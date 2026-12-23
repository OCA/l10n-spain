# Copyright 2023 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
from unittest.mock import MagicMock, patch

from odoo.exceptions import UserError

from odoo.addons.l10n_es_aeat_sii_oca.tests.test_l10n_es_aeat_sii import (
    TestL10nEsAeatSiiBase,
)
from odoo.addons.l10n_es_aeat_sii_oca.tests.test_sii_send_batch import (
    FakeSiiService,
)


class TestL10nEsAeatSiiMatch(TestL10nEsAeatSiiBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(
            context=dict(
                cls.env.context,
                test_queue_job_no_delay=True,  # no jobs thanks
            )
        )
        cls.invoice.action_post()
        cls.invoice = cls.env[cls.invoice._name].browse(cls.invoice.id)

    def test_invoice_diffs_values(self):
        self._activate_certificate()
        invoice = self.invoice
        invoice.aeat_state = "sent"
        invoice.sii_csv = invoice._get_aeat_invoice_dict()
        res = invoice._get_diffs_values(invoice.sii_csv)
        self.assertEqual(res, [])

    def _aeat_consulta_response(self, csv):
        return {
            "RegistroRespuestaConsultaLRFacturasEmitidas": [
                {
                    "IDFactura": {"NumSerieFacturaEmisor": self.invoice.name},
                    "DatosPresentacion": {"CSV": csv},
                    "EstadoFactura": {
                        "EstadoRegistro": "AceptadoConCSV",
                        "EstadoCuadre": "5",
                    },
                }
            ]
        }

    def test_contrast_aeat_recovers_duplicate_error(self):
        """A "3000 - Factura duplicada" send error means AEAT already has the
        invoice registered, but Odoo never stored aeat_state/sii_csv. Contrasting
        it must recover the real send state, not just the informational fields.
        """
        self._activate_certificate()
        invoice = self.invoice
        invoice.write(
            {
                "aeat_state": "not_sent",
                "aeat_send_failed": True,
                "aeat_send_error": "3000 | Factura duplicada",
                "sii_csv": False,
            }
        )
        fake_serv = MagicMock()
        fake_serv.ConsultaLRFacturasEmitidas.return_value = (
            self._aeat_consulta_response("FAKECSV123")
        )
        with patch.object(type(invoice), "_connect_aeat", return_value=fake_serv):
            invoice.contrast_aeat()
        self.assertEqual(invoice.aeat_state, "sent")
        self.assertEqual(invoice.sii_csv, "FAKECSV123")
        self.assertFalse(invoice.aeat_send_error)
        self.assertFalse(invoice.aeat_send_failed)
        self.assertEqual(invoice.sii_contrast_state, "correct")

    def test_send_duplicated_contrasts_with_aeat(self):
        """A record already registered in the AEAT when sending it is contrasted,
        recovering the CSV of its first registration."""
        self._activate_certificate()
        invoice = self.invoice
        company_nif = self.company.partner_id._parse_aeat_vat_info()[2]
        service = FakeSiiService(
            results={
                (company_nif, invoice.name): {
                    "EstadoRegistro": "Incorrecto",
                    "CodigoErrorRegistro": 3000,
                    "DescripcionErrorRegistro": "Factura duplicada",
                    "RegistroDuplicado": {"EstadoRegistro": "Correcta"},
                },
            }
        )

        def consulta(header, inv_dict):
            # The AEAT returns the data of the registered invoice
            res = self._aeat_consulta_response("FAKECSV123")
            res["RegistroRespuestaConsultaLRFacturasEmitidas"][0][
                "DatosFacturaEmitida"
            ] = json.loads(invoice.aeat_content_sent)["FacturaExpedida"]
            return res

        service.ConsultaLRFacturasEmitidas = consulta
        invoice.send_sii_now()
        with patch.object(
            type(invoice), "_connect_aeat", lambda move, mapping_key: service
        ):
            self.env.ref(
                "l10n_es_aeat_sii_oca.invoice_send_to_sii"
            ).method_direct_trigger()
        self.assertEqual(invoice.aeat_state, "sent")
        self.assertEqual(invoice.sii_csv, "FAKECSV123")
        self.assertEqual(invoice.sii_contrast_state, "correct")

    def test_contrast_aeat_not_found_in_aeat(self):
        """When AEAT has no record at all, contrasting must not raise nor
        invent a send state - it just reports "no_exist" for manual review.
        """
        self._activate_certificate()
        invoice = self.invoice
        invoice.write(
            {
                "aeat_state": "not_sent",
                "aeat_send_failed": True,
                "aeat_send_error": "3000 | Factura duplicada",
                "sii_csv": False,
            }
        )
        fake_serv = MagicMock()
        fake_serv.ConsultaLRFacturasEmitidas.return_value = {
            "RegistroRespuestaConsultaLRFacturasEmitidas": []
        }
        with patch.object(type(invoice), "_connect_aeat", return_value=fake_serv):
            invoice.contrast_aeat()
        self.assertEqual(invoice.sii_contrast_state, "no_exist")
        self.assertFalse(invoice.sii_csv)
        self.assertEqual(invoice.aeat_state, "not_sent")

    def test_contrast_aeat_duplicated_of_other_document(self):
        """The record found in the AEAT is the original bill, not the refund
        entered with its same number and date."""
        self._activate_certificate()
        moves = self.env["account.move"]
        service = FakeSiiService()
        for move_type in ("in_invoice", "in_refund"):
            move = self._create_invoice(move_type)
            move.ref = "SUP-1"
            move.action_post()
            moves |= move
        bill, refund = moves
        supplier_nif = bill.partner_id._parse_aeat_vat_info()[2]

        def consulta(header, inv_dict):
            return {
                "RegistroRespuestaConsultaLRFacturasRecibidas": [
                    {
                        "IDFactura": inv_dict["IDFactura"],
                        "DatosPresentacion": {"CSV": bill.sii_csv},
                        "DatosFacturaRecibida": {},
                        "EstadoFactura": {
                            "EstadoRegistro": "Correcta",
                            "EstadoCuadre": "3",
                        },
                    }
                ]
            }

        service.ConsultaLRFacturasRecibidas = consulta
        cron = self.env.ref("l10n_es_aeat_sii_oca.invoice_send_to_sii")
        with patch.object(
            type(bill), "_connect_aeat", lambda move, mapping_key: service
        ):
            bill.send_sii_now()
            cron.method_direct_trigger()
            service.results[(supplier_nif, "SUP-1")] = {
                "EstadoRegistro": "Incorrecto",
                "CodigoErrorRegistro": 3000,
                "DescripcionErrorRegistro": "Factura duplicada",
                "RegistroDuplicado": {"EstadoRegistro": "Correcta"},
            }
            refund.send_sii_now()
            cron.method_direct_trigger()
            refund.contrast_aeat()
        self.assertTrue(bill.sii_csv)
        self.assertFalse(refund.sii_csv)
        self.assertEqual(refund.aeat_state, "not_sent")
        self.assertTrue(refund.aeat_send_failed)
        self.assertEqual(refund.sii_contrast_state, "no_exist")

    def test_contrast_aeat_guard_rejects_never_sent(self):
        """An invoice that was never even attempted (no send, no failure) has
        nothing to contrast and must keep raising, as before."""
        invoice = self.invoice
        invoice.write(
            {"aeat_state": "not_sent", "aeat_send_failed": False, "sii_csv": False}
        )
        with self.assertRaises(UserError):
            invoice.contrast_aeat()

    def test_contrast_aeat_batch_continues_after_error(self):
        """Contrasting several invoices at once must not crash nor stop the
        batch just because one invoice raises (e.g. an AEAT communication
        error): it must record the error on that invoice and keep
        contrasting the rest.
        """
        self._activate_certificate()
        invoice = self.invoice
        invoice.write({"aeat_state": "sent", "sii_csv": "FAKECSV000"})
        invoice2 = self._create_invoice("out_invoice")
        invoice2.name = "INV002"
        invoice2.action_post()
        invoice2.write({"aeat_state": "sent", "sii_csv": "FAKECSV111"})
        fake_serv = MagicMock()
        fake_serv.ConsultaLRFacturasEmitidas.side_effect = [
            Exception("AEAT communication error"),
            {"RegistroRespuestaConsultaLRFacturasEmitidas": []},
        ]
        with patch.object(type(invoice), "_connect_aeat", return_value=fake_serv):
            (invoice + invoice2).contrast_aeat()
        self.assertFalse(invoice.sii_contrast_state)
        self.assertIn("AEAT communication error", invoice.sii_match_return)
        self.assertEqual(invoice2.sii_contrast_state, "no_exist")
