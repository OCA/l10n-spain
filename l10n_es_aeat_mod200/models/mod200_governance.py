# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import re

from odoo import api, fields, models

from odoo.addons.l10n_es_aeat.models.spanish_states_mapping import SPANISH_STATES


def _clean_es_vat(vat):
    if not vat:
        return ""
    vat_clean = re.sub(r"[\s\-\.]", "", vat.strip().upper())
    if vat_clean.startswith("ES") and len(vat_clean) > 2:
        vat_clean = vat_clean[2:]
    return vat_clean[:15]


def _partner_aeat_name(partner):
    """Format natural person as 'LASTNAME FIRSTNAME' via OCA partner_firstname."""
    if not partner:
        return ""
    if not partner.is_company and (
        getattr(partner, "lastname", False) or getattr(partner, "firstname", False)
    ):
        parts = [
            partner.lastname or "",
            getattr(partner, "lastname2", "") or "",
            partner.firstname or "",
        ]
        formatted = " ".join(p.strip() for p in parts if p and p.strip())
        if formatted:
            return formatted
    return partner.name or ""


def _partner_province_or_country_code(partner):
    """Resolve 2-char AEAT province code (01-52) or foreign country code."""
    if not partner:
        return ""
    if (
        partner.country_id
        and partner.country_id.code
        and partner.country_id.code != "ES"
    ):
        return partner.country_id.code[:2].upper()
    if (
        partner.zip
        and len(partner.zip.strip()) >= 2
        and partner.zip.strip()[:2].isdigit()
    ):
        return partner.zip.strip()[:2]
    if partner.state_id and partner.state_id.code:
        code = partner.state_id.code.strip()
        if code.isdigit() and len(code) <= 2:
            return code.zfill(2)
        if code in SPANISH_STATES:
            return SPANISH_STATES[code]
    return ""


class L10nEsAeatMod200Administrator(models.Model):
    _name = "l10n.es.aeat.mod200.administrator"
    _description = "AEAT Form 200 - Director / Administrator (Page 2 - Section A)"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        ondelete="cascade",
    )
    company_default_id = fields.Many2one(
        comodel_name="res.company",
        string="Company (Default)",
        ondelete="cascade",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Contact",
    )
    aeat_check_result = fields.Selection(
        related="partner_id.aeat_partner_check_result",
        string="AEAT Census",
        readonly=True,
    )
    vat = fields.Char(string="Tax ID (NIF)", size=9, required=True)
    person_type = fields.Selection(
        selection=[("F", "Natural Person"), ("J", "Legal Entity")],
        string="F/J",
        default="F",
        required=True,
    )
    is_representative = fields.Boolean(string="Representative", default=True)
    name = fields.Char(string="Full Name / Company Name", size=40, required=True)
    fiscal_address = fields.Char(string="Tax Domicile", size=17)
    province_code = fields.Char(size=2)

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if not self.partner_id:
            return
        self.vat = _clean_es_vat(self.partner_id.vat)[:9]
        self.person_type = "J" if self.partner_id.is_company else "F"
        self.name = _partner_aeat_name(self.partner_id)[:40]
        self.fiscal_address = (self.partner_id.street or self.partner_id.city or "")[
            :17
        ]
        self.province_code = _partner_province_or_country_code(self.partner_id)[:2]


