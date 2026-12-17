# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.tools import float_compare


class PosOrder(models.Model):
    _inherit = "pos.order"

    is_l10n_es_simplified_invoice = fields.Boolean(
        "Simplified invoice",
        copy=False,
        default=False,
    )
    l10n_es_unique_id = fields.Char(
        "Simplified invoice number",
        copy=False,
    )

    l10n_es_simplified_number = fields.Integer(
        "Simplified invoice sequence number",
        copy=False,
    )

    @api.model
    def _simplified_limit_check(self, amount_total, limit=3000):
        precision_digits = self.env["decimal.precision"].precision_get("Account")
        # -1 or 0: amount_total <= limit, simplified
        #       1: amount_total > limit, can not be simplified
        return float_compare(amount_total, limit, precision_digits=precision_digits) < 0

    @api.model
    def _order_fields(self, ui_order):
        res = super()._order_fields(ui_order)
        if ui_order.get("l10n_es_unique_id", False):
            res.update(
                {
                    "l10n_es_unique_id": ui_order["l10n_es_unique_id"],
                    "l10n_es_simplified_number": ui_order["l10n_es_simplified_number"],
                    "is_l10n_es_simplified_invoice": True,
                }
            )
        return res

    @api.model
    def _update_sequence_number(self, pos):
        pos.l10n_es_simplified_invoice_sequence_id.next_by_id()

    @api.model
    def _process_order(self, pos_order, existing_order):
        simplified_invoice_number = pos_order.get("l10n_es_unique_id", False)
        if not simplified_invoice_number:
            return super()._process_order(pos_order, existing_order)
        pos_order_obj = self.env["pos.order"]
        pos = self.env["pos.session"].browse(pos_order.get("session_id")).config_id

        if pos_order_obj._simplified_limit_check(
            pos_order.get("amount_total", 0), pos.l10n_es_simplified_invoice_limit
        ):
            pos_order.update(
                {
                    "l10n_es_unique_id": simplified_invoice_number,
                    "is_l10n_es_simplified_invoice": True,
                }
            )
            if not pos.prevent_offline_validation:
                self._update_sequence_number(pos)
        return super()._process_order(pos_order, existing_order)

    def _prepare_refund_values(self, current_session):
        res = super()._prepare_refund_values(current_session)
        if self.is_l10n_es_simplified_invoice:
            # If the original order is a simplified invoice, we need to generate
            # a new unique ID for the refund order.
            l10n_es_sequence = self.config_id.l10n_es_simplified_invoice_sequence_id
            res.update(
                {
                    "l10n_es_simplified_number": l10n_es_sequence.number_next_actual,
                    "l10n_es_unique_id": l10n_es_sequence.next_by_id(),
                    "is_l10n_es_simplified_invoice": True,
                }
            )
        return res

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        if (
            self.config_id.iface_l10n_es_simplified_invoice
            and not self.is_l10n_es_simplified_invoice
            and self.refunded_order_id
            and self.refunded_order_id.account_move
        ):
            self.action_pos_order_invoice()
        return res
