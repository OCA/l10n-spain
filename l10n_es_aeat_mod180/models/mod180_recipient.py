# Copyright 2025 Netkia Soluciones SLU - Carlos Sainz-Pardo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models

from odoo.addons.l10n_es_aeat.models.spanish_states_mapping import SPANISH_STATES


def _get_aeat_state_code(state, zip_code):
    zip_code = zip_code or ""
    # La Palma island has its own AEAT code (zip codes 387xx)
    if zip_code.startswith("387"):
        return "53"
    return SPANISH_STATES.get(state.code) or zip_code[:2]


class L10nEsAeatMod180Recipient(models.Model):
    _name = "l10n.es.aeat.mod180.recipient"
    _description = "AEAT 180 recipient record"

    report_id = fields.Many2one(
        "l10n.es.aeat.mod180.report", string="AEAT 180 Report", ondelete="cascade"
    )
    partner_id = fields.Many2one("res.partner", string="Partner")
    l10n_es_aeat_real_estate_id = fields.Many2one(
        "l10n.es.aeat.real_estate", string="Real estate"
    )
    sign = fields.Selection(
        selection=[(" ", "Positive"), ("N", "Negative")],
        string="Withholding base sign",
        compute="_compute_sign",
        store=True,
    )
    retentions_base = fields.Float(string="Withholding base", digits=(13, 2))
    retentions_fee = fields.Float(string="Withholdings", digits=(13, 2))
    retentions_percentage = fields.Float(string="Withholding %", digits=(4, 2))
    accrual_year = fields.Integer(
        help="Only filled for refunds of amounts accrued in previous years",
    )
    base_move_line_ids = fields.Many2many(
        "account.move.line",
        "l10n_es_aeat_mod180_recipient_base_move_line_rel",
        "recipient_id",
        "move_line_id",
        string="Base journal items",
    )
    representative_vat = fields.Char(
        string="Representative VAT",
        size=9,
        help="VAT number of the legal representative of the recipient, only for "
        "recipients under 14 years old",
        compute="_compute_representative_vat",
        store=True,
        readonly=False,
    )
    partner_state_code = fields.Char(
        compute="_compute_state_codes",
        help="AEAT state code of the recipient address",
    )
    real_estate_state_code = fields.Char(
        compute="_compute_state_codes",
        help="AEAT state code of the real estate",
    )

    @api.depends("retentions_base")
    def _compute_sign(self):
        for record in self:
            record.sign = "N" if record.retentions_base < 0 else " "

    @api.depends("l10n_es_aeat_real_estate_id.representative_vat", "partner_id.vat")
    def _compute_representative_vat(self):
        for record in self:
            if (
                record.partner_id.vat
                != record.l10n_es_aeat_real_estate_id.representative_vat
            ):
                record.representative_vat = (
                    record.l10n_es_aeat_real_estate_id.representative_vat
                )
            else:
                record.representative_vat = ""

    @api.depends(
        "partner_id.state_id",
        "partner_id.zip",
        "l10n_es_aeat_real_estate_id.state_id",
        "l10n_es_aeat_real_estate_id.zip",
    )
    def _compute_state_codes(self):
        for record in self:
            partner = record.partner_id
            real_estate = record.l10n_es_aeat_real_estate_id
            record.partner_state_code = _get_aeat_state_code(
                partner.state_id, partner.zip
            )
            record.real_estate_state_code = _get_aeat_state_code(
                real_estate.state_id, real_estate.zip
            )

    def action_get_base_move_lines(self):
        return self.env["l10n.es.aeat.report"]._view_move_lines(self.base_move_line_ids)