class L10nEsAeatMod200ParticipationOut(models.Model):
    _name = "l10n.es.aeat.mod200.participation.out"
    _description = (
        "AEAT Form 200 - Reporting Entity Shareholding in Other Entities (Page 2 B.1)"
    )
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        required=True,
        ondelete="cascade",
    )
    currency_id = fields.Many2one(related="report_id.currency_id", readonly=True)
    partner_id = fields.Many2one(comodel_name="res.partner", string="Investee Entity")
    vat = fields.Char(string="NIF / Tax ID", size=15)
    name = fields.Char(string="Name or Corporate Name", size=30, required=True)
    province_country_code = fields.Char(string="Province / Country", size=2)
    percentage = fields.Float(string="% Ownership", digits=(5, 2))
    nominal_value = fields.Monetary(
        string="Total Nominal Value", currency_field="currency_id"
    )
    book_value = fields.Monetary(string="Carrying Amount", currency_field="currency_id")
    dividend_income = fields.Monetary(currency_field="currency_id")
    val_corr_pyg = fields.Monetary(
        string="a) Value Adjustment in P&L", currency_field="currency_id"
    )
    rev_impairment_dt16 = fields.Monetary(
        string="b) Impairment Reversal (DT 16 LIS)", currency_field="currency_id"
    )
    elim_impairment_13_2b = fields.Monetary(
        string="c) Impairment Elimination (Art. 13.2.b LIS)",
        currency_field="currency_id",
    )
    elim_impairment_15k = fields.Monetary(
        string="d) Impairment Elimination (Art. 15.k LIS)", currency_field="currency_id"
    )
    fair_value_adj_15l = fields.Monetary(
        string="e) Fair Value Adjustment (Art. 15.l LIS)", currency_field="currency_id"
    )
    valuation_effect_bi = fields.Monetary(
        string="f) Taxable Base Effect (a+b+c+d+e)",
        currency_field="currency_id",
        compute="_compute_valuation_effect_bi",
        store=True,
    )
    pending_fiscal_balance = fields.Monetary(
        string="g) Pending Tax Adjustments Balance", currency_field="currency_id"
    )
    investee_capital = fields.Monetary(
        string="Investee Share Capital", currency_field="currency_id"
    )
    investee_reserves = fields.Monetary(currency_field="currency_id")
    investee_other_equity = fields.Monetary(
        string="Investee Other Equity Items", currency_field="currency_id"
    )
    investee_last_result = fields.Monetary(
        string="Investee Latest Net Result", currency_field="currency_id"
    )

    @api.depends(
        "val_corr_pyg",
        "rev_impairment_dt16",
        "elim_impairment_13_2b",
        "elim_impairment_15k",
        "fair_value_adj_15l",
    )
    def _compute_valuation_effect_bi(self):
        for line in self:
            line.valuation_effect_bi = (
                line.val_corr_pyg
                + line.rev_impairment_dt16
                + line.elim_impairment_13_2b
                + line.elim_impairment_15k
                + line.fair_value_adj_15l
            )

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if not self.partner_id:
            return
        self.vat = _clean_es_vat(self.partner_id.vat)[:15]
        self.name = _partner_aeat_name(self.partner_id)[:30]
        self.province_country_code = _partner_province_or_country_code(self.partner_id)[
            :2
        ]


class L10nEsAeatMod200ParticipationIn(models.Model):
    _name = "l10n.es.aeat.mod200.participation.in"
    _description = (
        "AEAT Form 200 - Shareholder Participation in Reporting Entity (Page 2 B.2)"
    )
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        ondelete="cascade",
    )
    company_default_id = fields.Many2one(
        comodel_name="res.company",
        string="Company (Default)",
        ondelete="cascade",
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        compute="_compute_currency_id",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner", string="Partner / Shareholder"
    )
    aeat_check_result = fields.Selection(
        related="partner_id.aeat_partner_check_result",
        string="AEAT Census",
        readonly=True,
    )
    vat = fields.Char(string="NIF / Tax ID", size=15, required=True)
    is_representative = fields.Boolean(string="Representative", default=False)
    person_type = fields.Selection(
        selection=[("F", "Natural Person"), ("J", "Legal Entity"), ("O", "Other")],
        string="F/J/Other",
        default="F",
        required=True,
    )
    name = fields.Char(string="Full Name / Company Name", size=37, required=True)
    province_country_code = fields.Char(string="Province / Country", size=2)
    nominal_value = fields.Monetary(currency_field="currency_id")
    percentage = fields.Float(string="% Ownership", digits=(5, 2))

    @api.depends("report_id.currency_id", "company_default_id.currency_id")
    def _compute_currency_id(self):
        for rec in self:
            rec.currency_id = (
                rec.report_id.currency_id
                or rec.company_default_id.currency_id
                or self.env.company.currency_id
            )

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if not self.partner_id:
            return
        self.vat = _clean_es_vat(self.partner_id.vat)[:15]
        self.person_type = "J" if self.partner_id.is_company else "F"
        self.name = _partner_aeat_name(self.partner_id)[:37]
        self.province_country_code = _partner_province_or_country_code(self.partner_id)[
            :2
        ]


class L10nEsAeatMod200Representative(models.Model):
    _name = "l10n.es.aeat.mod200.representative"
    _description = "AEAT Form 200 - Legal Representative (Page 2 bis - Section G)"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        ondelete="cascade",
    )
    company_default_id = fields.Many2one(
        comodel_name="res.company",
        string="Company (Default)",
        ondelete="cascade",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner", string="Legal Representative"
    )
    name = fields.Char(string="Last Name and First Name", size=36, required=True)
    vat = fields.Char(string="Tax ID (NIF)", size=9, required=True)
    power_date = fields.Date(string="Power of Attorney Date")
    notary = fields.Char(string="Notary Office", size=12)

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if not self.partner_id:
            return
        self.name = _partner_aeat_name(self.partner_id)[:36]
        self.vat = _clean_es_vat(self.partner_id.vat)[:9]
