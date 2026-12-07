# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain

# Law 3/2004, article 4: the agreed payment period cannot exceed 60 days
MAX_LEGAL_PAYMENT_DAYS = 60


class L10nEsPaymentPeriodReportWizard(models.TransientModel):
    _name = "l10n.es.payment.period.report.wizard"
    _description = "Spanish supplier payment period report wizard"

    company_id = fields.Many2one(
        comodel_name="res.company",
        required=True,
        default=lambda self: self.env.company,
        help="Its branches are included.",
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    date_from = fields.Date(
        required=True, default=lambda self: self._default_fiscal_year()["date_from"]
    )
    date_to = fields.Date(
        required=True, default=lambda self: self._default_fiscal_year()["date_to"]
    )
    method = fields.Selection(
        selection=[
            ("normal", "Normal annual accounts"),
            ("abbreviated", "Abbreviated annual accounts or SME"),
        ],
        required=True,
        default="normal",
        help="Normal: weighted paid and pending operations ratios (ICAC "
        "Resolution 29/01/2016, art. 5.1-5.4) plus the paid invoices figures of "
        "Law 18/2022.\n"
        "Abbreviated or SME: average trade creditors balance over net purchases "
        "and external services, multiplied by 365 (art. 5.5).",
    )
    date_start_type = fields.Selection(
        selection=[
            ("invoice_date", "Invoice date"),
            ("date", "Accounting date"),
        ],
        string="Start date",
        required=True,
        default="invoice_date",
        help="The payment period starts on the receipt of the goods or the "
        "provision of the services, and on the invoice receipt date only in the "
        "cases of Law 3/2004 (Law 18/2022). Invoices do not record those dates, "
        "so the invoice date or the accounting date are taken as an "
        "approximation.",
    )
    legal_payment_days = fields.Integer(
        required=True,
        default=30,
        help="Payment period of Law 3/2004: 30 days, or the period agreed with "
        "the suppliers, which cannot exceed 60 days. Only the payments made in "
        "fewer days count as paid within the legal period (ICAC, BOICAC "
        "146/2026, query 2).",
    )
    use_agreed_terms = fields.Boolean(
        string="Agreed payment terms",
        help="Take the period agreed for each instalment of the invoices, from "
        "the invoice date to its due date, up to 60 days. Instalments without a "
        "later due date take the legal payment days.",
    )
    computed_method = fields.Selection(
        selection=lambda self: self._fields["method"].selection,
        readonly=True,
        help="Method of the figures shown.",
    )
    computed_parameters = fields.Char(
        readonly=True,
        help="Parameters of the figures shown, to compute them again before "
        "exporting or viewing the detail when any of them has changed.",
    )
    line_ids = fields.One2many(
        comodel_name="l10n.es.payment.period.report.line",
        inverse_name="wizard_id",
        string="Supplier operations",
        readonly=True,
    )
    # Normal method
    average_payment_period = fields.Float(
        readonly=True, string="Average payment period to suppliers"
    )
    paid_operations_ratio = fields.Float(
        readonly=True, string="Ratio of paid operations"
    )
    pending_operations_ratio = fields.Float(
        readonly=True, string="Ratio of operations pending payment"
    )
    total_amount_paid = fields.Monetary(readonly=True, string="Total payments made")
    total_amount_pending = fields.Monetary(
        readonly=True, string="Total payments pending"
    )
    # Law 18/2022 figures
    total_amount_paid_within = fields.Monetary(
        readonly=True, string="Amount paid within legal period"
    )
    amount_within_percent = fields.Float(readonly=True, string="Amount %")
    invoice_count = fields.Integer(readonly=True, string="Number of invoices")
    invoice_count_within = fields.Integer(
        readonly=True, string="Invoices paid within legal period"
    )
    invoice_within_percent = fields.Float(readonly=True, string="Invoices %")
    # Abbreviated method
    creditor_opening_balance = fields.Monetary(
        readonly=True, string="Trade creditors opening balance"
    )
    creditor_closing_balance = fields.Monetary(
        readonly=True, string="Trade creditors closing balance"
    )
    creditor_average_balance = fields.Monetary(
        readonly=True, string="Average trade creditors balance"
    )
    net_purchases = fields.Monetary(readonly=True, string="Net purchases")
    external_services = fields.Monetary(readonly=True, string="External services")

    @api.model
    def _default_fiscal_year(self):
        """Last closed fiscal year, the one the annual accounts disclose."""
        company = self.env.company
        current = company.compute_fiscalyear_dates(fields.Date.context_today(self))
        return company.compute_fiscalyear_dates(current["date_from"] - timedelta(1))

    @api.constrains("date_from", "date_to", "legal_payment_days")
    def _check_parameters(self):
        for wizard in self:
            if wizard.date_from > wizard.date_to:
                raise ValidationError(self.env._("Start date must be before end date."))
            if not 0 < wizard.legal_payment_days <= MAX_LEGAL_PAYMENT_DAYS:
                raise ValidationError(
                    self.env._(
                        "Legal payment days must be between 1 and %s.",
                        MAX_LEGAL_PAYMENT_DAYS,
                    )
                )

    # Scope of the report

    @api.model
    def _get_account_prefixes(self):
        """Spanish chart of accounts codes in the scope of the report.

        Suppliers (40) and sundry creditors (41) for goods and services leave
        out fixed asset suppliers (523) and finance lease creditors (524), out
        of the scope of the ICAC Resolution, and salaries (465).
        """
        return {
            "creditor": ["400", "401", "403", "404", "405", "406", "41"],
            "purchase": ["60"],
            "external_service": ["62"],
        }

    @api.model
    def _get_account_domain(self, prefixes):
        return Domain.OR(
            Domain("account_id.code", "=like", f"{prefix}%") for prefix in prefixes
        )

    def _get_move_line_model(self):
        """Journal items with the account codes of the selected company.

        Account codes depend on the company, and are read from the active one.
        """
        return self.env["account.move.line"].with_company(self.company_id)

    def _get_companies(self):
        """The selected company and its branches, which share its accounts."""
        return self.env["res.company"].search([("id", "child_of", self.company_id.id)])

    def _get_company_domain(self):
        return Domain("company_id", "child_of", self.company_id.id)

    def _get_invoice_line_domain(self):
        """Payable journal items of the supplier invoices in scope."""
        return (
            self._get_company_domain()
            & Domain("parent_state", "=", "posted")
            & Domain("move_id.move_type", "in", ["in_invoice", "in_receipt"])
            & Domain("account_id.account_type", "=", "liability_payable")
            & self._get_account_domain(self._get_account_prefixes()["creditor"])
        )

    def _get_date_start(self, move):
        if self.date_start_type == "date":
            return move.date
        return move.invoice_date or move.date

    def _get_legal_days(self, invoice_line):
        """Legal payment period of an instalment, which must not be reached.

        Each payable journal item of an invoice is an instalment with its own
        due date, so the agreed period is not the one of the last instalment.
        """
        if self.use_agreed_terms and invoice_line.date_maturity:
            move = invoice_line.move_id
            agreed = (
                invoice_line.date_maturity - (move.invoice_date or move.date)
            ).days
            if agreed > 0:
                return min(agreed, MAX_LEGAL_PAYMENT_DAYS)
        return self.legal_payment_days

    def _is_payment(self, counterpart, exchange_journals):
        """Tell whether a reconciliation counterpart is a material payment.

        Credit notes, other invoices and exchange differences settle the
        invoice without a payment, so they reduce the operation amount instead.
        """
        move = counterpart.move_id
        return (
            not move.is_invoice(include_receipts=True)
            and move.journal_id not in exchange_journals
        )

    def _get_paid_share(self, invoice_line, payment_move, discount_moves):
        """Share of the amount reconciled with a payment that is actually paid.

        An early payment discount settles part of the instalment in the payment
        entry itself, on the early payment discount account of the company,
        when it is paid by its discount date. That part reduces the operation
        amount instead of being paid: the instalment keeps the discounted
        balance it was paid for.
        """
        if (
            payment_move in discount_moves
            and invoice_line.discount_date
            and payment_move.date <= invoice_line.discount_date
            and invoice_line.balance
        ):
            return invoice_line.discount_balance / invoice_line.balance
        return 1.0

    # Normal method

    def _prepare_line(self, invoice_line, amount, date_end, payment_move=None):
        move = invoice_line.move_id
        date_start = self._get_date_start(move)
        # A payment in advance is not paid later than the start date
        days = max((date_end - date_start).days, 0)
        legal_days = self._get_legal_days(invoice_line)
        return {
            "wizard_id": self.id,
            "line_type": "paid" if payment_move else "pending",
            "move_id": move.id,
            "partner_id": move.partner_id.id,
            "invoice_date": move.invoice_date,
            "accounting_date": move.date,
            "date_start": date_start,
            "payment_date": date_end if payment_move else False,
            "payment_move_id": payment_move.id if payment_move else False,
            "amount": amount,
            "days": days,
            "legal_days": legal_days,
            # Law 18/2022 counts the invoices paid in a period shorter than the
            # legal one, so a payment on its last day is not within it.
            "within_legal_period": days < legal_days,
        }

    def _get_paid_lines(self):
        """One line per payment made in the period.

        Each partial reconciliation weighs its own amount with its own days, so
        an invoice paid in instalments contributes each one (BOICAC 146/2026,
        query 2), and the payments of invoices of previous years count up to
        the actual payment.
        """
        date_from, date_to = self.date_from, self.date_to
        period = Domain("max_date", ">=", date_from) & Domain("max_date", "<=", date_to)
        invoice_lines = self._get_move_line_model().search(
            self._get_invoice_line_domain()
            & (
                Domain("matched_debit_ids", "any", period)
                | Domain("matched_credit_ids", "any", period)
            )
        )
        companies = self._get_companies()
        exchange_journals = companies.currency_exchange_journal_id
        discount_accounts = (
            companies.account_journal_early_pay_discount_gain_account_id
            | companies.account_journal_early_pay_discount_loss_account_id
        )
        currency = self.company_id.currency_id
        payment_moves = (
            invoice_lines.matched_debit_ids.debit_move_id
            | invoice_lines.matched_credit_ids.credit_move_id
        ).move_id
        discount_moves = payment_moves.line_ids.filtered(
            lambda line: line.account_id in discount_accounts
        ).move_id
        lines = []
        for invoice_line in invoice_lines:
            matches = [
                (partial, partial.debit_move_id)
                for partial in invoice_line.matched_debit_ids
            ] + [
                (partial, partial.credit_move_id)
                for partial in invoice_line.matched_credit_ids
            ]
            for partial, counterpart in matches:
                if not (
                    date_from <= partial.max_date <= date_to
                    and self._is_payment(counterpart, exchange_journals)
                ):
                    continue
                payment_move = counterpart.move_id
                amount = currency.round(
                    partial.amount
                    * self._get_paid_share(invoice_line, payment_move, discount_moves)
                )
                if not currency.is_zero(amount):
                    lines.append(
                        self._prepare_line(
                            invoice_line,
                            amount,
                            partial.max_date,
                            payment_move=payment_move,
                        )
                    )
        return lines

    def _get_settled_amounts(self, invoice_lines):
        """Amount reconciled with each journal item up to the end of the period."""
        settled = defaultdict(float)
        partial_model = self.env["account.partial.reconcile"]
        for side in ("debit_move_id", "credit_move_id"):
            for line, amount in partial_model._read_group(
                Domain(side, "in", invoice_lines.ids)
                & Domain("max_date", "<=", self.date_to),
                [side],
                ["amount:sum"],
            ):
                settled[line.id] += amount
        return settled

    def _get_pending_lines(self):
        """One line per invoice instalment still unpaid at the end of the period.

        An invoice is accrued when its start date is not later than the end of
        the period, even if it is posted afterwards. The residual is rebuilt at
        the end of the period from the reconciliations done up to then, as
        ``amount_residual`` reflects today's state.
        """
        date_to = self.date_to
        after_period = Domain("max_date", ">", date_to)
        invoice_lines = self._get_move_line_model().search(
            self._get_invoice_line_domain()
            & (
                Domain("date", "<=", date_to)
                | Domain("move_id.invoice_date", "<=", date_to)
            )
            & (
                Domain("reconciled", "=", False)
                | Domain("matched_debit_ids", "any", after_period)
                | Domain("matched_credit_ids", "any", after_period)
            ),
            order="date, id",
        )
        settled = self._get_settled_amounts(invoice_lines)
        currency = self.company_id.currency_id
        lines = []
        for invoice_line in invoice_lines:
            if self._get_date_start(invoice_line.move_id) > date_to:
                continue
            residual = abs(invoice_line.balance) - settled[invoice_line.id]
            if currency.compare_amounts(residual, 0.0) > 0:
                lines.append(self._prepare_line(invoice_line, residual, date_to))
        return lines

    @api.model
    def _get_normal_summary(self, paid, pending):
        """Ratios of the ICAC Resolution and paid invoices figures of Law 18/2022."""

        def ratio(numerator, denominator):
            return numerator / denominator if denominator else 0.0

        total_paid = sum(line["amount"] for line in paid)
        total_pending = sum(line["amount"] for line in pending)
        weighted_paid = sum(line["amount"] * line["days"] for line in paid)
        weighted_pending = sum(line["amount"] * line["days"] for line in pending)
        total_within = sum(
            line["amount"] for line in paid if line["within_legal_period"]
        )
        # An invoice counts as paid within the legal period when every payment
        # it received in the period was.
        invoices_within = {}
        for line in paid:
            invoices_within[line["move_id"]] = (
                invoices_within.get(line["move_id"], True)
                and line["within_legal_period"]
            )
        invoice_count = len(invoices_within)
        invoice_count_within = sum(invoices_within.values())
        return {
            "average_payment_period": ratio(
                weighted_paid + weighted_pending, total_paid + total_pending
            ),
            "paid_operations_ratio": ratio(weighted_paid, total_paid),
            "pending_operations_ratio": ratio(weighted_pending, total_pending),
            "total_amount_paid": total_paid,
            "total_amount_pending": total_pending,
            "total_amount_paid_within": total_within,
            "amount_within_percent": ratio(total_within, total_paid) * 100,
            "invoice_count": invoice_count,
            "invoice_count_within": invoice_count_within,
            "invoice_within_percent": ratio(invoice_count_within, invoice_count) * 100,
        }

    def _compute_normal(self):
        paid = self._get_paid_lines()
        pending = self._get_pending_lines()
        self.env["l10n.es.payment.period.report.line"].create(paid + pending)
        return self._get_normal_summary(paid, pending)

    # Abbreviated method

    def _get_balance(self, prefixes, domain):
        [(balance,)] = self._get_move_line_model()._read_group(
            self._get_company_domain()
            & Domain("parent_state", "=", "posted")
            & self._get_account_domain(prefixes)
            & domain,
            aggregates=["balance:sum"],
        )
        return balance or 0.0

    def _compute_abbreviated(self):
        """(Average trade creditors / (Net purchases + External services)) x 365"""
        prefixes = self._get_account_prefixes()
        creditor_opening = -self._get_balance(
            prefixes["creditor"], Domain("date", "<", self.date_from)
        )
        creditor_closing = -self._get_balance(
            prefixes["creditor"], Domain("date", "<=", self.date_to)
        )
        period = Domain("date", ">=", self.date_from) & Domain(
            "date", "<=", self.date_to
        )
        purchases = self._get_balance(prefixes["purchase"], period)
        services = self._get_balance(prefixes["external_service"], period)
        creditor_average = (creditor_opening + creditor_closing) / 2
        expenses = purchases + services
        return {
            "creditor_opening_balance": creditor_opening,
            "creditor_closing_balance": creditor_closing,
            "creditor_average_balance": creditor_average,
            "net_purchases": purchases,
            "external_services": services,
            "average_payment_period": creditor_average / expenses * 365
            if expenses
            else 0.0,
        }

    # Actions

    def _get_summary_fields(self):
        """Result fields of both methods, reset before each computation."""
        return [
            "average_payment_period",
            "paid_operations_ratio",
            "pending_operations_ratio",
            "total_amount_paid",
            "total_amount_pending",
            "total_amount_paid_within",
            "amount_within_percent",
            "invoice_count",
            "invoice_count_within",
            "invoice_within_percent",
            "creditor_opening_balance",
            "creditor_closing_balance",
            "creditor_average_balance",
            "net_purchases",
            "external_services",
        ]

    def _get_computed_parameters(self):
        return repr(
            [
                self.company_id.id,
                self.date_from,
                self.date_to,
                self.method,
                self.date_start_type,
                self.legal_payment_days,
                self.use_agreed_terms,
            ]
        )

    def action_compute(self):
        self.ensure_one()
        self.line_ids.unlink()
        values = dict.fromkeys(self._get_summary_fields(), 0)
        values.update(getattr(self, f"_compute_{self.method}")())
        values.update(
            computed_method=self.method,
            computed_parameters=self._get_computed_parameters(),
        )
        self.write(values)
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
        }

    def _ensure_computed(self):
        """Compute again when any parameter changed after the last computation."""
        self.ensure_one()
        if self.computed_parameters != self._get_computed_parameters():
            self.action_compute()

    def action_export_xlsx(self):
        self._ensure_computed()
        return self.env.ref(
            "l10n_es_payment_period_report.payment_period_report_xlsx"
        ).report_action(self)

    def action_view_lines(self):
        self._ensure_computed()
        return {
            "type": "ir.actions.act_window",
            "res_model": "l10n.es.payment.period.report.line",
            "view_mode": "list,form",
            "domain": [("wizard_id", "=", self.id)],
            "context": {"search_default_group_by_line_type": 1},
            "name": self.env._("Supplier Payment Period Detail"),
            "target": "current",
        }

    def get_report_file_name(self):
        self.ensure_one()
        return f"payment_period_report_{self.date_from}_{self.date_to}"


