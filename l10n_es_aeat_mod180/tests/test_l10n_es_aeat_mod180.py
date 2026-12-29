# Copyright 2025 Netkia Soluciones SLU - Carlos Sainz-Pardo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError

from odoo.addons.l10n_es_aeat.tests.test_l10n_es_aeat_mod_base import (
    TestL10nEsAeatModBase,
)


class TestL10nEsAeatMod180(TestL10nEsAeatModBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.supplier.write(
            {
                "vat": "ES12345678Z",
                "state_id": cls.env.ref("base.state_es_s").id,
                "zip": "39300",
                "country_id": cls.env.ref("base.es").id,
            }
        )
        cls.real_estate_1 = cls._real_estate_create(
            "Inmueble 1",
            "8374992BV4192Q4560EG",
            cls.env.ref("base.state_es_s"),
            "Torrelavega",
            "39300",
            municipality_code="39087",
        )
        # The city is a locality of another municipality
        cls.real_estate_2 = cls._real_estate_create(
            "Inmueble 2",
            "7466896WH0452Y6611MK",
            cls.env.ref("base.state_es_tf"),
            "Los Cancajos",
            "38712",
            municipality="Breña Baja",
            municipality_code="38009",
        )

    @classmethod
    def _real_estate_create(
        cls,
        name,
        reference,
        state,
        city,
        zip_code,
        municipality=False,
        municipality_code=False,
    ):
        return cls.env["l10n.es.aeat.real_estate"].create(
            {
                "name": name,
                "company_id": cls.company.id,
                "partner_id": cls.supplier.id,
                "address_type": "CALLE",
                "address": "Prueba",
                "number_type": "NUM",
                "number": 5,
                "state_id": state.id,
                "city": city,
                "municipality": municipality,
                "municipality_code": municipality_code,
                "zip": zip_code,
                "reference": reference,
            }
        )

    @classmethod
    def _invoice_create(cls, dt, lines):
        """Create a purchase invoice. lines: [(price, tax_code, real_estate)]"""
        invoice_lines = []
        for price, tax_code, real_estate in lines:
            invoice_lines.append(
                (
                    0,
                    0,
                    {
                        "name": f"Rent {tax_code}",
                        "account_id": cls.accounts["600000"].id,
                        "price_unit": price,
                        "quantity": 1,
                        "tax_ids": [(6, 0, cls._get_taxes(tax_code).ids)],
                        "l10n_es_aeat_real_estate_id": real_estate.id,
                    },
                )
            )
        invoice = cls.env["account.move"].create(
            {
                "company_id": cls.company.id,
                "partner_id": cls.supplier.id,
                "invoice_date": dt,
                "move_type": "in_invoice",
                "journal_id": cls.journal_purchase.id,
                "invoice_line_ids": invoice_lines,
            }
        )
        invoice.action_post()
        return invoice

    def _create_model_180(self, year=2023):
        report = self.env["l10n.es.aeat.mod180.report"].create(
            {
                "name": f"999000000{year}",
                "company_id": self.company.id,
                "company_vat": "B87530432",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": year,
                "period_type": "0A",
                "date_start": f"{year}-01-01",
                "date_end": f"{year}-12-31",
            }
        )
        report.button_calculate()
        return report

    def _fee_tax_line_amount(self, report):
        return sum(
            report.tax_line_ids.filtered(lambda x: x.field_number == 3).mapped("amount")
        )

    def test_recipient_records(self):
        self._invoice_create("2023-01-15", [(1000, "P_IRPF19A", self.real_estate_1)])
        self._invoice_create("2023-06-15", [(1000, "P_IRPF20A", self.real_estate_1)])
        self._invoice_create("2023-02-15", [(500, "P_IRPF19A", self.real_estate_2)])
        to_refund = self._invoice_create(
            "2023-03-15", [(300, "P_IRPF20A", self.real_estate_1)]
        )
        self._invoice_refund(to_refund, "2023-04-15")
        report = self._create_model_180()
        records = report.recipient_record_ids
        # One record per recipient and real estate, the same year refund nets out
        self.assertEqual(len(records), 2)
        record_1 = records.filtered(
            lambda x: x.l10n_es_aeat_real_estate_id == self.real_estate_1
        )
        self.assertAlmostEqual(record_1.retentions_base, 2000)
        self.assertAlmostEqual(record_1.retentions_fee, 390)
        # Last applied percentage, always positive
        self.assertAlmostEqual(record_1.retentions_percentage, 20)
        self.assertEqual(record_1.sign, " ")
        self.assertEqual(record_1.accrual_year, 0)
        record_2 = records - record_1
        self.assertAlmostEqual(record_2.retentions_base, 500)
        self.assertAlmostEqual(record_2.retentions_fee, 95)
        self.assertAlmostEqual(record_2.retentions_percentage, 19)
        self.assertEqual(report.casilla_01, 2)
        self.assertAlmostEqual(report.casilla_02, 2500)
        self.assertAlmostEqual(report.casilla_03, 485)
        self.assertAlmostEqual(report.casilla_03, self._fee_tax_line_amount(report))
        self.assertEqual(report.sign, " ")
        self.assertEqual(report.error_count, 0)
        action = record_1.action_get_base_move_lines()
        self.assertEqual(len(action["domain"][0][2]), 4)
        report.button_confirm()
        self.assertEqual(report.state, "done")

    def test_previous_year_refund(self):
        invoice = self._invoice_create(
            "2022-12-01", [(1000, "P_IRPF19A", self.real_estate_1)]
        )
        self._invoice_refund(invoice, "2023-02-01")
        self._invoice_create("2023-03-01", [(1000, "P_IRPF19A", self.real_estate_1)])
        report = self._create_model_180()
        records = report.recipient_record_ids
        self.assertEqual(len(records), 2)
        refund_record = records.filtered("accrual_year")
        self.assertEqual(refund_record.accrual_year, 2022)
        self.assertEqual(refund_record.sign, "N")
        self.assertAlmostEqual(refund_record.retentions_base, -1000)
        self.assertAlmostEqual(refund_record.retentions_fee, -190)
        current_record = records - refund_record
        self.assertEqual(current_record.sign, " ")
        self.assertAlmostEqual(current_record.retentions_base, 1000)
        self.assertAlmostEqual(report.casilla_02, 0)
        self.assertEqual(report.sign, " ")

    def test_several_real_estates_same_invoice(self):
        self._invoice_create(
            "2023-05-01",
            [
                (100.03, "P_IRPF19A", self.real_estate_1),
                (200.07, "P_IRPF19A", self.real_estate_2),
            ],
        )
        report = self._create_model_180()
        self.assertEqual(len(report.recipient_record_ids), 2)
        self.assertAlmostEqual(report.casilla_02, 300.10)
        self.assertAlmostEqual(report.casilla_03, self._fee_tax_line_amount(report))

    def test_missing_real_estate(self):
        invoice = self._invoice_create(
            "2023-05-01",
            [
                (1000, "P_IRPF19A", self.real_estate_1),
                (500, "P_IRPF19A", self.env["l10n.es.aeat.real_estate"]),
            ],
        )
        report = self._create_model_180()
        self.assertEqual(len(report.recipient_record_ids), 1)
        self.assertEqual(len(report.missing_real_estate_line_ids), 1)
        self.assertEqual(report.error_count, 1)
        action = report.action_view_missing_real_estate_lines()
        self.assertEqual(
            action["domain"][0][2], report.missing_real_estate_line_ids.ids
        )
        with self.assertRaises(UserError):
            report.button_confirm()
        invoice.invoice_line_ids.filtered(
            lambda x: not x.l10n_es_aeat_real_estate_id
        ).l10n_es_aeat_real_estate_id = self.real_estate_2
        report.button_recalculate()
        self.assertEqual(len(report.recipient_record_ids), 2)
        self.assertFalse(report.missing_real_estate_line_ids)
        report.button_confirm()
        self.assertEqual(report.state, "done")

    def test_missing_partner_state(self):
        self._invoice_create("2023-05-01", [(1000, "P_IRPF19A", self.real_estate_1)])
        self.supplier.write({"state_id": False, "zip": False})
        report = self._create_model_180()
        self.assertEqual(report.error_count, 1)
        with self.assertRaises(UserError):
            report.button_confirm()

    def test_export_boe(self):
        invoice = self._invoice_create(
            "2022-12-01", [(1000, "P_IRPF19A", self.real_estate_1)]
        )
        self._invoice_refund(invoice, "2023-02-01")
        self._invoice_create("2023-03-01", [(2000, "P_IRPF19A", self.real_estate_2)])
        report = self._create_model_180()
        wizard = self.env["l10n.es.aeat.report.export_to_boe"].create({})
        content = wizard.action_get_file_from_config(report).decode("iso-8859-1")
        self.assertEqual(len(content), 500 * 3)
        header, *recipients = (
            content[i : i + 500] for i in range(0, len(content), 500)
        )
        # Type 1 record
        self.assertEqual(header[:8], "11802023")
        self.assertEqual(header[135:144], "000000002")
        self.assertEqual(header[144], " ")
        self.assertEqual(header[145:160], "000000000100000")
        # Withholdings are unsigned: refund 190 + current 380
        self.assertEqual(header[160:175], "000000000057000")
        records = dict(zip(report.recipient_record_ids, recipients, strict=True))
        refund_record = report.recipient_record_ids.filtered("accrual_year")
        current_record = report.recipient_record_ids - refund_record
        # Type 2 record: previous year refund
        line = records[refund_record]
        self.assertEqual(line[:8], "21802023")
        self.assertEqual(line[8:17], "B87530432")
        self.assertEqual(line[17:26], "12345678Z")
        self.assertEqual(line[26:35], " " * 9)
        self.assertEqual(line[75:77], "39")
        self.assertEqual(line[78], "N")
        self.assertEqual(line[79:92], "0000000100000")
        self.assertEqual(line[92:96], "1900")
        self.assertEqual(line[96:109], "0000000019000")
        self.assertEqual(line[109:113], "2022")
        self.assertEqual(line[255:285].strip(), "")
        self.assertEqual(line[285:315].strip(), "TORRELAVEGA")
        self.assertEqual(line[315:320], "39087")
        self.assertEqual(line[320:322], "39")
        # Type 2 record: La Palma real estate
        line = records[current_record]
        self.assertEqual(line[78], " ")
        self.assertEqual(line[79:92], "0000000200000")
        self.assertEqual(line[109:113], "0000")
        self.assertEqual(line[255:285].strip(), "LOS CANCAJOS")
        self.assertEqual(line[285:315].strip(), "BREÑA BAJA")
        self.assertEqual(line[315:320], "38009")
        self.assertEqual(line[320:322], "53")
        self.assertEqual(line[322:327], "38712")
