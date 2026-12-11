# Copyright 2026 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import models


class L10nEsAtcTestReport(models.Model):
    _name = "l10n.es.atc.test.report"
    _inherit = "l10n.es.atc.report"
    _description = "L10nEsAtcTestReport"
    _aeat_number = "999"
