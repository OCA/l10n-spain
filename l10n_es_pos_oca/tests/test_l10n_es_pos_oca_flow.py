# Copyright 2026 Tecnativa - Christian Ramos
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

# Inherit the official PoS flow test
from odoo.addons.point_of_sale.tests.test_point_of_sale_flow import TestPointOfSaleFlow


class TestL10nEsPosOcaFlow(TestPointOfSaleFlow):
    def test_refund_to_invoice(self):
        invoice_partner_address = self.env["res.partner"].create(
            {
                "name": "Test invoice address",
                "street": "Invoice Street",
                "type": "invoice",
                "parent_id": self.partner1.id,
            }
        )

        self.pos_config.open_ui()
        self.pos_config.iface_l10n_es_simplified_invoice = True
        current_session = self.pos_config.current_session_id

        untax1, atax1 = self.compute_tax(self.product3, 450 * 0.95, 2)
        untax2, atax2 = self.compute_tax(self.product4, 300 * 0.95, 3)
        # I create a new PoS order with 2 units of PC1 at 450 EUR (Tax Incl)
        # and 3 units of PCSC349 at 300 EUR. (Tax Excl)
        self.pos_order_pos1 = self.PosOrder.create(
            {
                "company_id": self.env.company.id,
                "session_id": current_session.id,
                "partner_id": self.partner1.id,
                "pricelist_id": self.partner1.property_product_pricelist.id,
                "lines": [
                    (
                        0,
                        0,
                        {
                            "name": "OL/0001",
                            "product_id": self.product3.id,
                            "price_unit": 450,
                            "discount": 5.0,
                            "qty": 2.0,
                            "tax_ids": [
                                (
                                    6,
                                    0,
                                    self.product3.taxes_id.filtered(
                                        lambda t: t.company_id.id == self.env.company.id
                                    ).ids,
                                )
                            ],
                            "price_subtotal": untax1,
                            "price_subtotal_incl": untax1 + atax1,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "OL/0002",
                            "product_id": self.product4.id,
                            "price_unit": 300,
                            "discount": 5.0,
                            "qty": 3.0,
                            "tax_ids": [
                                (
                                    6,
                                    0,
                                    self.product4.taxes_id.filtered(
                                        lambda t: t.company_id.id == self.env.company.id
                                    ).ids,
                                )
                            ],
                            "price_subtotal": untax2,
                            "price_subtotal_incl": untax2 + atax2,
                        },
                    ),
                ],
                "amount_tax": atax1 + atax2,
                "amount_total": untax1 + untax2 + atax1 + atax2,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "last_order_preparation_change": "{}",
            }
        )

        # I click on the "Make Payment" wizard to pay the PoS order
        self.pos_make_payment = self.PosMakePayment.with_context(
            active_ids=[self.pos_order_pos1.id],
            active_id=self.pos_order_pos1.id,
        ).create(
            {
                "amount": untax1 + untax2 + atax1 + atax2,
            }
        )
        # I click on the validate button to register the payment.
        self.pos_make_payment.with_context(active_id=self.pos_order_pos1.id).check()

        # I check that the order is marked as paid and there is no invoice
        # attached to it
        self.assertEqual(
            self.pos_order_pos1.state, "paid", "Order should be in paid state."
        )
        self.assertFalse(
            self.pos_order_pos1.account_move, "Invoice should not be attached to order."
        )

        # I generate an invoice from the order
        res = self.pos_order_pos1.action_pos_order_invoice()
        self.assertIn("res_id", res, "Invoice should be created")
        self.assertEqual(
            self.pos_order_pos1.account_move.partner_id.id,
            invoice_partner_address.id,
            "Invoice address should be used",
        )

        # I test that the total of the attached invoice is correct
        invoice = self.env["account.move"].browse(res["res_id"])
        if invoice.state != "posted":
            invoice.action_post()
        self.assertAlmostEqual(
            invoice.amount_total,
            self.pos_order_pos1.amount_total,
            places=2,
            msg="Invoice not correct",
        )

        # Create a refund
        refund = self.pos_order_pos1.refund()
        refund = self.env["pos.order"].browse(refund["res_id"])
        self.assertFalse(
            refund.account_move, "Refund invoice should not be attached to order yet."
        )
        # I click on the "Make Payment" wizard to pay the PoS order
        self.pos_make_payment = self.PosMakePayment.with_context(
            active_ids=[refund.id], active_id=refund.id
        ).create(
            {
                "amount": -untax1 - untax2 - atax1 - atax2,
            }
        )
        # I click on the validate button to register the payment.
        self.pos_make_payment.with_context(active_id=refund.id).check()

        # Now the refund should be directly in invoiced state and
        # the invoice should be attached to it
        self.assertEqual(
            refund.state, "invoiced", "Refund should be in invoiced state."
        )
        self.assertTrue(
            refund.account_move, "Refund invoice should be attached to order."
        )
