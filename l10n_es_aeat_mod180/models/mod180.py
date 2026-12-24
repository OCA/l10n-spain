# Copyright 2025 Netkia Soluciones SLU - Carlos Sainz-Pardo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError


class L10nEsAeatMod180Report(models.Model):
    _description = "AEAT 180 report"
    _inherit = "l10n.es.aeat.report.tax.mapping"
    _name = "l10n.es.aeat.mod180.report"
    _aeat_number = "180"
    _period_yearly = True
    _period_quarterly = False
    _period_monthly = False

    casilla_01 = fields.Integer(
        string="[01] # Recipients",
        compute="_compute_totals",
        store=True,
        help="Number of recipient records",
    )
    casilla_02 = fields.Float(
        string="[02] Withholding base",
        compute="_compute_totals",
        store=True,
    )
    casilla_03 = fields.Float(
        string="[03] Withholdings",
        compute="_compute_totals",
        store=True,
        help="Unsigned sum of the withholdings of the recipient records, as in the "
        "AEAT file design. Refunds of previous years are added, not subtracted.",
    )
    sign = fields.Selection(
        selection=[(" ", "Positive"), ("N", "Negative")],
        string="Withholding base sign",
        compute="_compute_totals",
        store=True,
    )
    recipient_record_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod180.recipient",
        inverse_name="report_id",
        string="Recipient records",
    )
    missing_real_estate_line_ids = fields.Many2many(
        comodel_name="account.move.line",
        compute="_compute_missing_real_estate_line_ids",
        string="Journal items without real estate",
    )

    @api.depends(
        "recipient_record_ids.retentions_base", "recipient_record_ids.retentions_fee"
    )
    def _compute_totals(self):
        for report in self:
            records = report.recipient_record_ids
            currency = report.company_id.currency_id
            report.casilla_01 = len(records)
            report.casilla_02 = currency.round(sum(records.mapped("retentions_base")))
            report.casilla_03 = currency.round(
                sum(abs(fee) for fee in records.mapped("retentions_fee"))
            )
            report.sign = "N" if report.casilla_02 < 0 else " "

    def _get_base_move_lines(self):
        self.ensure_one()
        return self.tax_line_ids.filtered(lambda x: x.field_number == 2).move_line_ids

    @api.depends("tax_line_ids.move_line_ids.l10n_es_aeat_real_estate_id")
    def _compute_missing_real_estate_line_ids(self):
        for report in self:
            report.missing_real_estate_line_ids = (
                report._get_base_move_lines().filtered(
                    lambda x: not x.l10n_es_aeat_real_estate_id
                )
            )

    def _compute_error_count(self):
        res = super()._compute_error_count()
        for report in self:
            report.error_count += len(report.missing_real_estate_line_ids) + len(
                report.recipient_record_ids.filtered(lambda x: not x.partner_state_code)
            )
        return res

    def action_view_missing_real_estate_lines(self):
        self.ensure_one()
        return self._view_move_lines(self.missing_real_estate_line_ids)

    def button_confirm(self):
        for report in self:
            if report.missing_real_estate_line_ids:
                raise UserError(
                    self.env._(
                        "The following journal entries have withholdings without "
                        "real estate. Set the real estate and recalculate:\n%(moves)s",
                        moves="\n".join(
                            report.missing_real_estate_line_ids.move_id.mapped("name")
                        ),
                    )
                )
            missing_state = report.recipient_record_ids.filtered(
                lambda x: not x.partner_state_code
            )
            if missing_state:
                raise UserError(
                    self.env._(
                        "The following recipients have no Spanish state "
                        "defined:\n%(partners)s",
                        partners="\n".join(missing_state.partner_id.mapped("name")),
                    )
                )
        return super().button_confirm()

    def calculate(self):
        res = super().calculate()
        self._create_recipient_records()
        return res

    def _get_accrual_year(self, move_line):
        """Only refunds of previous years are declared with their accrual year."""
        self.ensure_one()
        origin = move_line.move_id.reversed_entry_id
        if origin and origin.date.year < self.year:
            return origin.date.year
        return 0

    def _create_recipient_records(self):
        for report in self:
            report.recipient_record_ids.unlink()
            currency = report.company_id.currency_id
            base_tax_lines = report.tax_line_ids.filtered(lambda x: x.field_number == 2)
            fee_tax_lines = report.tax_line_ids.filtered(lambda x: x.field_number == 3)
            taxes = self.env["account.tax"]
            for map_line in base_tax_lines.map_line_id:
                taxes |= map_line.get_taxes_for_company(report.company_id)
            fees = defaultdict(float)
            for line in fee_tax_lines.move_line_ids:
                fees[(line.move_id, line.tax_line_id)] += line.credit - line.debit
            # Tax lines don't carry the real estate, so their fee is split by base
            bases = defaultdict(lambda: defaultdict(list))
            for line in base_tax_lines.move_line_ids:
                tax = (line.tax_ids & taxes)[:1]
                key = (
                    line.partner_id,
                    line.l10n_es_aeat_real_estate_id,
                    report._get_accrual_year(line),
                )
                bases[(line.move_id, tax)][key].append(line)
            groups = defaultdict(lambda: {"base": 0.0, "fee": 0.0, "lines": []})
            for move_tax, lines_by_key in bases.items():
                total_fee = fees.get(move_tax, 0.0)
                total_base = sum(
                    line.balance for lines in lines_by_key.values() for line in lines
                )
                pending_fee = total_fee
                keys = list(lines_by_key)
                for i, key in enumerate(keys):
                    lines = lines_by_key[key]
                    base = sum(line.balance for line in lines)
                    if i == len(keys) - 1:
                        fee = pending_fee
                    elif currency.is_zero(total_base):
                        fee = 0.0
                    else:
                        fee = currency.round(total_fee * base / total_base)
                    pending_fee -= fee
                    groups[key]["base"] += base
                    groups[key]["fee"] += fee
                    groups[key]["lines"] += lines
            vals_list = []
            for (partner, real_estate, accrual_year), group in groups.items():
                base = currency.round(group["base"])
                fee = currency.round(group["fee"])
                if not real_estate or (
                    currency.is_zero(base) and currency.is_zero(fee)
                ):
                    continue
                last_line = max(group["lines"], key=lambda x: (x.date, x.id))
                vals_list.append(
                    {
                        "report_id": report.id,
                        "partner_id": partner.id,
                        "l10n_es_aeat_real_estate_id": real_estate.id,
                        "retentions_base": base,
                        "retentions_fee": fee,
                        "retentions_percentage": abs(
                            (last_line.tax_ids & taxes)[:1].amount
                        ),
                        "accrual_year": accrual_year,
                        "base_move_line_ids": [
                            (6, 0, [line.id for line in group["lines"]])
                        ],
                    }
                )
            self.env["l10n.es.aeat.mod180.recipient"].create(vals_list)
