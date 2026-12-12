# Copyright 2017 ForgeFlow, S.L.
# Copyright 2018 Tecnativa - Pedro M. Baeza
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0

import logging
from typing import ClassVar

from odoo import fields

from odoo.addons.l10n_es_aeat.tests.test_l10n_es_aeat_mod_base import (
    TestL10nEsAeatModBase,
)

_logger = logging.getLogger("aeat.vat.book")


class TestL10nEsAeatVatBookBase(TestL10nEsAeatModBase):
    debug = False
    taxes_sale: ClassVar[dict] = {
        # tax code: (base, tax_amount)
        "S_IVA21S": (1500, 315),
    }
    taxes_purchase: ClassVar[dict] = {
        # tax code: (base, tax_amount)
        "P_IVA21_SC": (230, 48.3),
        "P_IVA0_ND": (100, 21),
        "P_IVA21_IC_BC": (200, 42),
        "P_REQ05": (270, 1.35),
        "P_REQ014": (280, 3.92),
        "P_REQ52": (290, 15.08),
        "P_IRPF19": (1024, 194.56),
        "P_IVA21_IBC_GROUP": (1000, 210),
    }

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The tests run as an administrator, who gets the document layout
        # configurator instead of the report while the company has no layout
        cls.company.external_report_layout_id = cls.env.ref(
            "web.external_layout_standard"
        )


class TestL10nEsAeatVatBook(TestL10nEsAeatVatBookBase):
    def test_model_vat_book(self):
        # Customer with alternative AEAT identification
        self.customer.write(
            {
                "vat": False,
                "l10n_es_other_id": "ABC123456",
            }
        )
        # Purchase invoices
        self._invoice_purchase_create("2017-01-01")
        # Sale invoices
        sale = self._invoice_sale_create("2017-01-13")
        sale.ref = False
        self._invoice_refund(sale, "2017-01-14")
        # Deactivate a tax for checking that everything continues working
        tax = self.company._get_taxes_from_xmlids(["account_tax_template_p_iva21_sc"])
        tax.active = False
        # Create model
        # Company data are set by an administrator
        self.company.sudo().vat = "ES12345678Z"
        vat_book = self.env["l10n.es.vat.book"].create(
            {
                "name": "Test VAT Book",
                "company_id": self.company.id,
                "company_vat": "123456789",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": 2017,
                "period_type": "1T",
                "date_start": "2017-01-01",
                "date_end": "2017-03-31",
            }
        )
        _logger.debug("Calculate VAT Book 1T 2017")
        vat_book.button_calculate()
        # Check that the customer is not marked as "Without VAT"
        for line in vat_book.issued_line_ids:
            self.assertNotEqual(line.exception_text, self.env._("Without VAT"))
        for line in vat_book.rectification_issued_line_ids:
            self.assertNotEqual(line.exception_text, self.env._("Without VAT"))
        # Check issued invoices
        self.assertEqual(len(vat_book.issued_line_ids), 1)
        self.assertEqual(len(vat_book.issued_line_ids.tax_line_ids), 1)
        self.assertEqual(len(vat_book.rectification_issued_line_ids), 1)
        self.assertEqual(len(vat_book.rectification_issued_line_ids.tax_line_ids), 1)
        self.assertEqual(len(vat_book.issued_tax_summary_ids), 1)
        for line in vat_book.issued_line_ids:
            self.assertEqual(fields.Date.to_string(line.invoice_date), "2017-01-13")
            self.assertEqual(line.partner_id, self.customer)
            for tax_line in line.tax_line_ids:
                self.assertEqual(tax_line.base_amount, 1500)
                self.assertEqual(tax_line.tax_amount, 315)
        # Check issued refund invoices
        for line in vat_book.rectification_issued_line_ids:
            self.assertEqual(fields.Date.to_string(line.invoice_date), "2017-01-14")
            self.assertEqual(line.partner_id, self.customer)
            for tax_line in line.tax_line_ids:
                self.assertEqual(tax_line.base_amount, -1500)
                self.assertEqual(tax_line.tax_amount, -315)
        # Check tax summary for issued invoices
        for line in vat_book.issued_tax_summary_ids:
            self.assertEqual(line.base_amount, 0.0)
            self.assertEqual(line.tax_amount, 0.0)
        # Check tax summary for received invoices
        self.assertEqual(len(vat_book.received_tax_summary_ids), 8)
        rec_summaries = sorted(
            vat_book.received_tax_summary_ids,
            key=lambda line: line.tax_amount,
            reverse=True,
        )
        # P_IVA21_IBC_GROUP - IVA 21% Importaciones DUA bienes corrientes
        line = rec_summaries[0]
        self.assertAlmostEqual(line.base_amount, 1000)
        self.assertAlmostEqual(line.tax_amount, 210)
        # P_IVA21_SC - 21% IVA soportado (servicios corrientes)
        line = rec_summaries[1]
        self.assertAlmostEqual(line.base_amount, 230)
        self.assertAlmostEqual(line.tax_amount, 48.3)
        # P_IVA21_IC_BC - IVA 21% Adquisición Intracomunitaria. Bienes corrientes
        line = rec_summaries[2]
        self.assertAlmostEqual(line.base_amount, 200)
        self.assertAlmostEqual(line.tax_amount, 42)
        # P_IVA0_ND - 21% IVA Soportado no deducible
        line = rec_summaries[3]
        self.assertAlmostEqual(line.base_amount, 100)
        self.assertAlmostEqual(line.tax_amount, 21)
        # P_REQ52 - 5.2% Recargo de equivalencia sobre operaciones sujetas a IVA
        line = rec_summaries[4]
        self.assertAlmostEqual(line.base_amount, 290)
        self.assertAlmostEqual(line.tax_amount, 15.08)
        # P_REQ014 - 1.4% Recargo de equivalencia sobre operaciones sujetas a IVA
        line = rec_summaries[5]
        self.assertAlmostEqual(line.base_amount, 280)
        self.assertAlmostEqual(line.tax_amount, 3.92)
        # P_REQ05 - 0.5% Recargo de equivalencia sobre operaciones sujetas a IVA
        line = rec_summaries[6]
        self.assertAlmostEqual(line.base_amount, 270)
        self.assertAlmostEqual(line.tax_amount, 1.35)
        # P_IRPF19 - 19% Impuesto sobre la resta fisica
        line = rec_summaries[7]
        self.assertAlmostEqual(line.base_amount, 1024)
        self.assertAlmostEqual(line.tax_amount, -194.56)
        # Let's dig into this tax detail for checking the deductible amount
        tax_line = vat_book.received_line_ids.tax_line_ids.filtered(
            lambda x: "account_tax_template_p_iva0_nd" in x.tax_id.get_external_id()
        )
        self.assertAlmostEqual(tax_line.deductible_amount, 0)
        # Print to PDF
        report_pdf = self.env["ir.actions.report"]._render(
            "l10n_es_vat_book.act_report_vat_book_invoices_issued_pdf", vat_book.ids
        )
        self.assertGreaterEqual(len(report_pdf[0]), 1)
        report_pdf = self.env["ir.actions.report"]._render(
            "l10n_es_vat_book.act_report_vat_book_invoices_received_pdf", vat_book.ids
        )
        self.assertGreaterEqual(len(report_pdf[0]), 1)
        # Export to XLSX
        report_xlsx = self.env["ir.actions.report"]._render(
            "l10n_es_vat_book.l10n_es_vat_book_xlsx", vat_book.ids
        )
        self.assertGreaterEqual(len(report_xlsx[0]), 1)
        self.assertEqual(report_xlsx[1], "xlsx")
        # Check empty Vat Book
        vat_book.write(
            {
                "tax_agency_ids": [
                    (4, self.env.ref("l10n_es_aeat.aeat_tax_agency_araba").id)
                ],
            }
        )
        vat_book.button_calculate()
        self.assertEqual(len(vat_book.issued_line_ids), 0)
        self.assertEqual(len(vat_book.rectification_issued_line_ids), 0)
        self.assertEqual(len(vat_book.issued_tax_summary_ids), 0)


