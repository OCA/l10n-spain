# Copyright 2025 Juan Carlos Oñate - Tecnativa <juancarlos.onate@tecnativa.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import fields, models

from .caser_price_range import CASER_SURCHARGE_RATES


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    caser_is_production = fields.Boolean(
        string="Caser Production Environment",
        config_parameter="sale_insurance_caser.is_production",
        help="Use production Caser endpoint. If unchecked uses testing.",
    )
    caser_username = fields.Char(
        string="Caser Web Username",
        config_parameter="sale_insurance_caser.username",
        help="Username for Caser SOAP service authentication",
    )
    caser_agency_code = fields.Char(
        config_parameter="sale_insurance_caser.agency_code",
        help="Agency code provided by Caser",
    )
    caser_agent_code = fields.Char(
        config_parameter="sale_insurance_caser.agent_code",
        help="Agent code provided by Caser",
    )
    caser_sica_code = fields.Char(
        string="Caser SICA Code",
        config_parameter="sale_insurance_caser.sica_code",
        help="SICA code provided by Caser",
    )
    caser_product_categ_id = fields.Many2one(
        comodel_name="product.category",
        string="Caser Insurance Product Category",
        config_parameter="sale_insurance_caser.product_categ_id",
        help="Category of the insurance products created from the price ranges. "
        "Set its income account to book the insurance on it.",
    )
    caser_ips_rate = fields.Float(
        string="Caser IPS (%)",
        digits=(16, 4),
        config_parameter="sale_insurance_caser.ips_rate",
        default=CASER_SURCHARGE_RATES["ips"],
        help="Insurance Premium Tax, applied on the net premium",
    )
    caser_lea_rate = fields.Float(
        string="Caser LEA (%)",
        digits=(16, 4),
        config_parameter="sale_insurance_caser.lea_rate",
        default=CASER_SURCHARGE_RATES["lea"],
        help="Insurance companies liquidation surcharge, applied on the net premium",
    )
    caser_consorcio_rate = fields.Float(
        string="Caser Consorcio (%)",
        digits=(16, 4),
        config_parameter="sale_insurance_caser.consorcio_rate",
        default=CASER_SURCHARGE_RATES["consorcio"],
        help="Consorcio de Compensación de Seguros surcharge, applied on the price "
        "of the insured device",
    )

    def action_open_caser_price_ranges(self):
        return {
            "type": "ir.actions.act_window",
            "name": "Caser Price Ranges",
            "res_model": "caser.price.range",
            "view_mode": "list",
        }
