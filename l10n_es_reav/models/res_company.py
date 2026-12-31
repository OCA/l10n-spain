# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class ResCompany(models.Model):
    _inherit = "res.company"

    def _l10n_es_apply_fiscal_positions_by_state(self):
        """The REAV position replaces VAT taxes only, so in the Canary Islands
        it would remove the IGIC from the invoices: it is archived there, as its
        taxes are."""
        res = super()._l10n_es_apply_fiscal_positions_by_state()
        position = (
            self.env["account.chart.template"]
            .with_company(self)
            .ref("fp_reav", raise_if_not_found=False)
        )
        if position:
            position.active = not self._l10n_es_is_canary()
        return res
