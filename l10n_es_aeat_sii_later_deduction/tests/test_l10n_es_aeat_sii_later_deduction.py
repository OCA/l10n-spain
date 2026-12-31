# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from freezegun import freeze_time

from odoo import exceptions

from odoo.addons.l10n_es_aeat_sii_oca.tests.test_l10n_es_aeat_sii import (
    TestL10nEsAeatSiiBase,
)


class TestL10nEsAeatSiiLaterDeduction(TestL10nEsAeatSiiBase):
    @classmethod
    def _create_invoice(cls, move_type):
        invoice = super()._create_invoice(move_type)
        if move_type in ("in_invoice", "in_refund") and not invoice.ref:
            invoice.ref = "SUP-TEST"
        return invoice

    @freeze_time("2026-12-15")
    def test_purchase_deferred_first_send_uses_send_date_without_registration(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2025-10-09",
                "date": "2025-11-30",
                "sii_account_registration_date": False,
            }
        )
        # Both dates of the record share the same source, so a purchase
        # entered today can't declare the period of an already closed month.
        with self.assertRaises(exceptions.ValidationError):
            invoice.write(
                {
                    "sii_deducir_en_periodo_posterior": True,
                    "sii_ejercicio_deduccion": "2025",
                    "sii_periodo_deduccion": "12",
                }
            )
        invoice.write(
            {
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2027",
                "sii_periodo_deduccion": "01",
            }
        )
        self.assertFalse(invoice._is_sii_deduction_choice_allowed("2025", "12"))
        self.assertFalse(invoice._is_sii_deduction_choice_allowed("2026", "12"))
        self.assertTrue(invoice._is_sii_deduction_choice_allowed("2027", "01"))
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2026, "Periodo": "12"},
        )
        self.assertEqual(
            payload["FacturaRecibida"]["FechaRegContable"],
            "15-12-2026",
        )
        self.assertEqual(payload["FacturaRecibida"]["EjercicioDeduccion"], "2027")
        self.assertEqual(payload["FacturaRecibida"]["PeriodoDeduccion"], "01")

    def test_purchase_deferred_uses_registration_date_over_send_date(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2026-11-10",
                "date": "2026-11-30",
                "sii_account_registration_date": "2026-11-17",
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2026",
                "sii_periodo_deduccion": "12",
            }
        )
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2026, "Periodo": "11"},
        )
        self.assertEqual(
            payload["FacturaRecibida"]["FechaRegContable"],
            "17-11-2026",
        )

    def test_no_mark_keeps_base_period_on_sent_purchase(self):
        """Without the mark the module does not touch the base period.

        A sent purchase whose stored period differs from the accounting
        date keeps the base result, on a first send and on a modification.
        """
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2020-11-10",
                "date": "2020-05-31",
                "sii_account_registration_date": "2020-11-17",
            }
        )
        self.assertFalse(invoice.sii_deducir_en_periodo_posterior)
        self.assertEqual(
            invoice._get_sii_incoming_liquidation_period(),
            (2020, "05"),
        )
        invoice.write(
            {
                "aeat_state": "sent",
                "aeat_content_sent": json.dumps(
                    {"PeriodoLiquidacion": {"Ejercicio": 2020, "Periodo": "11"}}
                ),
            }
        )
        self.assertEqual(
            invoice._get_sii_incoming_liquidation_period(),
            (2020, "05"),
        )
        self.assertEqual(
            invoice._get_sii_incoming_liquidation_period(cancel=True),
            (2020, "05"),
        )
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "05"},
        )
        self.assertNotIn("ADeducirEnPeriodoPosterior", payload["FacturaRecibida"])

    def test_deferred_purchase_keeps_sent_period_on_modification(self):
        """With the mark, a modification or a cancellation reuses the period sent."""
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2020-10-15",
                "date": "2020-05-31",
                "sii_account_registration_date": "2020-11-17",
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2020",
                "sii_periodo_deduccion": "12",
            }
        )
        invoice.write(
            {
                "aeat_state": "sent",
                "aeat_content_sent": json.dumps(
                    {"PeriodoLiquidacion": {"Ejercicio": 2020, "Periodo": "11"}}
                ),
            }
        )
        self.assertEqual(
            invoice._get_sii_incoming_liquidation_period(),
            (2020, "11"),
        )
        self.assertEqual(
            invoice._get_sii_incoming_liquidation_period(cancel=True),
            (2020, "11"),
        )

    def test_purchase_liquidation_period_uses_accounting_date_unless_deferred(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2020-10-15",
                "sii_account_registration_date": "2020-11-17",
            }
        )
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "10"},
        )
        self.assertNotIn("ADeducirEnPeriodoPosterior", payload["FacturaRecibida"])
        invoice.write(
            {
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2020",
                "sii_periodo_deduccion": "12",
            }
        )
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "11"},
        )
        self.assertEqual(
            payload["FacturaRecibida"]["PeriodoDeduccion"],
            "12",
        )

    def test_purchase_later_deduction_period(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2020-11-10",
                "sii_account_registration_date": "2020-11-17",
            }
        )
        bounds = invoice.sii_deduction_period_bounds
        self.assertEqual(bounds["years"], ["2020", "2021", "2022", "2023", "2024"])
        self.assertEqual(bounds["periods_same_year"], ["12"])
        self.assertEqual(invoice.sii_deduction_year_whitelist, bounds["years"])
        self.assertEqual(
            invoice.sii_deduction_period_whitelist, bounds["periods_other_year"]
        )
        with self.assertRaises(exceptions.ValidationError):
            invoice.write({"sii_deducir_en_periodo_posterior": True})
        with self.assertRaises(exceptions.ValidationError):
            invoice.write(
                {
                    "sii_ejercicio_deduccion": "2020",
                    "sii_periodo_deduccion": "12",
                }
            )
        with self.assertRaises(exceptions.ValidationError):
            invoice.write(
                {
                    "sii_deducir_en_periodo_posterior": True,
                    "sii_ejercicio_deduccion": "2020",
                    "sii_periodo_deduccion": "11",
                }
            )
        invoice.write(
            {
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2020",
                "sii_periodo_deduccion": "12",
            }
        )
        self.assertEqual(invoice.sii_deduction_period_whitelist, ["12"])
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "11"},
        )
        factura = payload["FacturaRecibida"]
        self.assertEqual(factura["ADeducirEnPeriodoPosterior"], "S")
        self.assertEqual(factura["EjercicioDeduccion"], "2020")
        self.assertEqual(factura["PeriodoDeduccion"], "12")

    def test_purchase_deduction_last_year_limits_the_period(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2025-02-01",
                "sii_account_registration_date": "2025-02-20",
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2025",
                "sii_periodo_deduccion": "03",
            }
        )
        bounds = invoice.sii_deduction_period_bounds
        self.assertEqual(bounds["years"], ["2025", "2026", "2027", "2028", "2029"])
        # Four years from 01/02/2025 end on 01/02/2029: February is the last
        # period that starts inside the term.
        self.assertEqual(bounds["periods_by_year"]["2029"], ["01", "02"])
        self.assertEqual(
            invoice.sii_deduction_period_whitelist,
            bounds["periods_by_year"]["2025"],
        )
        invoice.write(
            {"sii_ejercicio_deduccion": "2029", "sii_periodo_deduccion": "01"}
        )
        self.assertEqual(invoice.sii_deduction_period_whitelist, ["01", "02"])
        with self.assertRaises(exceptions.ValidationError):
            invoice.write({"sii_periodo_deduccion": "03"})
        invoice.write({"sii_periodo_deduccion": "02"})
        self.assertEqual(invoice.sii_periodo_deduccion, "02")

    def test_purchase_deduction_year_window(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "invoice_date": "2018-06-01",
                "sii_account_registration_date": "2020-11-17",
            }
        )
        self.assertEqual(
            invoice.sii_deduction_period_bounds["years"],
            ["2018", "2019", "2020", "2021", "2022"],
        )
        invoice.write(
            {
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2022",
                "sii_periodo_deduccion": "01",
            }
        )
        self.assertEqual(
            invoice.sii_deduction_period_bounds["years"],
            ["2020", "2021", "2022"],
        )
        with self.assertRaises(exceptions.ValidationError):
            invoice.write(
                {
                    "sii_ejercicio_deduccion": "2023",
                    "sii_periodo_deduccion": "01",
                }
            )
        closed = self._create_invoice("in_invoice")
        closed.write(
            {
                "invoice_date": "2020-08-01",
                "sii_account_registration_date": "2020-12-17",
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2021",
                "sii_periodo_deduccion": "01",
            }
        )
        self.assertEqual(
            closed.sii_deduction_period_bounds["years"],
            ["2021", "2022", "2023", "2024"],
        )
        company = closed.company_id
        previous_period = company.sii_period
        company.sii_period = "quarterly"
        try:
            closed.sii_account_registration_date = "2020-08-15"
            self.assertEqual(
                closed.sii_deduction_period_bounds["periods_same_year"],
                ["4T"],
            )
            closed.sii_account_registration_date = "2020-11-17"
            bounds = closed.sii_deduction_period_bounds
            self.assertEqual(bounds["periods_same_year"], [])
            self.assertEqual(bounds["years"][0], "2021")
        finally:
            company.sii_period = previous_period

    def test_purchase_sent_period_keeps_liquidation_and_drops_deduction(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "sii_account_registration_date": "2020-11-17",
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2020",
                "sii_periodo_deduccion": "12",
            }
        )
        invoice.write(
            {
                "aeat_state": "sent",
                "aeat_content_sent": json.dumps(
                    {
                        "PeriodoLiquidacion": {"Ejercicio": 2020, "Periodo": "10"},
                        "FacturaRecibida": {
                            "ADeducirEnPeriodoPosterior": "S",
                            "EjercicioDeduccion": "2020",
                            "PeriodoDeduccion": "12",
                        },
                    }
                ),
            }
        )
        self.assertEqual(invoice._get_sii_send_group_key(cancel=False)[3], "A1")
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "10"},
        )
        self.assertEqual(
            payload["FacturaRecibida"]["PeriodoDeduccion"],
            "12",
        )
        invoice.write(
            {
                "sii_ejercicio_deduccion": "2021",
                "sii_periodo_deduccion": "01",
            }
        )
        self.assertEqual(invoice.aeat_state, "sent_modified")
        self.assertEqual(invoice._get_sii_send_group_key(cancel=False)[3], "A1")
        payload = invoice._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "10"},
        )
        self.assertEqual(payload["FacturaRecibida"]["ADeducirEnPeriodoPosterior"], "S")
        self.assertEqual(payload["FacturaRecibida"]["EjercicioDeduccion"], "2021")
        self.assertEqual(payload["FacturaRecibida"]["PeriodoDeduccion"], "01")
        self.assertFalse(invoice.reversal_move_ids)
        invoice.write(
            {
                "sii_deducir_en_periodo_posterior": False,
                "sii_ejercicio_deduccion": False,
                "sii_periodo_deduccion": False,
            }
        )
        payload = invoice._get_aeat_invoice_dict()
        factura = payload["FacturaRecibida"]
        self.assertEqual(invoice.aeat_state, "sent_modified")
        self.assertEqual(invoice._get_sii_send_group_key(cancel=False)[3], "A1")
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "10"},
        )
        self.assertNotIn("ADeducirEnPeriodoPosterior", factura)
        self.assertNotIn("EjercicioDeduccion", factura)
        self.assertNotIn("PeriodoDeduccion", factura)

    def test_purchase_deduction_blocked_in_closed_tax_period(self):
        invoice = self._create_invoice("in_invoice")
        invoice.write(
            {
                "sii_account_registration_date": "2020-11-17",
                "aeat_state": "sent",
                "aeat_content_sent": json.dumps(
                    {"PeriodoLiquidacion": {"Ejercicio": 2020, "Periodo": "11"}}
                ),
            }
        )
        company = invoice.company_id
        previous_lock = company.tax_lock_date
        deduction = {
            "sii_deducir_en_periodo_posterior": True,
            "sii_ejercicio_deduccion": "2020",
            "sii_periodo_deduccion": "12",
        }
        company.tax_lock_date = "2020-11-30"
        try:
            with self.assertRaises(exceptions.UserError):
                invoice.write(deduction)
            self.assertFalse(invoice.sii_deducir_en_periodo_posterior)
            self.assertEqual(invoice.aeat_state, "sent")
        finally:
            company.tax_lock_date = previous_lock
        invoice.write(deduction)
        self.assertEqual(invoice.aeat_state, "sent_modified")
        self.assertEqual(
            invoice._get_aeat_invoice_dict()["PeriodoLiquidacion"],
            {"Ejercicio": 2020, "Periodo": "11"},
        )

    def test_purchase_refund_of_open_later_deduction(self):
        origin = self._create_invoice("in_invoice")
        origin.write(
            {
                "ref": "ORIG-DED",
                "invoice_date": "2026-11-10",
                "sii_account_registration_date": "2026-11-17",
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2026",
                "sii_periodo_deduccion": "12",
            }
        )
        origin.action_post()
        refund = self._create_invoice("in_refund")
        refund.write(
            {
                "ref": "RECT-DED",
                "invoice_date": "2026-11-20",
                "sii_account_registration_date": "2026-11-20",
                "reversed_entry_id": origin.id,
            }
        )
        reversed_refund = origin._reverse_moves(
            [
                {
                    "ref": "RECT-AUTO",
                    "invoice_date": "2026-11-20",
                    "date": "2026-11-20",
                    "sii_account_registration_date": "2026-11-20",
                }
            ]
        )
        self.assertTrue(reversed_refund.sii_deducir_en_periodo_posterior)
        self.assertEqual(reversed_refund.sii_ejercicio_deduccion, "2026")
        self.assertEqual(reversed_refund.sii_periodo_deduccion, "12")
        refund._apply_open_later_deduction(origin)
        payload = refund._get_aeat_invoice_dict()
        self.assertEqual(
            payload["PeriodoLiquidacion"],
            {"Ejercicio": 2026, "Periodo": "11"},
        )
        factura = payload["FacturaRecibida"]
        self.assertEqual(factura["ADeducirEnPeriodoPosterior"], "S")
        self.assertEqual(factura["EjercicioDeduccion"], "2026")
        self.assertEqual(factura["PeriodoDeduccion"], "12")
        closed = self._create_invoice("in_refund")
        closed.write(
            {
                "ref": "RECT-NOW",
                "invoice_date": "2026-12-20",
                "sii_account_registration_date": "2026-12-20",
                "reversed_entry_id": origin.id,
            }
        )
        closed._apply_open_later_deduction(origin)
        self.assertFalse(closed.sii_ejercicio_deduccion)
        closed.write(
            {
                "sii_deducir_en_periodo_posterior": True,
                "sii_ejercicio_deduccion": "2027",
                "sii_periodo_deduccion": "01",
            }
        )
        closed_payload = closed._get_aeat_invoice_dict()
        self.assertEqual(closed_payload["PeriodoLiquidacion"]["Periodo"], "12")
        self.assertEqual(closed_payload["FacturaRecibida"]["PeriodoDeduccion"], "01")
