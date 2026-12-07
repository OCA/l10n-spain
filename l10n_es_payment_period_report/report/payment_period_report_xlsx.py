# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models

# Column of the values of the summaries in the normal method: the amount one.
NORMAL_VALUE_COL = 6


class L10nEsPaymentPeriodReportXlsx(models.AbstractModel):
    _name = "report.l10n_es_payment_period_report.payment_period_report_xlsx"
    _description = "Spanish supplier payment period report XLSX"
    _inherit = "report.report_xlsx.abstract"

    def generate_xlsx_report(self, workbook, data, objects):
        wizard = objects
        wizard._ensure_computed()
        formats = self._get_formats(workbook, wizard.currency_id)
        columns = self._get_columns(wizard)
        title = self.env._("Supplier Payment Period Report")
        sheet = workbook.add_worksheet(title[:31])
        for col, (_header, width) in enumerate(columns):
            sheet.set_column(col, col, width)
        last_col = len(columns) - 1
        sheet.merge_range(
            0,
            0,
            0,
            last_col,
            f"{title} - {wizard.company_id.name} - {wizard.currency_id.name}",
            formats["title"],
        )
        row = 2
        for label, value in self._get_filters(wizard):
            sheet.merge_range(row, 1, row, 2, label, formats["header"])
            sheet.merge_range(row, 4, row, 5, value)
            row += 1
        row += 2
        summary_title = self.env._("Average payment period to suppliers")
        if wizard.computed_method == "abbreviated":
            self._write_summary(
                sheet,
                row,
                summary_title,
                self._get_abbreviated_summary(wizard),
                formats,
                1,
            )
            return
        row = self._write_summary(
            sheet,
            row,
            summary_title,
            self._get_normal_summary(wizard),
            formats,
            NORMAL_VALUE_COL,
        )
        row = self._write_summary(
            sheet,
            row,
            self.env._("Payments within legal period"),
            self._get_legal_period_summary(wizard),
            formats,
            NORMAL_VALUE_COL,
        )
        for col, (header, _width) in enumerate(columns):
            sheet.write_string(row, col, header, formats["header"])
        sheet.freeze_panes(row + 1, 0)
        for line in wizard.line_ids:
            row += 1
            self._write_detail_line(sheet, row, line, formats)

    def _get_formats(self, workbook, currency):
        amount = "#,##0." + "0" * currency.decimal_places
        return {
            "title": workbook.add_format({"bold": True, "font_size": 14}),
            "section": workbook.add_format({"bold": True}),
            "header": workbook.add_format(
                {"bold": True, "border": True, "bg_color": "#FFFFCC"}
            ),
            "amount": workbook.add_format({"num_format": amount}),
            "days": workbook.add_format({"num_format": "#,##0.00"}),
            "percent": workbook.add_format({"num_format": "0.00%"}),
            "integer": workbook.add_format({"num_format": "0"}),
            "date": workbook.add_format({"num_format": "dd/mm/yyyy"}),
        }

    def _get_selection_label(self, record, field_name, value=None):
        selection = record._fields[field_name]._description_selection(record.env)
        return dict(selection).get(record[field_name] if value is None else value, "")

    def _get_columns(self, wizard):
        """Header and width of each column."""
        if wizard.computed_method == "abbreviated":
            return [(self.env._("Concept"), 45), (self.env._("Value"), 18)]
        return [
            (self.env._("Type"), 16),
            (self.env._("Invoice"), 20),
            (self.env._("Payment entry"), 20),
            (self.env._("Supplier"), 35),
            (self.env._("Start date"), 12),
            (self.env._("Payment date"), 12),
            (self.env._("Amount"), 16),
            (self.env._("Days"), 8),
            (self.env._("Legal days"), 8),
            (self.env._("Within legal period"), 12),
        ]

    def _get_filters(self, wizard):
        filters = [
            (self.env._("Date from"), wizard.date_from.strftime("%d/%m/%Y")),
            (self.env._("Date to"), wizard.date_to.strftime("%d/%m/%Y")),
            (
                self.env._("Method"),
                self._get_selection_label(wizard, "method", wizard.computed_method),
            ),
        ]
        if wizard.computed_method == "normal":
            filters += [
                (
                    self.env._("Start date"),
                    self._get_selection_label(wizard, "date_start_type"),
                ),
                (self.env._("Legal payment days"), str(wizard.legal_payment_days)),
                (
                    self.env._("Agreed payment terms"),
                    self.env._("Yes") if wizard.use_agreed_terms else self.env._("No"),
                ),
            ]
        return filters

    def _get_abbreviated_summary(self, wizard):
        return [
            (
                self.env._("Average payment period to suppliers (days)"),
                wizard.average_payment_period,
                "days",
            ),
            (
                self.env._("Trade creditors opening balance"),
                wizard.creditor_opening_balance,
                "amount",
            ),
            (
                self.env._("Trade creditors closing balance"),
                wizard.creditor_closing_balance,
                "amount",
            ),
            (
                self.env._("Average trade creditors balance"),
                wizard.creditor_average_balance,
                "amount",
            ),
            (self.env._("Net purchases"), wizard.net_purchases, "amount"),
            (self.env._("External services"), wizard.external_services, "amount"),
        ]

    def _get_normal_summary(self, wizard):
        return [
            (
                self.env._("Average payment period to suppliers (days)"),
                wizard.average_payment_period,
                "days",
            ),
            (
                self.env._("Ratio of paid operations (days)"),
                wizard.paid_operations_ratio,
                "days",
            ),
            (
                self.env._("Ratio of operations pending payment (days)"),
                wizard.pending_operations_ratio,
                "days",
            ),
            (self.env._("Total payments made"), wizard.total_amount_paid, "amount"),
            (
                self.env._("Total payments pending"),
                wizard.total_amount_pending,
                "amount",
            ),
        ]

    def _get_legal_period_summary(self, wizard):
        return [
            (
                self.env._("Monetary volume"),
                wizard.total_amount_paid_within,
                "amount",
            ),
            (
                self.env._("Percentage of total payments"),
                wizard.amount_within_percent / 100,
                "percent",
            ),
            (
                self.env._("Number of invoices"),
                wizard.invoice_count_within,
                "integer",
            ),
            (
                self.env._("Percentage of total invoices"),
                wizard.invoice_within_percent / 100,
                "percent",
            ),
        ]

    def _write_summary(self, sheet, row, title, rows, formats, value_col):
        """Write a title and its label/value rows; return the next free row."""
        sheet.write_string(row, 0, title, formats["section"])
        for label, value, format_name in rows:
            row += 1
            if value_col > 1:
                sheet.merge_range(row, 0, row, value_col - 1, label)
            else:
                sheet.write_string(row, 0, label)
            sheet.write_number(row, value_col, value, formats[format_name])
        return row + 2

    def _write_detail_line(self, sheet, row, line, formats):
        texts = [
            self._get_selection_label(line, "line_type"),
            line.move_id.name or "",
            line.payment_move_id.name or "",
            line.partner_id.display_name or "",
        ]
        for col, text in enumerate(texts):
            sheet.write_string(row, col, text)
        sheet.write_datetime(row, 4, line.date_start, formats["date"])
        if line.payment_date:
            sheet.write_datetime(row, 5, line.payment_date, formats["date"])
        sheet.write_number(row, 6, line.amount, formats["amount"])
        sheet.write_number(row, 7, line.days, formats["integer"])
        sheet.write_number(row, 8, line.legal_days, formats["integer"])
        sheet.write_string(
            row, 9, self.env._("Yes") if line.within_legal_period else self.env._("No")
        )
