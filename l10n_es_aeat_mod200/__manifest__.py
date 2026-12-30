# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "AEAT modelo 200 - Impuesto sobre Sociedades",
    "summary": (
        "Declaración anual del Impuesto sobre Sociedades e IRNR "
        "(establecimientos permanentes) - Procedimiento GE04 AEAT"
    ),
    "version": "19.0.1.0.0",
    "category": "Accounting & Finance",
    "author": "Acysos S.L., Odoo Community Association (OCA)",
    "maintainers": ["acysos"],
    "website": "https://github.com/OCA/l10n-spain",
    "license": "AGPL-3",
    "development_status": "Beta",
    "depends": [
        "l10n_es_aeat",
        "l10n_es_aeat_partner_check",
        "l10n_es_mis_report",
        "mis_builder",
        "report_xlsx",
    ],
    "external_dependencies": {
        "python": ["lxml", "unidecode"],
    },
    "data": [
        "security/l10n_es_aeat_mod200_security.xml",
        "security/ir.model.access.csv",
        "data/mod200_character_data.xml",
        "data/mod200_adjustment_type_data.xml",
        "data/l10n.es.aeat.map.tax.line.tax.csv",
        "data/l10n.es.aeat.map.tax.csv",
        "data/l10n.es.aeat.map.tax.line.csv",
        "data/aeat_export_config_data.xml",
        "wizards/export_xml_wizard_views.xml",
        "views/res_company_views.xml",
        "views/mod200_character_views.xml",
        "views/mod200_adjustment_type_views.xml",
        "views/mod200_report_views.xml",
        "report/mod200_report_templates.xml",
    ],
}
