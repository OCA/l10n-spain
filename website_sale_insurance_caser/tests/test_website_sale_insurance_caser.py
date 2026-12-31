# Copyright 2026 Juan Carlos Oñate - Tecnativa <juancarlos.onate@tecnativa.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestWebsiteSaleInsuranceCaser(BaseCommon, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.category = cls.env["product.category"].create(
            {"name": "Phones", "caser_asset_type": "200021"}
        )
        cls.brand_with_code = cls.env["product.brand"].create(
            {"name": "SAMSUNG", "caser_mobile_code": "479"}
        )
        cls.brand_without_code = cls.env["product.brand"].create({"name": "NONAME"})
        price_range = cls.env.ref("sale_insurance_caser.caser_price_range_mobile_5")
        price_range.product_id = price_range._create_or_update_insurance_product(
            price_range.insurance_price
        )
        cls.website = cls.env.ref("website.default_website")
        cls.website.caser_insurance_enabled = True

    def _create_product(self, brand):
        return self.env["product.template"].create(
            {
                "name": "Phone",
                "categ_id": self.category.id,
                "product_brand_id": brand.id,
            }
        )

    def test_insurable_only_when_brand_has_caser_code(self):
        product = self._create_product(self.brand_with_code)
        self.assertTrue(product.caser_insurance_ecommerce)

    def test_not_insurable_when_brand_has_no_caser_code(self):
        product = self._create_product(self.brand_without_code)
        self.assertFalse(product.caser_insurance_ecommerce)

    def test_not_insurable_recomputes_when_brand_code_filled(self):
        product = self._create_product(self.brand_without_code)
        self.assertFalse(product.caser_insurance_ecommerce)
        self.brand_without_code.caser_mobile_code = "999"
        self.assertTrue(product.caser_insurance_ecommerce)

    def test_checkout_insurance_price_is_the_order_price(self):
        order = self.env["sale.order"].create(
            {
                "partner_id": self.website.user_id.partner_id.id,
                "website_id": self.website.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self._create_product(
                                self.brand_with_code
                            ).product_variant_id.id,
                            "price_unit": price_unit,
                            "tax_id": [Command.clear()],
                        }
                    )
                    # Only 700.00 is inside the price ranges
                    for price_unit in (50.0, 700.0, 3000.0)
                ],
            }
        )
        self.authenticate(None, None, session_extra={"sale_order_id": order.id})
        uninsured_route = "/shop/caser_insurance/get_uninsured_products"
        (product,) = self.make_jsonrpc_request(uninsured_route)["products"]
        self.make_jsonrpc_request(
            "/shop/caser_insurance/update_insurance",
            {"line_insurances": {product["line_id"]: 1}},
        )
        self.assertFalse(self.make_jsonrpc_request(uninsured_route)["products"])
        insurance_line = order.caser_insurance_line_ids
        self.assertEqual(product["insurance_price"], 76.40)
        self.assertEqual(insurance_line.price_unit, product["insurance_price"])

    def test_product_page_offers_insurance_only_inside_the_price_ranges(self):
        product = self._create_product(self.brand_with_code)
        product.write({"is_published": True, "taxes_id": [Command.clear()]})
        for price, offered in ((50.0, False), (700.0, True), (3000.0, False)):
            product.list_price = price
            html = self.url_open(product.website_url).text
            self.assertIn("o_wsale_cta_wrapper", html)
            self.assertEqual("logo-caser.png" in html, offered)
            self.assertEqual("76.40€" in html, offered)
