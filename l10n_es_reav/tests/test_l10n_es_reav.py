# Copyright 2026 Juan Carlos Oñate - Tecnativa <juancarlos.onate@tecnativa.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
import importlib.util

from odoo.tests import tagged
from odoo.tools.misc import file_path

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestL10nEsReav(AccountTestInvoicingCommon):
    @classmethod
    @AccountTestInvoicingCommon.setup_chart_template("es_pymes")
    def setUpClass(cls):
        super().setUpClass()
        ChartTemplate = cls.env["account.chart.template"]
        cls.tax_p_reav = ChartTemplate.ref("account_tax_template_p_reav0")
        cls.tax_s_reav = ChartTemplate.ref("account_tax_template_s_reav0")
        cls.fp_reav = ChartTemplate.ref("fp_reav")
        cls.partner_a.property_account_position_id = cls.fp_reav

    def test_reav_on_customer_invoice(self):
        invoice = self.init_invoice(
            "out_invoice", partner=self.partner_a, products=self.product_a
        )
        self.assertEqual(invoice.fiscal_position_id, self.fp_reav)
        self.assertEqual(invoice.invoice_line_ids.tax_ids, self.tax_s_reav)
        self.assertEqual(invoice.l10n_es_regime_code, "05")

    def test_reav_on_vendor_bill(self):
        bill = self.init_invoice(
            "in_invoice", partner=self.partner_a, products=self.product_a
        )
        self.assertEqual(bill.fiscal_position_id, self.fp_reav)
        self.assertEqual(bill.invoice_line_ids.tax_ids, self.tax_p_reav)
        self.assertEqual(bill.l10n_es_regime_code, "05")

    def test_reav_not_available_in_canary_islands(self):
        """The REAV position would remove the IGIC from the invoices, so it is
        archived with its taxes in the companies of the Canary Islands, when the
        state is set and when the module is installed"""
        records = (self.fp_reav, self.tax_s_reav, self.tax_p_reav)
        self.env.company.state_id = self.env.ref("base.state_es_gc")
        for record in records:
            self.assertFalse(record.active)
            record.active = True
        module = self.env["ir.module.module"]._get("l10n_es_reav")
        module.state = "to install"
        module.state = "installed"
        for record in records:
            self.assertFalse(record.active)
        self.env.company.state_id = self.env.ref("base.state_es_m")
        for record in records:
            self.assertTrue(record.active)

    def test_reav_taxes_are_vat(self):
        """The REAV taxes are VAT ones (VERI*FACTU tax 01), with the travel
        agencies regime code."""
        for tax in self.tax_p_reav | self.tax_s_reav:
            self.assertEqual(tax.l10n_es_applicability, "01")
            self.assertEqual(tax.l10n_es_regime_code, "05")

    def test_only_the_reav_fiscal_position(self):
        """The module adds only the REAV fiscal position, without country, so it
        never becomes the domestic one of the company."""
        positions = self.env["account.fiscal.position"].search(
            [("company_id", "=", self.env.company.id)]
        )
        reav_positions = positions.filtered(
            lambda position: "reav" in position.get_external_id()[position.id]
        )
        self.assertEqual(reav_positions, self.fp_reav)
        self.assertFalse(self.fp_reav.country_id)
        self.assertNotEqual(self.env.company.domestic_fiscal_position_id, self.fp_reav)

    def _product_with_taxes(self, sale_tax, purchase_tax):
        ChartTemplate = self.env["account.chart.template"]
        return self.product_a.copy(
            {
                "taxes_id": [
                    (6, 0, ChartTemplate.ref(f"account_tax_template_{sale_tax}").ids)
                ],
                "supplier_taxes_id": [
                    (
                        6,
                        0,
                        ChartTemplate.ref(f"account_tax_template_{purchase_tax}").ids,
                    )
                ],
            }
        )

    def test_reav_other_rates(self):
        """The VAT of any rate is replaced, not only the 21 %: with the
        REAV position a tax that is not replaced would be removed. The 5 % is
        archived by the chart and is used once activated."""
        ChartTemplate = self.env["account.chart.template"]
        for xmlid in ("s_iva5s", "p_iva5_bc"):
            ChartTemplate.ref(f"account_tax_template_{xmlid}").active = True
        products = self._product_with_taxes(
            "s_iva10b", "p_iva10_sc"
        ) | self._product_with_taxes("s_iva0b", "p_iva0_s_bc")
        products |= self._product_with_taxes("s_iva0s", "p_iva10_nd")
        products |= self._product_with_taxes("s_iva5s", "p_iva5_bc")
        invoice = self.init_invoice(
            "out_invoice", partner=self.partner_a, products=products
        )
        for line in invoice.invoice_line_ids:
            self.assertEqual(line.tax_ids, self.tax_s_reav)
        bill = self.init_invoice(
            "in_invoice", partner=self.partner_a, products=products
        )
        for line in bill.invoice_line_ids:
            self.assertEqual(line.tax_ids, self.tax_p_reav)

    def test_reav_tax_without_reav_position(self):
        """A REAV tax put on a product only applies with the REAV position"""
        product = self.product_a.copy({"taxes_id": [(6, 0, self.tax_s_reav.ids)]})
        invoice = self.init_invoice(
            "out_invoice", partner=self.partner_b, products=product
        )
        self.assertNotEqual(invoice.fiscal_position_id, self.fp_reav)
        self.assertFalse(invoice.invoice_line_ids.tax_ids)

    def _run_migration(self):
        script = file_path("l10n_es_reav/migrations/20.0.1.0.0/post-migration.py")
        spec = importlib.util.spec_from_file_location(
            "odoo.addons.l10n_es_reav.migrations.post_migration", script
        )
        post_migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(post_migration)
        # Without the frame of the Odoo migration manager that its decorator
        # inspects
        post_migration.migrate.__wrapped__(self.env, "18.0.1.0.0")

    def test_migration(self):
        """The migration from 18.0 fills the regime code and the applicability
        of the REAV taxes without changing a value already set, and warns about
        the products with REAV taxes"""
        self.env.cr.execute(
            """UPDATE account_tax SET l10n_es_regime_code = NULL,
               l10n_es_applicability = NULL WHERE id = %s""",
            [self.tax_s_reav.id],
        )
        self.env.cr.execute(
            "UPDATE account_tax SET l10n_es_regime_code = '01' WHERE id = %s",
            [self.tax_p_reav.id],
        )
        product = self.product_a.copy(
            {"name": "Old REAV product", "taxes_id": [(6, 0, self.tax_s_reav.ids)]}
        )
        with self.assertLogs("odoo.addons.l10n_es_reav", "WARNING") as logs:
            self._run_migration()
        self.assertIn(product.display_name, logs.output[0])
        (self.tax_s_reav | self.tax_p_reav).invalidate_recordset()
        self.assertEqual(self.tax_s_reav.l10n_es_regime_code, "05")
        self.assertEqual(self.tax_s_reav.l10n_es_applicability, "01")
        self.assertEqual(self.tax_p_reav.l10n_es_regime_code, "01")
