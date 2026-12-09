# Copyright 2023 Tecnativa - Víctor Martínez
# Copyright 2023 Tecnativa - Pedro M. Baeza
# License AGPL-3 - See https://www.gnu.org/licenses/agpl-3.0


from odoo import Command, exceptions

from odoo.addons.l10n_es_aeat_mod303.tests.test_l10n_es_aeat_mod303 import (
    TestL10nEsAeatMod303Base,
)


class TestL10nEsAeatMod303VatProrate(TestL10nEsAeatMod303Base):
    taxes_sale = {
        # tax code: (base, tax_amount)
        "S_IVA21B": (1000, 210),
    }
    taxes_purchase = {
        # tax code: (base, tax_amount)
        "P_IVA21_BC": (500, 105),
    }

    def test_model_303_without_prorate(self):
        self._invoice_sale_create("2024-01-01")
        self._invoice_purchase_create("2024-01-01")
        self.model303.button_calculate()
        self.assertEqual(self.model303.total_devengado, 210)
        self.assertEqual(self.model303.total_deducir, 105)
        self.assertEqual(self.model303.resultado_liquidacion, 105)
        self.assertEqual(self.model303.casilla_44, 0)

    def test_model_303_with_prorate(self):
        # Set vat prorate configuration for company
        self.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create({"date": "2024-01-01", "vat_prorate": 90}),
                ],
            }
        )
        # create invoices + model 303 for 1T
        self._invoice_sale_create("2024-01-01")
        self._invoice_purchase_create("2024-01-01")
        self.model303.button_calculate()
        self.assertEqual(self.model303.total_devengado, 210)
        self.assertEqual(self.model303.total_deducir, 94.5)
        self.assertEqual(self.model303.resultado_liquidacion, 115.5)
        self.assertEqual(self.model303.casilla_44, 0)
        # create invoices + model 303 for 4T
        self._invoice_sale_create("2024-11-01")
        self._invoice_purchase_create("2024-11-01")
        with self.assertRaises(exceptions.ValidationError):
            self.model303_4t.vat_prorate_percent = 101
        self.model303_4t.vat_prorate_percent = 89
        self.model303_4t.button_calculate()
        self.assertEqual(self.model303_4t.prorate_account_id.code[:4], "6341")
        self.assertEqual(self.model303_4t.total_devengado, 210)
        # [45] = [29] + [44]: 94.5 - 2.1 (1 % of 105 in 1T and in 4T)
        self.assertEqual(self.model303_4t.total_deducir, 92.4)
        self.assertEqual(self.model303_4t.resultado_liquidacion, 117.6)
        self.assertEqual(self.model303_4t.casilla_44, -2.1)
        # Export to BOE and check the inclusion of field 44
        boe_wizard = self.env["l10n.es.aeat.report.export_to_boe"].create(
            {"name": "test_export_to_boe.txt"}
        )
        config = self.env.ref("l10n_es_aeat_mod303.aeat_mod303_2023_main_export_config")
        boe = boe_wizard._export_config(self.model303_4t, config)
        self.assertIn("N0000000000000210", str(boe))
        # Generate regularization move
        self.model303_4t.button_post()
        self.assertTrue(
            self.model303_4t.move_id.line_ids.filtered(lambda x: x.debit == 2.1)
        )

    def test_model_303_prorate_previous_declarations(self):
        """The regularization of the definitive prorate takes the filed
        declaration of each earlier period: not the drafts or the cancelled
        ones, and only the last complementary one of its period."""
        self.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create({"date": "2024-01-01", "vat_prorate": 90}),
                ],
            }
        )
        self._invoice_purchase_create("2024-01-01")
        self.model303.button_calculate()
        self.model303.button_confirm()
        self.assertEqual(self.model303.total_deducir, 94.5)
        # The complementary declaration of 1T adds a bill
        self._invoice_purchase_create("2024-02-01")
        dates = {"date_start": "2024-01-01", "date_end": "2024-03-31"}
        complementary = self.model303.copy(
            {
                "name": "9990000000304",
                "statement_type": "C",
                "previous_number": self.model303.name,
                **dates,
            }
        )
        complementary.button_calculate()
        complementary.button_confirm()
        self.assertEqual(complementary.total_deducir, 189)
        # Another bill in declarations of 1T that are not filed
        self._invoice_purchase_create("2024-03-01")
        cancelled = complementary.copy({"name": "9990000000305", **dates})
        cancelled.button_calculate()
        cancelled.button_cancel()
        draft = complementary.copy({"name": "9990000000306", **dates})
        draft.button_calculate()
        draft.button_recover()
        self.assertEqual(draft.total_deducir, 283.5)
        self._invoice_purchase_create("2024-11-01")
        self.model303_4t.vat_prorate_percent = 89
        self.model303_4t.button_calculate()
        # 1 % of 189 in 1T and of 94.5 in 4T
        self.assertEqual(self.model303_4t.casilla_44, -3.15)

    def test_model_303_prorate_compensation(self):
        """The quota of previous periods to compensate [78] is limited to the
        result with the regularization of the definitive prorate [44]."""
        # Company data are set by an administrator
        self.company.sudo().write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create({"date": "2024-01-01", "vat_prorate": 50}),
                ],
            }
        )
        # A sale refunded in 3T leaves 210 to compensate
        invoice = self._invoice_sale_create("2024-05-01")
        self._invoice_refund(invoice, "2024-08-01")
        model303_3t = self.model303.copy(
            {
                "name": "9990000000307",
                "period_type": "3T",
                "date_start": "2024-07-01",
                "date_end": "2024-09-30",
            }
        )
        model303_3t.button_calculate()
        model303_3t.button_confirm()
        self.assertEqual(model303_3t.resultado_liquidacion, -210)
        self._invoice_sale_create("2024-11-01")
        self._invoice_purchase_create("2024-11-01")
        self.model303_4t.vat_prorate_percent = 100
        self.model303_4t.button_calculate()
        # 50 % of 105 in 4T
        self.assertEqual(self.model303_4t.casilla_44, 52.5)
        self.assertEqual(self.model303_4t.casilla_46, 105)
        self.assertEqual(self.model303_4t.potential_cuota_compensar, 210)
        self.assertEqual(self.model303_4t.cuota_compensar, 105)
        self.assertEqual(self.model303_4t.resultado_liquidacion, 0)

    def test_model_303_with_special_prorate_default(self):
        # Set vat prorate configuration for company
        self.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create(
                        {
                            "date": "2024-01-01",
                            "vat_prorate": 90,
                            "type": "special",
                            "special_vat_prorate_default": True,
                        },
                    ),
                ],
            }
        )
        # create invoices + model 303 for 1T
        self._invoice_sale_create("2024-01-01")
        self._invoice_purchase_create("2024-01-01")
        self.model303.button_calculate()
        self.assertEqual(self.model303.total_devengado, 210)
        self.assertEqual(self.model303.total_deducir, 94.5)
        self.assertEqual(self.model303.resultado_liquidacion, 115.5)
        self.assertEqual(self.model303.casilla_44, 0)
        # create invoices + model 303 for 4T
        self._invoice_sale_create("2024-11-01")
        self._invoice_purchase_create("2024-11-01")

        self.model303_4t.button_calculate()
        self.assertEqual(self.model303_4t.prorate_account_id.code[:4], "6391")
        self.assertEqual(self.model303_4t.total_devengado, 210)
        self.assertEqual(self.model303_4t.total_deducir, 115.5)
        self.assertEqual(self.model303_4t.resultado_liquidacion, 94.5)
        self.assertEqual(self.model303_4t.casilla_44, 21)

    def test_model_303_with_special_prorate_manual(self):
        # Set vat prorate configuration for company
        self.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create(
                        {
                            "date": "2024-01-01",
                            "vat_prorate": 90,
                            "type": "special",
                            "special_vat_prorate_default": False,
                        },
                    ),
                ],
            }
        )
        p_inv_extra_data = {
            "invoice_line_ids": [
                Command.create(
                    {
                        "name": "Test for tax(es) without prorate",
                        "account_id": self.accounts["600000"].id,
                        "price_unit": 300,
                        "quantity": 1,
                        "tax_ids": [
                            Command.link(t.id)
                            for t in self._get_taxes("P_IVA21_BC".split("//")[0])
                        ],
                        "with_vat_prorate": False,
                    },
                ),
                Command.create(
                    {
                        "name": "Test for tax(es) with prorate",
                        "account_id": self.accounts["600000"].id,
                        "price_unit": 200,
                        "quantity": 1,
                        "tax_ids": [
                            Command.link(t.id)
                            for t in self._get_taxes("P_IVA21_BC".split("//")[0])
                        ],
                        "with_vat_prorate": True,
                    },
                ),
            ]
        }
        # create invoices + model 303 for 1T
        self._invoice_sale_create("2024-01-01")
        self._invoice_purchase_create("2024-01-01", p_inv_extra_data)
        self.model303.button_calculate()
        self.assertEqual(self.model303.total_devengado, 210)
        self.assertEqual(self.model303.total_deducir, 100.80)
        self.assertEqual(self.model303.resultado_liquidacion, 109.2)
        self.assertEqual(self.model303.casilla_44, 0)
        # create invoices + model 303 for 4T
        self._invoice_sale_create("2024-11-01")
        self._invoice_purchase_create("2024-11-01", p_inv_extra_data)
        with self.assertRaises(exceptions.ValidationError):
            self.model303_4t.vat_prorate_percent = 101
        self.model303_4t.vat_prorate_percent = 85
        self.model303_4t.button_calculate()
        self.assertEqual(self.model303_4t.prorate_account_id.code[:4], "6341")
        self.assertEqual(self.model303_4t.total_devengado, 210)
        self.assertEqual(self.model303_4t.total_deducir, 96.6)
        self.assertEqual(self.model303_4t.resultado_liquidacion, 113.40)
        self.assertEqual(self.model303_4t.casilla_44, -4.2)

    def test_button_compute(self):
        self.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create({"date": "2024-01-01", "vat_prorate": 10})
                ],
            }
        )
        self._invoice_purchase_create(
            "2024-01-01",
            {
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Compra 100€ + IVA 21%",
                            "account_id": self.accounts["600000"].id,
                            "price_unit": 100,
                            "quantity": 1,
                            "with_vat_prorate": True,
                            "tax_ids": [
                                Command.link(t.id)
                                for t in self._get_taxes("P_IVA21_BC")
                            ],
                        }
                    ),
                ]
            },
        )
        self._invoice_sale_create(
            "2024-01-01",
            {
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Venta 200€ + IVA 21%",
                            "account_id": self.accounts["700000"].id,
                            "price_unit": 200,
                            "quantity": 1,
                            "tax_ids": [
                                Command.link(t.id) for t in self._get_taxes("S_IVA21B")
                            ],
                        }
                    ),
                    Command.create(
                        {
                            "name": "Venta 100€ exento",
                            "account_id": self.accounts["700000"].id,
                            "price_unit": 100,
                            "quantity": 1,
                            "tax_ids": [
                                Command.link(t.id) for t in self._get_taxes("S_IVA0")
                            ],
                        }
                    ),
                ]
            },
        )
        self.model303.button_compute()
        self.assertEqual(self.model303.vat_prorate_percent, 67)
        self.assertEqual(self.model303.casilla_44, 0)

    def test_button_compute_other_exempt(self):
        self.company.write(
            {
                "with_vat_prorate": True,
                "vat_prorate_ids": [
                    Command.create({"date": "2024-01-01", "vat_prorate": 10})
                ],
            }
        )
        self._invoice_purchase_create(
            "2024-01-01",
            {
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Compra 100€ + IVA 21%",
                            "account_id": self.accounts["600000"].id,
                            "price_unit": 100,
                            "quantity": 1,
                            "with_vat_prorate": True,
                            "tax_ids": [
                                Command.link(t.id)
                                for t in self._get_taxes("P_IVA21_BC")
                            ],
                        }
                    ),
                ]
            },
        )
        self._invoice_sale_create(
            "2024-01-01",
            {
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Venta 200€ + IVA 21%",
                            "account_id": self.accounts["700000"].id,
                            "price_unit": 200,
                            "quantity": 1,
                            "tax_ids": [
                                Command.link(t.id) for t in self._get_taxes("S_IVA21B")
                            ],
                        }
                    ),
                    Command.create(
                        {
                            "name": "Venta 100€ exento art. 22",
                            "account_id": self.accounts["700000"].id,
                            "price_unit": 100,
                            "quantity": 1,
                            "tax_ids": [
                                Command.link(t.id)
                                for t in self._get_taxes("S_IVA0_ART22")
                            ],
                        }
                    ),
                ]
            },
        )
        self.model303.button_compute()
        self.assertEqual(self.model303.vat_prorate_percent, 67)
        self.assertEqual(self.model303.casilla_44, 0)
