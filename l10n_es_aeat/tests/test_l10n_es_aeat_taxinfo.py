# Copyright 2022 CreuBlanca
# Copyright 2022 Eric Antones <eantones@nuobit.com>
# Copyright 2024 Tecnativa - Pedro M. Baeza
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0

import logging

from odoo.fields import Command
from odoo.orm.model_classes import add_to_registry
from odoo.tests import tagged

from .test_l10n_es_aeat_mod_base import TestL10nEsAeatModBase

_logger = logging.getLogger("aeat")
TEST_MODEL_NAME = "l10n.es.aeat.mod999.report"


@tagged("post_install", "-at_install")
class TestL10nEsAeatTaxInfo(TestL10nEsAeatModBase):
    taxes_sale = {
        # tax code: (base, tax_amount)
        "S_IVA21B": (1000, 0),
    }

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The test report, for the base of the tax mappings
        from .models import L10nEsAeatTestReport

        add_to_registry(cls.env.registry, L10nEsAeatTestReport)
        cls.registry._setup_models__(cls.env.cr, [TEST_MODEL_NAME])
        cls.registry.init_models(
            cls.env.cr, [TEST_MODEL_NAME], {"models_to_check": True}
        )
        cls.addClassCleanup(cls.registry.__delitem__, TEST_MODEL_NAME)

    def test_tax_info_21B(self):
        invoice = self._invoice_sale_create("2024-02-01", {})
        tax_info = invoice._get_aeat_tax_info()
        tax = self._get_taxes("S_IVA21B")[0]
        self.assertEqual(tax_info[tax]["base"], 1000)
        self.assertEqual(tax_info[tax]["amount"], 210)

    def test_tax_info_refund_21B(self):
        invoice = self._invoice_sale_create("2024-02-01", {})
        refund = invoice._reverse_moves()
        tax_info = refund._get_aeat_tax_info()
        tax = self._get_taxes("S_IVA21B")[0]
        self.assertEqual(tax_info[tax]["base"], -1000)
        self.assertEqual(tax_info[tax]["amount"], -210)

    def test_tax_info_non_deductible_tax(self):
        """A non deductible tax gives its quota without deductible quota."""
        tax = self._get_taxes("P_IVA0_ND")
        bill = self._create_bill([(100, tax, 1)])
        self.assertEqual(self._get_tax_info_amounts(bill), {tax: (100, 21, 0)})

    def _create_bill(self, lines):
        """Bill of lines (price unit, taxes, deductible percentage)."""
        return self._invoice_purchase_create(
            "2024-01-15",
            {
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Expense",
                            "account_id": self.accounts["600000"].id,
                            "price_unit": price_unit,
                            "tax_ids": [Command.set(taxes.ids)],
                            "deductible_percentage": deductible_percentage,
                        }
                    )
                    for price_unit, taxes, deductible_percentage in lines
                ]
            },
        )

    def _get_tax_info_amounts(self, move):
        return {
            tax: tuple(
                round(vals[key], 2) for key in ("base", "amount", "deductible_amount")
            )
            for tax, vals in move._get_aeat_tax_info().items()
        }

    def test_tax_info_non_deductible(self):
        """Bill lines with a deductible percentage (arts. 95 and 96 LIVA): the
        bill is declared with its whole base and quota, and only the deductible
        part of the quota as deductible (AEAT SII FAQ 4.16, example 7), while
        the base of a tax mapping is the deductible part. Odoo core books the
        private part of both taxes on one line, with the taxes of its account."""
        tax21 = self._get_taxes("P_IVA21_BC")
        tax10 = self._get_taxes("P_IVA10_BC")
        bill = self._create_bill(
            [(100, tax21, 0.5), (200, tax10, 0.2), (300, tax21, 1)]
        )
        refund = self._invoice_refund(bill, "2024-01-15")
        for move, sign in ((bill, 1), (refund, -1)):
            self.assertEqual(
                self._get_tax_info_amounts(move),
                {
                    tax21: (400 * sign, 84 * sign, 73.5 * sign),
                    tax10: (200 * sign, 20 * sign, 4 * sign),
                },
            )
        report = self.env[TEST_MODEL_NAME].new({"company_id": self.company.id})
        for field_type, amount in (("base", 350), ("amount", 73.5), ("both", 423.5)):
            map_line = self.env["l10n.es.aeat.map.tax.line"].new(
                {
                    "field_type": field_type,
                    "move_type": "regular",
                    "sum_type": "both",
                    "inverse": True,
                    "tax_xmlid_ids": [
                        Command.create({"name": "account_tax_template_p_iva21_bc"})
                    ],
                }
            )
            move_lines = report._get_tax_lines("2024-01-01", "2024-01-31", map_line)
            self.assertAlmostEqual(map_line._get_amount_from_moves(move_lines), amount)


class TestL10nEsAeatTaxInfoGroup(TestL10nEsAeatModBase):
    taxes_sale = {
        # tax code: (base, tax_amount)
        "S_IVAG1021B": (1000, 0),
    }

    @classmethod
    def _chart_of_accounts_create(cls):
        res = super()._chart_of_accounts_create()
        iva10b = cls.env.ref(f"account.{cls.company.id}_account_tax_template_s_iva10b")
        iva21b = cls.env.ref(f"account.{cls.company.id}_account_tax_template_s_iva21b")
        cls.env["account.tax"]._load_records(
            [
                {
                    "xml_id": (
                        f"account.{cls.company.id}_account_tax_template_s_ivag1021b"
                    ),
                    "noupdate": True,
                    "values": {
                        "type_tax_use": "sale",
                        "name": "Grupo IVA 10%/21% (Bienes)",
                        "amount_type": "group",
                        "tax_scope": "consu",
                        "children_tax_ids": [(6, 0, [iva10b.id, iva21b.id])],
                    },
                }
            ]
        )
        return res

    def test_tax_info_1021B(self):
        invoice = self._invoice_sale_create("2024-02-01", {})
        tax_info = invoice._get_aeat_tax_info()
        tax10 = self._get_taxes("S_IVA10B")[0]
        tax21 = self._get_taxes("S_IVA21B")[0]
        self.assertEqual(tax_info[tax10]["base"], 1000)
        self.assertEqual(tax_info[tax10]["amount"], 100)
        self.assertEqual(tax_info[tax21]["base"], 1000)
        self.assertEqual(tax_info[tax21]["amount"], 210)

    def test_tax_info_refund_1021B(self):
        invoice = self._invoice_sale_create("2024-02-01", {})
        refund = invoice._reverse_moves()
        tax_info = refund._get_aeat_tax_info()
        tax10 = self._get_taxes("S_IVA10B")[0]
        tax21 = self._get_taxes("S_IVA21B")[0]
        self.assertEqual(tax_info[tax10]["base"], -1000)
        self.assertEqual(tax_info[tax10]["amount"], -100)
        self.assertEqual(tax_info[tax21]["base"], -1000)
        self.assertEqual(tax_info[tax21]["amount"], -210)
