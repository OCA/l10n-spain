# Copyright 2025 Netkia Soluciones SLU - Carlos Sainz-Pardo
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

{
    "name": "AEAT Modelo 180",
    "summary": "AEAT Modelo 180",
    "author": "Netkia Soluciones SLU, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "website": "https://github.com/OCA/l10n-spain",
    "version": "18.0.1.0.0",
    "depends": [
        "l10n_es",
        "l10n_es_aeat",
    ],
    "data": [
        "data/aeat.model.export.config.csv",
        "data/aeat.model.export.config.line.csv",
        "data/l10n.es.aeat.map.tax.csv",
        "data/l10n.es.aeat.map.tax.line.tax.csv",
        # l10n.es.aeat.map.tax.line.tax.csv should be before
        # l10n.es.aeat.map.tax.line.csv
        "data/l10n.es.aeat.map.tax.line.csv",
        "security/l10n_es_aeat_mod180_security.xml",
        "security/ir.model.access.csv",
        "views/mod180_recipient_view.xml",
        "views/mod180_view.xml",
    ],
    "installable": True,
    "maintainers": ["carlossainznetkia"],
}
