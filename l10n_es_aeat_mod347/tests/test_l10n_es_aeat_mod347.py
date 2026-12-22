# Copyright 2019 Tecnativa - Pedro M. Baeza
# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo.exceptions import ValidationError
from odoo.fields import Command
from odoo.tests import Form

from odoo.addons.l10n_es_aeat.tests.test_l10n_es_aeat_mod_base import (
    TestL10nEsAeatModBase,
)


class TestL10nEsAeatMod347(TestL10nEsAeatModBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Create model
        cls.model347 = cls.env["l10n.es.aeat.mod347.report"].create(
            {
                "name": "9990000000347",
                "company_id": cls.company.id,
                "company_vat": "1234567890",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": 2019,
                "date_start": "2019-01-01",
                "date_end": "2019-12-31",
            }
        )
        cls.customer_2 = cls.customer.copy(
            {"name": "Test customer 2", "vat": "ES12345678Z"}
        )
        cls.customer_3 = cls.customer.copy({"name": "Test customer 3"})
        cls.customer_4 = cls.customer.copy(
            {"name": "Test customer 4", "vat": "ESB29805314"}
        )
        # TODO: Zip set is not necessary https://github.com/odoo/odoo/pull/94333
        cls.customer_5 = cls.customer.copy(
            {
                "name": "Test customer 5",
                # For testing spanish states mapping
                "country_id": cls.env.ref("base.es").id,
                "vat": "12345678Z",
                "zip": 28001,
            }
        )
        cls.customer_6 = cls.customer.copy(
            {
                "name": "Test customer 6",
                "country_id": cls.env.ref("base.es").id,
                "vat": "B29805314",
                "zip": 28001,
            }
        )
        cls.supplier_2 = cls.supplier.copy({"name": "Test supplier 2"})
        # Invoice lower than the limit
        cls.taxes_sale = {
            "S_IVA10B": (2000, 200),
        }
        cls.invoice_1 = cls._invoice_sale_create("2019-01-01")
        # Cancelled invoice - Shouldn't count for partner `customer`
        cls.invoice_cancel = cls._invoice_sale_create("2019-01-01")
        cls.invoice_cancel.button_cancel()
        # Invoice higher than limit with IRPF
        cls.taxes_sale = {
            "S_IVA10S,S_IRPF20": (4000, 400),
        }
        cls.invoice_2 = cls._invoice_sale_create(
            "2019-04-01", {"partner_id": cls.customer_2.id}
        )
        # # Invoice higher than limit manually excluded
        cls.invoice_3 = cls._invoice_sale_create(
            "2019-01-01", {"partner_id": cls.customer_3.id, "not_in_mod347": True}
        )
        # # Invoice higher than cash limit
        cls.taxes_sale = {
            "S_IVA10S": (6000, 600),
        }
        cls.invoice_4 = cls._invoice_sale_create(
            "2019-07-01", {"partner_id": cls.customer_4.id}
        )
        # Create payment from invoice
        cls.payment_model = cls.env["account.payment.register"]
        payment_form = Form(
            cls.payment_model.with_context(
                active_model="account.move", active_ids=cls.invoice_4.ids
            )
        )
        payment_form.journal_id = cls.journal_cash
        payment_form.payment_date = "2019-07-01"
        payment_form.save().action_create_payments()
        # Invoice outside period higher than cash limit
        cls.invoice_5 = cls._invoice_sale_create(
            "2018-01-01", {"partner_id": cls.customer_5.id}
        )
        payment_form = Form(
            cls.payment_model.with_context(
                active_model="account.move", active_ids=cls.invoice_5.ids
            )
        )
        payment_form.journal_id = cls.journal_cash
        payment_form.payment_date = "2019-01-01"
        payment_form.save().action_create_payments()
        # Customer refund higher than limit
        cls.taxes_sale = {
            "S_IVA10S": (5000, 500),
        }
        cls.invoice_5 = cls._invoice_sale_create(
            "2019-01-01", {"partner_id": cls.customer_6.id, "move_type": "out_refund"}
        )
        # Purchase invoice higher than the limit
        cls.taxes_purchase = {
            "P_IVA10_SC": (3000, 300),
        }
        cls.invoice_suppler_1 = cls._invoice_purchase_create("2019-01-01")
        # Supplier refund higher than limit
        cls.taxes_purchase = {
            "P_IVA10_SC": (4000, 400),
        }
        cls.invoice_suppler_2 = cls._invoice_purchase_create(
            "2019-01-01", {"partner_id": cls.supplier_2.id, "move_type": "in_refund"}
        )

    def _create_report(self, name, year=2020):
        return self.env["l10n.es.aeat.mod347.report"].create(
            {
                "name": name,
                "company_id": self.company.id,
                "company_vat": "1234567890",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": year,
                "date_start": f"{year}-01-01",
                "date_end": f"{year}-12-31",
            }
        )

    def test_model_347(self):
        # Check flag propagation
        self.assertFalse(self.invoice_1.not_in_mod347)
        self.assertTrue(self.invoice_3.not_in_mod347)
        # Check model
        self.model347.button_calculate()
        # customer_5 shares NIF 12345678Z with customer_2, and customer_6
        # shares NIF B29805314 with customer_4, so each pair is one record
        # (ticket 03, INC-02: group operations by NIF).
        partner_record_vals = [
            # key, partner, amount, cash_amount, 1T, 2T, 3T, 4T
            ("A", self.supplier, 3300, 0, 3300, 0, 0, 0),
            ("A", self.supplier_2, -4400, 0, -4400, 0, 0, 0),
            ("B", self.customer_2, 4400, 6600, 0, 4400, 0, 0),
            ("B", self.customer_4, 0, 6600, 0, 0, 0, 0),
        ]
        self.assertEqual(self.model347.total_partner_records, len(partner_record_vals))
        self.assertAlmostEqual(
            self.model347.total_amount, sum(x[2] for x in partner_record_vals)
        )
        self.assertAlmostEqual(
            self.model347.total_cash_amount, sum(x[3] for x in partner_record_vals)
        )
        for vals in partner_record_vals:
            partner_record = self.model347.partner_record_ids.filtered(
                lambda x, v=vals: x.partner_id == v[1]
            )
            self.assertEqual(partner_record.operation_key, vals[0])
            self.assertAlmostEqual(partner_record.amount, vals[2])
            self.assertAlmostEqual(partner_record.cash_amount, vals[3])
            self.assertAlmostEqual(partner_record.first_quarter, vals[4])
            self.assertAlmostEqual(partner_record.second_quarter, vals[5])
            self.assertAlmostEqual(partner_record.third_quarter, vals[6])
            self.assertAlmostEqual(partner_record.fourth_quarter, vals[7])
        # Check VAT handle
        partner_record = self.model347.partner_record_ids.filtered(
            lambda x: x.partner_id == self.customer_2
        )
        self.assertEqual(partner_record.partner_vat, "12345678Z")
        self.assertEqual(partner_record.partner_country_code, "ES")
        partner_record = self.model347.partner_record_ids.filtered(
            lambda x: x.partner_id == self.customer_4
        )
        self.assertEqual(partner_record.partner_vat, "B29805314")
        self.assertEqual(partner_record.partner_country_code, "ES")
        # The partner sharing the NIF has no record of its own
        self.assertFalse(
            self.model347.partner_record_ids.filtered(
                lambda x: x.partner_id == self.customer_5
                or x.partner_id == self.customer_6
            )
        )
        # Export to BOE
        export_to_boe = self.env["l10n.es.aeat.report.export_to_boe"].create(
            {"name": "test_export_to_boe.txt"}
        )
        export_config_xml_ids = [
            "l10n_es_aeat_mod347.aeat_mod347_main_export_config",
        ]
        for xml_id in export_config_xml_ids:
            export_config = self.env.ref(xml_id)
            self.assertTrue(export_to_boe._export_config(self.model347, export_config))

    def _reverse_charge_invoices(self, partner):
        """One reverse charge purchase of 1000 in the first quarter and one
        ordinary purchase of 4000 plus 21 % VAT in the second one."""
        with patch.object(type(self), "taxes_purchase", {"P_IVA21_ISP": (1000, 210)}):
            self._invoice_purchase_create("2019-02-01", {"partner_id": partner.id})
        with patch.object(type(self), "taxes_purchase", {"P_IVA21_BC": (4000, 840)}):
            self._invoice_purchase_create("2019-05-01", {"partner_id": partner.id})

    def test_model_347_reverse_charge_operations_apart(self):
        """The reverse charge purchases of a supplier are declared apart from
        its ordinary ones, in their own key A record with the ISP mark (BOE
        Orden EHA/3012/2008 position 282), each with its own quarterly
        amounts. The limit applies to the total of the supplier, as the ISP
        record alone is under it."""
        partner = self.supplier.copy({"name": "Test reverse charge supplier"})
        self.assertEqual(self._get_taxes("P_IVA21_ISP").l10n_es_type, "sujeto_isp")
        self._reverse_charge_invoices(partner)
        self.model347.button_calculate()
        records = self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id == partner
        )
        self.assertEqual(len(records), 2)
        isp_record = records.filtered("tax_person_operation")
        general_record = records - isp_record
        self.assertEqual(isp_record.operation_key, "A")
        self.assertEqual(general_record.operation_key, "A")
        # The reverse charge amount is the base only: the quota the
        # recipient self-assesses is not added
        self.assertAlmostEqual(isp_record.amount, 1000)
        self.assertAlmostEqual(isp_record.first_quarter, 1000)
        self.assertAlmostEqual(general_record.amount, 4840)
        self.assertAlmostEqual(general_record.second_quarter, 4840)
        self.assertFalse(general_record.tax_person_operation)

    def test_model_347_reverse_charge_recompute(self):
        """Recomputing one of the two key A records of a supplier keeps the
        other one, and an ordinary bill added later reaches the general
        record alone."""
        partner = self.supplier.copy({"name": "Test reverse charge supplier"})
        self._reverse_charge_invoices(partner)
        self.model347.button_calculate()
        general_record = self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id == partner and not r.tax_person_operation
        )
        general_record.button_recompute()
        with patch.object(type(self), "taxes_purchase", {"P_IVA21_BC": (500, 105)}):
            self._invoice_purchase_create("2019-07-10", {"partner_id": partner.id})
        general_record.button_recompute()
        records = self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id == partner
        )
        self.assertEqual(len(records), 2)
        isp_record = records.filtered("tax_person_operation")
        general_record = records - isp_record
        self.assertAlmostEqual(isp_record.amount, 1000)
        self.assertAlmostEqual(isp_record.first_quarter, 1000)
        self.assertAlmostEqual(general_record.amount, 5445)
        self.assertAlmostEqual(general_record.second_quarter, 4840)
        self.assertAlmostEqual(general_record.third_quarter, 605)

    def test_partner_record_ids_states(self):
        self.model347.button_calculate()
        first_partner_mod347_record = self.model347.partner_record_ids[0]
        first_partner = first_partner_mod347_record.partner_id
        self.assertFalse(first_partner.email)

        second_partner_mod347_record = self.model347.partner_record_ids[1]
        second_partner = second_partner_mod347_record.partner_id
        second_partner.email = "test@email.com"

        self.model347.button_send_mails()
        self.assertTrue(first_partner_mod347_record.state, "pending")
        self.assertTrue(second_partner_mod347_record.state, "sent")

        self.model347.button_send_mails()
        self.assertTrue(first_partner_mod347_record.state, "pending")

        first_partner.email = "test1@email.com"
        self.model347.button_send_mails()
        self.assertTrue(first_partner_mod347_record.state, "sent")

    def _create_real_estates(self):
        self.env.user.groups_id |= self.env.ref(
            "l10n_es_aeat.group_use_aeat_real_estates"
        )
        estate_vals = {
            "partner_id": self.company.partner_id.id,
            "address_type": "CALLE",
            "address": "Mayor",
            "number_type": "NUM",
            "number": 5,
        }
        self.premises, self.shop = self.env["l10n.es.aeat.real_estate"].create(
            [
                {
                    **estate_vals,
                    "name": "Premises",
                    "reference": "8374992BV4192Q4560EG",
                    "city": "Aravaca",
                    "municipality": "Madrid",
                    "municipality_code": "28079",
                    "zip": "28023",
                    "state_id": self.env.ref("base.state_es_m").id,
                    "floor": "2",
                },
                {
                    **estate_vals,
                    "name": "Shop",
                    "reference": "201001000123400001",
                    "city": "Pamplona",
                    "municipality_code": "31201",
                    "zip": "31001",
                    "state_id": self.env.ref("base.state_es_na").id,
                },
            ]
        )
        self.tenant, self.tenant_2, self.tenant_3 = (
            self.customer.copy({"name": name, "vat": vat})
            for name, vat in (
                ("Tenant", "ESB38000030"),
                ("Tenant 2", "ESB38000048"),
                ("Tenant 3", "ESB38000055"),
            )
        )

    def _invoice_form(self, partner, date, lines, move_type="out_invoice"):
        invoice_form = Form(
            self.env["account.move"].with_context(default_move_type=move_type)
        )
        invoice_form.partner_id = partner
        invoice_form.invoice_date = date
        for price, taxes, real_estate in lines:
            with invoice_form.invoice_line_ids.new() as line_form:
                line_form.name = real_estate.name or "Sale"
                line_form.price_unit = price
                line_form.tax_ids.clear()
                for tax in self._get_taxes(taxes):
                    line_form.tax_ids.add(tax)
                line_form.l10n_es_aeat_real_estate_id = real_estate
        invoice = invoice_form.save()
        invoice.action_post()
        return invoice

    def _create_rents(self):
        """The tenant rents the premises and the shop and buys something else,
        paying in cash the invoice of a rent and the other purchase, the
        tenant 2 only rents the shop and pays it in cash, and the tenant 3
        rents the shop for less than the operations limit."""
        self._create_real_estates()
        no_estate = self.env["l10n.es.aeat.real_estate"]
        invoices = self.env["account.move"]
        for partner, date, lines, move_type in (
            (
                self.tenant,
                "2019-02-01",
                [
                    # The withholding is not a 347 operation
                    (1000, "S_IVA21S,S_IRPF19", self.premises),
                    (3000, "S_IVA21B", no_estate),
                ],
                "out_invoice",
            ),
            (self.tenant, "2019-05-01", [(500, "S_IVA21S", self.shop)], "out_invoice"),
            (
                self.tenant,
                "2019-06-01",
                [(200, "S_IVA21S", self.premises)],
                "out_refund",
            ),
            (
                self.tenant_2,
                "2019-03-01",
                [(5000, "S_IVA21S", self.shop)],
                "out_invoice",
            ),
            (
                self.tenant_3,
                "2019-04-01",
                [(2000, "S_IVA21S", self.shop)],
                "out_invoice",
            ),
        ):
            invoices |= self._invoice_form(partner, date, lines, move_type)
        # The first invoice of the tenant and the one of the tenant 2
        payment_form = Form(
            self.env["account.payment.register"].with_context(
                active_model="account.move", active_ids=invoices[0:4:3].ids
            )
        )
        payment_form.journal_id = self.journal_cash
        payment_form.payment_date = "2019-03-01"
        payment_form.save().action_create_payments()

    def _tenant_records(self):
        return self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id in (self.tenant | self.tenant_2 | self.tenant_3)
        )

    def _real_estate_records(self):
        return self.model347.real_estate_record_ids.filtered("calculated")

    def test_real_estate_rents(self):
        """The rents go to their own partner record, with the cash of their
        share in the invoices paid, and to a real estate record per partner
        and real estate, whatever its amount, filled from the real estate,
        unless a manual record declares it, and recomputing either partner
        record of a partner recomputes both."""
        self._create_rents()
        # The tenant pays more than the limit in cash
        self.model347.received_cash_limit = 4000
        fields = ["situation", "reference", "floor", "city", "township"]
        fields += ["township_code", "state_code", "postal_code"]
        estate_values = {
            self.premises: ("1", "8374992BV4192Q4560EG", "2", "Aravaca", "Madrid")
            + ("28079", "28", "28023"),
            self.shop: ("2", "201001000123400001", False, False, "Pamplona")
            + ("31201", "31", "31001"),
        }
        RealEstateRecord = self.env["l10n.es.aeat.mod347.real_estate_record"]
        manual = RealEstateRecord.create(
            {
                "report_id": self.model347.id,
                "partner_id": self.tenant.id,
                "situation": "3",
                "state_code": "28",
                "amount": 1000,
            }
        )
        with Form(RealEstateRecord.with_context(report_id=self.model347.id)) as form:
            form.real_estate_id = self.premises
            # The province of the real estate is kept
            form.partner_id = self.tenant_2
        chosen = form.record
        self.assertEqual(tuple(chosen[f] for f in fields), estate_values[self.premises])
        # A real estate abroad has no province code, and needs none
        abroad = self.premises.copy(
            {
                "name": "Abroad",
                "reference": False,
                "city": "Paris",
                "municipality": False,
                "municipality_code": False,
                "zip": "75001",
                "country_id": self.env.ref("base.fr").id,
                "state_id": False,
            }
        )
        with Form(RealEstateRecord.with_context(report_id=self.model347.id)) as form:
            form.real_estate_id = abroad
            form.partner_id = self.tenant_3
        chosen |= form.record
        self.assertEqual(
            (form.record.situation, form.record.state_code, form.record.check_ok),
            ("4", False, True),
        )
        # The shop of the tenant was declared by hand before
        declared = RealEstateRecord.create(
            {
                "report_id": self.model347.id,
                "partner_id": self.tenant.id,
                "situation": "2",
                "reference": "201001000123400001",
                "state_code": "31",
                "amount": 605,
            }
        )
        # The calculation replaces the calculated records
        self.model347.button_calculate()
        self.assertEqual(
            {
                (r.partner_id, r.bussiness_real_estate_rent, r.amount, r.cash_amount)
                + (r.first_quarter, r.second_quarter)
                for r in self._tenant_records()
            },
            {
                # The rent of the invoice paid in cash is 1210 - 190 withheld
                (self.tenant, False, 3630, 3630, 3630, 0),
                (self.tenant, True, 1573, 1020, 1210, 363),
                (self.tenant_2, True, 6050, 6050, 6050, 0),
            },
        )
        self.assertEqual(
            {
                (r.partner_id, r.partner_vat, r.real_estate_id, r.amount)
                + tuple(r[f] for f in fields)
                for r in self._real_estate_records()
            },
            {
                (partner, partner_vat, estate, amount) + estate_values[estate]
                for partner, partner_vat, estate, amount in (
                    (self.tenant, "B38000030", self.premises, 968),
                    (self.tenant_2, "B38000048", self.shop, 6050),
                    (self.tenant_3, "B38000055", self.shop, 2420),
                )
            },
        )
        # The manual records are kept, also the one with a real estate
        self.assertEqual(
            self.model347.real_estate_record_ids - self._real_estate_records(),
            manual | chosen | declared,
        )

        general, rent = (
            self._tenant_records()
            .filtered(lambda r: r.partner_id == self.tenant)
            .sorted("bussiness_real_estate_rent")
        )
        for amount, record, rent_amount, premises_amount in (
            (100, rent, 1694, 1089),
            (1000, general, 2904, 2299),
        ):
            self._invoice_form(
                self.tenant, "2019-11-01", [(amount, "S_IVA21S", self.premises)]
            )
            record.button_recompute()
            self.assertEqual(
                (general.amount, rent.amount, rent.fourth_quarter),
                (3630, rent_amount, rent_amount - 1573),
            )
            self.assertEqual(
                self._real_estate_records()
                .filtered(lambda r: r.real_estate_id == self.premises)
                .mapped("amount"),
                [premises_amount],
            )

    def test_real_estate_rents_recompute(self):
        """Recomputing a partner record splits the cash of the partner again,
        turns the rent record into the general one when the rents are gone,
        keeps only the cash when the operations are, and opens the other
        record of the partner when its own is gone, or the declaration."""
        self._create_rents()
        self.model347.received_cash_limit = 4000
        no_estate = self.env["l10n.es.aeat.real_estate"]
        sale = self._invoice_form(
            self.tenant_3, "2019-07-01", [(1000, "S_IVA21B", no_estate)]
        )
        self._invoice_form(self.tenant_3, "2019-08-01", [(2000, "S_IVA21S", self.shop)])
        self.model347.button_calculate()

        def partner_records(partner):
            return (
                self._tenant_records()
                .filtered(lambda r: r.partner_id == partner)
                .sorted("bussiness_real_estate_rent")
            )

        def values(records):
            return [
                (r.bussiness_real_estate_rent, r.amount, r.cash_amount) for r in records
            ]

        general, rent = partner_records(self.tenant_3)
        self.assertEqual(values(general | rent), [(False, 1210, 0), (True, 4840, 0)])
        # The sale is cancelled: the general record is gone
        sale.button_draft()
        sale.button_cancel()
        action = general.button_recompute()
        self.assertFalse(general.exists())
        self.assertEqual(action["res_id"], rent.id)
        self.assertEqual(values(partner_records(self.tenant_3)), [(True, 4840, 0)])
        # The invoice of the tenant 2, paid in cash, is not a rent any more
        rent = partner_records(self.tenant_2)
        self.assertEqual(values(rent), [(True, 6050, 6050)])
        invoice_lines = self.env["account.move.line"].search(
            [
                ("partner_id", "=", self.tenant_2.id),
                ("l10n_es_aeat_real_estate_id", "!=", False),
            ]
        )
        invoice_lines.l10n_es_aeat_real_estate_id = False
        self.assertFalse(rent.button_recompute())
        self.assertEqual(partner_records(self.tenant_2), rent)
        self.assertEqual(values(rent), [(False, 6050, 6050)])
        self.assertFalse(
            self._real_estate_records().filtered(
                lambda r: r.partner_id == self.tenant_2
            )
        )
        # The premises of the invoice of the tenant paid in cash is not a
        # rent any more: its cash goes to the general record
        general, rent = partner_records(self.tenant)
        self.assertEqual(
            values(general | rent), [(False, 3630, 3630), (True, 1573, 1020)]
        )
        invoice_lines = self.env["account.move.line"].search(
            [
                ("partner_id", "=", self.tenant.id),
                ("move_id.invoice_date", "=", "2019-02-01"),
                ("l10n_es_aeat_real_estate_id", "!=", False),
            ]
        )
        invoice_lines.l10n_es_aeat_real_estate_id = False
        rent.button_recompute()
        self.assertEqual(values(general | rent), [(False, 4840, 4650), (True, 363, 0)])
        # The invoices of the tenant 3 are cancelled: no record is left
        invoices = self.env["account.move"].search(
            [
                ("partner_id", "=", self.tenant_3.id),
                ("move_type", "=", "out_invoice"),
                ("state", "=", "posted"),
            ]
        )
        invoices.button_draft()
        invoices.button_cancel()
        rent = partner_records(self.tenant_3)
        action = rent.button_recompute()
        self.assertFalse(rent.exists())
        self.assertEqual(action["res_id"], self.model347.id)
        self.assertFalse(
            self._real_estate_records().filtered(
                lambda r: r.partner_id == self.tenant_3
            )
        )
        # The invoice of the tenant 2, paid in cash, is cancelled: the record
        # keeps only the cash
        invoice = self.env["account.move"].search(
            [("partner_id", "=", self.tenant_2.id), ("move_type", "=", "out_invoice")]
        )
        invoice.button_draft()
        invoice.button_cancel()
        record = partner_records(self.tenant_2)
        record.button_recompute()
        self.assertEqual(partner_records(self.tenant_2), record)
        self.assertEqual(values(record), [(False, 0, 6050)])

    def test_cash_excluded_invoice(self):
        """Cash paid for an invoice excluded from the declaration is not
        counted as received cash of its partner."""
        partner = self.customer.copy(
            {"name": "Test excluded cash customer", "vat": "ESB38000014"}
        )
        self.model347.received_cash_limit = 4000
        with patch.object(type(self), "taxes_sale", {"S_IVA10S": (5000, 500)}):
            invoice = self._invoice_sale_create(
                "2019-07-01", {"partner_id": partner.id, "not_in_mod347": True}
            )
        self.assertTrue(invoice.not_in_mod347)
        payment_form = Form(
            self.payment_model.with_context(
                active_model="account.move", active_ids=invoice.ids
            )
        )
        payment_form.journal_id = self.journal_cash
        payment_form.payment_date = "2019-07-01"
        payment_form.save().action_create_payments()
        self.model347.button_calculate()
        records = self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id == partner
        )
        self.assertFalse(records)
        self.assertAlmostEqual(sum(records.mapped("cash_amount")), 0)
        self.assertAlmostEqual(self.model347.total_cash_amount, 13200)

    def test_confirm_error_shows_partner_vat(self):
        """The confirmation error lists the partner name and NIF of the
        records to review, never their database id."""
        action = self.model347.btn_list_records()
        partner = self.customer.copy(
            {"name": "Test wrong record", "vat": "ES12345678Z"}
        )
        record_form = Form(
            self.env[action["res_model"]].with_context(**action.get("context", {}))
        )
        record_form.partner_id = partner
        record_form.operation_key = "B"
        record = record_form.save()
        no_vat = self.customer.copy({"name": "Test record without NIF"})
        no_vat_form = Form(
            self.env[action["res_model"]].with_context(**action.get("context", {}))
        )
        no_vat_form.partner_id = no_vat
        no_vat_form.operation_key = "B"
        no_vat_record = no_vat_form.save()
        self.assertFalse(record.check_ok)
        self.assertFalse(no_vat_record.check_ok)
        with self.assertRaises(ValidationError) as error:
            self.model347.button_confirm()
        message = str(error.exception)
        self.assertIn(f"- {partner.name} {record.partner_vat}", message)
        self.assertNotIn(f"- {partner.name} {partner.id}", message)
        self.assertIn(f"- {no_vat.name}", message)
        self.assertNotIn("False", message)

    def test_cash_limit_applies_after_exclusion(self):
        """The received-cash limit applies to the cash left after leaving out
        the payments of invoices excluded from the declaration."""
        partner = self.customer.copy({"name": "Test excluded cash limit"})
        self.model347.received_cash_limit = 6000
        with patch.object(type(self), "taxes_sale", {"S_IVA10S": (5000, 500)}):
            excluded = self._invoice_sale_create(
                "2019-07-01", {"partner_id": partner.id, "not_in_mod347": True}
            )
            included = self._invoice_sale_create(
                "2019-07-01", {"partner_id": partner.id}
            )
        self.assertTrue(excluded.not_in_mod347)
        payment_form = Form(
            self.payment_model.with_context(
                active_model="account.move", active_ids=(excluded | included).ids
            )
        )
        payment_form.journal_id = self.journal_cash
        payment_form.payment_date = "2019-07-01"
        payment_form.save().action_create_payments()
        self.model347.button_calculate()
        records = self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id == partner
        )
        self.assertTrue(records, "the included invoice must still be declared")
        self.assertAlmostEqual(sum(records.mapped("cash_amount")), 0)

    def test_cash_refund_excluded_invoice(self):
        """A cash refund of an excluded invoice does not reduce the cash of
        the included invoices below the limit."""
        partner = self.customer.copy(
            {"name": "Test excluded refund customer", "vat": "ESB87654323"}
        )
        self.model347.received_cash_limit = 6000
        with patch.object(type(self), "taxes_sale", {"S_IVA10S": (8000, 800)}):
            excluded = self._invoice_sale_create(
                "2019-07-01", {"partner_id": partner.id, "not_in_mod347": True}
            )
        with patch.object(type(self), "taxes_sale", {"S_IVA10S": (6000, 600)}):
            excluded_refund = self._invoice_sale_create(
                "2019-07-01",
                {
                    "partner_id": partner.id,
                    "move_type": "out_refund",
                    "not_in_mod347": True,
                },
            )
        with patch.object(type(self), "taxes_sale", {"S_IVA10S": (9000, 900)}):
            included = self._invoice_sale_create(
                "2019-07-01", {"partner_id": partner.id}
            )
        self.assertTrue(excluded.not_in_mod347)
        self.assertTrue(excluded_refund.not_in_mod347)
        for invoice in (excluded, excluded_refund, included):
            payment_form = Form(
                self.payment_model.with_context(
                    active_model="account.move", active_ids=invoice.ids
                )
            )
            payment_form.journal_id = self.journal_cash
            payment_form.payment_date = "2019-07-01"
            payment_form.save().action_create_payments()
        self.model347.button_calculate()
        records = self.model347.partner_record_ids.filtered(
            lambda r: r.partner_id == partner
        )
        self.assertTrue(records)
        self.assertAlmostEqual(sum(records.mapped("cash_amount")), 9900.0)

    def test_mod347_cash_other_company(self):
        """Cash collected by another company of the user is not declared."""
        company_2 = self.env["res.company"].sudo().create({"name": "Company 2"})
        self.env["account.chart.template"].sudo()._load(
            template_code="es_pymes", company=company_2, install_demo=False
        )
        self.env.user.sudo().company_ids = [Command.link(company_2.id)]
        env_2 = self.env(
            context=dict(
                self.env.context,
                company_id=company_2.id,
                allowed_company_ids=[company_2.id, self.company.id],
            )
        )
        # The 18.0 chart creates the cash journal of the company.
        cash_journal = env_2["account.journal"].search(
            [("type", "=", "cash"), ("company_id", "=", company_2.id)],
            limit=1,
        )
        receivable = env_2["account.account"].search(
            [
                ("company_ids", "=", company_2.id),
                ("account_type", "=", "asset_receivable"),
            ],
            limit=1,
        )
        move = env_2["account.move"].create(
            {
                "company_id": company_2.id,
                "journal_id": cash_journal.id,
                "date": "2019-05-01",
                "line_ids": [
                    Command.create(
                        {
                            "account_id": cash_journal.default_account_id.id,
                            "debit": 7000,
                        }
                    ),
                    Command.create(
                        {
                            "account_id": receivable.id,
                            "partner_id": self.customer_2.id,
                            "credit": 7000,
                        }
                    ),
                ],
            }
        )
        move.action_post()
        self.model347.with_context(
            allowed_company_ids=[self.company.id, company_2.id]
        ).button_calculate()
        partner_record = self.model347.partner_record_ids.filtered(
            lambda x: x.partner_id == self.customer_2
        )
        self.assertAlmostEqual(partner_record.amount, 4400)
        # customer_2 shares NIF with customer_5: its record carries the cash
        # of customer_5 but not the 7000 of the other company
        self.assertAlmostEqual(partner_record.cash_amount, 6600)
        self.assertAlmostEqual(self.model347.total_cash_amount, 13200)

    def test_partner_records_group_by_nif(self):
        """QA case B38000022 (partners 37 and 38): two commercial partners
        with the same NIF and purchases of 2140 and 1926 are one person for
        the 3,005.06 limit (Decreto 268/2011 art. 141.Uno.1 and 142.1.b),
        so each purchase below the limit and together above it yield one
        record with both invoices."""
        report = self._create_report("9990000000349")
        country_es = self.env.ref("base.es")
        partner_a = self.supplier.copy(
            {"name": "QA partner 37", "vat": "B38000022", "country_id": country_es.id}
        )
        partner_b = self.supplier.copy(
            {
                "name": "QA partner 38",
                "vat": "ESB38000022",
                "country_id": country_es.id,
            }
        )
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (2140, 0)}):
            invoice_a = self._invoice_purchase_create(
                "2020-01-15", {"partner_id": partner_a.id}
            )
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (1926, 0)}):
            invoice_b = self._invoice_purchase_create(
                "2020-02-15", {"partner_id": partner_b.id}
            )
        report.button_calculate()
        records = report.partner_record_ids
        self.assertEqual(len(records), 1)
        self.assertEqual(records.partner_id, partner_a)
        self.assertEqual(records.partner_vat, "B38000022")
        # 2140 + 10% IVA and 1926 + 10% IVA
        self.assertAlmostEqual(records.amount, 2354.0 + 2118.6)
        self.assertEqual(
            set(records.move_record_ids.mapped("move_id").ids),
            {invoice_a.id, invoice_b.id},
        )

    def test_partner_records_group_by_nif_formats(self):
        """The NIF is normalized with the shared AEAT identifier helper
        (country prefix already parsed by _parse_aeat_vat_info, case removed)
        to group commercial partners; base_vat keeps the with/without ES
        prefix and lowercase forms. With equal amounts the record shows the
        partner with the lowest id."""
        report = self._create_report("9990000000350")
        country_es = self.env.ref("base.es")
        partners = self.env["res.partner"]
        for name, vat in (
            ("Normalized NIF 1", "ESB38000089"),
            ("Normalized NIF 2", "B38000089"),
            ("Normalized NIF 3", "b38000089"),
        ):
            partners |= self.supplier.copy(
                {"name": name, "vat": vat, "country_id": country_es.id}
            )
        self.assertEqual(
            partners.mapped("vat"), ["ESB38000089", "B38000089", "b38000089"]
        )
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (1200, 0)}):
            invoices = self.env["account.move"]
            for partner in partners:
                invoices |= self._invoice_purchase_create(
                    "2020-03-01", {"partner_id": partner.id}
                )
        report.button_calculate()
        records = report.partner_record_ids
        self.assertEqual(len(records), 1)
        self.assertEqual(records.partner_id, partners[0])
        self.assertEqual(records.partner_vat, "B38000089")
        self.assertAlmostEqual(records.amount, 3 * 1320.0)
        self.assertEqual(
            set(records.move_record_ids.mapped("move_id").ids), set(invoices.ids)
        )

    def test_partner_records_without_nif_stay_per_partner(self):
        """Partners without NIF (consumers) keep grouping by commercial
        partner: each below the limit and together above it does not produce a
        record, and each above it keeps its own record."""
        report = self._create_report("9990000000351")
        consumer = self.customer.copy(
            {
                "name": "Spanish consumer",
                "vat": False,
                "country_id": self.env.ref("base.es").id,
            }
        )
        consumer_2 = self.customer.copy(
            {
                "name": "Spanish consumer 2",
                "vat": False,
                "country_id": self.env.ref("base.es").id,
            }
        )
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (2000, 0)}):
            self._invoice_purchase_create("2020-04-01", {"partner_id": consumer.id})
            self._invoice_purchase_create("2020-04-01", {"partner_id": consumer_2.id})
        report.button_calculate()
        self.assertFalse(report.partner_record_ids)
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (1000, 0)}):
            self._invoice_purchase_create("2020-05-01", {"partner_id": consumer.id})
            self._invoice_purchase_create("2020-05-01", {"partner_id": consumer_2.id})
        report.button_calculate()
        records = report.partner_record_ids.filtered(lambda r: r.operation_key == "A")
        self.assertEqual(len(records), 2)
        self.assertEqual(
            set(records.mapped("partner_id").ids), {consumer.id, consumer_2.id}
        )
        for record in records:
            self.assertAlmostEqual(record.amount, 2200.0 + 1100.0)
            self.assertEqual(
                set(record.move_record_ids.mapped("move_id.partner_id").ids),
                {record.partner_id.id},
            )

    def test_cash_moves_group_by_nif(self):
        """Cash receipts of commercial partners sharing a NIF add up for the
        6,000 limit: each partner's 4,400 is below it, together they are above,
        and the merged B record keeps every cash line."""
        report = self._create_report("9990000000352")
        partner_a = self.customer.copy(
            {"name": "Cash NIF partner 1", "vat": "ESB38000071"}
        )
        partner_b = self.customer.copy(
            {
                "name": "Cash NIF partner 2",
                "vat": "B38000071",
                "country_id": self.env.ref("base.es").id,
            }
        )
        with patch.object(type(self), "taxes_sale", {"S_IVA10S": (4000, 400)}):
            invoices = self.env["account.move"]
            for partner in (partner_a, partner_b):
                invoices |= self._invoice_sale_create(
                    "2019-12-01", {"partner_id": partner.id}
                )
        for invoice in invoices:
            payment_form = Form(
                self.payment_model.with_context(
                    active_model="account.move", active_ids=invoice.ids
                )
            )
            payment_form.journal_id = self.journal_cash
            payment_form.payment_date = "2020-01-15"
            payment_form.save().action_create_payments()
        report.button_calculate()
        records = report.partner_record_ids
        self.assertEqual(len(records), 1)
        self.assertEqual(records.partner_id, partner_a)
        self.assertAlmostEqual(records.amount, 0)
        self.assertAlmostEqual(records.cash_amount, 8800)
        self.assertEqual(
            set(records.cash_record_ids.mapped("partner_id").ids),
            {partner_a.id, partner_b.id},
        )

    def test_rent_records_group_by_nif(self):
        """Two commercial partners sharing a NIF that rent the same premises
        are one person: their rents are summed in one rent partner record and
        in one real estate record."""
        self.env.user.groups_id |= self.env.ref(
            "l10n_es_aeat.group_use_aeat_real_estates"
        )
        report = self._create_report("9990000000353", year=2021)
        estate = self.env["l10n.es.aeat.real_estate"].create(
            {
                "partner_id": self.company.partner_id.id,
                "name": "Premises",
                "address_type": "CALLE",
                "address": "Mayor",
                "number_type": "NUM",
                "number": 5,
                "reference": "8374992BV4192Q4560EG",
                "city": "Aravaca",
                "municipality": "Madrid",
                "municipality_code": "28079",
                "zip": "28023",
                "state_id": self.env.ref("base.state_es_m").id,
            }
        )
        country_es = self.env.ref("base.es")
        tenant_a = self.customer.copy(
            {"name": "Rent NIF tenant 1", "vat": "ESB38000063"}
        )
        tenant_b = self.customer.copy(
            {
                "name": "Rent NIF tenant 2",
                "vat": "B38000063",
                "country_id": country_es.id,
            }
        )
        self._invoice_form(tenant_a, "2021-02-01", [(2000, "S_IVA21S", estate)])
        self._invoice_form(tenant_b, "2021-03-01", [(2000, "S_IVA21S", estate)])
        report.button_calculate()
        records = report.partner_record_ids
        self.assertEqual(len(records), 1)
        self.assertEqual(records.partner_id, tenant_a)
        self.assertTrue(records.bussiness_real_estate_rent)
        self.assertAlmostEqual(records.amount, 2 * 2420.0)
        estate_records = report.real_estate_record_ids.filtered("calculated")
        self.assertEqual(len(estate_records), 1)
        self.assertEqual(estate_records.partner_id, tenant_a)
        self.assertEqual(estate_records.real_estate_id, estate)
        self.assertAlmostEqual(estate_records.amount, 2 * 2420.0)

    def test_recompute_merged_nif_record(self):
        """Recomputing a merged record recomputes its whole NIF group and
        shows the partner with the largest amount."""
        report = self._create_report("9990000000354")
        country_es = self.env.ref("base.es")
        partner_a = self.supplier.copy(
            {"name": "Recompute NIF 1", "vat": "B38000022", "country_id": country_es.id}
        )
        partner_b = self.supplier.copy(
            {"name": "Recompute NIF 2", "vat": "B38000022", "country_id": country_es.id}
        )
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (2140, 0)}):
            invoice_a = self._invoice_purchase_create(
                "2020-01-15", {"partner_id": partner_a.id}
            )
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (1926, 0)}):
            invoice_b = self._invoice_purchase_create(
                "2020-02-15", {"partner_id": partner_b.id}
            )
        report.button_calculate()
        record = report.partner_record_ids
        self.assertEqual(record.partner_id, partner_a)
        with patch.object(type(self), "taxes_purchase", {"P_IVA10_SC": (3000, 0)}):
            new_invoice = self._invoice_purchase_create(
                "2020-06-01", {"partner_id": partner_b.id}
            )
        record.button_recompute()
        self.assertEqual(len(report.partner_record_ids), 1)
        self.assertEqual(record.partner_id, partner_b)
        self.assertAlmostEqual(record.amount, 2354.0 + 2118.6 + 3300.0)
        self.assertEqual(
            set(record.move_record_ids.mapped("move_id").ids),
            {invoice_a.id, invoice_b.id, new_invoice.id},
        )
