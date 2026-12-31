# Copyright 2023 Manuel Regidor <manuel.regidor@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, models
from odoo.tools import float_compare


class SaleOrderLine(models.Model):
    _name = "sale.order.line"
    _inherit = ["sale.order.line", "sigaus.line.mixin"]

    _sigaus_secondary_unit_fields = {
        "parent_id": "order_id",
        "date_field": "date_order",
        "qty_field": "product_uom_qty",
        "uom_field": "product_uom",
        "invoice_lines_field": "invoice_lines",
    }

    def _prepare_invoice_line(self, **optional_values):
        """Transfer SIGAUS value from SOL to invoice."""
        res = super()._prepare_invoice_line(**optional_values)
        res["is_sigaus"] = self.is_sigaus
        return res

    @api.depends("is_sigaus")
    def _compute_invoice_status(self):
        precision = self.env["decimal.precision"].precision_get(
            "Product Unit of Measure",
        )
        sigaus_lines = self.filtered("is_sigaus")
        for line in sigaus_lines:
            if line.state == "sale" and (
                float_compare(
                    line.qty_invoiced,
                    line.product_uom_qty,
                    precision_digits=precision,
                )
                >= 0
            ):
                line.invoice_status = "invoiced"
            else:
                line.invoice_status = "no"
        return super(SaleOrderLine, self - sigaus_lines)._compute_invoice_status()

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get("avoid_recursion") and any(
            f in vals for f in ("product_id", "product_uom_qty", "product_uom")
        ):
            self.filtered(lambda li: not li.is_sigaus).mapped("order_id").filtered(
                lambda o: o.state in ["draft", "sent"],
            )._update_sigaus()
        return res

    def unlink(self):
        orders = (
            self.filtered(lambda li: not li.is_sigaus)
            .mapped("order_id")
            .filtered(lambda o: o.state in ["draft", "sent"])
        )
        res = super().unlink()
        if orders and not self.env.context.get("avoid_recursion"):
            orders._update_sigaus()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        if not self.env.context.get(
            "avoid_line_recursion"
        ) and not self.env.context.get(
            "avoid_recursion",
        ):
            lines.filtered(
                lambda li: not li.is_sigaus and li.product_id.sigaus_has_amount,
            ).mapped("order_id")._update_sigaus()
        return lines
