# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class Mod200XlsxReport(models.AbstractModel):
    _name = "report.l10n_es_aeat_mod200.mod200_xlsx"
    _inherit = "report.report_xlsx.abstract"
    _description = "Form 200 Excel Export (OCA report_xlsx)"

    def generate_xlsx_report(self, workbook, data, reports):
        hdr_fmt = workbook.add_format(
            {"bold": True, "bg_color": "#D9E1F2", "border": 1}
        )
        bold_fmt = workbook.add_format({"bold": True})
        num_fmt = workbook.add_format({"num_format": "#,##0.00"})
        bold_num_fmt = workbook.add_format({"bold": True, "num_format": "#,##0.00"})

        for report in reports:
            # 1. Tax settlement sheet
            sh_liq = workbook.add_worksheet(self.env._("CIT Settlement")[:31])
            sh_liq.set_column(0, 0, 12)
            sh_liq.set_column(1, 1, 62)
            sh_liq.set_column(2, 2, 18)
            sh_liq.write(0, 0, self.env._("Box"), hdr_fmt)
            sh_liq.write(
                0,
                1,
                self.env._(
                    "Concept - %(company)s (%(year)s)",
                    company=report.company_id.name,
                    year=report.year,
                ),
                hdr_fmt,
            )
            sh_liq.write(0, 2, self.env._("Amount"), hdr_fmt)

            liq_rows = [
                (
                    "00500",
                    self.env._("Profit and loss statement result"),
                    report.box_00500,
                    True,
                ),
                (
                    "00301",
                    self.env._("Corporate Income Tax adjustments - Increases"),
                    report.box_00301,
                    False,
                ),
                (
                    "00302",
                    self.env._("Corporate Income Tax adjustments - Decreases"),
                    report.box_00302,
                    False,
                ),
                (
                    "00501",
                    self.env._("Profit before Corporate Income Tax"),
                    report.box_00501,
                    True,
                ),
                (
                    "00417",
                    self.env._("Total adjustments to accounting result - Increases"),
                    report.box_00417,
                    False,
                ),
                (
                    "00418",
                    self.env._("Total adjustments to accounting result - Decreases"),
                    report.box_00418,
                    False,
                ),
                ("00550", self.env._("Prior taxable base"), report.box_00550, True),
                (
                    "01032",
                    self.env._("Capitalization reserve"),
                    report.box_01032,
                    False,
                ),
                (
                    "00547",
                    self.env._("Offset of prior-period tax loss carryforwards"),
                    report.box_00547,
                    False,
                ),
                ("00552", self.env._("Taxable base"), report.box_00552, True),
                (
                    "01330",
                    self.env._("Taxable base after leveling reserve"),
                    report.box_01330,
                    True,
                ),
                ("00558", self.env._("Tax rate (%)"), report.tax_rate, False),
                ("00562", self.env._("Gross tax payable"), report.box_00562, True),
                (
                    "00582",
                    self.env._("Positive adjusted gross tax"),
                    report.box_00582,
                    False,
                ),
                (
                    "00592",
                    self.env._("Positive net tax payable"),
                    report.box_00592,
                    True,
                ),
                (
                    "01766",
                    self.env._("Total withholdings and payments on account"),
                    report.box_01766,
                    False,
                ),
                (
                    "00599",
                    self.env._("Fiscal year tax payable or refundable"),
                    report.box_00599,
                    False,
                ),
                (
                    "00601",
                    self.env._("1st Form 202 instalment payment"),
                    report.box_00601,
                    False,
                ),
                (
                    "00603",
                    self.env._("2nd Form 202 instalment payment"),
                    report.box_00603,
                    False,
                ),
                (
                    "00605",
                    self.env._("3rd Form 202 instalment payment"),
                    report.box_00605,
                    False,
                ),
                ("00611", self.env._("Differential tax"), report.box_00611, True),
                (
                    "01586",
                    self.env._("Self-assessment result"),
                    report.box_01586,
                    False,
                ),
                (
                    "00621",
                    self.env._("NET AMOUNT TO PAY (+) OR REFUND (-)"),
                    report.box_00621,
                    True,
                ),
            ]
            for r_idx, (box, label, val, is_b) in enumerate(liq_rows, 1):
                sh_liq.write(r_idx, 0, f"[{box}]", bold_fmt if is_b else None)
                sh_liq.write(r_idx, 1, label, bold_fmt if is_b else None)
                sh_liq.write_number(
                    r_idx, 2, float(val or 0.0), bold_num_fmt if is_b else num_fmt
                )

            # 2. Balance Sheet & P&L sheets
            for sh_title, lines in [
                (
                    self.env._("Balance Sheet")[:31],
                    report.balance_asset_line_ids | report.balance_equity_line_ids,
                ),
                (self.env._("Profit and Loss")[:31], report.pyg_line_ids),
            ]:
                sh = workbook.add_worksheet(sh_title)
                sh.set_column(0, 0, 8)
                sh.set_column(1, 1, 10)
                sh.set_column(2, 2, 65)
                sh.set_column(3, 3, 18)
                sh.write(0, 0, self.env._("Page"), hdr_fmt)
                sh.write(0, 1, self.env._("Box"), hdr_fmt)
                sh.write(0, 2, self.env._("Concept"), hdr_fmt)
                sh.write(0, 3, self.env._("Amount"), hdr_fmt)
                for r_idx, line in enumerate(lines, 1):
                    is_b = line.is_subtotal
                    sh.write(r_idx, 0, line.page, bold_fmt if is_b else None)
                    sh.write(r_idx, 1, line.box_code, bold_fmt if is_b else None)
                    sh.write(r_idx, 2, line.name, bold_fmt if is_b else None)
                    sh.write_number(
                        r_idx,
                        3,
                        float(line.amount or 0.0),
                        bold_num_fmt if is_b else num_fmt,
                    )
