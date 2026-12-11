# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_date

SII_MONTHLY_PERIOD_SELECTION = [
    ("%02d" % month, "%02d" % month) for month in range(1, 13)
]
SII_QUARTERLY_PERIOD_SELECTION = [
    ("1T", "1T"),
    ("2T", "2T"),
    ("3T", "3T"),
    ("4T", "4T"),
]
SII_DEDUCTION_PERIOD_SELECTION = [
    *SII_MONTHLY_PERIOD_SELECTION,
    *SII_QUARTERLY_PERIOD_SELECTION,
]


def _get_sii_deduction_year_selection(record=None):
    """Years that can appear in EjercicioDeduccion.

    The form narrows this list from the liquidation year, or the next
    year when that year is closed, through four years after the
    accounting registration date when the later-deduction mark is set.
    The selection itself stays wide enough for older invoices.
    """
    current_year = fields.Date.today().year
    return [(str(year), str(year)) for year in range(2017, current_year + 9)]


class AccountMove(models.Model):
    _inherit = "account.move"

    sii_deducir_en_periodo_posterior = fields.Boolean(
        string="Deduct in a later period",
        copy=False,
        help="Sends ADeducirEnPeriodoPosterior as S. "
        "The deduction year and period are then required. "
        "Leave it unchecked to omit the three nodes.",
    )
    sii_ejercicio_deduccion = fields.Selection(
        selection=_get_sii_deduction_year_selection,
        string="Deduction year",
        copy=False,
        help="EjercicioDeduccion, four digits (YYYY). "
        "From the liquidation year, or the following year when that "
        "year has no later period, through four years from the "
        "accounting registration date when the later-deduction mark is set.",
    )
    sii_periodo_deduccion = fields.Selection(
        selection=SII_DEDUCTION_PERIOD_SELECTION,
        string="Deduction period",
        copy=False,
        help="PeriodoDeduccion. Use 01-12 when the company files monthly "
        "and 1T-4T when it files quarterly. "
        "The year and period together must be strictly later than the "
        "liquidation period: the month or quarter has to be greater "
        "only in the same year. The annual value 0A is not accepted.",
    )
    sii_deduction_period_bounds = fields.Json(
        compute="_compute_sii_deduction_period_bounds",
    )
    sii_deduction_year_whitelist = fields.Json(
        compute="_compute_sii_deduction_period_bounds",
    )
    sii_deduction_period_whitelist = fields.Json(
        compute="_compute_sii_deduction_period_bounds",
    )

    @api.depends(
        "move_type",
        "invoice_date",
        "date",
        "company_id.sii_period",
        "sii_account_registration_date",
        "sii_deducir_en_periodo_posterior",
        "sii_ejercicio_deduccion",
        "sii_periodo_deduccion",
        "aeat_state",
        "aeat_content_sent",
    )
    def _compute_sii_deduction_period_bounds(self):
        for move in self:
            bounds = move._prepare_sii_deduction_period_bounds()
            move.sii_deduction_period_bounds = bounds
            years = (bounds or {}).get("years") or []
            move.sii_deduction_year_whitelist = years
            if bounds and str(move.sii_ejercicio_deduccion or "") == str(
                bounds.get("liquidation_year") or ""
            ):
                periods = bounds.get("periods_same_year") or []
            else:
                periods = (bounds or {}).get("periods_other_year") or []
            move.sii_deduction_period_whitelist = periods

    @api.onchange("sii_deducir_en_periodo_posterior")
    def _onchange_sii_deducir_en_periodo_posterior(self):
        if self.move_type not in ("in_invoice", "in_refund"):
            return
        if (
            self.sii_deducir_en_periodo_posterior
            and self._is_sii_deduction_choice_allowed(
                self.sii_ejercicio_deduccion, self.sii_periodo_deduccion
            )
        ):
            return
        self.sii_ejercicio_deduccion = False
        self.sii_periodo_deduccion = False

    @api.onchange("sii_ejercicio_deduccion")
    def _onchange_sii_ejercicio_deduccion(self):
        if (
            self.move_type not in ("in_invoice", "in_refund")
            or not self.sii_deducir_en_periodo_posterior
            or self._is_sii_deduction_choice_allowed(
                self.sii_ejercicio_deduccion, self.sii_periodo_deduccion
            )
        ):
            return
        self.sii_periodo_deduccion = False

    def _clear_sii_deduction_if_not_allowed(self):
        if self.move_type not in ("in_invoice", "in_refund"):
            return
        if not self.sii_ejercicio_deduccion and not self.sii_periodo_deduccion:
            return
        if self._is_sii_deduction_choice_allowed(
            self.sii_ejercicio_deduccion, self.sii_periodo_deduccion
        ):
            return
        bounds = self._prepare_sii_deduction_period_bounds() or {}
        if str(self.sii_ejercicio_deduccion or "") not in (bounds.get("years") or []):
            self.sii_ejercicio_deduccion = False
        self.sii_periodo_deduccion = False

    @api.onchange(
        "invoice_date",
        "date",
        "sii_account_registration_date",
        "sii_deducir_en_periodo_posterior",
    )
    def _onchange_sii_deduction_invoice_date(self):
        """Drop a deduction choice that the dates no longer allow."""
        self._clear_sii_deduction_if_not_allowed()

    @api.constrains(
        "move_type",
        "invoice_date",
        "sii_deducir_en_periodo_posterior",
        "sii_ejercicio_deduccion",
        "sii_periodo_deduccion",
    )
    def _check_sii_deduction_period(self):
        for move in self.filtered(
            lambda record: record.move_type in ("in_invoice", "in_refund")
        ):
            has_year = bool(move.sii_ejercicio_deduccion)
            has_period = bool(move.sii_periodo_deduccion)
            if has_year != has_period:
                raise ValidationError(
                    self.env._(
                        "The SII deduction year and period must be filled together."
                    )
                )
            if not has_year:
                if move.sii_deducir_en_periodo_posterior:
                    raise ValidationError(
                        self.env._(
                            "A later deduction requires the deduction year "
                            "and period."
                        )
                    )
                continue
            if not move.sii_deducir_en_periodo_posterior:
                raise ValidationError(
                    self.env._(
                        "The later deduction checkbox must be checked when "
                        "a deduction year and period are set."
                    )
                )
            if (
                move.company_id.sii_period == "monthly"
                and not move.sii_periodo_deduccion.isdigit()
            ) or (
                move.company_id.sii_period == "quarterly"
                and not move.sii_periodo_deduccion.endswith("T")
            ):
                raise ValidationError(
                    self.env._(
                        "The SII deduction period must use the company's "
                        "monthly or quarterly periodicity."
                    )
                )
            liquidation_year, liquidation_period = (
                move._get_sii_incoming_liquidation_period()
            )
            if move._sii_period_key(
                int(move.sii_ejercicio_deduccion),
                move.sii_periodo_deduccion,
            ) <= move._sii_period_key(liquidation_year, liquidation_period):
                raise ValidationError(
                    self.env._(
                        "The SII deduction period must be later than the "
                        "liquidation period."
                    )
                )
            limit_year = move._get_sii_deduction_year_limit()
            if limit_year is None or int(move.sii_ejercicio_deduccion) > limit_year:
                raise ValidationError(
                    self.env._(
                        "The SII deduction period exceeds the four-year term "
                        "counted from the accounting registration date."
                    )
                )

    @staticmethod
    def _sii_period_key(year, period):
        if period == "0A":
            month = 12
        elif period.endswith("T"):
            month = int(period[0]) * 3
        else:
            month = int(period)
        return int(year), month

    def _get_sii_company_period_codes(self):
        self.ensure_one()
        if self.company_id.sii_period == "quarterly":
            selection = SII_QUARTERLY_PERIOD_SELECTION
        else:
            selection = SII_MONTHLY_PERIOD_SELECTION
        return [key for key, __ in selection]

    def _get_sii_later_deduction_registration_date(self):
        """FechaRegContable when the later-deduction mark is set.

        Explicit ``sii_account_registration_date`` first, then the invoice
        accounting ``date``. ``fields.Date.today()`` is only used when both
        are missing, so an A0 can follow the accounting period instead of
        the screen date.
        """
        self.ensure_one()
        if self.sii_account_registration_date:
            return fields.Date.to_date(self.sii_account_registration_date)
        if self.date:
            return fields.Date.to_date(self.date)
        return fields.Date.today()

    def _get_account_registration_date(self):
        self.ensure_one()
        if (
            self.move_type in ("in_invoice", "in_refund")
            and self.sii_deducir_en_periodo_posterior
        ):
            return self._get_sii_later_deduction_registration_date()
        return super()._get_account_registration_date()

    def _get_sii_deduction_year_limit(self):
        """Last EjercicioDeduccion allowed by the four-year term.

        With the later-deduction mark, the year cap uses the accounting
        registration date (see ``_get_sii_later_deduction_registration_date``).
        Without it, the form still caps from the invoice (accrual) date.
        """
        self.ensure_one()
        if self.sii_deducir_en_periodo_posterior:
            base = self._get_sii_later_deduction_registration_date()
        else:
            base = fields.Date.to_date(self.invoice_date)
        if not base:
            return None
        return base.year + 4

    def _prepare_sii_deduction_period_bounds(self):
        """Years and periods the form may offer for a later deduction.

        Same-year periods are only those strictly after the liquidation
        period. A closed year, such as December or 4T, starts at the
        next year. With the later-deduction mark, the last year is four
        years after the accounting registration date.
        """
        self.ensure_one()
        if self.move_type not in ("in_invoice", "in_refund"):
            return False
        liquidation_year, liquidation_period = (
            self._get_sii_incoming_liquidation_period()
        )
        liquidation_year = int(liquidation_year)
        company_periods = self._get_sii_company_period_codes()
        same_year_periods = [
            period
            for period in company_periods
            if self._sii_period_key(liquidation_year, period)
            > self._sii_period_key(liquidation_year, liquidation_period)
        ]
        limit_year = self._get_sii_deduction_year_limit()
        first_year = liquidation_year if same_year_periods else liquidation_year + 1
        if limit_year is None or limit_year < first_year:
            years = []
        else:
            years = [str(year) for year in range(first_year, limit_year + 1)]
        return {
            "liquidation_year": str(liquidation_year),
            "years": years,
            "periods_same_year": same_year_periods,
            "periods_other_year": company_periods,
        }

    def _is_sii_deduction_choice_allowed(self, year, period):
        self.ensure_one()
        bounds = self._prepare_sii_deduction_period_bounds()
        if not bounds or not year or not period:
            return False
        if str(year) not in bounds["years"]:
            return False
        if str(year) == bounds["liquidation_year"]:
            return period in bounds["periods_same_year"]
        return period in bounds["periods_other_year"]

    def _get_sii_period_from_date(self, date):
        self.ensure_one()
        month = fields.Date.to_date(date).month
        if self.company_id.sii_period == "monthly":
            return "%02d" % month
        return str(int(((month - 1) / 3) + 1)) + "T"

    def _get_sii_sent_period(self):
        self.ensure_one()
        if not self.aeat_content_sent:
            return None
        try:
            payload = json.loads(self.aeat_content_sent)
        except (TypeError, ValueError):
            return None
        return payload.get("PeriodoLiquidacion")

    def _get_sii_incoming_liquidation_period(self, cancel=False):
        """PeriodoLiquidacion of a received invoice.

        A cancellation, or a move that is no longer pending, reuses the
        period already sent. On a first send without the mark, the base
        SII logic uses the document fiscal date. With the later-deduction
        mark, liquidation follows the accounting registration date
        (FechaRegContable). See
        ``_get_sii_later_deduction_registration_date``. The move ``date``
        is read for that registration chain but is not rewritten here.
        """
        self.ensure_one()
        if cancel or self.aeat_state in {
            "sent",
            "sent_w_errors",
            "sent_modified",
            "cancelled",
            "cancelled_modified",
        }:
            sent_period = self._get_sii_sent_period()
            if sent_period:
                return sent_period["Ejercicio"], sent_period["Periodo"]
        if self.sii_deducir_en_periodo_posterior:
            registration_date = self._get_sii_later_deduction_registration_date()
            return (
                registration_date.year,
                self._get_sii_period_from_date(registration_date),
            )
        fiscal_date = fields.Date.to_date(self._get_document_fiscal_date())
        return fiscal_date.year, self._get_document_period()

    def _get_sii_deduction_period_values(self):
        """Later-deduction nodes follow the form, also on an A1.

        Empty year and period mean the invoice is not deferred. The
        previous ``aeat_content_sent`` is not copied back: an A1 replaces
        ``FacturaRecibida``, and omitting the nodes removes the deferral.
        ``PeriodoLiquidacion`` stays the one already sent.
        """
        self.ensure_one()
        if not self.sii_ejercicio_deduccion or not self.sii_periodo_deduccion:
            return {}
        return {
            "ADeducirEnPeriodoPosterior": (
                "S" if self.sii_deducir_en_periodo_posterior else "N"
            ),
            "EjercicioDeduccion": self.sii_ejercicio_deduccion,
            "PeriodoDeduccion": self.sii_periodo_deduccion,
        }

    def write(self, vals):
        previous_deduction = self._sii_deduction_before_write(vals)
        res = super().write(vals)
        self._sii_deduction_after_write(previous_deduction)
        return res

    def _sii_deduction_fields(self):
        return (
            "sii_deducir_en_periodo_posterior",
            "sii_ejercicio_deduccion",
            "sii_periodo_deduccion",
        )

    def _sii_deduction_values(self, vals=None):
        fields_to_read = self._sii_deduction_fields()
        return tuple(
            (vals[field] if vals and field in vals else self[field])
            for field in fields_to_read
        )

    def _sii_deduction_before_write(self, vals):
        """Remember the deduction and refuse a change inside a closed period.

        An empty dict means this write does not track the deduction.
        """
        deduction_fields = self._sii_deduction_fields()
        if not (set(deduction_fields) & set(vals)) or "aeat_state" in vals:
            return {}
        previous = {invoice.id: invoice._sii_deduction_values() for invoice in self}
        for invoice in self:
            if invoice._sii_deduction_values(vals) == previous[invoice.id]:
                continue
            if invoice.move_type not in ("in_invoice", "in_refund"):
                continue
            if invoice.aeat_state in ("not_sent", False) and invoice.state != "posted":
                continue
            invoice._check_sii_deduction_tax_lock()
        return previous

    def _sii_deduction_after_write(self, previous_deduction):
        """Queue a SII modification when a sent purchase changes deduction."""
        if not previous_deduction:
            return
        changed = self.filtered(
            lambda invoice: invoice.move_type in ("in_invoice", "in_refund")
            and invoice.aeat_state in ("sent", "sent_w_errors")
            and previous_deduction[invoice.id] != invoice._sii_deduction_values()
        )
        if changed:
            super(AccountMove, changed).write({"aeat_state": "sent_modified"})

    def _get_sii_deduction_tax_date(self):
        """Date of the period already declared for this purchase.

        The SII registration date is the liquidation month. Until the
        invoice is registered, the accounting date is the one a filed
        return would have used.
        """
        self.ensure_one()
        return fields.Date.to_date(self.sii_account_registration_date or self.date)

    def _check_sii_deduction_tax_lock(self):
        """Refuse a deduction change inside a closed tax period.

        ``tax_lock_date`` is set when the tax return is posted. A user
        lock exception, the same one Odoo uses for the tax lock, is the
        only way through.
        """
        self.ensure_one()
        tax_date = self._get_sii_deduction_tax_date()
        violations = self.company_id._get_lock_date_violations(
            tax_date,
            fiscalyear=False,
            sale=False,
            purchase=False,
            tax=True,
            hard=True,
        )
        if not violations:
            return
        raise UserError(
            self.env._(
                "The deduction period cannot be changed. The registration "
                "date %(date)s belongs to a tax period that is already "
                "closed (%(locks)s). Changing it would remove the quota "
                "from the return already filed and deduct it again later.",
                date=format_date(self.env, tax_date) if tax_date else "",
                locks=self.env["res.company"]._format_lock_dates(violations),
            )
        )

    def _apply_open_later_deduction(self, origin):
        """Defer the refund to the origin period when that period is still open.

        The refund liquidation stays its own registration period. The net
        of both documents is then deducted in the origin's later period.
        A period that is no longer later than this refund is left empty:
        the adjustment is registered in the reception period.
        """
        self.ensure_one()
        if self.move_type != "in_refund" or not origin:
            return
        if (
            not origin.sii_deducir_en_periodo_posterior
            or not origin.sii_ejercicio_deduccion
            or not origin.sii_periodo_deduccion
        ):
            return
        if not self._is_sii_deduction_choice_allowed(
            origin.sii_ejercicio_deduccion, origin.sii_periodo_deduccion
        ):
            return
        self.write(
            {
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": origin.sii_ejercicio_deduccion,
                "sii_periodo_deduccion": origin.sii_periodo_deduccion,
            }
        )

    def _get_aeat_invoice_dict_in(self, cancel=False):
        inv_dict = super()._get_aeat_invoice_dict_in(cancel=cancel)
        ejercicio, periodo = self._get_sii_incoming_liquidation_period(cancel=cancel)
        if "PeriodoLiquidacion" in inv_dict:
            inv_dict["PeriodoLiquidacion"] = {
                "Ejercicio": ejercicio,
                "Periodo": periodo,
            }
        received = inv_dict.get("FacturaRecibida")
        if not received:
            return inv_dict
        received.update(self._get_sii_deduction_period_values())
        return inv_dict

    def _reverse_moves(self, default_values_list=None, cancel=False):
        refunds = super()._reverse_moves(
            default_values_list=default_values_list,
            cancel=cancel,
        )
        for refund, origin in zip(refunds, self, strict=False):
            refund._apply_open_later_deduction(origin)
        return refunds
