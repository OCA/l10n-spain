from odoo import models

from odoo.addons.account.models.chart_template import template


class AccountChartTemplate(models.AbstractModel):
    _inherit = "account.chart.template"

    @template("es_common", "account.tax.group")
    def _get_es_common_reav_account_tax_group(self):
        return self._parse_csv("es_common", "account.tax.group", module="l10n_es_reav")

    @template("es_common", "account.tax")
    def _get_es_common_reav_account_tax(self):
        taxes = self._parse_csv("es_common", "account.tax", module="l10n_es_reav")
        for tax in taxes.values():
            tax["active"] = not self.env.company._l10n_es_is_canary()
        return taxes

    @template("es_common", "account.fiscal.position")
    def _get_es_common_reav_account_fiscal_position(self):
        positions = self._parse_csv(
            "es_common", "account.fiscal.position", module="l10n_es_reav"
        )
        # Installing the module on a company with its chart already loaded does
        # not adapt the chart to the state of the company
        positions["fp_reav"]["active"] = not self.env.company._l10n_es_is_canary()
        return positions
