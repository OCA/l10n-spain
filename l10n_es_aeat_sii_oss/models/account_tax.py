# Copyright 2021 FactorLibre - Rodrigo Bonilla <rodrigo.bonilla@factorlibre.com>
# Copyright 2021 Tecnativa - Pedro M. Baeza
# Copyright 2026 Dynapps
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, models

# Distance sales under the OSS scheme: not subject in Spain by the location rules
# and with the registration key 17. Same data as `l10n_eu_oss` of Odoo core.
OSS_TAX_VALUES = {
    "l10n_es_type": "no_sujeto_loc",
    "l10n_es_applicability": "01",
    "l10n_es_regime_code": "17",
}


class AccountTax(models.Model):
    _inherit = "account.tax"

    @api.model
    def _is_spanish_oss_tax(self, vals):
        """Whether these creation values are the ones of an OSS sale tax of a
        company with Spain as fiscal country."""
        if not vals.get("oss_country_id"):
            return False
        # `type_tax_use` is 'sale' by default
        if vals.get("type_tax_use", "sale") != "sale":
            return False
        company = self.env["res.company"].browse(
            vals.get("company_id") or self.env.company.id
        )
        return company.account_fiscal_country_id.code == "ES"

    @api.model_create_multi
    def create(self, vals_list):
        """Give the OSS taxes the Spanish data the SII takes the breakdown and the
        registration key from. Explicit values are respected."""
        return super().create(
            [
                {**OSS_TAX_VALUES, **vals} if self._is_spanish_oss_tax(vals) else vals
                for vals in vals_list
            ]
        )
