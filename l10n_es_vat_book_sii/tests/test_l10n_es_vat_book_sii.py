# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from calendar import monthrange

from odoo import Command

from odoo.addons.l10n_es_vat_book.tests.test_l10n_es_aeat_vat_book import (
    TestL10nEsAeatVatBookBase,
)


class TestL10nEsVatBookSii(TestL10nEsAeatVatBookBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.vat = "ES12345678Z"
        cls.purchase_tax = cls._get_taxes("P_IVA21_SC")
        cls.sale_tax = cls._get_taxes("S_IVA21S")
        cls.plain_purchase = cls._purchase("2026-11-05", "PLAIN")
        cls.deferred_january = cls._purchase(
            "2026-11-10",
            "JAN",
            deduction=("2027", "01"),
            registration="2026-11-10",
        )
        cls.deferred_december = cls._purchase(
            "2026-11-10",
            "DEC",
            deduction=("2026", "12"),
            registration="2026-11-10",
        )
        cls.january_refund = cls._refund(
            cls.deferred_january, "2026-12-15", "JAN-R", "2026-12-15"
        )
        cls.december_refund = cls._refund(
            cls.deferred_december, "2026-12-20", "DEC-R", "2026-12-20"
        )
        cls.sale = cls._sale("2026-11-13", "SALE")
        cls.company.sii_period = "quarterly"
        cls.deferred_quarter = cls._purchase(
            "2026-02-10",
            "Q2",
            deduction=("2026", "2T"),
            registration="2026-02-10",
        )
        cls.company.sii_period = "monthly"

    @classmethod
    def _invoice(cls, move_type, partner, journal, account, tax, day, ref):
        return (
            cls.env["account.move"]
            .with_company(cls.company)
            .create(
                {
                    "company_id": cls.company.id,
                    "partner_id": partner.id,
                    "move_type": move_type,
                    "journal_id": journal.id,
                    "invoice_date": day,
                    "date": day,
                    "ref": ref,
                    "invoice_line_ids": [
                        Command.create(
                            {
                                "name": ref,
                                "account_id": account.id,
                                "price_unit": 100,
                                "quantity": 1,
                                "tax_ids": [Command.set(tax.ids)],
                            }
                        )
                    ],
                }
            )
        )

    @classmethod
    def _purchase(cls, day, ref, deduction=None, registration=None):
        move = cls._invoice(
            "in_invoice",
            cls.supplier,
            cls.journal_purchase,
            cls.accounts["600000"],
            cls.purchase_tax,
            day,
            ref,
        )
        vals = {}
        if registration:
            vals["sii_account_registration_date"] = registration
        if deduction:
            year, period = deduction
            vals.update(
                {
                    "sii_deducir_en_periodo_posterior": True,
                    "sii_ejercicio_deduccion": year,
                    "sii_periodo_deduccion": period,
                }
            )
        if vals:
            move.write(vals)
        move.action_post()
        return move

    @classmethod
    def _sale(cls, day, ref):
        move = cls._invoice(
            "out_invoice",
            cls.customer,
            cls.journal_sale,
            cls.accounts["700000"],
            cls.sale_tax,
            day,
            ref,
        )
        move.action_post()
        return move

    @classmethod
    def _refund(cls, origin, day, ref, registration):
        refund = origin._reverse_moves(
            [
                {
                    "date": day,
                    "invoice_date": day,
                    "invoice_payment_term_id": False,
                    "ref": ref,
                    "sii_account_registration_date": registration,
                }
            ]
        )
        refund.action_post()
        return refund

    def _book(self, year, period):
        if period == "0A":
            date_start = f"{year}-01-01"
            date_end = f"{year}-12-31"
        elif period.endswith("T"):
            start_month = 1 + (int(period[0]) - 1) * 3
            end_month = start_month + 2
            date_start = f"{year}-{start_month:02d}-01"
            date_end = f"{year}-{end_month:02d}-{monthrange(year, end_month)[1]}"
        else:
            month = int(period)
            date_start = f"{year}-{month:02d}-01"
            date_end = f"{year}-{month:02d}-{monthrange(year, month)[1]}"
        book = self.env["l10n.es.vat.book"].create(
            {
                "name": f"Book {year} {period}",
                "company_id": self.company.id,
                "company_vat": "ES12345678Z",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": year,
                "period_type": period,
                "date_start": date_start,
                "date_end": date_end,
            }
        )
        book.button_calculate()
        return book

    def _moves(self, book, line_type):
        return book.line_ids.filtered(lambda line: line.line_type == line_type).move_id

    def test_received_deduction_period_replaces_accounting_date(self):
        november = self._book(2026, "11")
        december = self._book(2026, "12")
        january = self._book(2027, "01")
        year_2026 = self._book(2026, "0A")
        year_2027 = self._book(2027, "0A")

        self.assertIn(self.plain_purchase, self._moves(november, "received"))
        self.assertNotIn(self.deferred_january, self._moves(november, "received"))
        self.assertNotIn(self.deferred_december, self._moves(november, "received"))

        self.assertIn(self.deferred_december, self._moves(december, "received"))
        self.assertNotIn(self.deferred_january, self._moves(december, "received"))
        self.assertNotIn(self.plain_purchase, self._moves(december, "received"))

        received = self._moves(january, "received")
        self.assertIn(self.deferred_january, received)
        self.assertNotIn(self.plain_purchase, received)
        self.assertNotIn(self.deferred_december, received)
        line = january.received_line_ids.filtered(
            lambda item: item.move_id == self.deferred_january
        )
        self.assertEqual(len(line), 1)
        self.assertAlmostEqual(line.base_amount, 100)
        self.assertAlmostEqual(line.tax_line_ids.tax_amount, 21)
        self.assertTrue(line.sii_deducir_en_periodo_posterior)
        self.assertEqual(line.sii_ejercicio_deduccion, "2027")
        self.assertEqual(line.sii_periodo_deduccion, "01")
        plain = november.received_line_ids.filtered(
            lambda item: item.move_id == self.plain_purchase
        )
        self.assertFalse(plain.sii_deducir_en_periodo_posterior)
        self.assertFalse(plain.sii_ejercicio_deduccion)
        self.assertFalse(plain.sii_periodo_deduccion)

        self.assertIn(self.plain_purchase, self._moves(year_2026, "received"))
        self.assertIn(self.deferred_december, self._moves(year_2026, "received"))
        self.assertNotIn(self.deferred_january, self._moves(year_2026, "received"))
        self.assertIn(self.deferred_january, self._moves(year_2027, "received"))
        self.assertEqual(
            len(
                year_2027.received_line_ids.filtered(
                    lambda item: item.move_id == self.deferred_january
                )
            ),
            1,
        )

    def test_issued_invoice_stays_on_accounting_date(self):
        november = self._book(2026, "11")
        january = self._book(2027, "01")
        self.assertIn(self.sale, self._moves(november, "issued"))
        self.assertNotIn(self.sale, self._moves(january, "issued"))

    def test_quarter_deduction_follows_its_first_day(self):
        february = self._book(2026, "02")
        first_quarter = self._book(2026, "1T")
        second_quarter = self._book(2026, "2T")
        april = self._book(2026, "04")
        self.assertNotIn(self.deferred_quarter, self._moves(february, "received"))
        self.assertNotIn(self.deferred_quarter, self._moves(first_quarter, "received"))
        self.assertIn(self.deferred_quarter, self._moves(second_quarter, "received"))
        self.assertIn(self.deferred_quarter, self._moves(april, "received"))

    def test_refund_uses_its_own_deduction_period(self):
        december = self._book(2026, "12")
        january = self._book(2027, "01")
        self.assertFalse(self.december_refund.sii_deducir_en_periodo_posterior)
        self.assertIn(
            self.december_refund, self._moves(december, "rectification_received")
        )
        self.assertNotIn(
            self.december_refund, self._moves(january, "rectification_received")
        )
        self.assertTrue(self.january_refund.sii_deducir_en_periodo_posterior)
        self.assertEqual(self.january_refund.sii_periodo_deduccion, "01")
        self.assertNotIn(
            self.january_refund, self._moves(december, "rectification_received")
        )
        self.assertIn(
            self.january_refund, self._moves(january, "rectification_received")
        )
        line = january.rectification_received_line_ids.filtered(
            lambda item: item.move_id == self.january_refund
        )
        self.assertEqual(len(line), 1)
        self.assertAlmostEqual(line.base_amount, -100)
        self.assertAlmostEqual(line.tax_line_ids.tax_amount, -21)

    def test_received_report_separates_later_deduction(self):
        book = self._book(2026, "0A")
        current = book._received_report_lines(False).move_id
        later = book._received_report_lines(True)
        self.assertIn(self.plain_purchase, current)
        self.assertIn(self.december_refund, current)
        self.assertNotIn(self.deferred_december, current)
        self.assertNotIn(self.deferred_quarter, current)
        self.assertEqual(
            set(later.move_id),
            {self.deferred_december, self.deferred_quarter},
        )
        self.assertEqual(set(later.mapped("sii_ejercicio_deduccion")), {"2026"})
        self.assertEqual(set(later.mapped("sii_periodo_deduccion")), {"12", "2T"})
        self.assertEqual(
            set(book.received_later_line_ids.move_id),
            {self.deferred_december, self.deferred_quarter},
        )
        self.assertFalse(book.rectification_later_line_ids)
        current_base = sum(
            row["base_amount"] for row in book._received_report_tax_rows(False)
        )
        later_base = sum(
            row["base_amount"] for row in book._received_report_tax_rows(True)
        )
        total_base = sum(book.received_summary_ids.mapped("base_amount"))
        self.assertAlmostEqual(later_base, 200)
        self.assertAlmostEqual(current_base + later_base, total_base)
        self.assertAlmostEqual(
            sum(row["base_amount"] for row in book._received_report_total_rows()),
            total_base,
        )
        self.assertIn(
            "Total", [row["label"] for row in book._received_report_total_rows()]
        )
