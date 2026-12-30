# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from dateutil.relativedelta import relativedelta

from odoo import Command, api, exceptions, fields, models
from odoo.fields import Domain
from odoo.tools import float_compare, float_round

from .mod200_accounting_map import compute_accounting_box_values, recompute_subtotals
from .mod200_aeat_spec import ACCOUNTING_BOX_SPECS
from .mod200_governance import (
    _clean_es_vat,
    _partner_aeat_name,
)


class L10nEsAeatMod200Report(models.Model):
    _name = "l10n.es.aeat.mod200.report"
    _description = "AEAT Form 200 - Corporate Income Tax"
    _inherit = "l10n.es.aeat.report.tax.mapping"
    _aeat_number = "200"
    _period_quarterly = False
    _period_monthly = False
    _period_yearly = True

    # -------------------------------------------------------------------------
    # Identification, Fiscal Period, and Page 1
    # -------------------------------------------------------------------------
    date_start = fields.Date(
        compute="_compute_dates",
        store=True,
        precompute=True,
        readonly=False,
    )
    date_end = fields.Date(
        compute="_compute_dates",
        store=True,
        precompute=True,
        readonly=False,
    )
    exercise_type = fields.Selection(
        selection=[
            ("1", "1 - 12-month fiscal year matching the calendar year"),
            ("2", "2 - 12-month fiscal year not matching the calendar year"),
            ("3", "3 - Fiscal year shorter than 12 months"),
        ],
        string="Fiscal Year Type",
        compute="_compute_exercise_type",
        store=True,
        readonly=False,
        required=True,
        default="1",
    )
    cnae_code = fields.Char(
        string="Main Activity CNAE Code",
        size=4,
        default=lambda self: self.env.company.l10n_es_mod200_cnae_code or "6201",
        help="4-digit numeric CNAE code (e.g. 6201).",
    )
    has_agri_livestock = fields.Boolean(
        string="Carries out agricultural and/or livestock activities",
        default=False,
    )
    phone_2 = fields.Char(size=9)
    contact_mobile = fields.Char(string="Contact Mobile Phone", size=9)
    prior_turnover_bracket = fields.Selection(
        selection=[
            ("1", "Less than 20 million euros"),
            ("2", "At least 20 million but less than 60 million euros"),
            ("3", "At least 60 million euros"),
        ],
        string="Prior 12-Month Net Turnover",
        default="1",
        required=True,
    )

    # Rectifying self-assessment (Pages 1 and 14 bis)
    is_rectificative = fields.Boolean(
        string="Rectifying Self-Assessment",
        compute="_compute_is_rectificative",
        store=True,
        precompute=True,
        readonly=False,
    )
    rectificative_reason = fields.Selection(
        selection=[
            ("rectification", "Rectifications (except administrative discrepancy)"),
            ("discrepancy", "Discrepancy in administrative criteria"),
        ],
        string="Rectification Reason",
        default="rectification",
    )
    cancel_direct_debit = fields.Boolean(
        string="Request cancellation of direct debit made",
        default=False,
    )
    rectif_prev_to_pay_a = fields.Monetary(
        string="Previous amount to pay prior to rectification (A)",
        currency_field="currency_id",
    )
    rectif_prev_cancelled_b = fields.Monetary(
        string="Previous amount to pay being cancelled (B)",
        currency_field="currency_id",
    )

    # Frequent return characters and full Page 1 catalog (75 official codes)
    char_00006_erd = fields.Boolean(
        string="[00006] Small-sized entity incentives (ERD)",
        default=lambda self: self.env.company.l10n_es_mod200_is_erd,
    )
    char_00023_large_company = fields.Boolean(
        string="[00023] Large company",
        default=False,
    )
    char_00026_inactive = fields.Boolean(
        string="[00026] Inactive entity",
        default=False,
    )
    char_00027_negative_bi = fields.Boolean(
        string="[00027] Negative or zero taxable base",
        compute="_compute_liquidation",
        store=True,
    )
    char_00039_mercantile_group = fields.Boolean(
        string="[00039] Part of a commercial group (Art. 42 Commercial Code)",
        default=False,
    )
    char_00066_patrimonial = fields.Boolean(
        string="[00066] Asset-holding entity",
        default=False,
    )
    char_00071_new_entity = fields.Boolean(
        string="[00071] Reduced rate for newly created entity (Art. 29.1 LIS)",
        default=False,
    )
    char_00073_social_purposes = fields.Boolean(
        string="[00073] Option to allocate 0.7% of gross tax to social purposes",
        default=True,
    )
    char_00083_startup = fields.Boolean(
        string="[00083] Reduced rate for startup company",
        default=False,
    )
    char_00088_microenterprise = fields.Boolean(
        string="[00088] Reduced rate for prior turnover < 1M EUR (Art. 29.1 LIS)",
        default=lambda self: self.env.company.l10n_es_mod200_is_microenterprise,
    )
    character_ids = fields.Many2many(
        comodel_name="l10n.es.aeat.mod200.character",
        relation="l10n_es_aeat_mod200_report_character_rel",
        column1="report_id",
        column2="character_id",
        string="Other Return Characters (Page 1)",
    )

    # -------------------------------------------------------------------------
    # Page 1 bis - Financial Statement Formats (MIS Builder), Group, and Staff
    # -------------------------------------------------------------------------
    balance_type = fields.Selection(
        selection=[
            ("1", "1 - Normal format"),
            ("2", "2 - Abbreviated format"),
            ("3", "3 - SME format"),
        ],
        string="Financial Statement: Balance Sheet",
        required=True,
        default=lambda self: self.env.company.l10n_es_mod200_balance_type or "3",
    )
    ecpn_type = fields.Selection(
        selection=[
            ("0", "0 - Not applicable / Voluntary"),
            ("1", "1 - Normal format"),
            ("2", "2 - Abbreviated format"),
            ("3", "3 - SME format"),
        ],
        string="Financial Statement: Changes in Equity (ECPN)",
        required=True,
        default=lambda self: self.env.company.l10n_es_mod200_ecpn_type or "0",
    )
    pyg_type = fields.Selection(
        selection=[
            ("1", "1 - Normal format"),
            ("2", "2 - Abbreviated format"),
            ("3", "3 - SME format"),
        ],
        string="Financial Statement: Profit and Loss",
        required=True,
        default=lambda self: self.env.company.l10n_es_mod200_pyg_type or "3",
    )
    target_move = fields.Selection(
        selection=[
            ("posted", "All Posted Entries"),
            ("all", "All Entries"),
        ],
        string="Target Moves",
        default="posted",
        required=True,
    )
    mis_report_balance_id = fields.Many2one(
        comodel_name="mis.report",
        string="MIS Balance Sheet Template",
        compute="_compute_mis_reports",
        store=True,
        precompute=True,
        readonly=False,
    )
    mis_report_pyg_id = fields.Many2one(
        comodel_name="mis.report",
        string="MIS Profit and Loss Template",
        compute="_compute_mis_reports",
        store=True,
        precompute=True,
        readonly=False,
    )
    mis_report_ecpn_id = fields.Many2one(
        comodel_name="mis.report",
        string="MIS Recognized Income and Expense Template",
        compute="_compute_mis_reports",
        store=True,
        precompute=True,
        readonly=False,
    )
    permanent_staff_avg = fields.Float(
        string="[00041] Permanent salaried staff (average)",
        digits=(9, 2),
        default=0.0,
    )
    non_permanent_staff_avg = fields.Float(
        string="[00042] Non-permanent salaried staff (average)",
        digits=(9, 2),
        default=0.0,
    )
    fiscal_group_number = fields.Char(string="[00040] Tax Group Number", size=7)
    dominant_entity_vat = fields.Char(string="Parent Entity NIF (Tax Group)", size=9)
    parent_entity_vat = fields.Char(string="Ultimate Parent Entity NIF", size=15)
    parent_entity_name = fields.Char(string="Ultimate Parent Corporate Name", size=40)
    mercantile_group_name = fields.Char(string="Commercial Group Name", size=40)
    parent_country_id = fields.Many2one(
        comodel_name="res.country", string="Ultimate Parent Country of Residence"
    )
    parent_tin = fields.Char(string="Parent TIN in Country of Residence", size=15)

    # -------------------------------------------------------------------------
    # Pages 2 and 2 bis - Directors, Shareholdings, Beneficial Owner, Signature
    # -------------------------------------------------------------------------
    administrator_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.administrator",
        inverse_name="report_id",
        string="A. List of Directors / Administrators",
    )
    participation_out_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.participation.out",
        inverse_name="report_id",
        string="B.1 Reporting Entity Shareholdings in Other Entities",
    )
    participation_in_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.participation.in",
        inverse_name="report_id",
        string="B.2 Shareholdings of Persons or Entities in the Reporting Entity",
    )
    minor_shareholders_pct = fields.Float(
        string="Total % of shareholdings < 5% (or < 1% if listed)",
        digits=(5, 2),
    )
    special_shareholders_pct = fields.Float(
        string="Total % of shareholdings in special situations",
        digits=(5, 2),
    )
    beneficial_owner_exempt = fields.Boolean(
        string="No obligation to identify beneficial owner (Art. 4.2 Law 10/2010)",
        default=lambda self: self.env.company.l10n_es_mod200_beneficial_owner_exempt,
    )
    beneficial_owner_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Beneficial Owner Contact",
        default=lambda self: self.env.company.l10n_es_mod200_beneficial_owner_id,
    )
    beneficial_owner_id_type = fields.Selection(
        selection=[
            ("0", "0 - Not applicable"),
            ("1", "1 - DNI, NIF or NIE"),
            ("2", "2 - TIN"),
            ("3", "3 - Passport"),
            ("4", "4 - Other"),
        ],
        default="1",
    )
    beneficial_owner_vat = fields.Char(string="Beneficial Owner NIF/ID", size=18)
    beneficial_owner_name = fields.Char(
        string="Beneficial Owner Last and First Name", size=40
    )
    beneficial_owner_id_country_id = fields.Many2one(
        comodel_name="res.country", string="ID Issuing Country"
    )
    beneficial_owner_birthdate = fields.Date(
        default=lambda self: self.env.company.l10n_es_mod200_beneficial_owner_birthdate,
    )
    beneficial_owner_residence_country_id = fields.Many2one(
        comodel_name="res.country", string="Beneficial Owner Country of Residence"
    )
    beneficial_owner_nationality_id = fields.Many2one(comodel_name="res.country")
    secretary_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Secretary of the Board (Contact)",
        default=lambda self: self.env.company.l10n_es_mod200_secretary_partner_id,
    )
    secretary_name = fields.Char(
        string="Board Secretary - Last and First Name", size=21
    )
    secretary_vat = fields.Char(string="Board Secretary - NIF", size=9)
    legal_representative_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.representative",
        inverse_name="report_id",
        string="G. Entity Legal Representatives",
    )

    # -------------------------------------------------------------------------
    # Pages 3 to 11 - Financial Statements and Balance Sheet / P&L Summary
    # -------------------------------------------------------------------------
    accounting_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.accounting.line",
        inverse_name="report_id",
        string="Financial Statement Boxes (Pages 3-11)",
    )
    balance_asset_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.accounting.line",
        inverse_name="report_id",
        domain=[("statement", "=", "balance_assets")],
        string="Balance Sheet: Assets (Pages 3-4)",
    )
    balance_equity_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.accounting.line",
        inverse_name="report_id",
        domain=[("statement", "=", "balance_equity_liabilities")],
        string="Balance Sheet: Equity and Liabilities (Pages 5-6)",
    )
    pyg_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.accounting.line",
        inverse_name="report_id",
        domain=[("statement", "=", "pyg")],
        string="Profit and Loss Statement (Pages 7-8)",
    )
    ecpn_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.accounting.line",
        inverse_name="report_id",
        domain=[("statement", "=", "ecpn")],
        string="Statement of Changes in Equity (Pages 9-11)",
    )
    box_00101 = fields.Monetary(
        string="[00101] Non-current assets",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00136 = fields.Monetary(
        string="[00136] Current assets",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00180 = fields.Monetary(
        string="[00180] TOTAL ASSETS",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00185 = fields.Monetary(
        string="[00185] Equity",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00210 = fields.Monetary(
        string="[00210] Non-current liabilities",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00228 = fields.Monetary(
        string="[00228] Current liabilities",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00252 = fields.Monetary(
        string="[00252] TOTAL EQUITY AND LIABILITIES",
        compute="_compute_accounting_totals",
        store=True,
    )
    balance_diff = fields.Monetary(
        string="Balance Sheet Discrepancy ([00180] - [00252])",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00255 = fields.Monetary(
        string="[00255] Net turnover",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00296 = fields.Monetary(
        string="[00296] Operating result",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00324 = fields.Monetary(
        string="[00324] Financial result",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00325 = fields.Monetary(
        string="[00325] Profit before tax",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00326 = fields.Monetary(
        string="[00326] Income taxes",
        compute="_compute_accounting_totals",
        store=True,
    )
    box_00500 = fields.Monetary(
        string="[00500] Profit and loss statement result",
        compute="_compute_accounting_totals",
        store=True,
    )

    # -------------------------------------------------------------------------
    # Pages 12 and 13 - Adjustments to Accounting Result
    # -------------------------------------------------------------------------
    manual_is_correction = fields.Boolean(
        string="Manually edit CIT adjustment ([00301]/[00302])",
        default=False,
    )
    manual_box_00301 = fields.Monetary(
        string="[00301] CIT adjustment - Increases (manual)",
    )
    manual_box_00302 = fields.Monetary(
        string="[00302] CIT adjustment - Decreases (manual)",
    )
    box_00301 = fields.Monetary(
        string="[00301] Corporate Income Tax adjustments - Increases",
        compute="_compute_liquidation",
        store=True,
    )
    box_00302 = fields.Monetary(
        string="[00302] Corporate Income Tax adjustments - Decreases",
        compute="_compute_liquidation",
        store=True,
    )
    box_00004 = fields.Monetary(
        string="[00004] Complementary Tax adjustments",
        default=0.0,
    )
    box_00501 = fields.Monetary(
        string="[00501] P&L result before Corporate Income Tax",
        compute="_compute_liquidation",
        store=True,
    )
    adjustment_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.adjustment.line",
        inverse_name="report_id",
        string="Accounting Result Adjustments Breakdown (Pages 12-13)",
    )
    box_00417 = fields.Monetary(
        string="[00417] Total adjustments to P&L result - Increases",
        compute="_compute_liquidation",
        store=True,
    )
    box_00418 = fields.Monetary(
        string="[00418] Total adjustments to P&L result - Decreases",
        compute="_compute_liquidation",
        store=True,
    )

    # -------------------------------------------------------------------------
    # Pages 14, 14 bis, and 15 - Taxable Base, Tax Losses, Reserves, Tax Quotas
    # -------------------------------------------------------------------------
    box_00550 = fields.Monetary(
        string="[00550] Taxable base before capitalization reserve and tax losses",
        compute="_compute_liquidation",
        store=True,
    )
    box_01032 = fields.Monetary(
        string="[01032] Capitalization reserve (Art. 25 LIS)",
        default=0.0,
    )
    bin_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.bin.line",
        inverse_name="report_id",
        string="Tax Loss Carryforwards Offset Breakdown (Page 15)",
    )
    reserve_line_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod200.reserve.line",
        inverse_name="report_id",
        string="Capitalization and Leveling Reserve Breakdown (Page 20 bis)",
    )
    box_00670 = fields.Monetary(
        string="[00670] Total pending tax losses at period start",
        compute="_compute_liquidation",
        store=True,
    )
    box_00547 = fields.Monetary(
        string="[00547] Offset of prior-period tax loss carryforwards",
        compute="_compute_liquidation",
        store=True,
    )
    box_00671 = fields.Monetary(
        string="[00671] Total pending tax losses for future periods",
        compute="_compute_liquidation",
        store=True,
    )
    box_00552 = fields.Monetary(
        string="[00552] Taxable base",
        compute="_compute_liquidation",
        store=True,
    )
    box_01033 = fields.Monetary(
        string="[01033] SME leveling reserve - Increases",
        default=0.0,
    )
    box_01034 = fields.Monetary(
        string="[01034] SME leveling reserve - Decreases",
        default=0.0,
    )
    box_01330 = fields.Monetary(
        string="[01330] Taxable base after leveling reserve",
        compute="_compute_liquidation",
        store=True,
    )

    # Tax rate and gross tax payable
    tax_rate = fields.Float(
        string="[00558] Tax rate (%)",
        digits=(5, 2),
        default=lambda self: self.env.company.l10n_es_mod200_tax_rate or 25.0,
        required=True,
    )
    use_dual_tax_scale = fields.Boolean(
        string="Apply bracketed tax scale (Micro-enterprises Art. 29.1 / DT 44 LIS)",
        default=False,
        help=(
            "Applies the first rate up to the threshold (e.g. EUR 50,000 at 17%/21%) "
            "and the second rate to the remainder."
        ),
    )
    tax_rate_second = fields.Float(
        string="Second Tax Rate Bracket (%)",
        digits=(5, 2),
        default=20.0,
    )
    dual_scale_threshold = fields.Monetary(
        string="First Bracket Scale Threshold",
        default=50000.0,
    )
    manual_quota_integra = fields.Boolean(
        string="Manually edit gross tax payable",
        default=False,
    )
    manual_box_00562 = fields.Monetary(string="[00562] Gross tax payable (manual)")
    box_00562 = fields.Monetary(
        string="[00562] Gross tax payable",
        compute="_compute_liquidation",
        store=True,
    )
    box_01038 = fields.Monetary(
        string="[01038] Increase due to leveling reserve non-compliance",
        default=0.0,
    )

    # Tax reliefs and double taxation deductions (Page 14)
    box_00567 = fields.Monetary(
        string="[00567] Tax relief for income in Ceuta and Melilla (Art. 33 LIS)"
    )
    box_00568 = fields.Monetary(
        string="[00568] Tax relief for provision of public services (Art. 34 LIS)"
    )
    box_00563 = fields.Monetary(
        string="[00563] Tax relief for tangible goods produced in Canary Islands"
    )
    box_00815 = fields.Monetary(
        string="[00815] Tax relief for tangible goods produced in Balearic Islands"
    )
    box_00576 = fields.Monetary(string="[00576] Tax relief for housing rental entities")
    box_00569 = fields.Monetary(string="[00569] Other tax reliefs")
    box_00570 = fields.Monetary(
        string=(
            "[00570] Domestic double taxation from prior periods (Art. 30 RDLeg 4/2004)"
        )
    )
    box_01344 = fields.Monetary(
        string="[01344] Domestic double taxation from prior periods (DT 23.1 LIS)"
    )
    box_01280 = fields.Monetary(
        string=(
            "[01280] Domestic double taxation generated and applied in year "
            "(DT 23.1 LIS)"
        )
    )
    box_00572 = fields.Monetary(
        string="[00572] International double taxation from prior periods (RDLeg 4/2004)"
    )
    box_00571 = fields.Monetary(
        string=(
            "[00571] International double taxation from prior periods "
            "(Arts. 31 & 32 LIS)"
        )
    )
    box_00573 = fields.Monetary(
        string=(
            "[00573] International double taxation generated and applied in year "
            "(Arts. 31 & 32 LIS)"
        )
    )
    box_00575 = fields.Monetary(
        string="[00575] Controlled foreign company tax transparency (Art. 100.10 LIS)"
    )
    box_00582 = fields.Monetary(
        string="[00582] Positive adjusted gross tax",
        compute="_compute_liquidation",
        store=True,
    )

    # Other tax credits and net tax payable (Page 14 bis)
    box_00583 = fields.Monetary(
        string="[00583] Tax support for investment and other tax credits"
    )
    box_00585 = fields.Monetary(
        string="[00585] Reinvestment of extraordinary profits credit (DT 24.7 LIS)"
    )
    box_00584 = fields.Monetary(string="[00584] DT 24.1 LIS tax credits")
    box_00588 = fields.Monetary(
        string=(
            "[00588] Tax credits to incentivize specific activities "
            "(R&D&i, Ch. IV Tit. VI LIS)"
        )
    )
    box_01039 = fields.Monetary(
        string="[01039] Foreign film production tax credits (Art. 36.2 LIS)"
    )
    box_02314 = fields.Monetary(
        string="[02314] Foreign film production tax credits in Canary Islands"
    )
    box_02315 = fields.Monetary(
        string="[02315] Port authority investment tax credit (Art. 38 bis LIS)"
    )
    box_00565 = fields.Monetary(
        string="[00565] Donations to non-profit entities tax credit (Law 49/2002)"
    )
    box_00590 = fields.Monetary(string="[00590] Canary Islands investment tax credits")
    box_00082 = fields.Monetary(string="[00082] R&D&i tax credits excluded from limit")
    box_01040 = fields.Monetary(
        string="[01040] Reversal of temporary measures tax credits (DT 37.1 LIS)"
    )
    box_01041 = fields.Monetary(
        string="[01041] Reversal of temporary measures tax credits (DT 37.2 LIS)"
    )
    box_00619 = fields.Monetary(
        string="[00619] Minimum net tax payable (Art. 30 bis LIS)"
    )
    box_00592 = fields.Monetary(
        string="[00592] Positive net tax payable",
        compute="_compute_liquidation",
        store=True,
    )

    # Withholdings, Instalment Payments (Form 202), and Final Result (Page 14 bis)
    box_01785 = fields.Monetary(string="[01785] Withholdings on investment income")
    box_01787 = fields.Monetary(
        string="[01787] Withholdings on urban real estate leases"
    )
    box_01789 = fields.Monetary(
        string=(
            "[01789] Investment income withholdings attributed by pass-through entities"
        )
    )
    box_01791 = fields.Monetary(
        string=(
            "[01791] Real estate lease withholdings attributed by pass-through entities"
        )
    )
    box_01793 = fields.Monetary(
        string="[01793] Other withholdings attributed by pass-through entities"
    )
    box_01795 = fields.Monetary(
        string="[01795] Withholdings and payments on account on CIU shares"
    )
    box_00597 = fields.Monetary(
        string="[00597] Withholdings on lottery and gaming prizes"
    )
    box_01798 = fields.Monetary(
        string="[01798] Withholdings for other concepts not included above"
    )
    box_01766 = fields.Monetary(
        string="[01766] Total withholdings and payments on account made to the entity",
        compute="_compute_liquidation",
        store=True,
    )
    box_01784 = fields.Monetary(
        string="[01784] Total withholdings imputed by EIGs and JVs (AIEs/UTEs)",
        default=0.0,
    )
    box_00599 = fields.Monetary(
        string="[00599] Fiscal year tax payable or refundable (State)",
        compute="_compute_liquidation",
        store=True,
    )
    box_00601 = fields.Monetary(
        string="[00601] 1st Form 202 instalment payment (State)"
    )
    box_00603 = fields.Monetary(
        string="[00603] 2nd Form 202 instalment payment (State)"
    )
    box_00605 = fields.Monetary(
        string="[00605] 3rd Form 202 instalment payment (State)"
    )
    box_00611 = fields.Monetary(
        string="[00611] Differential tax (State)",
        compute="_compute_liquidation",
        store=True,
    )
    box_00615 = fields.Monetary(
        string="[00615] Increase due to loss of prior-period tax benefits"
    )
    box_00617 = fields.Monetary(string="[00617] Late-payment interest (State)")
    box_00083 = fields.Monetary(
        string="[00083] Monetization of R&D&i tax credits due to insufficient tax"
    )
    box_01042 = fields.Monetary(
        string="[01042] Monetization of foreign film production tax credits"
    )
    box_01893 = fields.Monetary(
        string="[01893] Monetization of Canary Islands film production tax credits"
    )
    box_00032 = fields.Monetary(
        string="[00032] Discrepancy in administrative criteria (rectifying return)"
    )
    box_01586 = fields.Monetary(
        string="[01586] Self-assessment result (State)",
        compute="_compute_liquidation",
        store=True,
    )
    box_01578 = fields.Monetary(
        string="[01578] Rectifying return: Previous amount to pay (State)"
    )
    box_01584 = fields.Monetary(
        string="[01584] Rectifying return: Previous agreed refund (State)"
    )
    box_00621 = fields.Monetary(
        string="[00621] NET AMOUNT TO PAY (+) OR REFUND (-) (State)",
        compute="_compute_liquidation",
        store=True,
    )
    box_00866 = fields.Monetary(
        string="[00866] Refund amount requested due to rectification (State)"
    )

    # -------------------------------------------------------------------------
    # Page 20 quater (DP200020D) - Profit Allocation
    # -------------------------------------------------------------------------
    box_00650 = fields.Monetary(
        string="[00650] Allocation base: Profit and loss",
        compute="_compute_profit_allocation",
        store=True,
        readonly=False,
    )
    box_00651 = fields.Monetary(string="[00651] Allocation base: Retained earnings")
    box_00652 = fields.Monetary(string="[00652] Allocation base: Reserves")
    box_00653 = fields.Monetary(
        string="[00653] Total allocation base",
        compute="_compute_profit_allocation",
        store=True,
    )
    box_01270 = fields.Monetary(string="[01270] Allocation: To capitalization reserve")
    box_01271 = fields.Monetary(string="[01271] Allocation: To leveling reserve")
    box_01522 = fields.Monetary(
        string="[01522] Allocation: To other reserves (legal/voluntary)"
    )
    box_00654 = fields.Monetary(
        string="[00654] Allocation: Total to reserves",
        compute="_compute_profit_allocation",
        store=True,
    )
    box_00656 = fields.Monetary(string="[00656] Allocation: To dividends")
    box_00664 = fields.Monetary(
        string="[00664] Allocation: To retained earnings and others"
    )
    box_00665 = fields.Monetary(
        string="[00665] Allocation: To offset prior-year losses"
    )
    box_00666 = fields.Monetary(
        string="[00666] Total profit allocation",
        compute="_compute_profit_allocation",
        store=True,
    )

    # -------------------------------------------------------------------------
    # Payment or Refund Document (DP200DID) and Accounting Entry
    # -------------------------------------------------------------------------
    use_cct = fields.Boolean(
        string="Tax Current Account (CCT)",
        default=False,
    )
    payment_method = fields.Selection(
        selection=[
            ("domiciliation", "Direct debit (U)"),
            ("income_nrc", "Payment / NRC (I)"),
            ("refund_transfer", "Refund request by bank transfer (D)"),
            ("refund_waiver", "Waiver of refund (R)"),
            ("refund_foreign", "Refund by international transfer (X)"),
        ],
        string="Payment / Refund Method",
        default="domiciliation",
        required=True,
    )
    declaration_type = fields.Selection(
        selection=[
            ("U", "U - Direct debit payment to IBAN"),
            ("I", "I - Payment"),
            ("G", "G - Payment recorded in Tax Current Account"),
            ("D", "D - Refund request"),
            ("R", "R - Waiver of refund"),
            ("V", "V - Refund recorded in Tax Current Account"),
            ("X", "X - Refund by international transfer"),
            ("N", "N - Negative / Zero result"),
        ],
        string="AEAT Declaration Type",
        compute="_compute_declaration_type",
        store=True,
    )
    include_did_in_boe = fields.Boolean(
        string="Include DID00 record in BOE export",
        default=True,
    )
    accrue_corporate_tax_expense = fields.Boolean(
        string="Accrue current corporate tax expense (6300) on posting",
        default=False,
        help=(
            "If enabled, the Form 200 journal entry posts the net tax payable "
            "to account 6300 in addition to settling account 473 against 4752/4709. "
            "If you already accrued the corporate tax expense before year-end closing, "
            "leave it unchecked and select the accrued tax payable account in "
            "'Counterpart Account'."
        ),
    )
    tax_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Current Corporate Tax Expense Account (6300)",
        check_company=True,
    )
    withholding_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Withholdings and Payments on Account (473)",
        check_company=True,
    )
    validation_summary = fields.Text(
        string="Validation Warnings",
        compute="_compute_error_count",
    )

    # -------------------------------------------------------------------------
    # Defaults & Onchanges
    # -------------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company = self.env["res.company"].browse(
                vals.get("company_id") or self.env.company.id
            )
            if not vals.get("name"):
                seq_name = self._get_sequence_code()
                seq = (
                    self.env["ir.sequence"]
                    .sudo()
                    .search(
                        Domain.AND(
                            [
                                Domain("name", "=", seq_name),
                                Domain("company_id", "=", company.id),
                            ]
                        ),
                        limit=1,
                    )
                )
                if not seq:
                    self.sudo()._register_hook(companies=company)
            self._populate_company_defaults_in_vals(company, vals)
        return super().create(vals_list)

    def _populate_company_defaults_in_vals(self, company, vals):
        if not vals.get("partner_bank_id") and company.partner_id.bank_ids:
            iban_banks = company.partner_id.bank_ids.filtered(
                lambda b: b.acc_type == "iban"
            )
            if iban_banks:
                vals["partner_bank_id"] = iban_banks[0].id
        if not vals.get("tax_expense_account_id"):
            acc = (
                company.l10n_es_mod200_tax_expense_account_id
                or self._find_account_by_prefix(company, ("6300", "630"))
            )
            if acc:
                vals["tax_expense_account_id"] = acc.id
        if not vals.get("withholding_account_id"):
            acc = (
                company.l10n_es_mod200_withholding_account_id
                or self._find_account_by_prefix(company, ("473",))
            )
            if acc:
                vals["withholding_account_id"] = acc.id
        if not vals.get("counterpart_account_id"):
            acc = (
                company.l10n_es_mod200_tax_payable_account_id
                or self._find_account_by_prefix(company, ("4752",))
            )
            if acc:
                vals["counterpart_account_id"] = acc.id
        if (
            not vals.get("beneficial_owner_birthdate")
            and company.l10n_es_mod200_beneficial_owner_birthdate
        ):
            vals["beneficial_owner_birthdate"] = (
                company.l10n_es_mod200_beneficial_owner_birthdate
            )
        if (
            not vals.get("administrator_ids")
            and company.l10n_es_mod200_administrator_ids
        ):
            vals["administrator_ids"] = [
                Command.create(
                    {
                        "sequence": adm.sequence,
                        "partner_id": adm.partner_id.id,
                        "vat": adm.vat,
                        "person_type": adm.person_type,
                        "is_representative": adm.is_representative,
                        "name": adm.name,
                        "fiscal_address": adm.fiscal_address,
                        "province_code": adm.province_code,
                    }
                )
                for adm in company.l10n_es_mod200_administrator_ids
            ]
        if (
            not vals.get("participation_in_ids")
            and company.l10n_es_mod200_shareholder_ids
        ):
            vals["participation_in_ids"] = [
                Command.create(
                    {
                        "sequence": sh.sequence,
                        "partner_id": sh.partner_id.id,
                        "vat": sh.vat,
                        "is_representative": sh.is_representative,
                        "person_type": sh.person_type,
                        "name": sh.name,
                        "province_country_code": sh.province_country_code,
                        "nominal_value": sh.nominal_value,
                        "percentage": sh.percentage,
                    }
                )
                for sh in company.l10n_es_mod200_shareholder_ids
            ]
        if (
            not vals.get("legal_representative_ids")
            and company.l10n_es_mod200_representative_ids
        ):
            vals["legal_representative_ids"] = [
                Command.create(
                    {
                        "sequence": rep.sequence,
                        "partner_id": rep.partner_id.id,
                        "name": rep.name,
                        "vat": rep.vat,
                        "power_date": rep.power_date,
                        "notary": rep.notary,
                    }
                )
                for rep in company.l10n_es_mod200_representative_ids
            ]

    @api.model
    def _find_account_by_prefix(self, company, prefixes):
        Account = self.env["account.account"].with_company(company)
        for pref in prefixes:
            acc = Account.search(
                Domain.AND(
                    [
                        Domain("company_ids", "in", [company.id]),
                        Domain("code", "=like", f"{pref}%"),
                    ]
                ),
                limit=1,
            )
            if acc:
                return acc
        return self.env["account.account"]

    @api.onchange("beneficial_owner_partner_id")
    def _onchange_beneficial_owner_partner_id(self):
        partner = self.beneficial_owner_partner_id
        if not partner:
            return
        self.beneficial_owner_vat = _clean_es_vat(partner.vat)[:18]
        self.beneficial_owner_name = _partner_aeat_name(partner)[:40]
        if (
            self.company_id.l10n_es_mod200_beneficial_owner_id == partner
            and self.company_id.l10n_es_mod200_beneficial_owner_birthdate
            and not self.beneficial_owner_birthdate
        ):
            self.beneficial_owner_birthdate = (
                self.company_id.l10n_es_mod200_beneficial_owner_birthdate
            )
        if partner.country_id:
            self.beneficial_owner_residence_country_id = partner.country_id
            self.beneficial_owner_nationality_id = partner.country_id
            self.beneficial_owner_id_country_id = partner.country_id

    @api.onchange("secretary_partner_id")
    def _onchange_secretary_partner_id(self):
        if self.secretary_partner_id:
            self.secretary_name = _partner_aeat_name(self.secretary_partner_id)[:21]
            self.secretary_vat = _clean_es_vat(self.secretary_partner_id.vat)[:9]

    @api.onchange("char_00088_microenterprise", "year")
    def _onchange_char_00088_microenterprise(self):
        if not self.char_00088_microenterprise:
            return
        self.use_dual_tax_scale = True
        self.dual_scale_threshold = 50000.0
        yr = self.year or 2025
        if yr <= 2025:
            self.tax_rate = 21.0
            self.tax_rate_second = 22.0
        elif yr == 2026:
            self.tax_rate = 19.0
            self.tax_rate_second = 21.0
        else:
            self.tax_rate = 17.0
            self.tax_rate_second = 20.0

    # -------------------------------------------------------------------------
    # Computed Fields
    # -------------------------------------------------------------------------
    def _compute_allow_posting(self):
        for report in self:
            report.allow_posting = True

    @api.depends("date_start", "date_end")
    def _compute_exercise_type(self):
        for report in self:
            if not report.date_start or not report.date_end:
                report.exercise_type = "1"
                continue
            if (
                report.date_start.month == 1
                and report.date_start.day == 1
                and report.date_end.month == 12
                and report.date_end.day == 31
                and report.date_start.year == report.date_end.year
            ):
                report.exercise_type = "1"
            else:
                expected_12m_end = report.date_start + relativedelta(years=1, days=-1)
                if report.date_end == expected_12m_end:
                    report.exercise_type = "2"
                else:
                    report.exercise_type = "3"

    @api.depends("statement_type")
    def _compute_is_rectificative(self):
        for report in self:
            report.is_rectificative = report.statement_type in ("C", "S")

    @api.depends("balance_type", "pyg_type", "ecpn_type")
    def _compute_mis_reports(self):
        bal_xmlids = {
            "1": "l10n_es_mis_report.mis_report_es_balance_normal",
            "2": "l10n_es_mis_report.mis_report_es_balance_abreviado",
            "3": "l10n_es_mis_report.mis_report_es_balance_pymes",
        }
        pyg_xmlids = {
            "1": "l10n_es_mis_report.mis_report_es_pyg_normal",
            "2": "l10n_es_mis_report.mis_report_es_pyg_abreviado",
            "3": "l10n_es_mis_report.mis_report_es_pyg_pymes",
        }
        for report in self:
            bal_ref = bal_xmlids.get(report.balance_type)
            pyg_ref = pyg_xmlids.get(report.pyg_type)
            report.mis_report_balance_id = (
                self.env.ref(bal_ref, raise_if_not_found=False) if bal_ref else False
            )
            report.mis_report_pyg_id = (
                self.env.ref(pyg_ref, raise_if_not_found=False) if pyg_ref else False
            )
            report.mis_report_ecpn_id = (
                self.env.ref(
                    "l10n_es_mis_report.mis_report_es_eiyg_normal",
                    raise_if_not_found=False,
                )
                if report.ecpn_type != "0"
                else False
            )

    @api.depends(
        "accounting_line_ids.amount",
        "accounting_line_ids.page",
        "accounting_line_ids.box_code",
    )
    def _compute_accounting_totals(self):
        for report in self:
            bmap = {
                (line.page, line.box_code): line.amount
                for line in report.accounting_line_ids
            }
            if bmap:
                recompute_subtotals(bmap)
            report.box_00101 = bmap.get(("03", "00101"), 0.0)
            report.box_00136 = bmap.get(("03", "00136"), 0.0)
            report.box_00180 = bmap.get(("04", "00180"), 0.0)
            report.box_00185 = bmap.get(("05", "00185"), 0.0)
            report.box_00210 = bmap.get(("05", "00210"), 0.0)
            report.box_00228 = bmap.get(("06", "00228"), 0.0)
            report.box_00252 = bmap.get(("06", "00252"), 0.0)
            report.balance_diff = round(report.box_00180 - report.box_00252, 2)
            report.box_00255 = bmap.get(("07", "00255"), 0.0)
            report.box_00296 = bmap.get(("07", "00296"), 0.0)
            report.box_00324 = bmap.get(("08", "00324"), 0.0)
            report.box_00325 = bmap.get(("08", "00325"), 0.0)
            report.box_00326 = bmap.get(("08", "00326"), 0.0)
            report.box_00500 = bmap.get(("08", "00500"), 0.0)

    @api.depends(
        "box_00500",
        "box_00326",
        "manual_is_correction",
        "manual_box_00301",
        "manual_box_00302",
        "box_00004",
        "adjustment_line_ids.increase_amount",
        "adjustment_line_ids.decrease_amount",
        "box_01032",
        "bin_line_ids.pending_start",
        "bin_line_ids.applied_amount",
        "bin_line_ids.pending_end",
        "box_01033",
        "box_01034",
        "tax_rate",
        "use_dual_tax_scale",
        "tax_rate_second",
        "dual_scale_threshold",
        "manual_quota_integra",
        "manual_box_00562",
        "box_01038",
        "box_00567",
        "box_00568",
        "box_00563",
        "box_00815",
        "box_00576",
        "box_00569",
        "box_00570",
        "box_01344",
        "box_01280",
        "box_00572",
        "box_00571",
        "box_00573",
        "box_00575",
        "box_00583",
        "box_00585",
        "box_00584",
        "box_00588",
        "box_01039",
        "box_02314",
        "box_02315",
        "box_00565",
        "box_00590",
        "box_00082",
        "box_01040",
        "box_01041",
        "box_00619",
        "box_01785",
        "box_01787",
        "box_01789",
        "box_01791",
        "box_01793",
        "box_01795",
        "box_00597",
        "box_01798",
        "box_01784",
        "box_00601",
        "box_00603",
        "box_00605",
        "box_00615",
        "box_00617",
        "box_00083",
        "box_01042",
        "box_01893",
        "box_00032",
        "box_01578",
        "box_01584",
    )
    def _compute_liquidation(self):
        for r in self:
            # 1. Corporate Income Tax adjustment ([00301] / [00302])
            if r.manual_is_correction:
                r.box_00301 = round(r.manual_box_00301, 2)
                r.box_00302 = round(r.manual_box_00302, 2)
            else:
                # box_00326 is negative when it is an expense (630 debit balance)
                # and positive when income
                if r.box_00326 < 0:
                    r.box_00301 = round(abs(r.box_00326), 2)
                    r.box_00302 = 0.0
                elif r.box_00326 > 0:
                    r.box_00301 = 0.0
                    r.box_00302 = round(r.box_00326, 2)
                else:
                    r.box_00301 = 0.0
                    r.box_00302 = 0.0

            # 2. P&L result before CIT ([00501]) and adjustments ([00417] / [00418])
            r.box_00501 = round(
                r.box_00500 + r.box_00301 - r.box_00302 + r.box_00004, 2
            )
            r.box_00417 = round(sum(r.adjustment_line_ids.mapped("increase_amount")), 2)
            r.box_00418 = round(sum(r.adjustment_line_ids.mapped("decrease_amount")), 2)

            # 3. Prior taxable base ([00550]), Cap. reserve, and BINs ([00547])
            r.box_00550 = round(r.box_00501 + r.box_00417 - r.box_00418, 2)
            r.box_00670 = round(sum(r.bin_line_ids.mapped("pending_start")), 2)
            r.box_00547 = round(sum(r.bin_line_ids.mapped("applied_amount")), 2)
            r.box_00671 = round(sum(r.bin_line_ids.mapped("pending_end")), 2)

            if r.box_00550 <= 0:
                r.box_00552 = r.box_00550
            else:
                r.box_00552 = round(
                    max(0.0, r.box_00550 - r.box_01032 - r.box_00547), 2
                )

            r.box_01330 = round(r.box_00552 + r.box_01033 - r.box_01034, 2)
            r.char_00027_negative_bi = r.box_01330 <= 0.0

            # 4. Gross tax payable ([00562])
            if r.manual_quota_integra:
                r.box_00562 = round(max(0.0, r.manual_box_00562), 2)
            elif r.box_01330 <= 0:
                r.box_00562 = 0.0
            elif r.use_dual_tax_scale and r.dual_scale_threshold > 0:
                first_slice = min(r.box_01330, r.dual_scale_threshold)
                second_slice = max(0.0, r.box_01330 - r.dual_scale_threshold)
                quota = first_slice * (r.tax_rate / 100.0) + second_slice * (
                    r.tax_rate_second / 100.0
                )
                r.box_00562 = float_round(quota, precision_digits=2)
            else:
                r.box_00562 = float_round(
                    r.box_01330 * (r.tax_rate / 100.0), precision_digits=2
                )

            # 5. Tax reliefs & double taxation -> Adjusted gross tax ([00582])
            bonif_di = (
                r.box_00567
                + r.box_00568
                + r.box_00563
                + r.box_00815
                + r.box_00576
                + r.box_00569
                + r.box_00570
                + r.box_01344
                + r.box_01280
                + r.box_00572
                + r.box_00571
                + r.box_00573
                + r.box_00575
            )
            r.box_00582 = round(max(0.0, r.box_00562 + r.box_01038 - bonif_di), 2)

            # 6. Other tax credits -> Net tax payable ([00592])
            other_ded = (
                r.box_00583
                + r.box_00585
                + r.box_00584
                + r.box_00588
                + r.box_01039
                + r.box_02314
                + r.box_02315
                + r.box_00565
                + r.box_00590
                + r.box_00082
                + r.box_01040
                + r.box_01041
            )
            cuota_liquida = round(max(0.0, r.box_00582 - other_ded), 2)
            if (
                r.box_00619 > 0
                and cuota_liquida < r.box_00619
                and r.box_00582 >= r.box_00619
            ):
                cuota_liquida = round(r.box_00619, 2)
            r.box_00592 = cuota_liquida

            # 7. Withholdings, Instalments, Final result ([00599]..[00621])
            r.box_01766 = round(
                r.box_01785
                + r.box_01787
                + r.box_01789
                + r.box_01791
                + r.box_01793
                + r.box_01795
                + r.box_00597
                + r.box_01798,
                2,
            )
            r.box_00599 = round(r.box_00592 - r.box_01766 - r.box_01784, 2)
            r.box_00611 = round(
                r.box_00599 - r.box_00601 - r.box_00603 - r.box_00605, 2
            )
            r.box_01586 = round(
                r.box_00611
                + r.box_00615
                + r.box_00617
                - r.box_00083
                - r.box_01042
                - r.box_01893
                + r.box_00032,
                2,
            )
            r.box_00621 = round(r.box_01586 - r.box_01578 + r.box_01584, 2)

    @api.depends(
        "box_00500",
        "box_00650",
        "box_00651",
        "box_00652",
        "box_01270",
        "box_01271",
        "box_01522",
        "box_00656",
        "box_00664",
        "box_00665",
    )
    def _compute_profit_allocation(self):
        for r in self:
            if not r.box_00650 and r.box_00500 > 0:
                r.box_00650 = round(r.box_00500, 2)
            r.box_00653 = round(r.box_00650 + r.box_00651 + r.box_00652, 2)
            r.box_00654 = round(r.box_01270 + r.box_01271 + r.box_01522, 2)
            r.box_00666 = round(
                r.box_00654 + r.box_00656 + r.box_00664 + r.box_00665, 2
            )

    @api.depends("box_00621", "payment_method", "use_cct")
    def _compute_declaration_type(self):
        for r in self:
            cmp = float_compare(r.box_00621, 0.0, precision_digits=2)
            if cmp == 0:
                r.declaration_type = "N"
            elif cmp > 0:
                if r.use_cct:
                    r.declaration_type = "G"
                elif r.payment_method == "income_nrc":
                    r.declaration_type = "I"
                else:
                    r.declaration_type = "U"
            else:
                if r.use_cct:
                    r.declaration_type = "V"
                elif r.payment_method == "refund_waiver":
                    r.declaration_type = "R"
                elif r.payment_method == "refund_foreign":
                    r.declaration_type = "X"
                else:
                    r.declaration_type = "D"

    def _collect_extra_validation_errors(self, errors):
        self.ensure_one()
        if self.accounting_line_ids:
            bal_result = sum(
                self.accounting_line_ids.filtered(
                    lambda line: line.page == "05" and line.box_code == "00199"
                ).mapped("amount")
            )
            if float_compare(bal_result, self.box_00500, precision_digits=2) != 0:
                errors.append(
                    self.env._(
                        "The result for the year in the Balance Sheet [00199] "
                        "(%(balance).2f) does not match the Profit and Loss "
                        "Statement [00500] (%(pyg).2f). Check whether income "
                        "and expense accounts have entries in the period or "
                        "were already closed against account 129.",
                        balance=bal_result,
                        pyg=self.box_00500,
                    )
                )
        if self.char_00088_microenterprise and not self.use_dual_tax_scale:
            errors.append(
                self.env._(
                    "Micro-enterprises [00088] must use the bracketed tax scale "
                    "in box [00558] (e.g. 21% / 22% for 2025)."
                )
            )
        incomplete = self.participation_in_ids.filtered(
            lambda p: not (
                p.vat
                and p.name
                and p.province_country_code
                and p.nominal_value
                and p.percentage
            )
        )
        if incomplete:
            labels = ", ".join(p.name or p.vat or f"#{p.sequence}" for p in incomplete)
            errors.append(
                self.env._(
                    "Shareholders (Page 2, B.2): tax ID, name, province/country, "
                    "nominal value, and percentage are mandatory for: %s.",
                    labels,
                )
            )
        if not self.beneficial_owner_exempt and not self.beneficial_owner_vat:
            errors.append(
                self.env._(
                    "You must identify the Beneficial Owner NIF/ID (Page 2 bis) "
                    "or mark the entity as exempt (Art. 4.2 Law 10/2010)."
                )
            )

    @api.depends(
        "balance_diff",
        "box_00500",
        "accounting_line_ids.amount",
        "char_00088_microenterprise",
        "use_dual_tax_scale",
        "participation_in_ids.vat",
        "participation_in_ids.name",
        "participation_in_ids.province_country_code",
        "participation_in_ids.nominal_value",
        "participation_in_ids.percentage",
        "beneficial_owner_exempt",
        "beneficial_owner_vat",
        "box_00653",
        "box_00666",
        "declaration_type",
        "partner_bank_id",
        "use_cct",
        "cnae_code",
        "box_01032",
        "box_00550",
        "box_00547",
    )
    def _compute_error_count(self):
        for r in self:
            errors = []
            if float_compare(abs(r.balance_diff), 0.01, precision_digits=2) > 0:
                errors.append(
                    self.env._(
                        "The Balance Sheet does not balance: "
                        "Assets [00180] (%(assets).2f) != "
                        "Equity and Liabilities [00252] (%(equity).2f).",
                        assets=r.box_00180,
                        equity=r.box_00252,
                    )
                )
            r._collect_extra_validation_errors(errors)
            if (
                r.box_00653 > 0
                and r.box_00666 > 0
                and float_compare(r.box_00653, r.box_00666, precision_digits=2) != 0
            ):
                errors.append(
                    self.env._(
                        "Profit allocation (Page 20D): Total allocation base "
                        "[00653] (%(base).2f) does not match Total allocation "
                        "[00666] (%(total).2f).",
                        base=r.box_00653,
                        total=r.box_00666,
                    )
                )
            if (
                r.declaration_type in ("U", "D", "X")
                and not r.use_cct
                and not r.partner_bank_id
            ):
                errors.append(
                    self.env._(
                        "You must select an IBAN bank account for returns with "
                        "direct debit or refund request (%s).",
                        r.declaration_type,
                    )
                )
            if not r.cnae_code or not r.cnae_code.strip().isdigit():
                errors.append(
                    self.env._("The main CNAE code must be a 4-digit number.")
                )
            if r.box_00550 > 0 and (r.box_01032 + r.box_00547) > r.box_00550 + 0.01:
                errors.append(
                    self.env._(
                        "The sum of Capitalization reserve [01032] and Tax loss "
                        "offset [00547] exceeds the Prior taxable base [00550]."
                    )
                )
            r.error_count = len(errors)
            r.validation_summary = "\n".join(errors)

    def button_confirm(self):
        for r in self:
            if r.error_count:
                raise exceptions.UserError(
                    self.env._(
                        "Cannot confirm Form 200 with validation errors:\n%s",
                        r.validation_summary,
                    )
                )
        return super().button_confirm()

    # -------------------------------------------------------------------------
    # Main Calculation Engine (MIS Builder + Account Move Lines + Tax Mapping)
    # -------------------------------------------------------------------------
    def calculate(self):
        res = super().calculate()
        for report in self:
            report._calculate_accounting_statements()
            report._calculate_suggested_adjustments()
            report._calculate_withholdings_and_payments()
            report._initialize_profit_allocation()
        return res

    def _get_account_balances_by_code(self, date_from, date_to):
        """Fetch {account.code: sum(balance)} in a single Odoo 19 _read_group query."""
        self.ensure_one()
        domains = [Domain("company_id", "=", self.company_id.id)]
        if date_from:
            domains.append(Domain("date", ">=", date_from))
        if date_to:
            domains.append(Domain("date", "<=", date_to))
        if self.target_move == "posted":
            domains.append(Domain("parent_state", "=", "posted"))
        else:
            domains.append(Domain("parent_state", "!=", "cancel"))
        if self.move_id:
            domains.append(Domain("move_id", "!=", self.move_id.id))

        groups = self.env["account.move.line"]._read_group(
            Domain.AND(domains),
            groupby=["account_id"],
            aggregates=["balance:sum"],
        )
        return {
            account.code: round(bal or 0.0, 2) for account, bal in groups if account
        }

    def _evaluate_mis_template(self, mis_report):
        """Evaluate an OCA mis.report template from l10n_es_mis_report."""
        self.ensure_one()
        if not mis_report:
            return {}
        mis_report = mis_report.with_company(self.company_id).with_context(
            allowed_company_ids=[self.company_id.id]
        )
        aep = mis_report._prepare_aep(self.company_id)
        return mis_report.evaluate(
            aep,
            self.date_start,
            self.date_end,
            target_move=self.target_move,
        )

    def _calculate_accounting_statements(self):
        self.ensure_one()
        if not self.mis_report_balance_id or not self.mis_report_pyg_id:
            self._compute_mis_reports()
        bal_kpis = self._evaluate_mis_template(self.mis_report_balance_id)
        pyg_kpis = self._evaluate_mis_template(self.mis_report_pyg_id)
        ecpn_kpis = (
            self._evaluate_mis_template(self.mis_report_ecpn_id)
            if self.ecpn_type != "0"
            else {}
        )
        period_balances = self._get_account_balances_by_code(
            self.date_start, self.date_end
        )
        opening_end = self.date_start - relativedelta(days=1)
        opening_balances = self._get_account_balances_by_code(False, opening_end)
        ending_balances = self._get_account_balances_by_code(False, self.date_end)

        values, kpi_refs = compute_accounting_box_values(
            balance_type=self.balance_type,
            pyg_type=self.pyg_type,
            ecpn_type=self.ecpn_type,
            bal_kpis=bal_kpis,
            pyg_kpis=pyg_kpis,
            ecpn_kpis=ecpn_kpis,
            period_balances=period_balances,
            opening_balances=opening_balances,
            ending_balances=ending_balances,
        )

        # Preserve any manual overrides the user already entered
        existing_by_key = {
            (line.page, line.box_code): line for line in self.accounting_line_ids
        }
        from .mod200_accounting_map import SUBTOTAL_CHILDREN

        if not existing_by_key:
            lines_vals = []
            for idx, spec in enumerate(ACCOUNTING_BOX_SPECS, 1):
                if spec["page"] in ("09", "10", "11") and self.ecpn_type == "0":
                    continue
                key = (spec["page"], spec["box_code"])
                is_sub = (
                    not spec["is_xsd"]
                    or (
                        key in SUBTOTAL_CHILDREN
                        and self.balance_type == "1"
                        and spec["page"] in ("03", "04", "05", "06")
                    )
                    or (
                        key in SUBTOTAL_CHILDREN
                        and self.pyg_type == "1"
                        and spec["page"] in ("07", "08")
                    )
                )
                lines_vals.append(
                    Command.create(
                        {
                            "sequence": idx * 10,
                            "statement": spec["statement"],
                            "page": spec["page"],
                            "boe_pos": spec["pos"],
                            "box_code": spec["box_code"],
                            "xml_tag": spec["xml_tag"],
                            "is_xsd": spec["is_xsd"],
                            "is_subtotal": is_sub,
                            "name": f"[{spec['box_code']}] {spec['name']}",
                            "mis_kpi_code": kpi_refs.get(key, ""),
                            "computed_amount": values.get(key, 0.0),
                        }
                    )
                )
            self.accounting_line_ids = lines_vals
        else:
            # Remove ECPN lines if ecpn_type was switched to '0', or add if enabled
            if self.ecpn_type == "0":
                self.accounting_line_ids.filtered(
                    lambda line: line.page in ("09", "10", "11")
                ).unlink()
            # Apply manual overrides before recomputing subtotals
            for key, line in list(existing_by_key.items()):
                if not line.exists():
                    continue
                line.computed_amount = values.get(key, 0.0)
                if kpi_refs.get(key):
                    line.mis_kpi_code = kpi_refs[key]
                if line.manual_override:
                    values[key] = line.manual_amount
            recompute_subtotals(values)
            for key, line in existing_by_key.items():
                if line.exists() and not line.manual_override:
                    line.computed_amount = values.get(key, 0.0)

            # Create missing ECPN lines if ecpn_type != '0'
            if self.ecpn_type != "0":
                new_ecpn = []
                for idx, spec in enumerate(ACCOUNTING_BOX_SPECS, 1):
                    key = (spec["page"], spec["box_code"])
                    if (
                        spec["page"] in ("09", "10", "11")
                        and key not in existing_by_key
                    ):
                        new_ecpn.append(
                            Command.create(
                                {
                                    "sequence": idx * 10,
                                    "statement": spec["statement"],
                                    "page": spec["page"],
                                    "boe_pos": spec["pos"],
                                    "box_code": spec["box_code"],
                                    "xml_tag": spec["xml_tag"],
                                    "is_xsd": spec["is_xsd"],
                                    "is_subtotal": not spec["is_xsd"],
                                    "name": f"[{spec['box_code']}] {spec['name']}",
                                    "mis_kpi_code": kpi_refs.get(key, ""),
                                    "computed_amount": values.get(key, 0.0),
                                }
                            )
                        )
                if new_ecpn:
                    self.accounting_line_ids = new_ecpn

    def _calculate_suggested_adjustments(self):
        """Auto-suggest adjustments configured with PGC account_prefixes."""
        self.ensure_one()
        configured_types = self.env["l10n.es.aeat.mod200.adjustment.type"].search(
            Domain("account_prefixes", "!=", False)
        )
        if not configured_types:
            return
        period_balances = self._get_account_balances_by_code(
            self.date_start, self.date_end
        )
        existing_types = self.adjustment_line_ids.mapped("adjustment_type_id")
        for adj_type in configured_types - existing_types:
            prefixes = tuple(
                p.strip()
                for p in (adj_type.account_prefixes or "").split(",")
                if p.strip()
            )
            if not prefixes:
                continue
            bal = sum(
                amount
                for code, amount in period_balances.items()
                if code and any(code.startswith(pref) for pref in prefixes)
            )
            if bal > 0.005 and adj_type.box_increase:
                self.env["l10n.es.aeat.mod200.adjustment.line"].create(
                    {
                        "report_id": self.id,
                        "adjustment_type_id": adj_type.id,
                        "nature": adj_type.default_nature,
                        "increase_amount": round(bal, 2),
                        "notes": self.env._(
                            "Computed from accounts %s", adj_type.account_prefixes
                        ),
                    }
                )

    @staticmethod
    def _classify_manual_473_lines(manual_473_lines):
        p1 = p2 = p3 = other_wh = 0.0
        for aml in manual_473_lines:
            if aml.balance <= 0:
                continue
            label = f"{aml.name or ''} {aml.move_id.ref or ''}".lower()
            month = aml.date.month
            if "202" in label or "fraccionado" in label:
                if month <= 5 or "1p" in label:
                    p1 += aml.balance
                elif month <= 11 or "2p" in label:
                    p2 += aml.balance
                else:
                    p3 += aml.balance
            else:
                other_wh += aml.balance
        return p1, p2, p3, other_wh

    def _calculate_withholdings_and_payments(self):
        """Populate withholdings [01785]/[01787]/[01798] and 473% payments."""
        self.ensure_one()
        mapped_by_box = {}
        for tline in self.tax_line_ids:
            mapped_by_box[tline.field_number] = round(
                mapped_by_box.get(tline.field_number, 0.0) + tline.amount, 2
            )
        for box_num in ("01785", "01787", "01798"):
            if box_num in mapped_by_box:
                setattr(self, f"box_{box_num}", max(0.0, mapped_by_box[box_num]))

        # Check remaining 473% debit movements (Form 202 instalments or manual 473)
        domains = [
            Domain("company_id", "=", self.company_id.id),
            Domain("date", ">=", self.date_start),
            Domain("date", "<=", self.date_end),
            Domain("account_id.code", "=like", "473%"),
            Domain("tax_line_id", "=", False),
            Domain(
                "parent_state",
                "=",
                "posted",
            )
            if self.target_move == "posted"
            else Domain("parent_state", "!=", "cancel"),
        ]
        if self.move_id:
            domains.append(Domain("move_id", "!=", self.move_id.id))

        manual_473_lines = self.env["account.move.line"].search(Domain.AND(domains))
        if manual_473_lines and not (
            self.box_00601 or self.box_00603 or self.box_00605
        ):
            p1, p2, p3, other_wh = self._classify_manual_473_lines(manual_473_lines)
            if p1:
                self.box_00601 = round(p1, 2)
            if p2:
                self.box_00603 = round(p2, 2)
            if p3:
                self.box_00605 = round(p3, 2)
            if other_wh and not mapped_by_box.get("01798"):
                self.box_01798 = round(other_wh, 2)

    def _initialize_profit_allocation(self):
        self.ensure_one()
        if self.box_00500 > 0:
            self.box_00650 = round(self.box_00500, 2)
            if not (
                self.box_01270
                or self.box_01271
                or self.box_01522
                or self.box_00656
                or self.box_00664
                or self.box_00665
            ):
                if self.box_01032 > 0:
                    self.box_01270 = min(
                        round(self.box_00500, 2), round(self.box_01032, 2)
                    )
                if self.box_01034 > 0:
                    rem = max(0.0, round(self.box_00500 - self.box_01270, 2))
                    self.box_01271 = min(rem, round(self.box_01034, 2))
                self.box_01522 = max(
                    0.0, round(self.box_00500 - self.box_01270 - self.box_01271, 2)
                )
        else:
            self.box_00650 = 0.0

    def action_auto_compensate_bins(self):
        """FIFO compensation of pending BINs up to available positive taxable base."""
        for report in self:
            available = max(0.0, round(report.box_00550 - report.box_01032, 2))
            for line in report.bin_line_ids.sorted("origin_year"):
                apply_now = min(line.pending_start, available)
                line.applied_amount = round(apply_now, 2)
                available = round(max(0.0, available - apply_now), 2)
        return True

    # -------------------------------------------------------------------------
    # Regularization / Corporate Income Tax Accounting Entry
    # -------------------------------------------------------------------------
    def create_regularization_move(self):
        """Create the CIT settlement journal entry (4752/4709, 473, 6300)."""
        self.ensure_one()
        if not self.journal_id:
            raise exceptions.UserError(
                self.env._("You must select an accounting journal to post the entry.")
            )
        payable_or_receivable = self.counterpart_account_id
        if self.box_00621 < 0:
            receivable = (
                self.company_id.l10n_es_mod200_tax_receivable_account_id
                or self._find_account_by_prefix(self.company_id, ("4709",))
                or payable_or_receivable
            )
            settlement_account = receivable
        else:
            settlement_account = payable_or_receivable or self._find_account_by_prefix(
                self.company_id, ("4752",)
            )
        if not settlement_account:
            raise exceptions.UserError(
                self.env._(
                    "You must configure the counterpart account (4752 Corporate "
                    "Income Tax payable or 4709 Corporate Income Tax refund "
                    "receivable)."
                )
            )

        withholding_total = round(
            self.box_01766
            + self.box_01784
            + self.box_00601
            + self.box_00603
            + self.box_00605,
            2,
        )
        aeat_partner = self.env.ref(
            "l10n_es_aeat.aeat_partner", raise_if_not_found=False
        )
        partner_id = aeat_partner.id if aeat_partner else self.company_id.partner_id.id

        line_commands = []
        if self.accrue_corporate_tax_expense:
            expense_acc = self.tax_expense_account_id or self._find_account_by_prefix(
                self.company_id, ("6300", "630")
            )
            if not expense_acc:
                raise exceptions.UserError(
                    self.env._(
                        "You must select the current Corporate Income Tax expense "
                        "account (6300)."
                    )
                )
            net_tax_expense = round(self.box_00621 + withholding_total, 2)
            if net_tax_expense > 0:
                line_commands.append(
                    Command.create(
                        {
                            "name": self.env._(
                                "Corporate Income Tax %s - Form 200", self.year
                            ),
                            "account_id": expense_acc.id,
                            "partner_id": partner_id,
                            "debit": net_tax_expense,
                            "credit": 0.0,
                        }
                    )
                )
            elif net_tax_expense < 0:
                line_commands.append(
                    Command.create(
                        {
                            "name": self.env._(
                                "Corporate Income Tax credit %s - Form 200", self.year
                            ),
                            "account_id": expense_acc.id,
                            "partner_id": partner_id,
                            "debit": 0.0,
                            "credit": abs(net_tax_expense),
                        }
                    )
                )
            if withholding_total > 0:
                wh_acc = self.withholding_account_id or self._find_account_by_prefix(
                    self.company_id, ("473",)
                )
                if not wh_acc:
                    raise exceptions.UserError(
                        self.env._(
                            "You must select account 473 for withholdings and "
                            "payments on account."
                        )
                    )
                line_commands.append(
                    Command.create(
                        {
                            "name": self.env._(
                                "Offset of withholdings and instalment payments %s",
                                self.year,
                            ),
                            "account_id": wh_acc.id,
                            "partner_id": partner_id,
                            "debit": 0.0,
                            "credit": withholding_total,
                        }
                    )
                )
            if self.box_00621 > 0:
                line_commands.append(
                    Command.create(
                        {
                            "name": self.env._(
                                "Corporate Income Tax payable %s - Form 200", self.year
                            ),
                            "account_id": settlement_account.id,
                            "partner_id": partner_id,
                            "debit": 0.0,
                            "credit": round(self.box_00621, 2),
                        }
                    )
                )
            elif self.box_00621 < 0:
                line_commands.append(
                    Command.create(
                        {
                            "name": self.env._(
                                "Corporate Income Tax refund receivable %s - Form 200",
                                self.year,
                            ),
                            "account_id": settlement_account.id,
                            "partner_id": partner_id,
                            "debit": abs(round(self.box_00621, 2)),
                            "credit": 0.0,
                        }
                    )
                )
        else:
            # Current tax expense (6300) was already accrued against 4752 at closing:
            # settle 473 against the tax settlement account for withholdings/payments.
            if withholding_total > 0:
                wh_acc = self.withholding_account_id or self._find_account_by_prefix(
                    self.company_id, ("473",)
                )
                if not wh_acc:
                    raise exceptions.UserError(
                        self.env._(
                            "You must select account 473 for withholdings and "
                            "payments on account."
                        )
                    )
                line_commands.extend(
                    [
                        Command.create(
                            {
                                "name": self.env._(
                                    "Settlement of CIT withholdings and payments "
                                    "on account %s",
                                    self.year,
                                ),
                                "account_id": settlement_account.id,
                                "partner_id": partner_id,
                                "debit": withholding_total,
                                "credit": 0.0,
                            }
                        ),
                        Command.create(
                            {
                                "name": self.env._(
                                    "Offset of CIT withholdings and payments on "
                                    "account %s",
                                    self.year,
                                ),
                                "account_id": wh_acc.id,
                                "partner_id": partner_id,
                                "debit": 0.0,
                                "credit": withholding_total,
                            }
                        ),
                    ]
                )

        if not line_commands:
            return False

        move_vals = self._prepare_move_vals()
        move_vals["line_ids"] = line_commands
        move = self.env["account.move"].create(move_vals)
        move.action_post()
        self.move_id = move.id
        return move

    # -------------------------------------------------------------------------
    # OCA Smart Actions (mis_builder, l10n_es_aeat_partner_check)
    # -------------------------------------------------------------------------
    def action_check_governance_partners_aeat(self):
        """Verify NIF & name of governance partners via l10n_es_aeat_partner_check."""
        self.ensure_one()
        partners = (
            self.administrator_ids.mapped("partner_id")
            | self.participation_in_ids.mapped("partner_id")
            | self.participation_out_ids.mapped("partner_id")
            | self.legal_representative_ids.mapped("partner_id")
            | self.beneficial_owner_partner_id
            | self.secretary_partner_id
        ).filtered("vat")
        if not partners:
            raise exceptions.UserError(
                self.env._(
                    "There are no contacts with a NIF linked in directors, "
                    "shareholders, or representatives."
                )
            )
        partners.aeat_check_partner()
        return True

    def action_open_mis_balance(self):
        self.ensure_one()
        if not self.mis_report_balance_id:
            raise exceptions.UserError(
                self.env._("No MIS Balance Sheet template is selected.")
            )
        return {
            "type": "ir.actions.act_window",
            "name": self.mis_report_balance_id.name,
            "res_model": "mis.report",
            "res_id": self.mis_report_balance_id.id,
            "view_mode": "form",
        }

    def action_open_mis_pyg(self):
        self.ensure_one()
        if not self.mis_report_pyg_id:
            raise exceptions.UserError(
                self.env._("No MIS Profit and Loss template is selected.")
            )
        return {
            "type": "ir.actions.act_window",
            "name": self.mis_report_pyg_id.name,
            "res_model": "mis.report",
            "res_id": self.mis_report_pyg_id.id,
            "view_mode": "form",
        }

    def action_open_export_xml_wizard(self):
        self.ensure_one()
        wizard = self.env["l10n.es.aeat.mod200.export.xml.wizard"].create(
            {"report_id": self.id}
        )
        return wizard.action_generate_xml()
