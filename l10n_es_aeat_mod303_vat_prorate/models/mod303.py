# Copyright 2023 Tecnativa - Víctor Martínez
# Copyright 2023 Tecnativa - Pedro M. Baeza
# Copyright 2023 Tecnativa - Carolina Fernandez
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0

import datetime
import math
import re

from odoo import Command, api, exceptions, fields, models
from odoo.fields import Domain
from odoo.tools import float_is_zero


class L10nEsAeatMod303Report(models.Model):
    _inherit = "l10n.es.aeat.mod303.report"

    casilla_44 = fields.Float(
        string="[44] Prorate regularization",
        default=0,
        readonly=True,
        help="Regularización por aplicación del porcentaje definitivo de prorrata.",
    )
    with_vat_prorate = fields.Boolean(related="company_id.with_vat_prorate")
    prorate_id = fields.Many2one(
        comodel_name="res.company.vat.prorate",
        compute="_compute_prorate_id",
        ondelete="restrict",
        store=True,
    )
    with_special_vat_prorate = fields.Boolean(compute="_compute_prorate_id", store=True)
    vat_prorate_percent = fields.Float(
        string="Definitive VAT prorate percentage",
        default=100,
        readonly=True,
    )
    prorate_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Prorate regularization account",
        help="This account will be the one where charging the regularization of the VAT"
        " prorate.",
        readonly=True,
    )
    prorate_analytic_account_id = fields.Many2one(
        comodel_name="account.analytic.account",
        string="Prorate regularization analytic account",
        help="This analytic account will be the one where charging the regularization "
        "of the VAT prorate.",
        readonly=True,
    )

    @api.depends(
        "company_id.vat_prorate_ids",
        "company_id.with_vat_prorate",
        "date_start",
    )
    def _compute_prorate_id(self):
        for rec in self:
            if rec.company_id.with_vat_prorate:
                prorate_date = rec.date_start or fields.Date.today()
                rec.prorate_id = rec.company_id.get_prorate(prorate_date)
                rec.with_special_vat_prorate = rec.prorate_id.type == "special"
            else:
                rec.prorate_id = rec.with_special_vat_prorate = False

    @api.constrains("vat_prorate_percent")
    def check_vat_prorate_percent(self):
        if not (0 <= self.vat_prorate_percent <= 100):
            raise exceptions.ValidationError(
                self.env._("VAT prorate percent must be between 0.00 and 100")
            )

    def _get_previous_prorate_reports(self):
        """Declaration of each earlier period of the year whose deductible
        amount is regularized with the definitive prorate: drafts and cancelled
        declarations were not filed, and a complementary or substitutive
        declaration replaces the previous ones of its period, so only the
        latest one of each period is taken.
        """
        self.ensure_one()
        reports = self._get_previous_fiscalyear_reports(self.date_start).filtered(
            lambda report: report.state not in ("draft", "cancelled")
        )
        res = self.browse()
        for period_reports in reports.grouped("period_type").values():
            res |= period_reports.sorted("id")[-1:]
        return res

    def _general_prorate_method(self):
        self.ensure_one()
        theoretical_prorate = self.prorate_id.vat_prorate
        if float_is_zero(theoretical_prorate, precision_digits=2):
            raise exceptions.ValidationError(
                self.env._(
                    "Prorate percentage not found, or it's 0. "
                    "Please review the company's prorate adjustments."
                )
            )
        diff_perc = self.vat_prorate_percent - theoretical_prorate
        if not diff_perc:
            return
        result = 0
        # Get the difference for the previous reports
        for report in self._get_previous_prorate_reports():
            result += diff_perc * report.total_deducir / theoretical_prorate
        # Get the diff for this declaration (the last of the year)
        diff_amount = round(diff_perc * self.total_deducir / theoretical_prorate, 2)
        result += diff_amount
        # Set field 44 and add it to the amount to deduce ([45] includes [44])
        self.casilla_44 = round(result, 2)
        self.total_deducir += self.casilla_44

    def _special_prorate_method(self):
        self.ensure_one()
        domain = Domain(
            [
                ("company_id", "child_of", self.company_id.id),
                (
                    "date",
                    ">=",
                    datetime.date(year=self.date_start.year, month=1, day=1),
                ),
                (
                    "date",
                    "<=",
                    datetime.date(year=self.date_end.year, month=12, day=31),
                ),
                ("parent_state", "=", "posted"),
                ("vat_prorate", "=", True),
            ]
        )
        company_prorate = self.prorate_id.vat_prorate
        theoretical_prorate = 100 - company_prorate
        diff_perc = self.vat_prorate_percent - company_prorate
        theoretical_result = sum(
            self.env["account.move.line"].search(domain).mapped("debit")
        )
        result = theoretical_result * diff_perc / theoretical_prorate

        self.total_deducir += result
        self.casilla_44 = round(result, 2)

    def _calculate_casilla_44_mod303_vat_prorate(self):
        self.ensure_one()
        if self.with_special_vat_prorate:
            self._special_prorate_method()
        else:
            self._general_prorate_method()

    def calculate(self):
        """Calculate the field 44 according the definitive one and adjust results."""
        res = super().calculate()
        for report in self:
            report.casilla_44 = 0
            if report.period_type not in {"4T", "12"} or not report.with_vat_prorate:
                continue
            report._calculate_casilla_44_mod303_vat_prorate()
            # The quota to compensate [78] is limited to the result, which [44]
            # changes after l10n_es_aeat_mod303 calculated it
            if not report.return_last_period:
                report.cuota_compensar = 0
                report.cuota_compensar = max(
                    0,
                    min(report.potential_cuota_compensar, report.resultado_liquidacion),
                )
            account_number = "6391%" if report.casilla_44 >= 0 else "6341%"
            # Choose default account according result
            report.prorate_account_id = self.env["account.account"].search(
                [
                    ("code", "like", account_number),
                    ("company_ids", "=", report.company_id.id),
                ],
                limit=1,
            )
        return res

    def _get_move_line_domain(self, date_start, date_end, map_line):
        """Restrict the deductible taxes to the lines that are not prorate ones."""
        res = super()._get_move_line_domain(date_start, date_end, map_line)
        if (
            map_line.field_number in {29, 33, 35, 37, 39, 41}
            and self.company_id.with_vat_prorate
        ):
            res += [("vat_prorate", "=", False)]
        return res

    def _prepare_regularization_extra_move_lines(self):
        """Add the amount of the regularization to the liquidation entry."""
        lines = super()._prepare_regularization_extra_move_lines()
        if self.casilla_44 and self.with_vat_prorate:
            line_vals = {
                "name": self.env._("VAT prorate regularization"),
                "account_id": self.prorate_account_id.id,
                "debit": -self.casilla_44 if self.casilla_44 < 0 else 0.0,
                "credit": self.casilla_44 if self.casilla_44 > 0 else 0.0,
            }
            # Add analytic_distribution only if prorate_analytic_account_id is set
            if self.prorate_analytic_account_id:
                line_vals["analytic_distribution"] = {
                    self.prorate_analytic_account_id.id: 100
                }
            lines.append(line_vals)
        return lines

    def button_compute(self):
        self.ensure_one()
        date_from = f"{self.year}-01-01"
        date_to = f"{self.year}-12-31"
        # Get base amount for taxed operations
        model_data = self.env["ir.model.data"].search(
            [
                ("module", "=", "l10n_es_aeat_mod303"),
                ("name", "like", "s_iva%"),
            ]
        )
        regex = re.compile(r"^s_iva[1-9]\d*(b|s|isp)$")
        affected_taxes = [
            f"{rec.module}.{rec.name}" for rec in model_data if regex.match(rec.name)
        ]
        MapLine = self.env["l10n.es.aeat.map.tax.line"]
        mapline_vals = {
            "move_type": "all",
            "field_type": "base",
            "sum_type": "both",
            "exigible_type": "yes",
            "tax_xmlid_ids": [Command.link(self.env.ref(x).id) for x in affected_taxes],
        }
        map_line = MapLine.new(mapline_vals)
        move_lines = self._get_tax_lines(date_from, date_to, map_line)
        taxed = -sum(move_lines.mapped("balance"))
        # Get base amount of exempt operations
        mapline_vals["tax_xmlid_ids"] = [
            Command.link(self.env.ref(f"l10n_es_aeat_mod303.{x}").id)
            for x in [
                "s_iva0",
                "s_iva0_art22",
                "s_iva0_art23",
                "s_iva0_nsd",
                "s_iva0_ns",
            ]
        ]
        map_line = MapLine.new(mapline_vals)
        move_lines = self._get_tax_lines(date_from, date_to, map_line)
        exempt = -sum(move_lines.mapped("balance"))
        total_base = taxed + exempt
        self.vat_prorate_percent = (
            math.ceil(taxed / total_base * 100) if total_base > 0 else 100
        )
        return True
