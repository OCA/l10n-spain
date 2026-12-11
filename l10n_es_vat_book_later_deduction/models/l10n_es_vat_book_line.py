# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class L10nEsVatBookLine(models.Model):
    _inherit = "l10n.es.vat.book.line"

    sii_deducir_en_periodo_posterior = fields.Boolean(
        related="move_id.sii_deducir_en_periodo_posterior",
        string="Deduct in a later period",
        store=True,
    )
    sii_ejercicio_deduccion = fields.Selection(
        related="move_id.sii_ejercicio_deduccion",
        string="Deduction year",
    )
    sii_periodo_deduccion = fields.Selection(
        related="move_id.sii_periodo_deduccion",
        string="Deduction period",
    )
