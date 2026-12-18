# Copyright 2023 Manuel Regidor <manuel.regidor@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import ValidationError

from odoo.addons.l10n_es_sigaus_account.tests.common import TestL10nEsSigausCommon


class TestL10nEsSigausPurchase(TestL10nEsSigausCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product_sigaus_no.purchase_method = "purchase"
        cls.product_sigaus_in_product.purchase_method = "purchase"
        cls.product_sigaus_in_category.purchase_method = "purchase"
        cls.product_sigaus_in_category_excluded.purchase_method = "purchase"
        cls.product_sigaus_no_weight.purchase_method = "purchase"

    def create_purchase_order(self, date, fiscal_position, lines, sigaus_no=False):
        order_lines = []
        for line in lines:
            order_lines.append(
                Command.create(
                    {
                        "product_id": line["product"].id,
                        "product_qty": line["quantity"],
                        "price_unit": line["price_unit"],
                    },
                )
            )
        vals = {
            "company_id": self.company.id,
            "partner_id": self.partner.id,
            "date_order": date,
            "fiscal_position_id": fiscal_position.id,
            "order_line": order_lines,
        }
        if sigaus_no:
            vals["is_sigaus"] = False
        return self.env["purchase.order"].create(vals)

    def test_purchase_without_sigaus_products(self):
        lines = [{"product": self.product_sigaus_no, "quantity": 2.0, "price_unit": 1}]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines
        )
        self.assertEqual(purchase.sigaus_company, True)
        self.assertEqual(purchase.sigaus_has_line, False)
        self.assertEqual(purchase.amount_untaxed, 2)

    def test_purchase_with_sigaus_products_no_weight(self):
        lines = [
            {"product": self.product_sigaus_no_weight, "quantity": 2.0, "price_unit": 1}
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines
        )
        self.assertTrue(purchase.sigaus_automated_exception_id)

    def test_purchase_with_sigaus(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            },
            {
                "product": self.product_sigaus_in_category,
                "quantity": 2.0,
                "price_unit": 3,
            },
            {
                "product": self.product_sigaus_in_category_excluded,
                "quantity": 3.0,
                "price_unit": 4,
            },
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines, True
        )
        self.assertEqual(purchase.sigaus_has_line, False)
        self.assertEqual(purchase.amount_untaxed, 20.00)
        product_sigaus_in_product_line = purchase.order_line.filtered(
            lambda a: a.product_id == self.product_sigaus_in_product
        )
        self.assertEqual(product_sigaus_in_product_line.sigaus_amount, 0.06)
        product_sigaus_in_category_line = purchase.order_line.filtered(
            lambda a: a.product_id == self.product_sigaus_in_category
        )
        self.assertEqual(product_sigaus_in_category_line.sigaus_amount, 0.24)
        product_sigaus_in_category_excluded_line = purchase.order_line.filtered(
            lambda a: a.product_id == self.product_sigaus_in_category_excluded
        )
        self.assertEqual(product_sigaus_in_category_excluded_line.sigaus_amount, 0.00)

        purchase.is_sigaus = True
        self.assertEqual(purchase.sigaus_has_line, True)
        self.assertEqual(purchase.amount_untaxed, 20.3)
        purchase.order_line = [
            Command.create(
                {
                    "product_id": self.product_sigaus_in_product.id,
                    "product_qty": 1.0,
                    "price_unit": 2,
                },
            )
        ]
        self.assertEqual(purchase.amount_untaxed, 22.36)
        purchase.is_sigaus = False
        self.assertEqual(purchase.amount_untaxed, 22.00)

    def test_single_invoice_from_purchase(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            },
            {
                "product": self.product_sigaus_in_category,
                "quantity": 2.0,
                "price_unit": 3,
            },
            {
                "product": self.product_sigaus_in_category_excluded,
                "quantity": 3.0,
                "price_unit": 4,
            },
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines
        )
        purchase.button_confirm()
        purchase.action_create_invoice()
        invoice = purchase.invoice_ids[0]
        self.assertEqual(invoice.sigaus_has_line, True)
        self.assertEqual(invoice.amount_untaxed, 20.3)

        # Delete SIGAUS line from invoice a recreate it.
        # It needs to be related to the SIGAUS line in the sale order.
        invoice.invoice_line_ids.filtered(lambda a: a.is_sigaus).unlink()
        sigaus_line_in_order = purchase.order_line.filtered(lambda a: a.is_sigaus)
        sigaus_line_in_invoice = invoice.invoice_line_ids.filtered(
            lambda a: a.is_sigaus
        )
        self.assertEqual(sigaus_line_in_order, sigaus_line_in_invoice.purchase_line_id)

        # A copied bill is not linked to the purchase (core purchase_line_id is
        # copy=False), so its SIGAUS line is an independent one.
        invoice_copy = invoice.copy()
        sigaus_line_in_copy = invoice_copy.invoice_line_ids.filtered("is_sigaus")
        self.assertEqual(len(sigaus_line_in_copy), 1)
        self.assertFalse(sigaus_line_in_copy.purchase_line_id)
        self.assertEqual(sigaus_line_in_order.qty_invoiced, 5.0)

    def test_invoice_from_multiple_purchases(self):
        lines_1 = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            }
        ]
        purchase_1 = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines_1
        )
        lines_2 = [
            {
                "product": self.product_sigaus_in_category,
                "quantity": 2.0,
                "price_unit": 3,
            }
        ]
        purchase_2 = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines_2
        )
        purchase_1_sigaus_line = purchase_1.order_line.filtered(lambda a: a.is_sigaus)
        purchase_1.button_confirm()
        purchase_2_sigaus_line = purchase_2.order_line.filtered(lambda a: a.is_sigaus)
        purchase_2.button_confirm()
        (purchase_1 + purchase_2).action_create_invoice()
        invoice = purchase_1.invoice_ids[0]
        sigaus_lines = invoice.invoice_line_ids.filtered(lambda a: a.is_sigaus)
        self.assertEqual(len(sigaus_lines), 2)
        invoice_purchase_1_sigaus_line = invoice.invoice_line_ids.filtered(
            lambda a: a.purchase_line_id == purchase_1_sigaus_line
        )
        self.assertTrue(invoice_purchase_1_sigaus_line)
        invoice_purchase_2_sigaus_line = invoice.invoice_line_ids.filtered(
            lambda a: a.purchase_line_id == purchase_2_sigaus_line
        )
        self.assertTrue(invoice_purchase_2_sigaus_line)

        # Delete and regenerate one of the SIGAUS lines in invoice
        invoice_purchase_1_sigaus_line.unlink()
        sigaus_lines = invoice.invoice_line_ids.filtered(lambda a: a.is_sigaus)
        self.assertEqual(len(sigaus_lines), 2)
        invoice_purchase_1_sigaus_line = invoice.invoice_line_ids.filtered(
            lambda a: a.purchase_line_id == purchase_1_sigaus_line
        )
        self.assertEqual(
            invoice_purchase_1_sigaus_line.price_subtotal,
            purchase_1_sigaus_line.price_subtotal,
        )
        self.assertTrue(invoice_purchase_1_sigaus_line)
        invoice_purchase_2_sigaus_line = invoice.invoice_line_ids.filtered(
            lambda a: a.purchase_line_id == purchase_2_sigaus_line
        )
        self.assertEqual(
            invoice_purchase_2_sigaus_line.price_subtotal,
            purchase_2_sigaus_line.price_subtotal,
        )
        self.assertTrue(invoice_purchase_2_sigaus_line)

        invoice_copy = invoice.copy()
        sigaus_line_in_copy = invoice_copy.invoice_line_ids.filtered("is_sigaus")
        self.assertEqual(len(sigaus_line_in_copy), 1)
        self.assertFalse(sigaus_line_in_copy.purchase_line_id)

    def test_sigaus_purchase_copy(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            },
            {
                "product": self.product_sigaus_in_category,
                "quantity": 2.0,
                "price_unit": 3,
            },
            {
                "product": self.product_sigaus_in_category_excluded,
                "quantity": 3.0,
                "price_unit": 4,
            },
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines
        )
        purchase_copy = purchase.copy({"date_order": purchase.date_order})
        self.assertEqual(purchase.amount_untaxed, purchase_copy.amount_untaxed)
        self.assertTrue(purchase_copy.is_sigaus)
        self.assertTrue(purchase_copy.sigaus_has_line)
        self.assertEqual(len(purchase_copy.order_line.filtered("is_sigaus")), 1)
        self.assertEqual(
            purchase_copy.order_line.filtered("is_sigaus").price_subtotal, 0.3
        )

    def test_cancel_purchase(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            },
            {
                "product": self.product_sigaus_in_category,
                "quantity": 2.0,
                "price_unit": 3,
            },
            {
                "product": self.product_sigaus_in_category_excluded,
                "quantity": 3.0,
                "price_unit": 4,
            },
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines
        )
        purchase.button_confirm()
        purchase.action_create_invoice()
        sigaus_line = purchase.order_line.filtered(lambda a: a.is_sigaus)
        sigaus_invoice_line = sigaus_line.invoice_lines
        self.assertTrue(sigaus_invoice_line)
        purchase.button_cancel()
        self.assertEqual(purchase.state, "cancel")
        purchase.button_draft()
        self.assertEqual(purchase.state, "draft")
        sigaus_line = purchase.order_line.filtered(lambda a: a.is_sigaus)
        self.assertEqual(sigaus_line.invoice_lines, sigaus_invoice_line)

    def test_purchase_error_date(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            }
        ]
        with self.assertRaises(ValidationError):
            self.create_purchase_order("2022-01-01", self.fiscal_position_sigaus, lines)

    def test_add_sigaus_line_create_method(self):
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, []
        )
        self.env["purchase.order.line"].create(
            {
                "product_id": self.product_sigaus_in_category_excluded.id,
                "product_qty": 1.0,
                "price_unit": 2,
                "order_id": purchase.id,
            }
        )
        self.assertEqual(purchase.sigaus_company, True)
        self.assertEqual(purchase.sigaus_has_line, False)
        self.assertEqual(purchase.amount_untaxed, 2)
        self.env["purchase.order.line"].create(
            {
                "product_id": self.product_sigaus_in_product.id,
                "product_qty": 3.0,
                "price_unit": 3,
                "order_id": purchase.id,
            }
        )
        self.assertEqual(purchase.sigaus_company, True)
        self.assertEqual(purchase.sigaus_has_line, True)
        self.assertEqual(purchase.amount_untaxed, 11.18)
        purchase.order_line.filtered(
            lambda a: a.product_id == self.product_sigaus_in_product
        ).product_qty = 6.0
        self.assertEqual(purchase.sigaus_company, True)
        self.assertEqual(purchase.sigaus_has_line, True)
        self.assertEqual(purchase.amount_untaxed, 20.36)
        purchase.order_line = [
            Command.create(
                {
                    "product_id": self.product_sigaus_in_category.id,
                    "product_uom_qty": 2,
                    "price_unit": 1,
                    "product_qty": 2.0,
                },
            ),
        ]
        self.assertEqual(purchase.sigaus_company, True)
        self.assertEqual(purchase.sigaus_has_line, True)
        self.assertEqual(purchase.amount_untaxed, 22.6)

    def test_bill_from_purchase_not_subject(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            }
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines
        )
        purchase.button_confirm()
        purchase.action_create_invoice()
        invoice = purchase.invoice_ids
        self.assertEqual(invoice.amount_untaxed, 2.06)
        invoice.is_sigaus = False
        self.assertFalse(invoice.invoice_line_ids.filtered("is_sigaus"))
        self.assertEqual(invoice.amount_untaxed, 2.0)

    def test_refund_bill_from_purchase(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 3.0,
                "price_unit": 2,
            }
        ]
        purchase = self.create_purchase_order(
            "2023-06-01", self.fiscal_position_sigaus, lines
        )
        purchase.button_confirm()
        purchase.action_create_invoice()
        invoice = purchase.invoice_ids
        invoice.invoice_date = "2023-06-01"
        invoice.action_post()
        reversal = (
            self.env["account.move.reversal"]
            .with_context(active_model="account.move", active_ids=invoice.ids)
            .create({"date": "2024-02-01", "journal_id": invoice.journal_id.id})
            .refund_moves()
        )
        refund = self.env["account.move"].browse(reversal["res_id"])
        sigaus_line = refund.invoice_line_ids.filtered("is_sigaus")
        self.assertEqual(
            sigaus_line.purchase_line_id, purchase.order_line.filtered("is_sigaus")
        )
        # The SIGAUS amount of the bill is refunded, not the one of the refund date
        self.assertEqual(refund.amount_untaxed, invoice.amount_untaxed)
        self.assertEqual(sigaus_line.balance, -0.18)

    def test_bill_from_purchase_without_sigaus_line(self):
        lines = [
            {
                "product": self.product_sigaus_in_product,
                "quantity": 1.0,
                "price_unit": 2,
            }
        ]
        purchase = self.create_purchase_order(
            "2023-01-01", self.fiscal_position_sigaus, lines, sigaus_no=True
        )
        purchase.is_sigaus = False
        self.assertFalse(purchase.order_line.filtered("is_sigaus"))
        purchase.button_confirm()
        purchase.action_create_invoice()
        invoice = purchase.invoice_ids
        self.assertFalse(invoice.invoice_line_ids.filtered("is_sigaus"))

    def test_purchase_user_without_billing_rights(self):
        user = self.env["res.users"].create(
            {
                "name": "Purchase user without billing rights",
                "login": "purchase_user_no_billing",
                "company_id": self.company.id,
                "company_ids": [Command.set(self.company.ids)],
                "groups_id": [
                    Command.set(
                        [
                            self.env.ref("base.group_user").id,
                            self.env.ref("purchase.group_purchase_user").id,
                        ]
                    )
                ],
            }
        )
        purchase = (
            self.env["purchase.order"]
            .with_user(user)
            .create(
                {
                    "company_id": self.company.id,
                    "partner_id": self.partner.id,
                    "date_order": "2023-01-01",
                    "fiscal_position_id": self.fiscal_position_sigaus.id,
                    "order_line": [
                        Command.create(
                            {
                                "product_id": self.product_sigaus_in_product.id,
                                "product_qty": 1.0,
                                "price_unit": 2,
                            }
                        )
                    ],
                }
            )
        )
        self.assertEqual(len(purchase.order_line.filtered("is_sigaus")), 1)