class TestL10nEsAeatVatBookCoreTaxes(TestL10nEsAeatVatBookBase):
    """Taxes of the Odoo core chart that the book did not list before."""

    taxes_sale: ClassVar[dict] = {
        "S_IVA0_EU_E_T": (1000, 0),
        "S_IVA0_BC": (1100, 0),
        "S_REQ1": (1200, 12),
        "S_IRPF24": (1300, -312),
    }
    taxes_purchase: ClassVar[dict] = {
        "P_IVA5_BI": (100, 5),
        "P_IVA10_IBI": (200, 20),
        "P_IVA5_IC_BI": (300, 15),
        "P_REQ026": (400, 1.04),
        "P_IRPF24": (500, -120),
    }

    def test_vat_book_core_taxes(self):
        self._invoice_sale_create("2024-01-10")
        self._invoice_purchase_create("2024-01-10")
        # Company data are set by an administrator
        self.company.sudo().vat = "ES12345678Z"
        vat_book = self.env["l10n.es.vat.book"].create(
            {
                "name": "Test VAT Book",
                "company_id": self.company.id,
                "company_vat": "123456789",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": 2024,
                "period_type": "1T",
                "date_start": "2024-01-01",
                "date_end": "2024-03-31",
            }
        )
        vat_book.button_calculate()
        for summaries, taxes in (
            (vat_book.issued_tax_summary_ids, self.taxes_sale),
            (vat_book.received_tax_summary_ids, self.taxes_purchase),
        ):
            self.assertEqual(len(summaries), len(taxes))
            for code, (base, amount) in taxes.items():
                summary = summaries.filtered(
                    lambda x, code=code: x.tax_id == self._get_taxes(code)
                )
                self.assertAlmostEqual(summary.base_amount, base, 2, code)
                self.assertAlmostEqual(summary.tax_amount, amount, 2, code)
