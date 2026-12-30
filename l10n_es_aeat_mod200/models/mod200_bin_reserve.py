# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, exceptions, fields, models

from .mod200_aeat_spec import (
    BIN_YEAR_POSITIONS,
    CAP_RESERVE_POSITIONS,
    LEV_RESERVE_ADD_POSITIONS,
    LEV_RESERVE_DOT_POSITIONS,
)


class L10nEsAeatMod200BinLine(models.Model):
    _name = "l10n.es.aeat.mod200.bin.line"
    _description = "AEAT Form 200 - Tax Loss Carryforward Offset (Page 15)"
    _order = "origin_year, id"

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        required=True,
        ondelete="cascade",
    )
    currency_id = fields.Many2one(related="report_id.currency_id", readonly=True)
    origin_year = fields.Selection(
        selection=[(yr, yr) for yr in BIN_YEAR_POSITIONS],
        string="Origin Fiscal Year",
        required=True,
    )
    pending_start = fields.Monetary(
        string="Pending Offset at Period Start",
        currency_field="currency_id",
        required=True,
        default=0.0,
    )
    applied_amount = fields.Monetary(
        string="Applied in Current Assessment",
        currency_field="currency_id",
        default=0.0,
    )
    pending_end = fields.Monetary(
        string="Pending Offset for Future Periods",
        currency_field="currency_id",
        compute="_compute_pending_end",
        store=True,
    )

    _report_year_uniq = models.Constraint(
        "unique(report_id, origin_year)",
        "Only one tax loss carryforward line per origin year is allowed in the return.",
    )

    @api.depends("pending_start", "applied_amount")
    def _compute_pending_end(self):
        for line in self:
            line.pending_end = max(0.0, line.pending_start - line.applied_amount)

    @api.constrains("pending_start", "applied_amount")
    def _check_amounts(self):
        for line in self:
            if line.pending_start < 0 or line.applied_amount < 0:
                raise exceptions.ValidationError(
                    self.env._("Tax loss carryforward amounts cannot be negative.")
                )
            if line.applied_amount > line.pending_start + 0.005:
                raise exceptions.ValidationError(
                    self.env._(
                        "The offset tax loss amount for fiscal year %s cannot exceed "
                        "the opening pending balance.",
                        line.origin_year,
                    )
                )


class L10nEsAeatMod200ReserveLine(models.Model):
    _name = "l10n.es.aeat.mod200.reserve.line"
    _description = (
        "AEAT Form 200 - Capitalization and Leveling Reserve Breakdown (Page 20 bis)"
    )
    _order = "reserve_type, origin_year, id"

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        required=True,
        ondelete="cascade",
    )
    currency_id = fields.Many2one(related="report_id.currency_id", readonly=True)
    reserve_type = fields.Selection(
        selection=[
            ("capitalization", "Capitalization reserve (Art. 25 LIS)"),
            ("leveling", "SME leveling reserve (Art. 105 LIS)"),
        ],
        required=True,
        default="capitalization",
    )
    origin_year = fields.Selection(
        selection=lambda self: self._get_origin_year_selection(),
        string="Origin Fiscal Year",
        required=True,
    )
    pending_or_generated = fields.Monetary(
        string="Generated / Opening Pending",
        currency_field="currency_id",
        default=0.0,
    )
    applied_or_added = fields.Monetary(
        string="Applied / Added in Assessment",
        currency_field="currency_id",
        default=0.0,
    )
    pending_future = fields.Monetary(
        string="Pending for Future Periods",
        currency_field="currency_id",
        compute="_compute_pending_future",
        store=True,
    )
    reserve_allocated = fields.Monetary(
        string="Accounting Reserve Allocated",
        currency_field="currency_id",
        default=0.0,
    )
    reserve_disposed = fields.Monetary(
        string="Disposed Reserve",
        currency_field="currency_id",
        default=0.0,
    )

    @api.model
    def _get_origin_year_selection(self):
        years = list(
            dict.fromkeys(
                list(CAP_RESERVE_POSITIONS)
                + list(LEV_RESERVE_ADD_POSITIONS)
                + list(LEV_RESERVE_DOT_POSITIONS)
            )
        )
        return [(y, y) for y in years]

    @api.depends("pending_or_generated", "applied_or_added")
    def _compute_pending_future(self):
        for line in self:
            line.pending_future = max(
                0.0, line.pending_or_generated - line.applied_or_added
            )
