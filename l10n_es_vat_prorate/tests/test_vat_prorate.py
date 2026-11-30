# Copyright 2022 Creu Blanca
# Copyright 2023 Tecnativa - Pedro M. Baeza
# Copyright 2023 Tecnativa - Carolina Fernandez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from datetime import date

from psycopg2 import IntegrityError, errors

from odoo import Command, exceptions
from odoo.tests import Form
from odoo.tests.common import tagged
from odoo.tools import mute_logger

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestVatProrate(AccountTestInvoicingCommon):
    # Because we are using the AccountTestInvoicingCommon the final user is
    # 'Because I am accountman!' so we need to add the account_aeat
    # group to create account.update.vat_prorate records
    @classmethod
    def get_default_groups(cls):
        groups = super().get_default_groups()
        group_account_aeat = cls.env.ref(
            "l10n_es_aeat.group_account_aeat", raise_if_not_found=True
        )
        if group_account_aeat:
            return groups | group_account_aeat
        return groups

    @classmethod
    @AccountTestInvoicingCommon.setup_chart_template("es_pymes")
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(
            context=dict(
                cls.env.context,
                mail_create_nolog=True,
                mail_create_nosubscribe=True,
                mail_notrack=True,
                no_reset_password=True,
                tracking_disable=True,
            )
        )
        cls.env.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    (0, 0, {"date": date(2000, 1, 1), "vat_prorate": 10}),
                    (0, 0, {"date": date(2001, 1, 1), "vat_prorate": 20}),
                ],
            }
        )
        cls.product_b.write(
            {
                "supplier_taxes_id": [(6, 0, cls.tax_purchase_a.ids)],
                "taxes_id": [(6, 0, cls.tax_sale_a.ids)],
            }
        )
        cls.analytic_plan = cls.env["account.analytic.plan"].create({"name": "Default"})
        cls.analytic_account = cls.env["account.analytic.account"].create(
            {
                "name": "Test analytic account",
                "plan_id": cls.analytic_plan.id,
            }
        )

    # Put `zzz` for making sure that the test is executed in last place, as the cursor
    # gets incoherent after returning from the SQL constraint violation
    @mute_logger("odoo.sql_db")
    def test_zzz_company_vat_prorate_out_of_range(self):
        vat_prorate_line = self.env.company.vat_prorate_ids[0]
        with self.assertRaises(IntegrityError):
            vat_prorate_line.vat_prorate = 200

    @mute_logger("odoo.sql_db")
    def test_company_special_vat_prorate_out_of_range(self):
        # A error should be displayed if special prorates are 100%
        prorate_id = self.env.company.vat_prorate_ids[0]
        with self.assertRaises(errors.CheckViolation):
            prorate_id.write({"type": "special", "vat_prorate": 100})

    def test_no_company_vat_prorate_information(self):
        self.assertTrue(self.env.company.vat_prorate_ids)
        with self.assertRaises(exceptions.ValidationError):
            self.env.company.write({"vat_prorate_ids": False})

    def test_no_prorate_in_invoice(self):
        self.env.company.write(
            {"with_vat_prorate": False}
        )  # We want to be sure that it is executed properly
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_different_accounts_in_invoice(self):
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(6, len(invoice.line_ids))
        self.assertEqual(3, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))
        # Deal with analytics: the prorate line of the expense takes its analytic
        self.env.user.sudo().groups_id += self.env.ref(
            "analytic.group_analytic_accounting"
        )
        with (
            Form(invoice) as invoice_form,
            invoice_form.invoice_line_ids.edit(0) as line_form,
        ):
            line_form.analytic_distribution = {self.analytic_account.id: 100}
        self.assertEqual(6, len(invoice.line_ids))
        self.assertEqual(
            1,
            len(
                invoice.line_ids.filtered(
                    lambda r: r.tax_line_id and r.analytic_distribution
                )
            ),
        )

    def test_prorate_tax_with_prorate_account(self):
        # 21% EU S (Services) tax
        tax = self.env.ref(
            f"account.{self.env.company.id}_account_tax_template_p_iva21_sp_in"
        )
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b], taxes=[tax]
        )
        self.assertEqual(7, len(invoice.line_ids))
        self.assertEqual(4, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_same_accounts_in_invoice(self):
        self.product_b.property_account_expense_id = self.company_data[
            "default_account_expense"
        ]
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(5, len(invoice.line_ids))
        tax_lines = invoice.line_ids.filtered(lambda r: r.tax_line_id)
        self.assertEqual(2, len(tax_lines))
        self.assertEqual(1, len(tax_lines.filtered("vat_prorate")))
        # One of the tax lines should have expense account and the other the tax account
        self.assertNotEqual(tax_lines[0].account_id, tax_lines[1].account_id)

    def test_no_prorate_in_refund(self):
        self.env.company.write(
            {"with_vat_prorate": False}
        )  # We want to be sure that it is executed properly
        invoice = self.init_invoice(
            "in_refund", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_different_accounts_in_refund(self):
        invoice = self.init_invoice(
            "in_refund", products=[self.product_a, self.product_b]
        )
        self.assertEqual(6, len(invoice.line_ids))
        self.assertEqual(3, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_same_accounts_in_refund(self):
        self.product_b.property_account_expense_id = self.company_data[
            "default_account_expense"
        ]
        invoice = self.init_invoice(
            "in_refund", products=[self.product_a, self.product_b]
        )
        self.assertEqual(5, len(invoice.line_ids))
        self.assertEqual(2, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_no_prorate_out_invoice(self):
        self.env.company.write(
            {"with_vat_prorate": False}
        )  # We want to be sure that it is executed properly
        invoice = self.init_invoice(
            "out_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_out_invoice(self):
        invoice = self.init_invoice(
            "out_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_no_prorate_out_refund(self):
        self.env.company.write(
            {"with_vat_prorate": False}
        )  # We want to be sure that it is executed properly
        invoice = self.init_invoice(
            "out_refund", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_out_refund(self):
        invoice = self.init_invoice(
            "out_refund", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered(lambda r: r.tax_line_id)))

    def test_prorate_make_refund(self):
        invoice = self.init_invoice("in_invoice", products=[self.product_a])
        invoice.action_post()
        wizard = (
            self.env["account.move.reversal"]
            .with_context(active_ids=invoice.ids, active_model="account.move")
            .create({"journal_id": invoice.journal_id.id})
        )
        wizard.reverse_moves()
        refund = wizard.new_move_ids
        self.assertEqual(len(refund.line_ids), 4)
        tax_lines = refund.line_ids.filtered(lambda r: r.tax_line_id)
        self.assertEqual(len(tax_lines), 2)
        # One of the tax lines should have expense account and the other the tax account
        self.assertNotEqual(tax_lines[0].account_id, tax_lines[1].account_id)

    def test_special_prorate_default_true(self):
        self.env.company.vat_prorate_ids[0].write(
            {
                "type": "special",
                "special_vat_prorate_default": True,
            }
        )
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(6, len(invoice.line_ids))
        self.assertEqual(2, len(invoice.line_ids.filtered("vat_prorate")))

    def test_special_prorate_default_false(self):
        self.env.company.vat_prorate_ids[0].write(
            {
                "type": "special",
                "special_vat_prorate_default": False,
            }
        )
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        self.assertEqual(4, len(invoice.line_ids))
        self.assertEqual(0, len(invoice.line_ids.filtered("vat_prorate")))

    def test_special_prorate_mixed(self):
        self.env.company.vat_prorate_ids[0].write(
            {
                "type": "special",
                "special_vat_prorate_default": True,
            }
        )
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        invoice.write(
            {
                "invoice_line_ids": [
                    (1, line.id, {"with_vat_prorate": False})
                    for line in invoice.invoice_line_ids.filtered(
                        lambda r: r.product_id == self.product_a
                    )
                ]
            }
        )
        self.assertEqual(5, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered("vat_prorate")))
        inv_line_b = invoice.line_ids.filtered(lambda r: r.product_id == self.product_b)
        prorate_id = self.env.company.vat_prorate_ids[0]
        self.assertAlmostEqual(
            invoice.line_ids.filtered("vat_prorate").debit,
            inv_line_b.price_subtotal
            * inv_line_b.tax_ids[:1].amount
            * (100 - prorate_id.vat_prorate)
            / 10000,
        )

    def test_special_prorate_line_choice_kept_on_date_change(self):
        self.env.company.vat_prorate_ids[0].write(
            {
                "type": "special",
                "special_vat_prorate_default": True,
            }
        )
        invoice = self.init_invoice(
            "in_invoice", products=[self.product_a, self.product_b]
        )
        with (
            Form(invoice) as invoice_form,
            invoice_form.invoice_line_ids.edit(0) as line_form,
        ):
            line_form.with_vat_prorate = False
        line_a = invoice.invoice_line_ids.filtered(
            lambda r: r.product_id == self.product_a
        )
        self.assertFalse(line_a.with_vat_prorate)
        # Another date in the same prorate period keeps the choice of the user
        with Form(invoice) as invoice_form:
            invoice_form.invoice_date = date(2019, 12, 31)
        self.assertFalse(line_a.with_vat_prorate)
        self.assertEqual(1, len(invoice.line_ids.filtered("vat_prorate")))
        # A general prorate applies to every line
        with Form(invoice) as invoice_form:
            invoice_form.invoice_date = date(2000, 6, 1)
        self.assertEqual(invoice.prorate_id.type, "general")
        self.assertTrue(line_a.with_vat_prorate)
        # Back to the special prorate, the lines take its default again
        with Form(invoice) as invoice_form:
            invoice_form.invoice_date = date(2019, 1, 1)
        self.assertTrue(line_a.with_vat_prorate)

    def test_prorate_update_with_wizard(self):
        wizard = (
            self.env["account.update.vat_prorate"]
            .with_company(self.env.company)
            .create({})
        )
        self.assertEqual(wizard.company_id.id, self.env.company.id)
        self.assertTrue(wizard.with_vat_prorate)
        self.assertEqual(len(wizard.vat_prorate_ids), 2)
        # Update company data through the wizard
        wizard.with_vat_prorate = False
        wizard.vat_prorate_ids = wizard.vat_prorate_ids[1:]
        wizard.execute()
        self.assertFalse(self.env.company.with_vat_prorate)
        self.assertEqual(len(self.env.company.vat_prorate_ids), 1)

    def test_special_prorate_intra_community_tax(self):
        self.env.company.vat_prorate_ids[0].write(
            {
                "type": "special",
                "vat_prorate": 40,
                "special_vat_prorate_default": True,
            }
        )
        # 21% EU S (Services) tax
        tax = self.env.ref(
            f"account.{self.env.company.id}_account_tax_template_p_iva21_sp_in"
        )
        invoice = self.init_invoice(
            "in_invoice",
            amounts=[100],
            taxes=[tax],
            invoice_date=date(2026, 1, 1),
        )
        invoice_line = invoice.invoice_line_ids
        self.assertEqual(1, len(invoice_line))
        self.assertTrue(invoice_line.with_vat_prorate)
        self.assertEqual(5, len(invoice.line_ids))
        self.assertEqual(1, len(invoice.line_ids.filtered("vat_prorate")))
        self.assertAlmostEqual(invoice.line_ids.filtered("vat_prorate").debit, 12.60)
        # Disable special VAT prorate on the invoice line
        invoice.write(
            {"invoice_line_ids": [(1, invoice_line.id, {"with_vat_prorate": False})]}
        )
        self.assertFalse(invoice_line.with_vat_prorate)
        self.assertEqual(4, len(invoice.line_ids))
        self.assertFalse(invoice.line_ids.filtered("vat_prorate"))
        tax_lines = invoice.line_ids.filtered(lambda r: r.tax_line_id == tax)
        self.assertEqual(2, len(tax_lines))
        self.assertAlmostEqual(
            tax_lines.filtered(lambda r: r.account_type == "asset_current").debit,
            21.00,
        )
        self.assertAlmostEqual(
            tax_lines.filtered(lambda r: r.account_type == "liability_current").credit,
            21.00,
        )
        self.assertAlmostEqual(sum(invoice.line_ids.mapped("balance")), 0.00)

    def test_special_prorate_intra_community_tax_multiple_lines(self):
        self.env.company.vat_prorate_ids[0].write(
            {
                "type": "special",
                "vat_prorate": 40,
                "special_vat_prorate_default": True,
            }
        )
        # 21% EU S (Services) tax
        tax = self.env.ref(
            f"account.{self.env.company.id}_account_tax_template_p_iva21_sp_in"
        )
        invoice = self.init_invoice(
            "in_invoice",
            amounts=[100, 200],
            taxes=[tax],
            invoice_date=date(2026, 1, 1),
        )
        invoice_lines = invoice.invoice_line_ids
        self.assertEqual(2, len(invoice_lines))
        # Both invoice lines with special VAT prorate
        self.assertTrue(all(invoice_lines.mapped("with_vat_prorate")))
        self.assertEqual(1, len(invoice.line_ids.filtered("vat_prorate")))
        self.assertAlmostEqual(invoice.line_ids.filtered("vat_prorate").debit, 37.80)
        # Disable special VAT prorate on the first invoice line
        invoice.write(
            {
                "invoice_line_ids": [
                    (1, invoice_lines[0].id, {"with_vat_prorate": False})
                ]
            }
        )
        self.assertFalse(invoice_lines[0].with_vat_prorate)
        self.assertTrue(invoice_lines[1].with_vat_prorate)
        self.assertEqual(1, len(invoice.line_ids.filtered("vat_prorate")))
        self.assertAlmostEqual(invoice.line_ids.filtered("vat_prorate").debit, 25.20)
        # Disable special VAT prorate on the second invoice line
        invoice.write(
            {
                "invoice_line_ids": [
                    (1, invoice_lines[1].id, {"with_vat_prorate": False})
                ]
            }
        )
        self.assertFalse(any(invoice_lines.mapped("with_vat_prorate")))
        self.assertFalse(invoice.line_ids.filtered("vat_prorate"))
        tax_lines = invoice.line_ids.filtered(lambda r: r.tax_line_id == tax)
        self.assertEqual(2, len(tax_lines))
        self.assertAlmostEqual(
            tax_lines.filtered(lambda r: r.account_type == "asset_current").debit,
            63.00,
        )
        self.assertAlmostEqual(
            tax_lines.filtered(lambda r: r.account_type == "liability_current").credit,
            63.00,
        )
        self.assertAlmostEqual(sum(invoice.line_ids.mapped("balance")), 0.00)

    def _tax(self, name):
        return self.env.ref(
            f"account.{self.env.company.id}_account_tax_template_{name}"
        )

    def _create_bill(self, lines, move_type="in_invoice", invoice_date="2019-01-01"):
        """Vendor bill with one line per (price, tax, account) given."""
        return self.env["account.move"].create(
            {
                "move_type": move_type,
                "partner_id": self.partner_a.id,
                "invoice_date": invoice_date,
                "date": invoice_date,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": f"Line {price}",
                            "price_unit": price,
                            "tax_ids": [Command.set(tax.ids)],
                            "account_id": (
                                account or self.company_data["default_account_expense"]
                            ).id,
                        }
                    )
                    for price, tax, account in lines
                ],
            }
        )

    def _tax_lines(self, move):
        return move.line_ids.filtered("tax_line_id").sorted(
            lambda line: (line.vat_prorate, line.account_id.code, line.balance)
        )

    def test_prorate_on_journal_item_edition(self):
        """The journal items list saves each line on its own: the tax lines that
        Odoo core computes again keep the prorate."""
        expense = self.company_data["default_account_expense"]
        other_expense = self.copy_account(expense)
        tax = self._tax("p_iva21_bc")
        account_472 = tax.invoice_repartition_line_ids.account_id
        bill = self._create_bill([(100, tax, expense)])
        expense_line = bill.invoice_line_ids
        expense_line.write({"analytic_distribution": {self.analytic_account.id: 100}})
        self.assertRecordValues(
            self._tax_lines(bill),
            [
                {"account_id": account_472.id, "balance": 4.2, "vat_prorate": False},
                {"account_id": expense.id, "balance": 16.8, "vat_prorate": True},
            ],
        )
        self.assertEqual(
            bill.line_ids.filtered("vat_prorate").analytic_distribution,
            {str(self.analytic_account.id): 100},
        )
        expense_line.write({"account_id": other_expense.id})
        self.assertRecordValues(
            self._tax_lines(bill),
            [
                {"account_id": account_472.id, "balance": 4.2, "vat_prorate": False},
                {"account_id": other_expense.id, "balance": 16.8, "vat_prorate": True},
            ],
        )
        bill.action_post()
        tax_info = bill._get_aeat_tax_info()[tax]
        self.assertAlmostEqual(tax_info["deductible_amount"], 4.2)

    def test_prorate_on_bill_lines_write(self):
        """Lines written, added or removed on their own keep the prorate."""
        expense = self.company_data["default_account_expense"]
        tax = self._tax("p_iva21_bc")
        bill = self._create_bill([(100, tax, expense)])
        bill.invoice_line_ids.write({"price_unit": 200})
        self.assertRecordValues(
            self._tax_lines(bill),
            [
                {"balance": 8.4, "vat_prorate": False},
                {"balance": 33.6, "vat_prorate": True},
            ],
        )
        new_line = self.env["account.move.line"].create(
            {
                "move_id": bill.id,
                "name": "Line 300",
                "price_unit": 300,
                "tax_ids": [Command.set(tax.ids)],
                "account_id": expense.id,
            }
        )
        self.assertRecordValues(
            self._tax_lines(bill),
            [
                {"balance": 21, "vat_prorate": False},
                {"balance": 84, "vat_prorate": True},
            ],
        )
        new_line.unlink()
        self.assertRecordValues(
            self._tax_lines(bill),
            [
                {"balance": 8.4, "vat_prorate": False},
                {"balance": 33.6, "vat_prorate": True},
            ],
        )
        self.assertAlmostEqual(bill.amount_total, 242)

    def test_prorate_round_globally(self):
        """With the taxes rounded globally, the quota rounded line by line may be
        a cent off: the prorate must split the quota of Odoo core and keep the move
        balanced when a line is edited."""
        self.env.company.tax_calculation_rounding_method = "round_globally"
        tax = self.env.ref(
            f"account.{self.env.company.id}_account_tax_template_p_iva21_sc"
        )
        bill = self.init_invoice(
            "in_invoice",
            invoice_date=date(2026, 1, 1),
            amounts=[18.69, 21.42, 81.32, 18.85, 14.85, 14.85],
            taxes=tax,
        )
        with Form(bill) as bill_form, bill_form.invoice_line_ids.edit(0) as line:
            # 169.89 x 21 % = 35.68 rounded globally, 35.69 line by line
            line.price_unit = 18.60
        tax_lines = bill.line_ids.filtered(lambda line: line.tax_line_id == tax)
        self.assertAlmostEqual(sum(tax_lines.mapped("balance")), 35.68)
        self.assertTrue(tax_lines.filtered("vat_prorate"))
        self.assertAlmostEqual(sum(bill.line_ids.mapped("balance")), 0)
        bill.action_post()

    def test_prorate_on_edi_import(self):
        """The documents imported (UBL, Factur-X, OCR) fill the bill inside
        ``_get_edi_creation``, where Odoo core computes the tax lines at the end."""
        expense = self.company_data["default_account_expense"]
        tax = self._tax("p_iva21_bc")
        bill = self.env["account.move"].create({"move_type": "in_invoice"})
        with bill._get_edi_creation() as bill:
            bill.partner_id = self.partner_a
            bill.invoice_date = date(2019, 1, 1)
            bill.invoice_line_ids = [
                Command.create(
                    {
                        "name": "Imported line",
                        "price_unit": 100,
                        "tax_ids": [Command.set(tax.ids)],
                        "account_id": expense.id,
                    }
                )
            ]
        self.assertRecordValues(
            self._tax_lines(bill),
            [
                {"balance": 4.2, "vat_prorate": False},
                {"balance": 16.8, "vat_prorate": True},
            ],
        )

    def test_prorate_reset_to_draft(self):
        tax = self._tax("p_iva21_bc")
        invoice = self._create_bill([(100, tax, None)])
        invoice.action_post()
        invoice.button_draft()
        invoice.action_post()
        self.assertRecordValues(
            self._tax_lines(invoice),
            [
                {"balance": 4.2, "vat_prorate": False},
                {"balance": 16.8, "vat_prorate": True},
            ],
        )

    def test_no_prorate_in_journal_entry(self):
        """Writing a journal entry with a purchase tax doesn't add prorate lines."""
        tax = self._tax("p_iva21_bc")
        expense = self.company_data["default_account_expense"]
        entry = self.env["account.move"].create(
            {
                "move_type": "entry",
                "date": "2019-01-01",
                "line_ids": [
                    Command.create(
                        {
                            "name": "Expense",
                            "account_id": expense.id,
                            "balance": 100,
                            "tax_ids": [Command.set(tax.ids)],
                        }
                    ),
                    Command.create(
                        {
                            "name": "Counterpart",
                            "account_id": self.company_data[
                                "default_account_payable"
                            ].id,
                            "balance": -121,
                        }
                    ),
                ],
            }
        )
        lines = entry.line_ids
        self.assertEqual(len(lines.filtered("tax_line_id")), 1)
        entry.date = "2019-01-02"
        self.assertEqual(entry.line_ids, lines)
        self.assertFalse(entry.line_ids.filtered("vat_prorate"))
