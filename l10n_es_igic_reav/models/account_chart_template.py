from odoo import models

from odoo.addons.account.models.chart_template import template


class AccountChartTemplate(models.AbstractModel):
    _inherit = "account.chart.template"

    @template("es_canary_common", "account.tax.group")
    def _get_es_canary_common_reav_account_tax_group(self):
        return self._parse_csv(
            "es_canary_common", "account.tax.group", module="l10n_es_igic_reav"
        )

    @template("es_canary_common", "account.tax")
    def _get_es_canary_common_reav_account_tax(self):
        return self._parse_csv(
            "es_canary_common", "account.tax", module="l10n_es_igic_reav"
        )

    @template("es_canary_common", "account.fiscal.position")
    def _get_es_canary_common_reav_account_fiscal_position(self):
        return self._parse_csv(
            "es_canary_common", "account.fiscal.position", module="l10n_es_igic_reav"
        )
