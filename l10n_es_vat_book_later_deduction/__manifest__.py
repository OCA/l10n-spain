# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Libro de IVA: deducción en periodo posterior",
    "version": "18.0.1.0.0",
    "category": "Accounting",
    "website": "https://github.com/OCA/l10n-spain",
    "author": "Binhex, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "application": False,
    "installable": True,
    "auto_install": True,
    "depends": ["l10n_es_vat_book", "l10n_es_aeat_sii_later_deduction"],
    "data": [
        "views/l10n_es_vat_book_line.xml",
        "report/vat_book_invoices_received.xml",
    ],
}
