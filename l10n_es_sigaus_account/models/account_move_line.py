# Copyright 2023 Manuel Regidor <manuel.regidor@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class AccountMoveLine(models.Model):
    _name = "account.move.line"
    _inherit = ["account.move.line", "sigaus.line.mixin"]

    _sigaus_secondary_unit_fields = {
        "parent_id": "move_id",
        "date_field": "date",
        "qty_field": "quantity",
        "uom_field": "product_uom_id",
    }

    def unlink(self):
        if self.env.context.get("avoid_recursion") or self.env.context.get(
            "dynamic_unlink"
        ):
            return super().unlink()
        # Core tax-line sync must not trigger the SIGAUS recompute: product lines only.
        sigaus_invoices = self.filtered(
            lambda line: line.display_type == "product"
        ).move_id.filtered(
            lambda a: a.state == "draft" and a.is_sigaus and a.sigaus_is_date
        )
        res = super().unlink()
        if sigaus_invoices and not self.env.context.get("avoid_recursion"):
            sigaus_invoices.with_context(avoid_recursion=True)._delete_sigaus()
            sigaus_invoices.apply_sigaus()
        return res
