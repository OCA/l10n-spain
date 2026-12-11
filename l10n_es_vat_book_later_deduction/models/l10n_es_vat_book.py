# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date

from odoo import fields, models

_PURCHASE_MOVE_TYPES = ("in_invoice", "in_refund")
_QUARTER_START_MONTH = {"1T": 1, "2T": 4, "3T": 7, "4T": 10}


class L10nEsVatBook(models.Model):
    _inherit = "l10n.es.vat.book"

    later_deduction_line_ids = fields.One2many(
        comodel_name="l10n.es.vat.book.line",
        inverse_name="vat_book_id",
        domain=[("sii_deducir_en_periodo_posterior", "=", True)],
        string="Later Deduction Lines",
        copy=False,
        readonly=True,
    )
    later_deduction_filter = fields.Boolean(
        help="Show only the received invoices deducted in a later period.",
        store=False,
    )
    received_later_line_ids = fields.One2many(
        comodel_name="l10n.es.vat.book.line",
        inverse_name="vat_book_id",
        domain=[
            ("line_type", "=", "received"),
            ("sii_deducir_en_periodo_posterior", "=", True),
        ],
        string="Received Invoices (Later Deduction)",
        copy=False,
        readonly=True,
    )
    rectification_later_line_ids = fields.One2many(
        comodel_name="l10n.es.vat.book.line",
        inverse_name="vat_book_id",
        domain=[
            ("line_type", "=", "rectification_received"),
            ("sii_deducir_en_periodo_posterior", "=", True),
        ],
        string="Received Refund Invoices (Later Deduction)",
        copy=False,
        readonly=True,
    )

    def _get_account_move_lines(self, taxes=None, account=None):
        """Report a deferred purchase in its SII deduction period.

        Issued invoices stay on the accounting date. A posted supplier
        invoice or refund is deferred only when the later-deduction
        checkbox, year and period are all set. It then belongs to the
        book whose dates contain the first day of that period: day 1 of
        the month, or 1 January, April, July or October for a quarter.
        IVA and IGIC share this selection; the tax-agency filter still
        decides which taxes of those lines are reported.
        """
        self.ensure_one()
        lines = super()._get_account_move_lines(taxes=taxes, account=account)
        deferred_outside = lines.move_id.filtered(
            lambda move: self._deduction_period_start(move)
            and not self._deduction_period_in_book(move)
        )
        if deferred_outside:
            lines = lines.filtered(lambda line: line.move_id not in deferred_outside)
        return lines | self._deferred_purchase_lines(taxes=taxes, account=account)

    def _deduction_period_start(self, move):
        """Return the first day of the purchase deduction period."""
        if (
            move.move_type not in _PURCHASE_MOVE_TYPES
            or not move.sii_deducir_en_periodo_posterior
            or not move.sii_ejercicio_deduccion
            or not move.sii_periodo_deduccion
        ):
            return False
        period = move.sii_periodo_deduccion
        month = _QUARTER_START_MONTH.get(period)
        if month is None and period.isdigit():
            month = int(period)
        if not month or month < 1 or month > 12:
            return False
        return date(int(move.sii_ejercicio_deduccion), month, 1)

    def _deduction_period_in_book(self, move):
        start = self._deduction_period_start(move)
        if not start:
            return False
        return (
            fields.Date.to_date(self.date_start)
            <= start
            <= fields.Date.to_date(self.date_end)
        )

    def _deferred_purchase_lines(self, taxes=None, account=None):
        """Tax lines of purchases whose deduction period falls in this book."""
        moves = self.env["account.move"].search(
            [
                ("company_id", "=", self.company_id.id),
                ("state", "=", "posted"),
                ("move_type", "in", list(_PURCHASE_MOVE_TYPES)),
                ("sii_deducir_en_periodo_posterior", "=", True),
                ("sii_ejercicio_deduccion", "!=", False),
                ("sii_periodo_deduccion", "!=", False),
            ]
        )
        moves = moves.filtered(self._deduction_period_in_book)
        if not moves:
            return self.env["account.move.line"]
        domain = [
            leaf
            for leaf in self._account_move_line_domain(taxes=taxes, account=account)
            if not (isinstance(leaf, tuple) and leaf and leaf[0] == "date")
        ]
        domain.append(("move_id", "in", moves.ids))
        return self.env["account.move.line"].search(domain)

    def _received_report_lines(self, later, line_type=None):
        """Received lines of this book, split by later deduction.

        ``later`` selects the invoices that carry a deduction year and
        period. ``line_type`` restricts the result to received invoices
        or their refunds. Without it, both are returned.
        """
        self.ensure_one()
        lines = self.received_line_ids | self.rectification_received_line_ids
        if line_type:
            lines = lines.filtered(lambda line: line.line_type == line_type)
        lines = lines.filtered(
            lambda line: bool(line.sii_deducir_en_periodo_posterior) is bool(later)
        )
        return lines.sorted(key=lambda line: (line.invoice_date or "", line.ref or ""))

    def _received_report_tax_rows(self, later):
        """Tax totals of the received report for one deduction block."""
        self.ensure_one()
        groups = self._prepare_vat_book_tax_summary(
            self._received_report_lines(later).mapped("tax_line_ids"),
            "received",
        )
        rows = [
            {
                "tax_name": tax.name,
                "base_amount": vals["base_amount"],
                "tax_amount": vals["tax_amount"],
                "total_amount": vals["total_amount"],
            }
            for tax, vals in groups.items()
        ]
        return sorted(rows, key=lambda row: row["tax_name"] or "")

    def _received_report_total_rows(self):
        """Final received totals, one row per tax group.

        The book stores a total for ordinary taxes and another for IRPF.
        Their bases are not meant to be added together.
        """
        self.ensure_one()
        labels = {
            False: self.env._("Total"),
            "irpf": self.env._("Total IRPF"),
            "req": self.env._("Total R.Eq."),
        }
        return [
            {
                "label": labels.get(summary.special_tax_group, "Total"),
                "base_amount": summary.base_amount,
                "tax_amount": summary.tax_amount,
                "total_amount": summary.total_amount,
            }
            for summary in self.received_summary_ids
        ]
