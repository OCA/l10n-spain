# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class L10nEsAeatMod200AccountingLine(models.Model):
    _name = "l10n.es.aeat.mod200.accounting.line"
    _description = "AEAT Form 200 - Financial Statement Box (Pages 3 to 11)"
    _order = "sequence, id"

    sequence = fields.Integer(default=10, index=True)
    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        required=True,
        ondelete="cascade",
        index=True,
    )
    currency_id = fields.Many2one(
        related="report_id.currency_id",
        readonly=True,
    )
    statement = fields.Selection(
        selection=[
            ("balance_assets", "Balance Sheet: Assets (Pages 3-4)"),
            (
                "balance_equity_liabilities",
                "Balance Sheet: Equity and Liabilities (Pages 5-6)",
            ),
            ("pyg", "Profit and Loss Statement (Pages 7-8)"),
            ("ecpn", "Statement of Changes in Equity (Pages 9-11)"),
        ],
        string="Financial Statement",
        required=True,
        index=True,
    )
    page = fields.Char(size=2, required=True, index=True)
    boe_pos = fields.Integer(string="BOE Position")
    box_code = fields.Char(string="Box", size=5, required=True, index=True)
    xml_tag = fields.Char(string="XML Tag (XSD)", size=10)
    is_xsd = fields.Boolean(string="Exportable in XSD XML", default=False)
    is_subtotal = fields.Boolean(string="Is Subtotal/Total", default=False)
    name = fields.Char(string="Accounting Concept", required=True)
    mis_kpi_code = fields.Char(string="MIS Builder KPI")
    computed_amount = fields.Monetary(
        currency_field="currency_id",
        readonly=True,
        default=0.0,
    )
    manual_override = fields.Boolean(
        default=False,
    )
    manual_amount = fields.Monetary(
        currency_field="currency_id",
        default=0.0,
    )
    amount = fields.Monetary(
        string="Reported Amount",
        currency_field="currency_id",
        compute="_compute_amount",
        store=True,
    )

    @api.depends("manual_override", "manual_amount", "computed_amount")
    def _compute_amount(self):
        for line in self:
            line.amount = (
                line.manual_amount if line.manual_override else line.computed_amount
            )
