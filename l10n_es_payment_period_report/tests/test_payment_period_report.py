# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date
from io import BytesIO

from freezegun import freeze_time
from openpyxl import load_workbook

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import Form
from odoo.tests.common import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestPaymentPeriodReport(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.bank_journal = cls.company_data["default_journal_bank"]
        cls.expense_account = cls.company_data["default_account_expense"]
        # A company without document layout gets the layout configurator first
        cls.company.external_report_layout_id = cls.env.ref(
            "web.external_layout_standard"
        )
        # Spanish chart of accounts codes in the scope of the report
        cls.payable_account = cls.env["account.account"].create(
            {
                "code": "400099",
                "name": "Suppliers",
                "account_type": "liability_payable",
                "reconcile": True,
            }
        )
        cls.partner_a.with_company(
            cls.company
        ).property_account_payable_id = cls.payable_account

    def _create_supplier_invoice(
        self,
        invoice_date,
        amount,
        move_type="in_invoice",
        account=None,
        date=None,
        date_due=None,
        payment_term=None,
        currency=None,
        company=None,
    ):
        company = company or self.company
        invoice = (
            self.env["account.move"]
            .with_company(company)
            .create(
                {
                    "move_type": move_type,
                    "partner_id": self.partner_a.id,
                    "invoice_date": invoice_date,
                    "invoice_date_due": date_due or invoice_date,
                    "invoice_payment_term_id": payment_term.id
                    if payment_term
                    else False,
                    "currency_id": (currency or company.currency_id).id,
                    "date": date or invoice_date,
                    "company_id": company.id,
                    "invoice_line_ids": [
                        Command.create(
                            {
                                "name": "Test line",
                                "quantity": 1,
                                "price_unit": amount,
                                "account_id": (account or self.expense_account).id,
                                "tax_ids": [Command.clear()],
                            }
                        )
                    ],
                }
            )
        )
        invoice.action_post()
        return invoice

    def _register_payment(self, invoices, payment_date, amount=None, **values):
        values.update(payment_date=payment_date, journal_id=self.bank_journal.id)
        if amount:
            values.update(amount=amount, payment_difference_handling="open")
        wizard = (
            self.env["account.payment.register"]
            .with_context(active_model="account.move", active_ids=invoices.ids)
            .create(values)
        )
        return wizard._create_payments()

    def _assign_credit_note(self, invoice, refund):
        refund_line = refund.line_ids.filtered(
            lambda line: line.account_id.account_type == "liability_payable"
        )
        invoice.js_assign_outstanding_line(refund_line.id)

    def _export_xlsx_rows(self, wizard):
        action = wizard.action_export_xlsx()
        content, report_type = self.env["ir.actions.report"]._render(
            action["report_name"], wizard.ids
        )
        self.assertEqual(report_type, "xlsx")
        sheet = load_workbook(BytesIO(content)).worksheets[0]
        return [list(row) for row in sheet.iter_rows(values_only=True)]

    def _get_row(self, rows, label):
        return next(row for row in rows if row[0] == label)

    def _open_wizard(self, method, **values):
        with Form(self.env["l10n.es.payment.period.report.wizard"]) as wizard_form:
            wizard_form.date_from = "2024-01-01"
            wizard_form.date_to = "2024-12-31"
            wizard_form.method = method
            for name, value in values.items():
                setattr(wizard_form, name, value)
        wizard = wizard_form.save()
        wizard.action_compute()
        return wizard

    def _get_paid(self, wizard):
        return sorted(
            wizard.line_ids.filtered(lambda line: line.line_type == "paid").mapped(
                lambda line: (line.move_id.id, line.amount, line.days)
            )
        )

    def test_normal_method(self):
        invoice_in_time = self._create_supplier_invoice("2024-01-01", 100)
        self._register_payment(invoice_in_time, "2024-01-21")
        invoice_late = self._create_supplier_invoice("2024-01-01", 200)
        self._register_payment(invoice_late, "2024-04-15")
        invoice_previous_year = self._create_supplier_invoice("2023-01-01", 300)
        self._register_payment(invoice_previous_year, "2023-02-01")
        # Instalments are weighted with their own days
        invoice_instalments = self._create_supplier_invoice("2024-01-01", 1000)
        self._register_payment(invoice_instalments, "2024-01-11", 500)
        self._register_payment(invoice_instalments, "2024-03-31", 500)
        # A credit note settles part of the invoice without being a payment, and
        # a payment on the last day of the legal period is not within it
        invoice_refunded = self._create_supplier_invoice("2024-06-01", 300)
        refund = self._create_supplier_invoice("2024-06-10", 100, "in_refund")
        self._assign_credit_note(invoice_refunded, refund)
        self._register_payment(invoice_refunded, "2024-07-01")
        # Pending at the end of the period although it is paid afterwards
        invoice_pending = self._create_supplier_invoice("2024-11-30", 400)
        self._register_payment(invoice_pending, "2025-01-10")

        wizard = self._open_wizard("normal")

        self.assertEqual(
            self._get_paid(wizard),
            sorted(
                [
                    (invoice_in_time.id, 100, 20),
                    (invoice_late.id, 200, 105),
                    (invoice_instalments.id, 500, 10),
                    (invoice_instalments.id, 500, 90),
                    (invoice_refunded.id, 200, 30),
                ]
            ),
        )
        pending = wizard.line_ids.filtered(lambda line: line.line_type == "pending")
        self.assertEqual(pending.move_id, invoice_pending)
        self.assertEqual(pending.amount, 400)
        self.assertEqual(pending.days, 31)
        self.assertFalse(pending.payment_date)
        self.assertEqual(wizard.total_amount_paid, 1500)
        self.assertEqual(wizard.total_amount_pending, 400)
        paid_weighted = 100 * 20 + 200 * 105 + 500 * 10 + 500 * 90 + 200 * 30
        self.assertAlmostEqual(wizard.paid_operations_ratio, paid_weighted / 1500)
        self.assertAlmostEqual(wizard.pending_operations_ratio, 31)
        self.assertAlmostEqual(
            wizard.average_payment_period, (paid_weighted + 400 * 31) / 1900
        )
        self.assertEqual(wizard.legal_payment_days, 30)
        self.assertEqual(wizard.total_amount_paid_within, 600)
        self.assertAlmostEqual(wizard.amount_within_percent, 600 / 1500 * 100)
        # The invoice paid in instalments has one payment out of the legal period
        self.assertEqual(wizard.invoice_count, 4)
        self.assertEqual(wizard.invoice_count_within, 1)
        self.assertAlmostEqual(wizard.invoice_within_percent, 25)
        self.assertEqual(
            wizard.get_report_file_name(),
            "payment_period_report_2024-01-01_2024-12-31",
        )
        self.assertEqual(wizard.action_view_lines()["res_model"], wizard.line_ids._name)
        # Exporting after changing a parameter computes the report again
        wizard.legal_payment_days = 31
        rows = self._export_xlsx_rows(wizard)
        self.assertEqual(wizard.total_amount_paid_within, 800)
        self.assertEqual(wizard.invoice_count_within, 2)
        pmp_row = self._get_row(rows, "Average payment period to suppliers (days)")
        self.assertAlmostEqual(pmp_row[6], wizard.average_payment_period)
        self.assertEqual(self._get_row(rows, "Monetary volume")[6], 800)
        self.assertEqual(self._get_row(rows, "Total payments pending")[6], 400)
        detail = [row for row in rows if row[9] in ("Yes", "No")]
        self.assertEqual(len(detail), 6)
        self.assertIn(
            ["Pending payment", invoice_pending.name, ""], [row[:3] for row in detail]
        )

    def test_agreed_terms(self):
        # Agreed 45 days: paid in 40 days, within the agreed period
        invoice_45 = self._create_supplier_invoice(
            "2024-01-01", 100, date_due="2024-02-15"
        )
        self._register_payment(invoice_45, "2024-02-10")
        # Agreed 90 days, limited to 60: paid in 59 days, within the legal period
        invoice_90 = self._create_supplier_invoice(
            "2024-01-01", 200, date_due="2024-03-31"
        )
        self._register_payment(invoice_90, "2024-02-29")
        # Agreed 90 days, limited to 60: paid in 60 days, out of the legal period
        invoice_90_late = self._create_supplier_invoice(
            "2024-01-01", 300, date_due="2024-03-31"
        )
        self._register_payment(invoice_90_late, "2024-03-01")
        # No agreed period: the legal payment days apply
        invoice_cash = self._create_supplier_invoice("2024-01-01", 400)
        self._register_payment(invoice_cash, "2024-02-05")

        wizard = self._open_wizard("normal", use_agreed_terms=True)

        legal_days = {
            line.move_id: (line.legal_days, line.within_legal_period)
            for line in wizard.line_ids
        }
        self.assertEqual(
            legal_days,
            {
                invoice_45: (45, True),
                invoice_90: (60, True),
                invoice_90_late: (60, False),
                invoice_cash: (30, False),
            },
        )
        self.assertEqual(wizard.total_amount_paid_within, 300)
        self.assertEqual(wizard.invoice_count_within, 2)
        # Without agreed terms every invoice takes the legal payment days
        wizard.use_agreed_terms = False
        wizard.action_compute()
        self.assertEqual(set(wizard.line_ids.mapped("legal_days")), {30})
        self.assertFalse(wizard.invoice_count_within)

    def test_agreed_terms_instalments(self):
        payment_term = self.env["account.payment.term"].create(
            {
                "name": "30/60 days",
                "line_ids": [
                    Command.create(
                        {"value": "percent", "value_amount": 50.0, "nb_days": 30}
                    ),
                    Command.create(
                        {"value": "percent", "value_amount": 50.0, "nb_days": 60}
                    ),
                ],
            }
        )
        invoice = self._create_supplier_invoice(
            "2024-01-01", 1000, payment_term=payment_term
        )
        self.assertEqual(invoice.invoice_date_due.isoformat(), "2024-03-01")
        # Each payment settles the instalment that falls due first
        self._register_payment(invoice, "2024-02-05", 500)
        self._register_payment(invoice, "2024-02-20", 500)

        wizard = self._open_wizard("normal", use_agreed_terms=True)

        # The first instalment is checked against its own 30 days, not against
        # the 60 days of the last one
        self.assertEqual(
            sorted(
                wizard.line_ids.mapped(
                    lambda line: (line.days, line.legal_days, line.within_legal_period)
                )
            ),
            [(35, 30, False), (50, 60, True)],
        )
        self.assertEqual(wizard.total_amount_paid_within, 500)
        self.assertEqual(wizard.invoice_count, 1)
        self.assertFalse(wizard.invoice_count_within)

    def test_pending_invoice_posted_after_period(self):
        invoice = self._create_supplier_invoice("2024-12-20", 100, date="2025-01-05")
        self.assertEqual(invoice.date.isoformat(), "2025-01-05")
        wizard = self._open_wizard("normal")
        self.assertEqual(wizard.line_ids.move_id, invoice)
        self.assertEqual(wizard.line_ids.line_type, "pending")
        self.assertEqual(wizard.line_ids.days, 11)
        # Viewing the detail after changing a parameter computes it again
        wizard.date_start_type = "date"
        wizard.action_view_lines()
        self.assertFalse(wizard.line_ids)

    def test_other_active_company(self):
        # Account codes depend on the company, and the report reads the ones of
        # the selected company whatever the active one is
        invoice = self._create_supplier_invoice("2024-01-01", 100)
        self._register_payment(invoice, "2024-01-21")
        company_2 = self.setup_other_company()["company"]
        wizard = (
            self.env["l10n.es.payment.period.report.wizard"]
            .with_context(allowed_company_ids=(company_2 + self.company).ids)
            .create(
                {
                    "company_id": self.company.id,
                    "date_from": "2024-01-01",
                    "date_to": "2024-12-31",
                }
            )
        )
        self.assertEqual(wizard.env.company, company_2)
        wizard.action_compute()
        self.assertEqual(wizard.line_ids.move_id, invoice)
        self.assertEqual(wizard.total_amount_paid, 100)

    def test_branch(self):
        branch = self.env["res.company"].create(
            {"name": "Branch", "parent_id": self.company.id}
        )
        self.env.user.company_ids |= branch
        self.env = self.env(
            context=dict(
                self.env.context, allowed_company_ids=(self.company + branch).ids
            )
        )
        self.partner_a.with_company(
            branch
        ).property_account_payable_id = self.payable_account
        invoice = self._create_supplier_invoice("2024-01-01", 100, company=branch)
        self.assertEqual(invoice.company_id, branch)
        wizard = self._open_wizard("normal")
        self.assertEqual(wizard.line_ids.move_id, invoice)
        self.assertEqual(wizard.total_amount_pending, 100)

    def test_exchange_difference(self):
        # The company pays less than booked because the rate changed: the
        # exchange difference settles the rest of the invoice, it is not paid
        currency = self.setup_other_currency(
            "EUR", rates=[("2024-01-01", 2.0), ("2024-02-01", 2.5)]
        )
        invoice = self._create_supplier_invoice("2024-01-01", 200, currency=currency)
        payment = self._register_payment(invoice, "2024-02-10")
        self.assertEqual(invoice.payment_state, "paid")

        wizard = self._open_wizard("normal")

        self.assertEqual(
            wizard.line_ids.mapped(lambda line: (line.line_type, line.amount)),
            [("paid", 80)],
        )
        self.assertEqual(wizard.line_ids.payment_move_id, payment.move_id)
        self.assertEqual(wizard.total_amount_paid, 80)
        self.assertFalse(wizard.total_amount_pending)

    def test_early_payment_discount(self):
        # The discount settles part of the invoice in the payment entry itself:
        # it reduces the operation instead of being paid
        payment_term = self.env["account.payment.term"].create(
            {
                "name": "2% 10 days, net 30",
                "early_discount": True,
                "discount_percentage": 2.0,
                "discount_days": 10,
                "line_ids": [
                    Command.create(
                        {"value": "percent", "value_amount": 100.0, "nb_days": 30}
                    )
                ],
            }
        )
        invoice = self._create_supplier_invoice(
            "2024-01-01", 1000, payment_term=payment_term
        )
        invoice_late = self._create_supplier_invoice(
            "2024-01-01", 1000, payment_term=payment_term
        )
        invoice_no_term = self._create_supplier_invoice("2024-01-01", 500)
        payment = self._register_payment(
            invoice + invoice_no_term, "2024-01-08", group_payment=True
        )
        self.assertEqual(payment.amount, 1480)
        self.assertEqual(invoice.payment_state, "paid")
        # Paid after the discount date, so without discount
        self._register_payment(invoice_late, "2024-01-20")

        wizard = self._open_wizard("normal")

        self.assertEqual(
            self._get_paid(wizard),
            sorted(
                [
                    (invoice.id, 980, 7),
                    (invoice_late.id, 1000, 19),
                    (invoice_no_term.id, 500, 7),
                ]
            ),
        )
        self.assertEqual(wizard.total_amount_paid, 2480)
        self.assertFalse(wizard.total_amount_pending)

    @freeze_time("2025-03-15")
    def test_default_dates(self):
        wizard = self.env["l10n.es.payment.period.report.wizard"].create({})
        self.assertEqual(wizard.date_from, date(2024, 1, 1))
        self.assertEqual(wizard.date_to, date(2024, 12, 31))
        self.assertEqual(wizard.legal_payment_days, 30)

    def test_parameters_check(self):
        wizard_model = self.env["l10n.es.payment.period.report.wizard"]
        with self.assertRaises(ValidationError):
            wizard_model.create({"legal_payment_days": 61})
        with self.assertRaises(ValidationError):
            wizard_model.create({"date_from": "2024-12-31", "date_to": "2024-01-01"})

    def test_abbreviated_method(self):
        account_model = self.env["account.account"]
        purchase = account_model.create(
            {"code": "600099", "name": "Purchases", "account_type": "expense"}
        )
        service = account_model.create(
            {"code": "621099", "name": "Leases", "account_type": "expense"}
        )
        invoice_previous_year = self._create_supplier_invoice(
            "2023-12-01", 1000, account=purchase
        )
        self._register_payment(invoice_previous_year, "2024-01-20")
        invoice_purchase = self._create_supplier_invoice(
            "2024-03-01", 2000, account=purchase
        )
        self._register_payment(invoice_purchase, "2024-04-01")
        self._create_supplier_invoice("2024-05-01", 1000, account=service)

        wizard = self._open_wizard("abbreviated")

        self.assertEqual(wizard.computed_method, "abbreviated")
        self.assertFalse(wizard.line_ids)
        self.assertEqual(wizard.creditor_opening_balance, 1000)
        self.assertEqual(wizard.creditor_closing_balance, 1000)
        self.assertEqual(wizard.creditor_average_balance, 1000)
        self.assertEqual(wizard.net_purchases, 2000)
        self.assertEqual(wizard.external_services, 1000)
        self.assertAlmostEqual(wizard.average_payment_period, 1000 / 3000 * 365)
        rows = self._export_xlsx_rows(wizard)
        pmp_row = self._get_row(rows, "Average payment period to suppliers (days)")
        self.assertAlmostEqual(pmp_row[1], 1000 / 3000 * 365)
        self.assertEqual(self._get_row(rows, "Net purchases")[1], 2000)
        # Switching the method clears the figures of the other one
        wizard.method = "normal"
        wizard.action_compute()
        self.assertEqual(wizard.computed_method, "normal")
        self.assertFalse(wizard.creditor_average_balance)
        self.assertEqual(wizard.total_amount_paid, 3000)
