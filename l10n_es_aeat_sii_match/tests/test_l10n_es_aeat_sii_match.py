# Copyright 2023 Tecnativa - Víctor Martínez
# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import copy
import json
from unittest.mock import patch

from zeep.exceptions import Fault

from odoo import Command
from odoo.exceptions import UserError

from odoo.addons.l10n_es_aeat_sii_oca.tests.test_l10n_es_aeat_sii import (
    TestL10nEsAeatSiiBase,
)
from odoo.addons.l10n_es_aeat_sii_oca.tests.test_sii_send_batch import (
    FakeSiiService,
)

MIXIN_LOGGER = "odoo.addons.l10n_es_aeat_sii_match.models.sii_mixin"


class FakeSiiMatchService(FakeSiiService):
    """AEAT service that keeps the records it accepts and answers the queries
    with them, as the AEAT does: with the amounts and tax rates as text, and a
    record sent again as duplicated."""

    def __init__(self, results=None, faulty=()):
        super().__init__(results=results, faulty=faulty)
        self.registered = []
        self.queries = []
        # Numbers that the AEAT registers, but whose answer doesn't reach Odoo
        self.lost = set()
        # Numbers whose query fails
        self.failing_queries = set()

    def _answer(self, operation, header, payload):
        records = [payload] if isinstance(payload, dict) else payload
        if operation.startswith("Suministro"):
            for record in records:
                if self.find(record["IDFactura"]):
                    self.results[self._key(record["IDFactura"])] = {
                        "EstadoRegistro": "Incorrecto",
                        "CodigoErrorRegistro": 3000,
                        "DescripcionErrorRegistro": "Factura duplicada",
                        "RegistroDuplicado": {"EstadoRegistro": "Correcta"},
                    }
        res = super()._answer(operation, header, payload)
        if operation.startswith("Suministro"):
            for record, line in zip(records, res["RespuestaLinea"], strict=True):
                if line["EstadoRegistro"] == "Correcto":
                    self.register(record, res["CSV"])
            numbers = {
                record["IDFactura"]["NumSerieFacturaEmisor"] for record in records
            }
            if numbers & self.lost:
                raise TimeoutError("Read timed out")
        return res

    def _key(self, id_invoice):
        return (
            id_invoice["IDEmisorFactura"].get("NIF"),
            id_invoice["NumSerieFacturaEmisor"],
        )

    def find(self, id_invoice):
        """The registered record of an invoice."""
        for record in self.registered:
            if self._key(record["IDFactura"]) == self._key(id_invoice):
                return record
        return None

    def _aeat_format(self, values, key=None):
        if isinstance(values, dict):
            return {k: self._aeat_format(v, k) for k, v in values.items()}
        if isinstance(values, list):
            return [self._aeat_format(v, key) for v in values]
        if isinstance(values, float) or key == "TipoImpositivo":
            return f"{float(values):.2f}"
        return values

    def register(self, record, csv):
        """Store a record as the AEAT returns it in the queries."""
        if "FacturaExpedida" in record:
            data_key, sent_key = "DatosFacturaEmitida", "FacturaExpedida"
        else:
            data_key, sent_key = "DatosFacturaRecibida", "FacturaRecibida"
        registered = {
            "IDFactura": copy.deepcopy(record["IDFactura"]),
            "PeriodoLiquidacion": {
                key: str(value) for key, value in record["PeriodoLiquidacion"].items()
            },
            data_key: self._aeat_format(record[sent_key]),
            "DatosPresentacion": {"CSV": csv},
            "EstadoFactura": {"EstadoRegistro": "Correcta", "EstadoCuadre": "2"},
        }
        self.registered.append(registered)
        return registered

    def ConsultaLRFacturasEmitidas(self, header, query):
        return {
            "RegistroRespuestaConsultaLRFacturasEmitidas": self._query(
                "DatosFacturaEmitida", query
            )
        }

    def ConsultaLRFacturasRecibidas(self, header, query):
        return {
            "RegistroRespuestaConsultaLRFacturasRecibidas": self._query(
                "DatosFacturaRecibida", query
            )
        }

    def _query(self, data_key, query):
        self.queries.append(query)
        if "IDFactura" in query:
            if query["IDFactura"]["NumSerieFacturaEmisor"] in self.failing_queries:
                raise Fault("Codigo[1000].Servicio no disponible.")
            record = self.find(query["IDFactura"])
            return copy.deepcopy([record] if record else [])
        period = {key: str(value) for key, value in query["PeriodoLiquidacion"].items()}
        return copy.deepcopy(
            [
                rec
                for rec in self.registered
                if data_key in rec and rec["PeriodoLiquidacion"] == period
            ]
        )


