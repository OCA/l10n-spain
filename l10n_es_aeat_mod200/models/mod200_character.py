# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class L10nEsAeatMod200Character(models.Model):
    _name = "l10n.es.aeat.mod200.character"
    _description = "AEAT Form 200 - Return Character (Page 1)"
    _order = "boe_pos, sequence, id"

    sequence = fields.Integer(default=10)
    code = fields.Char(string="AEAT Code", size=5, required=True, index=True)
    name = fields.Char(string="Description", required=True)
    boe_pos = fields.Integer(
        string="BOE Position (Page 1)",
        required=True,
        help="1-based starting byte position within the DP200001 record.",
    )
    boe_field_num = fields.Integer(string="BOE Field Number")
    active = fields.Boolean(default=True)

    _boe_pos_uniq = models.Constraint(
        "unique(boe_pos)",
        "The BOE position of each Page 1 return character must be unique.",
    )

    @api.depends("code", "name")
    def _compute_display_name(self):
        for rec in self:
            if rec.code and not rec.code.startswith("P"):
                rec.display_name = f"[{rec.code}] {rec.name}"
            else:
                rec.display_name = rec.name
