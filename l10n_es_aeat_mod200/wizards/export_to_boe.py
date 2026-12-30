# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class L10nEsAeatReportExportToBoe(models.TransientModel):
    _inherit = "l10n.es.aeat.report.export_to_boe"

    def action_get_file(self):
        res = super().action_get_file()
        active_model = self.env.context.get("active_model")
        active_id = self.env.context.get("active_id")
        if active_model == "l10n.es.aeat.mod200.report" and active_id and self.name:
            report = self.env[active_model].browse(active_id)
            boe_filename = f"{report.company_vat}_{report.year}_mod200.200"
            self.write({"name": boe_filename})
        return res

    def action_get_file_from_config(self, report):
        self.ensure_one()
        if report._name == "l10n.es.aeat.mod200.report":
            return report.generate_full_boe_content()
        return super().action_get_file_from_config(report)