class TestL10nEsAeatSiiMatch(TestL10nEsAeatSiiBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cron = cls.env.ref("l10n_es_aeat_sii_oca.invoice_send_to_sii")
        cls.tax_21 = cls.company._get_taxes_from_xmlids(
            ["account_tax_template_s_iva21b"]
        )

    @classmethod
    def _create_posted_invoice(cls, move_type="out_invoice", **vals):
        invoice = cls._create_invoice(move_type)
        invoice.write(vals)
        invoice.action_post()
        return invoice

    def _patch_aeat(self, connect):
        return patch.object(type(self.env["account.move"]), "_connect_aeat", connect)

    def _send(self, invoices, service, connect=None):
        invoices.send_sii_now()
        with (
            self._patch_aeat(connect or (lambda move, mapping_key: service)),
            self.enter_registry_test_mode(),
        ):
            # As the cron worker, which runs it with its own user
            self.cron.sudo().method_direct_trigger()

    def _contrast(self, invoices, service):
        with self._patch_aeat(lambda move, mapping_key: service):
            invoices.contrast_aeat()

    def _calculate_report(self, service, invoice_type="out"):
        report = self.env["l10n.es.aeat.sii.match.report"].create(
            {
                "name": "Test match",
                "fiscalyear": 2018,
                "period_type": "02",
                "invoice_type": invoice_type,
            }
        )
        with self._patch_aeat(lambda move, mapping_key: service):
            report.button_calculate()
        self.assertEqual(report.state, "calculated")
        return report

    def _find_key(self, values, key):
        """Value of the first occurrence of a key in a nested SII dict."""
        if isinstance(values, dict):
            if key in values:
                return values[key]
            values = list(values.values())
        if isinstance(values, list):
            for value in values:
                found = self._find_key(value, key)
                if found is not None:
                    return found
        return None

    def test_contrast_invoices(self):
        """The invoices sent, or whose send failed, are contrasted one by one: an
        AEAT error on one doesn't stop the rest, and an invoice the AEAT
        registered without Odoo getting the answer recovers its send state. An
        invoice not sent yet can't be contrasted."""
        sent = self._create_posted_invoice()
        with self.assertRaises(UserError):
            sent.contrast_aeat()
        service = FakeSiiMatchService()
        self._send(sent, service)
        # Posting queues the invoices for the next send
        lost = self._create_posted_invoice()
        rejected = self._create_posted_invoice()
        service.faulty = (rejected.name,)
        service.lost.add(lost.name)
        self._send(lost + rejected, service)
        self.assertEqual(sent.aeat_state, "sent")
        self.assertTrue(lost.aeat_send_failed)
        self.assertTrue(rejected.aeat_send_failed)
        service.failing_queries.add(sent.name)
        with (
            self._patch_aeat(lambda move, mapping_key: service),
            self.assertLogs(MIXIN_LOGGER, "ERROR"),
        ):
            (sent + lost + rejected).contrast_aeat()
        self.assertFalse(sent.sii_contrast_state)
        self.assertIn("Servicio no disponible", sent.sii_match_return)
        self.assertEqual(lost.sii_contrast_state, "correct")
        self.assertEqual(lost.aeat_state, "sent")
        self.assertEqual(
            lost.sii_csv,
            service.find(lost._get_aeat_invoice_dict()["IDFactura"])[
                "DatosPresentacion"
            ]["CSV"],
        )
        self.assertFalse(lost.aeat_send_error)
        self.assertFalse(lost.aeat_send_failed)
        self.assertEqual(rejected.sii_contrast_state, "no_exist")
        self.assertEqual(rejected.aeat_state, "not_sent")
        self.assertFalse(rejected.sii_csv)

    def test_send_duplicated(self):
        """A record already registered in the AEAT when sending it is contrasted,
        recovering the CSV of its first registration."""
        invoice = self._create_posted_invoice()
        service = FakeSiiMatchService()
        # Registered by a previous send whose answer didn't reach Odoo
        service.register(invoice._get_aeat_invoice_dict(), "CSV-FIRST")
        self._send(invoice, service)
        self.assertEqual(invoice.aeat_state, "sent")
        self.assertEqual(invoice.sii_csv, "CSV-FIRST")
        self.assertFalse(invoice.aeat_send_error)
        self.assertEqual(invoice.sii_contrast_state, "correct")

    def test_send_duplicated_contrast_fails(self):
        """A contrast of a duplicated record that fails keeps the send result."""
        invoice = self._create_posted_invoice()
        service = FakeSiiMatchService()
        service.register(invoice._get_aeat_invoice_dict(), "CSV-FIRST")

        def connect(move, mapping_key):
            if service.operations:  # The connection fails after the send
                raise OSError("Certificate expired")
            return service

        with self.assertLogs(MIXIN_LOGGER, "ERROR"):
            self._send(invoice, service, connect=connect)
        self.assertEqual(invoice.aeat_state, "sent")
        self.assertEqual(invoice.aeat_send_error, "3000 | Factura duplicada")
        self.assertFalse(invoice.sii_contrast_state)

    def test_contrast_differences(self):
        """The data the AEAT has that differs from the sent one is shown, and
        cleared once the AEAT has the right data."""
        invoice = self._create_invoice("out_invoice")
        invoice.invoice_line_ids.tax_ids = self.tax_21
        invoice.action_post()
        service = FakeSiiMatchService()
        self._send(invoice, service)
        registered = service.registered[0]
        right_data = copy.deepcopy(registered["DatosFacturaEmitida"])
        aeat_data = registered["DatosFacturaEmitida"]
        aeat_data["ImporteTotal"] = "99.00"
        aeat_data["Contraparte"]["NombreRazon"] = "Other partner"
        tax_lines = self._find_key(aeat_data, "DetalleIVA")
        tax_lines.append(dict(tax_lines[0], TipoImpositivo="10.00"))
        self._contrast(invoice, service)
        self.assertEqual(invoice.sii_contrast_state, "partially")
        query = service.queries[0]["IDFactura"]
        self.assertEqual(query["NumSerieFacturaEmisor"], invoice.name)
        self.assertEqual(query["IDEmisorFactura"]["NIF"], "U2687761C")
        differences = {
            difference.sii_field: difference
            for difference in invoice.sii_match_difference_ids
        }
        self.assertEqual(
            set(differences), {"ImporteTotal", "NombreRazon", "DetalleIVA[1]"}
        )
        total = differences["ImporteTotal"]
        self.assertEqual(float(total.sii_return_field_value), 99.0)
        self.assertEqual(float(total.sii_sent_field_value), invoice.amount_total)
        self.assertEqual(
            differences["NombreRazon"].sii_return_field_value, "Other partner"
        )
        extra_line = differences["DetalleIVA[1]"]
        self.assertEqual(
            json.loads(extra_line.sii_return_field_value)["TipoImpositivo"], "10.00"
        )
        self.assertFalse(extra_line.sii_sent_field_value)
        registered["DatosFacturaEmitida"] = right_data
        self._contrast(invoice, service)
        self.assertEqual(invoice.sii_contrast_state, "correct")
        self.assertEqual(invoice.sii_match_state, "2")
        # As the next request reads them
        invoice.invalidate_recordset(["sii_match_difference_ids"])
        self.assertFalse(invoice.sii_match_difference_ids)

    def test_supplier_invoices(self):
        """The supplier invoices are contrasted by the supplier's number and
        matched in the report by reference, date and supplier."""
        invoice = self._create_posted_invoice("in_invoice", ref="SUP-001")
        other_invoice = self._create_posted_invoice("in_invoice", ref="SUP-002")
        service = FakeSiiMatchService()
        # Sent together, so they share the CSV
        self._send(invoice + other_invoice, service)
        # Same reference and date, of a supplier without VAT
        no_vat_draft = self._create_invoice("in_invoice")
        no_vat_draft.write(
            {
                "ref": "SUP-001",
                "partner_id": self.env["res.partner"].create({"name": "No VAT"}).id,
            }
        )
        self._contrast(invoice, service)
        self.assertEqual(invoice.sii_contrast_state, "correct")
        query = service.queries[0]["IDFactura"]
        self.assertEqual(query["NumSerieFacturaEmisor"], "SUP-001")
        self.assertEqual(query["IDEmisorFactura"]["NIF"], "F35999705")
        report = self._calculate_report(service, invoice_type="in")
        self.assertEqual(report.number_records, 2)
        self.assertEqual(report.number_records_both, 2)
        self.assertEqual(report.number_records_correct, 2)
        self.assertEqual(other_invoice.sii_contrast_state, "correct")
        self.assertFalse(no_vat_draft.sii_contrast_state)

    def test_report(self):
        """The report shows the invoices only in the AEAT or only in Odoo, and
        contrasts the ones in both."""
        alone_invoice = self._create_posted_invoice()
        service = FakeSiiMatchService()
        self._send(alone_invoice, service)
        # Sent together, so they share the CSV and are matched by number
        together_invoices = (
            self._create_posted_invoice() + self._create_posted_invoice()
        )
        self._send(together_invoices, service)
        not_sent_invoice = self._create_posted_invoice()
        aeat_only = copy.deepcopy(service.registered[0])
        aeat_only["IDFactura"]["NumSerieFacturaEmisor"] = "OTHER/2018/0001"
        aeat_only["DatosPresentacion"]["CSV"] = "CSV-OTHER"
        service.registered.append(aeat_only)
        report = self._calculate_report(service)
        self.assertEqual(report.number_records, 5)
        self.assertEqual(report.number_records_both, 3)
        self.assertEqual(report.number_records_sii, 1)
        self.assertEqual(report.number_records_odoo, 1)
        self.assertEqual(report.number_records_correct, 3)
        self.assertEqual(report.number_records_no_exist, 2)
        self.assertEqual(
            set((alone_invoice + together_invoices).mapped("sii_contrast_state")),
            {"correct"},
        )
        aeat_result = report.result_ids.filtered(
            lambda result: result.invoice_location == "sii"
        )
        self.assertEqual(aeat_result.invoice, "OTHER/2018/0001")
        odoo_result = report.result_ids - aeat_result
        self.assertEqual(odoo_result.invoice_id, not_sent_invoice.id)

    def test_report_last_day_of_period(self):
        invoice = self._create_posted_invoice(invoice_date="2018-02-28")
        report = self._calculate_report(FakeSiiMatchService())
        self.assertEqual(report.number_records_odoo, 1)
        self.assertEqual(report.result_ids.invoice_id, invoice.id)

    def test_report_other_company_same_number(self):
        other_company = (
            self.env["res.company"]
            .sudo()
            .create(
                {"name": "Other company", "currency_id": self.company.currency_id.id}
            )
        )
        self.env["account.chart.template"].sudo()._load(
            template_code="es_pymes", company=other_company, install_demo=False
        )
        self.env.user.sudo().company_ids = [Command.link(other_company.id)]
        # The user works with both companies selected
        self.env = self.env(
            context=dict(
                self.env.context,
                allowed_company_ids=[self.company.id, other_company.id],
            )
        )
        other_invoice = (
            self.env["account.move"]
            .with_company(other_company)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": self.partner.id,
                    "invoice_date": "2018-02-01",
                    "invoice_line_ids": [
                        Command.create(
                            {"name": "Test line", "price_unit": 100, "quantity": 1}
                        )
                    ],
                }
            )
        )
        other_invoice.action_post()
        # An invoice of this company with the same number registered in the
        # AEAT from another software
        service = FakeSiiMatchService()
        service.registered.append(
            {
                "IDFactura": {
                    "IDEmisorFactura": {"NIF": "U2687761C"},
                    "NumSerieFacturaEmisor": other_invoice.name,
                    "FechaExpedicionFacturaEmisor": "01-02-2018",
                },
                "PeriodoLiquidacion": {"Ejercicio": "2018", "Periodo": "02"},
                "DatosFacturaEmitida": {"ImporteTotal": "121.00"},
                "DatosPresentacion": {"CSV": "CSV-OTHER-SOFTWARE"},
                "EstadoFactura": {"EstadoRegistro": "Correcta", "EstadoCuadre": "2"},
            }
        )
        report = self._calculate_report(service)
        self.assertEqual(report.company_id, self.company)
        self.assertEqual(report.number_records, 1)
        self.assertEqual(report.number_records_sii, 1)
        self.assertFalse(other_invoice.sii_contrast_state)
