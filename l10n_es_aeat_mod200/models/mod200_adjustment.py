# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, exceptions, fields, models


class L10nEsAeatMod200AdjustmentType(models.Model):
    _name = "l10n.es.aeat.mod200.adjustment.type"
    _description = "AEAT Form 200 - Accounting Result Adjustment Type"
    _order = "page, sequence, id"

    sequence = fields.Integer(default=10)
    page = fields.Selection(
        selection=[
            ("12", "Page 12 (Tax Settlement I)"),
            ("13", "Page 13 (Tax Settlement II)"),
        ],
        string="Form 200 Page",
        required=True,
        default="12",
    )
    code = fields.Char(string="Boxes [Inc/Dec]", required=True)
    name = fields.Char(string="Adjustment Concept", required=True)
    box_increase = fields.Char(string="Increase Box", size=5)
    pos_increase = fields.Integer(string="Increase BOE Position")
    box_decrease = fields.Char(string="Decrease Box", size=5)
    pos_decrease = fields.Integer(string="Decrease BOE Position")
    default_nature = fields.Selection(
        selection=[
            ("permanent", "Permanent adjustment"),
            ("temp_current", "Temporary adjustment (originating in current year)"),
            ("temp_prior", "Temporary adjustment (originating in prior years)"),
        ],
        string="Default Nature (Page 20 bis)",
        default="permanent",
        required=True,
    )
    account_prefixes = fields.Char(
        string="PGC Account Prefixes (optional)",
        help=(
            "Comma-separated account prefixes (e.g. '678') to automatically "
            "suggest positive adjustments for booked non-deductible expenses."
        ),
    )
    active = fields.Boolean(default=True)

    @api.depends("code", "name")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"[{rec.code}] {rec.name}"


class L10nEsAeatMod200AdjustmentLine(models.Model):
    _name = "l10n.es.aeat.mod200.adjustment.line"
    _description = "AEAT Form 200 - P&L Result Adjustment Line"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        required=True,
        ondelete="cascade",
    )
    currency_id = fields.Many2one(
        related="report_id.currency_id",
        store=True,
        readonly=True,
    )
    adjustment_type_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.adjustment.type",
        string="AEAT Concept (Pages 12-13)",
        required=True,
    )
    page = fields.Selection(related="adjustment_type_id.page", store=True)
    box_increase = fields.Char(related="adjustment_type_id.box_increase")
    box_decrease = fields.Char(related="adjustment_type_id.box_decrease")
    nature = fields.Selection(
        selection=[
            ("permanent", "Permanent"),
            ("temp_current", "Temporary (current year origin)"),
            ("temp_prior", "Temporary (prior years origin)"),
        ],
        string="Nature (Page 20 bis)",
        required=True,
        default="permanent",
    )
    increase_amount = fields.Monetary(
        string="Increases",
        currency_field="currency_id",
        default=0.0,
    )
    decrease_amount = fields.Monetary(
        string="Decreases",
        currency_field="currency_id",
        default=0.0,
    )
    pending_start_increase = fields.Monetary(
        string="Opening Pending Future Inc. [02305]",
        currency_field="currency_id",
        default=0.0,
    )
    pending_start_decrease = fields.Monetary(
        string="Opening Pending Future Dec. [02306]",
        currency_field="currency_id",
        default=0.0,
    )
    pending_end_increase = fields.Monetary(
        string="Closing Pending Future Inc. [02309]",
        currency_field="currency_id",
        default=0.0,
    )
    pending_end_decrease = fields.Monetary(
        string="Closing Pending Future Dec. [02310]",
        currency_field="currency_id",
        default=0.0,
    )
    notes = fields.Char()

    @api.onchange("adjustment_type_id")
    def _onchange_adjustment_type_id(self):
        if self.adjustment_type_id:
            self.nature = self.adjustment_type_id.default_nature

    @api.constrains("adjustment_type_id", "increase_amount", "decrease_amount")
    def _check_allowed_directions(self):
        for line in self:
            if line.increase_amount < 0 or line.decrease_amount < 0:
                raise exceptions.ValidationError(
                    self.env._(
                        "Increase and decrease amounts must be positive or zero."
                    )
                )
            if line.increase_amount and not line.adjustment_type_id.box_increase:
                raise exceptions.ValidationError(
                    self.env._(
                        "Concept '%s' does not allow an increase box in Form 200.",
                        line.adjustment_type_id.display_name,
                    )
                )
            if line.decrease_amount and not line.adjustment_type_id.box_decrease:
                raise exceptions.ValidationError(
                    self.env._(
                        "Concept '%s' does not allow a decrease box in Form 200.",
                        line.adjustment_type_id.display_name,
                    )
                )
