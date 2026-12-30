# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    l10n_es_mod200_cnae_code = fields.Char(
        string="Main Activity CNAE Code (Form 200)",
        size=4,
        help="4-digit numeric CNAE code (without dots) for Page 1 of Form 200.",
    )
    l10n_es_mod200_balance_type = fields.Selection(
        selection=[
            ("1", "1 - Normal format"),
            ("2", "2 - Abbreviated format"),
            ("3", "3 - SME format"),
        ],
        string="Default Balance Sheet Format (Form 200)",
        default="3",
    )
    l10n_es_mod200_ecpn_type = fields.Selection(
        selection=[
            ("0", "0 - Not applicable / Voluntary"),
            ("1", "1 - Normal format"),
            ("2", "2 - Abbreviated format"),
            ("3", "3 - SME format"),
        ],
        string="Default Statement of Changes in Equity Format (Form 200)",
        default="0",
    )
    l10n_es_mod200_pyg_type = fields.Selection(
        selection=[
            ("1", "1 - Normal format"),
            ("2", "2 - Abbreviated format"),
            ("3", "3 - SME format"),
        ],
        string="Default Profit and Loss Format (Form 200)",
        default="3",
    )
    l10n_es_mod200_tax_rate = fields.Float(
        string="Corporate Income Tax Rate (%)",
        digits=(5, 2),
        default=25.0,
    )
    l10n_es_mod200_is_erd = fields.Boolean(
        string="Small-Sized Entity (ERD) [00006]",
        default=False,
    )
    l10n_es_mod200_is_microenterprise = fields.Boolean(
        string="Micro-enterprise Prior Turnover < 1M EUR [00088]",
        default=False,
    )
    l10n_es_mod200_secretary_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Secretary of the Board of Directors",
    )
    l10n_es_mod200_beneficial_owner_exempt = fields.Boolean(
        string="Exempt from Identifying Beneficial Owner (Art. 4.2 Law 10/2010)",
        default=False,
    )
    l10n_es_mod200_beneficial_owner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Beneficial Owner of the Entity",
    )
    l10n_es_mod200_beneficial_owner_birthdate = fields.Date(
        string="Beneficial Owner Birthdate",
    )
    l10n_es_mod200_administrator_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.administrator",
        inverse_name="company_default_id",
        string="Directors / Administrators (Form 200)",
    )
    l10n_es_mod200_shareholder_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.participation.in",
        inverse_name="company_default_id",
        string="Shareholders / Participations in Entity (Form 200)",
    )
    l10n_es_mod200_representative_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.representative",
        inverse_name="company_default_id",
        string="Legal Representatives (Form 200)",
    )
    l10n_es_mod200_tax_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Current Corporate Tax Expense Account (6300)",
        check_company=True,
    )
    l10n_es_mod200_tax_payable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Corporate Income Tax Payable Account (4752)",
        check_company=True,
    )
    l10n_es_mod200_tax_receivable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Corporate Income Tax Refund Receivable Account (4709)",
        check_company=True,
    )
    l10n_es_mod200_withholding_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Tax Withholdings and Payments on Account (473)",
        check_company=True,
    )
