# Copyright 2026 SDi - Ángel Moya
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

{
    "name": "Payment Provider: Redsys Token",
    "version": "19.0.1.0.0",
    "category": "Accounting/Payment Providers",
    "summary": "Saved cards and payments with saved cards for Redsys.",
    "website": "https://github.com/OCA/l10n-spain",
    "author": "SDi, Odoo Community Association (OCA)",
    "maintainers": ["angelmoya"],
    "license": "LGPL-3",
    "depends": ["payment_redsys"],
    "data": [
        "views/payment_provider_views.xml",
        "views/payment_token_views.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "payment_redsys_token/static/src/interactions/payment_form.esm.js",
        ],
    },
    "installable": True,
}
