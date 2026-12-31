# Copyright 2023 Binhex - Nicolás Ramos
# Copyright 2024 Binhex - Christian Ramos
# Copyright 2025 Tecnativa - Carlos Lopez
# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl

from datetime import date

from odoo import api, fields, models

from odoo.addons.l10n_es_atc.models.l10n_es_atc_report import ATC_JAR_URL

ATC_JAR_URL["417"] = (
    "https://www3.gobiernodecanarias.org/tributos/atc/documents/d/agencia-tributaria-canaria/m417v232e26-zip"
)


class L10nEsAtcmod417Report(models.Model):
    """Monthly self-assessment of the IGIC: the boxes, the result and the
    checks of the quarterly model 420, filed with its own ATC program."""

    _inherit = "l10n.es.atc.mod420.report"
    _name = "l10n.es.atc.mod417.report"
    _description = "ATC 417 Report"
    _aeat_number = "417"
    _period_quarterly = False
    _period_monthly = True
    _period_yearly = False

    # Operaciones realizadas en el ejercicio (casillas 52-65), only in period 12.
    casilla_52 = fields.Monetary(
        string="[52] General regime operations",
        compute="_compute_casilla_52",
        store=True,
        readonly=False,
        help="Computed in period 12 from the accrued bases of the whole year "
        "(boxes 01, 04, 07, 10, 13 and 16), less the sales refunds (box 21).",
    )
    casilla_53 = fields.Monetary(
        string="[53] Cash-basis regime operations",
        default=0,
        help="Operations that, had the special cash-basis regime not "
        "applied, would have accrued under the general rule",
    )
    casilla_54 = fields.Monetary(
        string="[54] Exports and assimilated operations",
        default=0,
        help="Definitive exports and operations assimilated to exports",
    )
    casilla_55 = fields.Monetary(
        string="[55] Exempt-area operations",
        default=0,
        help="Operations relating to exempt areas",
    )
    casilla_56 = fields.Monetary(
        string="[56] Exempt operations art. 25 Ley 19/1994",
        default=0,
        help="Domestic deliveries of investment goods exempt under "
        "article 25 of Ley 19/1994",
    )
    casilla_57 = fields.Monetary(
        string="[57] Other exempt operations with deduction",
        default=0,
    )
    casilla_58 = fields.Monetary(
        string="[58] Exempt operations without deduction",
        default=0,
    )
    casilla_59 = fields.Monetary(
        string="[59] Non-subject / reverse-charge operations",
        default=0,
        help="Operations not subject due to place-of-supply rules "
        "and reverse-charge deliveries made by the taxpayer",
    )
    casilla_60 = fields.Monetary(
        string="[60] Agriculture and livestock regime operations",
        default=0,
        help="Operations under the special agriculture, livestock "
        "and fishing regime, including compensations received",
    )
    casilla_61 = fields.Monetary(
        string="[61] Used goods regime operations",
        default=0,
        help="Operations under the special used goods, art and antiques regime",
    )
    casilla_62 = fields.Monetary(
        string="[62] Travel agencies regime operations",
        default=0,
    )
    casilla_63 = fields.Monetary(
        string="[63] Occasional real estate / financial operations",
        default=0,
        help="Occasional deliveries of real estate and non-habitual "
        "financial operations",
    )
    casilla_64 = fields.Monetary(
        string="[64] Investment goods deliveries",
        default=0,
        help="Deliveries of goods considered investment goods for the transferor",
    )
    casilla_65 = fields.Monetary(
        string="[65] Total volume of operations",
        compute="_compute_casilla_65",
        store=True,
        help="52+53+54+55+56+57+58+59+60+61+62-63-64",
    )

    @api.depends("tax_line_ids", "tax_line_ids.amount")
    def _compute_total_devengado(self):
        """The boxes 23 and 24 (travelers) of the model 420 were removed from the
        417 (ATC 417 v2.3.2): they are hidden and kept only for old reports."""
        res = super()._compute_total_devengado()
        for report in self:
            if not report.currency_id.is_zero(report.casilla_23):
                report.total_devengado += report.casilla_24
        return res

    @api.depends("tax_line_ids", "tax_line_ids.amount")
    def _compute_casilla_52(self):
        # Box 21 also has the refunds of reverse charge purchases, which are not
        # operations of the taxpayer, so only its sales line is taken
        refund_map_line = self.env.ref(
            "l10n_es_atc_mod417.atc_mod417_map_line_21_sale", raise_if_not_found=False
        )
        self.casilla_52 = 0
        for report in self.filtered(lambda r: r.period_type == "12"):
            map_lines = report.tax_line_ids.map_line_id.filtered(
                lambda x: (
                    x.field_number in (1, 4, 7, 10, 13, 16) or x == refund_map_line
                )
            )
            date_start = date(report.year, 1, 1)
            date_end = date(report.year, 12, 31)
            report.casilla_52 = sum(
                map_line._get_amount_from_moves(
                    report._get_tax_lines(date_start, date_end, map_line)
                )
                for map_line in map_lines
            )

    @api.depends(
        "casilla_52",
        "casilla_53",
        "casilla_54",
        "casilla_55",
        "casilla_56",
        "casilla_57",
        "casilla_58",
        "casilla_59",
        "casilla_60",
        "casilla_61",
        "casilla_62",
        "casilla_63",
        "casilla_64",
    )
    def _compute_casilla_65(self):
        for report in self:
            report.casilla_65 = (
                report.casilla_52
                + report.casilla_53
                + report.casilla_54
                + report.casilla_55
                + report.casilla_56
                + report.casilla_57
                + report.casilla_58
                + report.casilla_59
                + report.casilla_60
                + report.casilla_61
                + report.casilla_62
                - report.casilla_63
                - report.casilla_64
            )

    def _has_accrued_amounts(self):
        """The travelers boxes are not in the model 417, so they do not count."""
        self.ensure_one()
        return any(line.amount for line in self.tax_line_ids if line.field_number <= 22)

    def action_generar_mod417(self):
        self.ensure_one()
        self._atc_validate_fields()
        report_name = "l10n_es_atc_mod417.mod417_report_xml"
        # the jar filename to be used from .zip
        # downloaded from the url in ATC_JAR_URL
        jar_filename = "pa-mod417.jar"
        # the main class to be used from the jar file
        main_class = "org.grecasa.ext.pa.mod417.MIModelo417"
        # The filename of the report that the user will download
        filename = f"modelo{self._aeat_number}"
        # run the command and get the attachment
        attachment = self._atc_run_cmd(report_name, filename, jar_filename, main_class)
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment.id}?download=true",
        }
