# Copyright 2021 FactorLibre - Rodrigo Bonilla <rodrigo.bonilla@factorlibre.com>
# Copyright 2021 Tecnativa - Pedro M. Baeza
# Copyright 2026 Dynapps
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command

from odoo.addons.l10n_es_aeat_sii_oca.tests.test_l10n_es_aeat_sii import (
    TestL10nEsAeatSiiBase,
)


class TestL10nEsAeatSiiBaseOss(TestL10nEsAeatSiiBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.country_fr = cls.env.ref("base.fr")
        cls.env["l10n.eu.oss.wizard"].with_company(cls.company).create(
            {
                "company_id": cls.company.id,
                "general_tax": cls.company._get_taxes_from_xmlids(
                    ["account_tax_template_s_iva21b"]
                ).id,
                "todo_country_ids": [Command.set(cls.country_fr.ids)],
            }
        ).sudo().generate_eu_oss_taxes()
        cls.tax_fr = cls.env["account.tax"].search(
            [
                ("oss_country_id", "=", cls.country_fr.id),
                ("company_id", "=", cls.company.id),
            ]
        )
        cls.fpos_fr = cls.env["account.fiscal.position"].search(
            [("oss_oca", "=", True), ("company_id", "=", cls.company.id)]
        )

    def _create_tax(self, **vals):
        return self.env["account.tax"].create(
            {
                "name": "Test OSS tax",
                "amount": 20,
                "company_id": self.company.id,
                "oss_country_id": self.country_fr.id,
                **vals,
            }
        )

    def _create_oss_invoice(self, taxes, move_type="out_invoice"):
        return self.env["account.move"].create(
            {
                "move_type": move_type,
                "partner_id": self.partner.id,
                "invoice_date": "2021-07-01",
                "fiscal_position_id": self.fpos_fr.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "price_unit": 100,
                            "quantity": 1,
                            "tax_ids": [Command.set(tax.ids)],
                        },
                    )
                    for tax in taxes
                ],
            }
        )

    def test_wizard_tax_data(self):
        """The wizard of l10n_eu_oss_oca creates taxes ready for the SII."""
        self.assertEqual(len(self.tax_fr), 1)
        self.assertEqual(self.tax_fr.amount, 20)
        self.assertEqual(self.tax_fr.l10n_es_type, "no_sujeto_loc")
        self.assertEqual(self.tax_fr.l10n_es_applicability, "01")
        self.assertEqual(self.tax_fr.l10n_es_regime_code, "17")

    def test_invoice_sii_oss(self):
        for move_type, sign in (("out_invoice", 1), ("out_refund", -1)):
            with self.subTest(move_type=move_type):
                invoice = self._create_oss_invoice(self.tax_fr, move_type)
                self.assertEqual(invoice.amount_total, 120)
                res = invoice._get_aeat_invoice_dict()["FacturaExpedida"]
                # The French VAT is not in the total for the AEAT
                self.assertEqual(res["ImporteTotal"], sign * 100)
                self.assertEqual(res["ClaveRegimenEspecialOTrascendencia"], "17")
                self.assertIn(
                    f"'ImporteTAIReglasLocalizacion': {sign * 100.0}",
                    str(res["TipoDesglose"]),
                )
                self.assertNotIn("'Sujeta'", str(res["TipoDesglose"]))

    def test_invoice_sii_oss_simplified(self):
        self.partner.aeat_simplified_invoice = True
        res = self._create_oss_invoice(self.tax_fr)._get_aeat_invoice_dict()
        self.assertEqual(res["FacturaExpedida"]["ImporteTotal"], 100)
        self.assertEqual(res["FacturaExpedida"]["TipoFactura"], "F2")

    def test_tax_explicit_data(self):
        tax = self._create_tax(l10n_es_type="exento", l10n_es_regime_code="01")
        self.assertEqual(tax.l10n_es_type, "exento")
        self.assertEqual(tax.l10n_es_regime_code, "01")

    def test_tax_out_of_oss(self):
        """Other taxes keep the default data of Odoo core."""
        for vals in (
            {"oss_country_id": False},
            {"type_tax_use": "purchase"},
        ):
            with self.subTest(vals=vals):
                tax = self._create_tax(name=f"Test {vals}", **vals)
                self.assertEqual(tax.l10n_es_type, "sujeto")
                self.assertFalse(tax.l10n_es_regime_code)

    def test_tax_foreign_company(self):
        """A company of another country does not get Spanish data."""
        company = (
            self.env["res.company"]
            .sudo()
            .create({"name": "French company", "country_id": self.country_fr.id})
        )
        self.assertFalse(
            self.env["account.tax"]._is_spanish_oss_tax(
                {"oss_country_id": self.env.ref("base.es").id, "company_id": company.id}
            )
        )
