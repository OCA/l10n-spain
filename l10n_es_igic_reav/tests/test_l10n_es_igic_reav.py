from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestL10nEsIgicReav(TransactionCase):
    def _check_coa_loading(self, coa):
        company = self.env["res.company"].create({"name": f"Canary Company {coa}"})
        chart_template = self.env["account.chart.template"].with_company(company)
        chart_template.try_loading(coa, company=company, install_demo=False)
        self.assertEqual(company.chart_template, coa, "Created with wrong COA")
        fiscal_position = chart_template.ref("fp_igic_reav")
        purchase_reav = chart_template.ref("account_tax_template_p_igic_reav0")
        sale_reav = chart_template.ref("account_tax_template_s_igic_reav0")
        for src, dest in (
            ("account_tax_template_igic_sop_5", purchase_reav),
            ("account_tax_template_igic_sop_7_s", purchase_reav),
            ("account_tax_template_igic_r_7", sale_reav),
        ):
            self.assertEqual(fiscal_position.map_tax(chart_template.ref(src)), dest)

    def test_01_es_canary_pymes(self):
        self._check_coa_loading("es_canary_pymes")

    def test_02_es_canary_full(self):
        self._check_coa_loading("es_canary_full")

    def test_03_es_canary_assoc(self):
        self._check_coa_loading("es_canary_assoc")