class L10nEsPaymentPeriodReportLine(models.TransientModel):
    _name = "l10n.es.payment.period.report.line"
    _description = "Spanish supplier payment period report line"
    _order = "line_type, payment_date, move_id, id"

    wizard_id = fields.Many2one(
        comodel_name="l10n.es.payment.period.report.wizard",
        required=True,
        ondelete="cascade",
    )
    currency_id = fields.Many2one(related="wizard_id.currency_id")
    line_type = fields.Selection(
        selection=[("paid", "Paid"), ("pending", "Pending payment")],
        string="Type",
        readonly=True,
    )
    move_id = fields.Many2one(
        comodel_name="account.move", string="Invoice", readonly=True
    )
    payment_move_id = fields.Many2one(
        comodel_name="account.move", string="Payment entry", readonly=True
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner", string="Supplier", readonly=True
    )
    invoice_date = fields.Date(readonly=True)
    accounting_date = fields.Date(readonly=True)
    date_start = fields.Date(readonly=True, string="Start date")
    payment_date = fields.Date(readonly=True)
    amount = fields.Monetary(
        readonly=True,
        help="Amount paid, or amount pending payment at the end of the period.",
    )
    days = fields.Integer(
        readonly=True,
        help="Days from the start date to the payment, or to the end of the "
        "period for pending operations.",
    )
    legal_days = fields.Integer(
        readonly=True,
        string="Legal days",
        help="Legal payment period of the instalment: the payment is within it "
        "when it is made in fewer days.",
    )
    within_legal_period = fields.Boolean(readonly=True)

    @api.depends("move_id.name", "partner_id.name")
    def _compute_display_name(self):
        for line in self:
            line.display_name = (
                f"{line.move_id.name or ''} - {line.partner_id.name or ''}"
            )
