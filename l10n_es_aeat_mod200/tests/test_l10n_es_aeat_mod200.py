# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from lxml import etree

from odoo import Command, exceptions, fields
from odoo.fields import Domain
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..models.mod200_accounting_map import _num
from ..models.mod200_aeat_spec import BOE_PAGE_SIZES
from ..models.mod200_governance import (
    _clean_es_vat,
    _partner_aeat_name,
    _partner_province_or_country_code,
)
from ..wizards.boe_builder import format_boe_str, format_date_yyyymmdd


@tagged("post_install", "-at_install")
class TestL10nEsAeatMod200(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.country_es = cls.env.ref("base.es")
        cls.state_madrid = cls.env.ref(
            "base.state_es_m", raise_if_not_found=False
        ) or cls.env["res.country.state"].search(
            [("country_id", "=", cls.country_es.id)], limit=1
        )
        cls.company = cls.env["res.company"].create(
            {
                "name": "Acysos Sociedades Test S.L.",
                "vat": "ESB12345674",
                "street": "Calle Alcalá 100",
                "city": "Madrid",
                "zip": "28009",
                "state_id": cls.state_madrid.id,
                "country_id": cls.country_es.id,
                "phone": "910123456",
                "email": "fiscal@acysos-test.es",
                "currency_id": cls.env.ref("base.EUR").id,
                "l10n_es_mod200_cnae_code": "6201",
            }
        )
        cls.env["account.chart.template"].try_loading(
            "es_pymes", company=cls.company, install_demo=False
        )
        cls.company_bank = cls.env["res.partner.bank"].create(
            {
                "acc_number": "ES5900496608132665031369",
                "partner_id": cls.company.partner_id.id,
                "company_id": cls.company.id,
            }
        )
        cls.admin_partner = cls.env["res.partner"].create(
            {
                "name": "GARCIA PEREZ IGNACIO",
                "is_company": False,
                "vat": "ES12345678Z",
                "street": "Gran Via 1",
                "city": "Madrid",
                "zip": "28013",
                "country_id": cls.country_es.id,
            }
        )
        cls.journal_misc = cls.env["account.journal"].search(
            [("company_id", "=", cls.company.id), ("type", "=", "general")],
            limit=1,
        )

        # Lookup PGC accounts
        cls.acc_100 = cls._find_acc("100")
        cls.acc_572 = cls._find_acc("572")
        cls.acc_705 = cls._find_acc("705")
        cls.acc_623 = cls._find_acc("623")
        cls.acc_678 = cls._find_acc("678")
        cls.acc_473 = cls._find_acc("473")
        cls.acc_6300 = cls._find_acc("6300")
        cls.acc_4752 = cls._find_acc("4752")
        cls.acc_4709 = cls._find_acc("4709")

        # Post 2025 accounting entries
        cls._post_entry(
            "2025-01-02",
            "Constitución capital social",
            [
                (cls.acc_572, 50000.0, 0.0, "Aportación bancaria"),
                (cls.acc_100, 0.0, 50000.0, "Capital social"),
            ],
        )
        cls._post_entry(
            "2025-06-15",
            "Facturación servicios con retención",
            [
                (cls.acc_572, 118500.0, 0.0, "Cobro cliente"),
                (cls.acc_473, 1500.0, 0.0, "Retención soportada cliente"),
                (cls.acc_705, 0.0, 120000.0, "Prestación de servicios"),
            ],
        )
        cls._post_entry(
            "2025-07-10",
            "Gastos servicios profesionales y sanción",
            [
                (cls.acc_623, 30000.0, 0.0, "Servicios profesionales"),
                (cls.acc_678, 2000.0, 0.0, "Sanción administrativa no deducible"),
                (cls.acc_572, 0.0, 32000.0, "Pago proveedores"),
            ],
        )
        cls._post_entry(
            "2025-04-20",
            "Mod 202 1P 2025",
            [
                (cls.acc_473, 3000.0, 0.0, "Pago fraccionado Mod 202 1P"),
                (cls.acc_572, 0.0, 3000.0, "Cargo banco Mod 202"),
            ],
        )
        cls._post_entry(
            "2025-12-31",
            "Devengo contable Impuesto sobre Sociedades",
            [
                (cls.acc_6300, 15000.0, 0.0, "Gasto impuesto corriente"),
                (cls.acc_4752, 0.0, 15000.0, "HP acreedora por IS"),
            ],
        )

    @classmethod
    def _find_acc(cls, prefix):
        acc = (
            cls.env["account.account"]
            .with_company(cls.company)
            .search(
                Domain.AND(
                    [
                        Domain("company_ids", "in", [cls.company.id]),
                        Domain("code", "=like", f"{prefix}%"),
                    ]
                ),
                limit=1,
            )
        )
        assert acc, f"Account {prefix}% not found in es_pymes"
        return acc

    @classmethod
    def _post_entry(cls, date_str, ref, lines):
        move = (
            cls.env["account.move"]
            .with_company(cls.company)
            .create(
                {
                    "date": date_str,
                    "journal_id": cls.journal_misc.id,
                    "ref": ref,
                    "company_id": cls.company.id,
                    "line_ids": [
                        Command.create(
                            {
                                "account_id": acc.id,
                                "debit": debit,
                                "credit": credit,
                                "name": label,
                            }
                        )
                        for acc, debit, credit, label in lines
                    ],
                }
            )
        )
        move.action_post()
        return move

    def _create_base_report(self, **extra_vals):
        vals = {
            "company_id": self.company.id,
            "company_vat": "B12345674",
            "year": 2025,
            "period_type": "0A",
            "date_start": fields.Date.to_date("2025-01-01"),
            "date_end": fields.Date.to_date("2025-12-31"),
            "cnae_code": "6201",
            "contact_name": "IGNACIO GARCIA PEREZ",
            "contact_phone": "910123456",
            "contact_email": "fiscal@acysos-test.es",
            "partner_bank_id": self.company_bank.id,
            "journal_id": self.journal_misc.id,
            "counterpart_account_id": self.acc_4752.id,
            "withholding_account_id": self.acc_473.id,
            "tax_expense_account_id": self.acc_6300.id,
            "beneficial_owner_partner_id": self.admin_partner.id,
            "beneficial_owner_birthdate": fields.Date.to_date("1980-05-14"),
            "secretary_partner_id": self.admin_partner.id,
        }
        vals.update(extra_vals)
        report = (
            self.env["l10n.es.aeat.mod200.report"]
            .with_company(self.company)
            .create(vals)
        )
        report._onchange_beneficial_owner_partner_id()
        report._onchange_secretary_partner_id()
        return report

    def test_01_pymes_calculation_liquidation_and_post(self):
        report = self._create_base_report(
            administrator_ids=[
                Command.create(
                    {
                        "partner_id": self.admin_partner.id,
                        "vat": "12345678Z",
                        "person_type": "F",
                        "is_representative": True,
                        "name": "GARCIA PEREZ IGNACIO",
                        "fiscal_address": "GRAN VIA 1",
                        "province_code": "28",
                    }
                )
            ],
            participation_in_ids=[
                Command.create(
                    {
                        "partner_id": self.admin_partner.id,
                        "vat": "12345678Z",
                        "person_type": "F",
                        "is_representative": True,
                        "name": "GARCIA PEREZ IGNACIO",
                        "province_country_code": "28",
                        "nominal_value": 50000.0,
                        "percentage": 100.0,
                    }
                )
            ],
        )
        report.button_calculate()
        self.assertEqual(report.state, "calculated")
        self.assertEqual(report.exercise_type, "1")

        # Verify Balance & PyG from MIS Builder (es_pymes)
        self.assertAlmostEqual(report.balance_diff, 0.0, places=2)
        self.assertAlmostEqual(report.box_00180, 138000.0, places=2)
        self.assertAlmostEqual(report.box_00252, 138000.0, places=2)
        self.assertAlmostEqual(report.box_00255, 120000.0, places=2)
        self.assertAlmostEqual(report.box_00325, 88000.0, places=2)
        self.assertAlmostEqual(report.box_00326, -15000.0, places=2)
        self.assertAlmostEqual(report.box_00500, 73000.0, places=2)

        # Automatic corporate tax correction [00301] = 15,000 -> [00501] = 88,000
        self.assertAlmostEqual(report.box_00301, 15000.0, places=2)
        self.assertAlmostEqual(report.box_00501, 88000.0, places=2)

        # Add Fines and Penalties [01815] (+2,000), Capitalization Reserve (5,000),
        # and Tax Losses (6,000 + 4,000)
        adj_fines = self.env["l10n.es.aeat.mod200.adjustment.type"].search(
            [("box_increase", "=", "01815")], limit=1
        )
        self.assertTrue(adj_fines)
        report.write(
            {
                "adjustment_line_ids": [
                    Command.create(
                        {
                            "adjustment_type_id": adj_fines.id,
                            "nature": "permanent",
                            "increase_amount": 2000.0,
                        }
                    )
                ],
                "box_01032": 5000.0,
                "bin_line_ids": [
                    Command.create({"origin_year": "2023", "pending_start": 6000.0}),
                    Command.create({"origin_year": "2024", "pending_start": 4000.0}),
                ],
                "box_00565": 750.0,
            }
        )
        report.action_auto_compensate_bins()
        report._initialize_profit_allocation()

        self.assertAlmostEqual(report.box_00417, 2000.0, places=2)
        self.assertAlmostEqual(report.box_00550, 90000.0, places=2)
        self.assertAlmostEqual(report.box_00547, 10000.0, places=2)
        self.assertAlmostEqual(report.box_00552, 75000.0, places=2)
        self.assertAlmostEqual(report.box_01330, 75000.0, places=2)
        self.assertAlmostEqual(report.box_00562, 18750.0, places=2)
        self.assertAlmostEqual(report.box_00592, 18000.0, places=2)
        # Withholding (1,500) + Mod 202 1P (3,000) detected from 473
        self.assertAlmostEqual(report.box_01766, 1500.0, places=2)
        self.assertAlmostEqual(report.box_00601, 3000.0, places=2)
        self.assertAlmostEqual(report.box_00621, 13500.0, places=2)
        self.assertEqual(report.declaration_type, "U")
        self.assertEqual(report.error_count, 0, report.validation_summary)

        # Confirm and post settlement journal entry
        report.button_confirm()
        self.assertEqual(report.state, "done")
        report.button_post()
        self.assertEqual(report.state, "posted")
        self.assertTrue(report.move_id)
        self.assertEqual(report.move_id.state, "posted")

        # Unpost & test full accrual posting mode
        report.button_unpost()
        report.button_recover()
        report.accrue_corporate_tax_expense = True
        report.button_calculate()
        report.button_confirm()
        report.button_post()
        self.assertEqual(report.move_id.state, "posted")

    def test_02_boe_export_dr200e25_exact_byte_sizes(self):
        # Include 6 administrators to verify complementary page <T20002000>C generation
        admin_cmds = [
            Command.create(
                {
                    "vat": f"1234567{i}Z",
                    "person_type": "F",
                    "is_representative": i == 0,
                    "name": f"ADMINISTRADOR NUMERO {i}",
                    "fiscal_address": "CALLE MAYOR 1",
                    "province_code": "28",
                }
            )
            for i in range(6)
        ]
        adj_fines = self.env["l10n.es.aeat.mod200.adjustment.type"].search(
            [("box_increase", "=", "01815")], limit=1
        )
        report = self._create_base_report(
            administrator_ids=admin_cmds,
            adjustment_line_ids=[
                Command.create(
                    {
                        "adjustment_type_id": adj_fines.id,
                        "nature": "permanent",
                        "increase_amount": 2000.0,
                    }
                )
            ],
            bin_line_ids=[
                Command.create(
                    {
                        "origin_year": "2024",
                        "pending_start": 5000.0,
                        "applied_amount": 5000.0,
                    }
                )
            ],
        )
        report.button_calculate()
        report.button_confirm()

        wizard = (
            self.env["l10n.es.aeat.report.export_to_boe"]
            .with_context(active_model=report._name, active_id=report.id)
            .create({})
        )
        wizard.action_get_file()
        self.assertEqual(wizard.name, "B12345674_2025_mod200.200")
        boe_bytes = base64.decodebytes(wizard.data)
        boe_str = boe_bytes.decode("iso-8859-1")

        self.assertTrue(boe_str.startswith("<T200020250A0000><AUX>"))
        self.assertTrue(boe_str.endswith("</T200020250A0000>"))
        self.assertEqual(boe_str[92:96], "ODOO")
        self.assertEqual(boe_str[100:109], "G87846952")
        self.assertEqual(boe_str[322:328], "</AUX>")

        body = boe_str[328:-18]
        # Parse sequential pages <T200XXXXX>...</T200XXXXX>
        pos = 0
        found_pages = []
        code_to_sheet = {
            "01000": "DP200001",
            "01B00": "DP200001B",
            "02000": "DP200002",
            "02B00": "DP200002B",
            "03000": "DP200003",
            "04000": "DP200004",
            "05000": "DP200005",
            "06000": "DP200006",
            "07000": "DP200007",
            "08000": "DP200008",
            "12000": "DP200012",
            "13000": "DP200013",
            "14000": "DP200014",
            "14B00": "DP200014B",
            "15000": "DP200015",
            "20000": "DP200020",
            "20B00": "DP200020B",
            "20D00": "DP200020D",
            "DID00": "DP200DID",
        }
        while pos < len(body):
            self.assertEqual(body[pos : pos + 5], "<T200")
            pcode = body[pos + 5 : pos + 10]
            end_tag = f"</T200{pcode}>"
            end_idx = body.index(end_tag, pos) + len(end_tag)
            chunk = body[pos:end_idx]
            sheet_name = code_to_sheet[pcode]
            self.assertEqual(
                len(chunk.encode("iso-8859-1")),
                BOE_PAGE_SIZES[sheet_name],
                f"Wrong byte length for page {pcode}",
            )
            found_pages.append((pcode, chunk[11]))
            pos = end_idx

        self.assertEqual(pos, len(body))
        # Two 02000 pages: first main (' '), second complementary ('C')
        p02_flags = [comp for code, comp in found_pages if code == "02000"]
        self.assertEqual(p02_flags, [" ", "C"])
        self.assertIn(("20000", " "), found_pages)
        self.assertIn("19800514", body)
        self.assertNotIn("CALLE MAYOR 1", body)
        self.assertEqual(found_pages[-1][0], "DID00")

        # Verify conditional BOE fields:
        # - DP200002B pos 2273 blank for NIF (1) vs populated for Passport (3)
        p02b_nif = report.get_boe_pages_02b()[0]
        self.assertEqual(p02b_nif[2272:2274], "  ")
        # - DP200014 pos 30 zero without SOCIMI character
        p14_std = report.get_boe_page_14()
        self.assertEqual(p14_std[29:46], "0" * 17)
        # Activate [00021] (establishment/admin domicile) and [00012] (SOCIMI)
        chars_special = self.env["l10n.es.aeat.mod200.character"].search(
            [("code", "in", ["00021", "00012"])]
        )
        report.write(
            {
                "character_ids": [Command.set(chars_special.ids)],
                "beneficial_owner_id_type": "3",
                "beneficial_owner_id_country_id": self.country_es.id,
            }
        )
        self.assertIn("CALLE MAYOR 1", report.get_boe_pages_02()[0])
        self.assertEqual(report.get_boe_pages_02b()[0][2272:2274], "ES")
        self.assertNotEqual(report.get_boe_page_14()[29:46], "0" * 17)

    def test_03_xml_export_xsd_validation_pymes_and_normal_ecpn(self):
        schema_path = (
            Path(__file__).resolve().parent.parent / "schemas" / "mod2002025.xsd"
        )
        xml_schema = etree.XMLSchema(etree.parse(str(schema_path)))

        # 1. PYMES XML validation
        report_pymes = self._create_base_report(
            balance_type="3", pyg_type="3", ecpn_type="0"
        )
        report_pymes.button_calculate()
        act = report_pymes.action_open_export_xml_wizard()
        wiz = self.env["l10n.es.aeat.mod200.export.xml.wizard"].browse(act["res_id"])
        raw_xml = base64.decodebytes(wiz.data)
        self.assertNotIn(b"\n", raw_xml)
        self.assertNotIn(b"\r", raw_xml)
        xml_doc = etree.fromstring(raw_xml)
        self.assertTrue(xml_schema.validate(xml_doc), xml_schema.error_log)
        self.assertEqual(xml_doc.findtext(".//Pagina07/T00255"), "120000.00")
        self.assertEqual(xml_doc.findtext(".//Pagina05/T00188"), "50000.00")

        # 2. Normal + ECPN XML validation
        report_normal = self._create_base_report(
            balance_type="1", pyg_type="1", ecpn_type="1"
        )
        report_normal.button_calculate()
        self.assertAlmostEqual(report_normal.balance_diff, 0.0, places=2)
        act_norm = report_normal.action_open_export_xml_wizard()
        wiz_norm = self.env["l10n.es.aeat.mod200.export.xml.wizard"].browse(
            act_norm["res_id"]
        )
        xml_doc_norm = etree.fromstring(base64.decodebytes(wiz_norm.data))
        self.assertTrue(xml_schema.validate(xml_doc_norm), xml_schema.error_log)
        # In Normal mode, T00257 (Provision of services) is emitted and
        # T00255 parent is omitted
        self.assertIsNone(xml_doc_norm.find(".//Pagina07/T00255"))
        self.assertEqual(xml_doc_norm.findtext(".//Pagina07/T00257"), "120000.00")
        self.assertIsNotNone(xml_doc_norm.find(".//CambiosPN"))

    def test_04_dual_scale_microenterprise_and_refund_did(self):
        # Verify Law 7/2024 (DT 44a LIS) automatic micro-enterprise scale onchange
        micro_new = self.env["l10n.es.aeat.mod200.report"].new(
            {"char_00088_microenterprise": False, "year": 2025, "tax_rate": 25.0}
        )
        micro_new._onchange_char_00088_microenterprise()
        self.assertEqual(micro_new.tax_rate, 25.0)
        micro_new.char_00088_microenterprise = True
        micro_new._onchange_char_00088_microenterprise()
        self.assertEqual((micro_new.tax_rate, micro_new.tax_rate_second), (21.0, 22.0))
        micro_new.year = 2026
        micro_new._onchange_char_00088_microenterprise()
        self.assertEqual((micro_new.tax_rate, micro_new.tax_rate_second), (19.0, 21.0))
        micro_new.year = 2027
        micro_new._onchange_char_00088_microenterprise()
        self.assertEqual((micro_new.tax_rate, micro_new.tax_rate_second), (17.0, 20.0))

        report = self._create_base_report(
            char_00088_microenterprise=True,
            tax_rate=17.0,
            use_dual_tax_scale=True,
            tax_rate_second=20.0,
            dual_scale_threshold=50000.0,
            payment_method="refund_transfer",
        )
        report.button_calculate()
        # box_01330 = 88,000 -> 50,000 * 17% (8,500) + 38,000 * 20% (7,600) = 16,100
        self.assertAlmostEqual(report.box_00562, 16100.0, places=2)
        self.assertEqual(report._format_boe_tax_rate_00558(), "1720")

        # Add extra fractional payments to force a refund (< 0)
        report.write({"box_00603": 15000.0})
        # 16,100 - 1,500 (wh) - 3,000 (1P) - 15,000 (2P) = -3,400.00
        self.assertAlmostEqual(report.box_00621, -3400.0, places=2)
        self.assertEqual(report.declaration_type, "D")
        did_page = report.get_boe_page_did()
        self.assertEqual(len(did_page), BOE_PAGE_SIZES["DP200DID"])
        # Pos 207 (0-indexed 206) = 'D', Pos 242 (0-indexed 241) = '1' (SEPA ES),
        # Pos 243..266 = IBAN
        self.assertEqual(did_page[206], "D")
        self.assertEqual(did_page[241], "1")
        self.assertTrue(did_page[242:276].startswith("ES5900496608132665031369"))
        # Verify smart actions, primary form/list views (header buttons), and XLSX
        views_res = self.env["l10n.es.aeat.mod200.report"].get_views(
            [(False, "list"), (False, "form")]
        )
        form_arch = views_res["views"]["form"]["arch"]
        self.assertIn('name="button_calculate"', form_arch)
        self.assertIn('name="button_recalculate"', form_arch)
        self.assertIn('name="button_confirm"', form_arch)
        self.assertIn('name="action_open_export_xml_wizard"', form_arch)
        self.assertIn("Export to BOE", form_arch)
        self.assertTrue(
            re.match(r"^ir\.actions\.", report.action_open_mis_balance()["type"])
        )
        xlsx_report = self.env.ref("l10n_es_aeat_mod200.action_report_mod200_xlsx")
        xlsx_bytes, ext = xlsx_report._render_xlsx(
            xlsx_report.report_name, report.ids, {}
        )
        self.assertEqual(ext, "xlsx")
        self.assertTrue(len(xlsx_bytes) > 100)

        # Verify English source label and Spanish es.po translation when es_ES is active
        en_meta = (
            self.env["l10n.es.aeat.mod200.report"]
            .with_context(lang="en_US")
            .fields_get(["box_00601"])
        )
        self.assertEqual(
            en_meta["box_00601"]["string"],
            "[00601] 1st Form 202 instalment payment (State)",
        )
        self.env["res.lang"]._activate_lang("es_ES")
        self.env["ir.module.module"]._load_module_terms(
            ["l10n_es_aeat_mod200"], ["es_ES"], overwrite=True
        )
        es_meta = (
            self.env["l10n.es.aeat.mod200.report"]
            .with_context(lang="es_ES")
            .fields_get(["box_00601"])
        )
        self.assertEqual(
            es_meta["box_00601"]["string"],
            "[00601] 1er pago fraccionado Modelo 202 (Estado)",
        )

    def test_05_governance_helpers_onchanges_and_company_defaults(self):
        # 1. Pure helper unit checks (governance, accounting map, BOE formatters)
        self.assertEqual(_num(None), 0.0)
        self.assertEqual(_num("invalid"), 0.0)
        self.assertAlmostEqual(_num("12.346"), 12.35, places=2)
        self.assertEqual(format_boe_str(None, 5), "     ")
        self.assertEqual(format_boe_str("AB", 5, align=">"), "   AB")
        self.assertEqual(format_boe_str("A\r\nB<C>", 7), "A B C  ")
        self.assertEqual(format_date_yyyymmdd(False), "00000000")
        self.assertEqual(_clean_es_vat(""), "")
        self.assertEqual(_clean_es_vat("ES-B12.345.674"), "B12345674")
        self.assertEqual(_partner_aeat_name(False), "")
        self.assertEqual(
            _partner_aeat_name(
                SimpleNamespace(
                    is_company=False,
                    lastname="GARCIA",
                    lastname2="PEREZ",
                    firstname="IGNACIO",
                    name="IGNORED",
                )
            ),
            "GARCIA PEREZ IGNACIO",
        )
        self.assertEqual(
            _partner_aeat_name(
                SimpleNamespace(
                    is_company=False,
                    lastname=" ",
                    lastname2="",
                    firstname="",
                    name="FALLBACK NAME",
                )
            ),
            "FALLBACK NAME",
        )
        self.assertEqual(_partner_province_or_country_code(False), "")
        country_fr = self.env.ref("base.fr")
        partner_fr = self.env["res.partner"].create(
            {"name": "Partner FR", "country_id": country_fr.id, "zip": "75001"}
        )
        self.assertEqual(_partner_province_or_country_code(partner_fr), "FR")
        self.assertEqual(_partner_province_or_country_code(self.admin_partner), "28")
        partner_state_only = self.env["res.partner"].create(
            {
                "name": "Partner State M",
                "country_id": self.country_es.id,
                "state_id": self.env.ref("base.state_es_m").id,
            }
        )
        self.assertEqual(_partner_province_or_country_code(partner_state_only), "28")
        self.assertEqual(
            _partner_province_or_country_code(
                SimpleNamespace(
                    country_id=False,
                    zip="",
                    state_id=SimpleNamespace(code="8"),
                )
            ),
            "08",
        )
        self.assertEqual(
            _partner_province_or_country_code(
                SimpleNamespace(country_id=False, zip="", state_id=False)
            ),
            "",
        )

        # 2. Character display_name branches & Governance model onchanges
        char_norm = self.env["l10n.es.aeat.mod200.character"].search(
            [("code", "=", "00006")], limit=1
        )
        self.assertIn("[00006]", char_norm.display_name)
        char_p = self.env["l10n.es.aeat.mod200.character"].create(
            {"code": "P0999", "name": "Special P flag", "boe_pos": 999}
        )
        self.assertEqual(char_p.display_name, "Special P flag")

        adm_empty = self.env["l10n.es.aeat.mod200.administrator"].new({})
        adm_empty._onchange_partner_id()
        adm_filled = self.env["l10n.es.aeat.mod200.administrator"].new(
            {"partner_id": self.admin_partner.id}
        )
        adm_filled._onchange_partner_id()
        self.assertEqual(adm_filled.vat, "12345678Z")
        self.assertEqual(adm_filled.province_code, "28")

        base_rep = self._create_base_report()
        pout_empty = self.env["l10n.es.aeat.mod200.participation.out"].new(
            {"report_id": base_rep.id}
        )
        pout_empty._onchange_partner_id()
        pout_filled = self.env["l10n.es.aeat.mod200.participation.out"].new(
            {"report_id": base_rep.id, "partner_id": self.admin_partner.id}
        )
        pout_filled._onchange_partner_id()
        self.assertEqual(pout_filled.vat, "12345678Z")
        base_rep.unlink()

        pin_comp = self.env["l10n.es.aeat.mod200.participation.in"].new(
            {"company_default_id": self.company.id}
        )
        self.assertEqual(pin_comp.currency_id, self.company.currency_id)
        pin_comp._onchange_partner_id()
        pin_comp.partner_id = self.admin_partner
        pin_comp._onchange_partner_id()
        self.assertEqual(pin_comp.vat, "12345678Z")

        rep_empty = self.env["l10n.es.aeat.mod200.representative"].new({})
        rep_empty._onchange_partner_id()
        rep_filled = self.env["l10n.es.aeat.mod200.representative"].new(
            {"partner_id": self.admin_partner.id}
        )
        rep_filled._onchange_partner_id()
        self.assertEqual(rep_filled.vat, "12345678Z")

        # 3. Company defaults auto-population & sequence creation on create()
        self.company.write(
            {
                "l10n_es_mod200_beneficial_owner_id": self.admin_partner.id,
                "l10n_es_mod200_beneficial_owner_birthdate": "1980-05-14",
                "l10n_es_mod200_secretary_partner_id": self.admin_partner.id,
                "l10n_es_mod200_tax_expense_account_id": self.acc_6300.id,
                "l10n_es_mod200_tax_payable_account_id": self.acc_4752.id,
                "l10n_es_mod200_tax_receivable_account_id": self.acc_4709.id,
                "l10n_es_mod200_withholding_account_id": self.acc_473.id,
                "l10n_es_mod200_administrator_ids": [
                    Command.create(
                        {
                            "partner_id": self.admin_partner.id,
                            "vat": "12345678Z",
                            "person_type": "F",
                            "name": "GARCIA PEREZ IGNACIO",
                            "fiscal_address": "GRAN VIA 1",
                            "province_code": "28",
                        }
                    )
                ],
                "l10n_es_mod200_shareholder_ids": [
                    Command.create(
                        {
                            "partner_id": self.admin_partner.id,
                            "vat": "12345678Z",
                            "person_type": "F",
                            "name": "GARCIA PEREZ IGNACIO",
                            "province_country_code": "28",
                            "nominal_value": 50000.0,
                            "percentage": 100.0,
                        }
                    )
                ],
                "l10n_es_mod200_representative_ids": [
                    Command.create(
                        {
                            "partner_id": self.admin_partner.id,
                            "name": "GARCIA PEREZ IGNACIO",
                            "vat": "12345678Z",
                            "power_date": "2024-01-15",
                            "notary": "NOTARIO MADRID",
                        }
                    )
                ],
            }
        )
        self.env["ir.sequence"].sudo().search(
            [
                ("name", "=", "aeat200-sequence"),
                ("company_id", "=", self.company.id),
            ]
        ).unlink()
        auto_rep = (
            self.env["l10n.es.aeat.mod200.report"]
            .with_company(self.company)
            .create(
                {
                    "company_id": self.company.id,
                    "company_vat": "B12345674",
                    "year": 2026,
                    "period_type": "0A",
                    "contact_name": "IGNACIO GARCIA PEREZ",
                    "contact_phone": "910123456",
                }
            )
        )
        self.assertEqual(auto_rep.partner_bank_id, self.company_bank)
        self.assertEqual(auto_rep.counterpart_account_id, self.acc_4752)
        self.assertEqual(len(auto_rep.administrator_ids), 1)
        self.assertEqual(len(auto_rep.participation_in_ids), 1)
        self.assertEqual(len(auto_rep.legal_representative_ids), 1)
        auto_rep.beneficial_owner_birthdate = False
        auto_rep._onchange_beneficial_owner_partner_id()
        self.assertEqual(
            str(auto_rep.beneficial_owner_birthdate),
            "1980-05-14",
        )
        auto_rep.beneficial_owner_partner_id = False
        auto_rep._onchange_beneficial_owner_partner_id()
        auto_rep.secretary_partner_id = False
        auto_rep._onchange_secretary_partner_id()
        self.assertFalse(auto_rep._find_account_by_prefix(self.company, ("99999",)))

        # 4. AEAT partner check smart action (with and without VAT contacts)
        with patch.object(
            type(self.admin_partner), "aeat_check_partner", return_value=True
        ) as mock_check:
            self.assertTrue(auto_rep.action_check_governance_partners_aeat())
            self.assertTrue(mock_check.called)
        empty_gov_rep = self._create_base_report(
            beneficial_owner_partner_id=False,
            secretary_partner_id=False,
        )
        empty_gov_rep.write(
            {
                "administrator_ids": [Command.clear()],
                "participation_in_ids": [Command.clear()],
                "legal_representative_ids": [Command.clear()],
            }
        )
        with self.assertRaises(exceptions.UserError):
            empty_gov_rep.action_check_governance_partners_aeat()

    def test_06_abbreviated_ecpn_boe_pages_reserves_and_did_variants(self):
        # Post prior-year opening balances and current-year equity variations
        acc_112 = self._find_acc("112")
        acc_120 = self._find_acc("120")
        acc_118 = self._find_acc("118")
        acc_557 = self._find_acc("557")
        self._post_entry(
            "2024-12-30",
            "Saldos apertura patrimonio neto",
            [
                (self.acc_572, 25000.0, 0.0, "Bancos apertura"),
                (acc_112, 0.0, 15000.0, "Reserva legal apertura"),
                (acc_120, 0.0, 10000.0, "Remanente apertura"),
            ],
        )
        self._post_entry(
            "2025-05-10",
            "Variaciones patrimonio neto y dividendo a cuenta",
            [
                (self.acc_572, 8000.0, 0.0, "Aportación socios banco"),
                (acc_557, 2000.0, 0.0, "Dividendo a cuenta"),
                (acc_118, 0.0, 10000.0, "Aportaciones de socios"),
            ],
        )

        adj_p12 = self.env["l10n.es.aeat.mod200.adjustment.type"].create(
            {
                "page": "12",
                "code": "T12",
                "name": "Test Page 12 Dual Adjustment",
                "box_increase": "01815",
                "pos_increase": 183,
                "box_decrease": "01816",
                "pos_decrease": 200,
                "default_nature": "temp_current",
            }
        )
        adj_p13 = self.env["l10n.es.aeat.mod200.adjustment.type"].create(
            {
                "page": "13",
                "code": "T13",
                "name": "Test Page 13 Dual Adjustment",
                "box_increase": "00355",
                "pos_increase": 13,
                "box_decrease": "00356",
                "pos_decrease": 30,
                "default_nature": "temp_prior",
            }
        )

        rep_cmds = [
            Command.create(
                {
                    "name": f"APODERADO NUMERO {i}",
                    "vat": f"8765432{i}X",
                    "power_date": "2023-06-01",
                    "notary": "NOTARIA 1",
                }
            )
            for i in range(4)
        ]
        report = self._create_base_report(
            balance_type="2",
            pyg_type="2",
            ecpn_type="2",
            target_move="all",
            statement_type="C",
            previous_number="2000000000001",
            rectificative_reason="discrepancy",
            cancel_direct_debit=True,
            rectif_prev_to_pay_a=1200.0,
            rectif_prev_cancelled_b=600.0,
            prior_turnover_bracket="2",
            fiscal_group_number="0012/25",
            parent_country_id=self.country_es.id,
            has_agri_livestock=True,
            char_00039_mercantile_group=True,
            beneficial_owner_exempt=True,
            participation_out_ids=[
                Command.create(
                    {
                        "vat": "B98765432",
                        "name": "FILIAL PARTICIPADA SL",
                        "province_country_code": "28",
                        "percentage": 50.0,
                        "nominal_value": 10000.0,
                        "book_value": 12000.0,
                        "dividend_income": 1000.0,
                        "val_corr_pyg": 100.0,
                        "rev_impairment_dt16": 50.0,
                        "investee_capital": 20000.0,
                        "investee_reserves": 5000.0,
                        "investee_last_result": 3000.0,
                    }
                )
            ],
            participation_in_ids=[
                Command.create(
                    {
                        "vat": "12345678Z",
                        "person_type": "F",
                        "is_representative": True,
                        "name": "GARCIA PEREZ IGNACIO",
                        "province_country_code": "28",
                        "nominal_value": 50000.0,
                        "percentage": 100.0,
                    }
                )
            ],
            legal_representative_ids=rep_cmds,
            adjustment_line_ids=[
                Command.create(
                    {
                        "adjustment_type_id": adj_p12.id,
                        "nature": "temp_current",
                        "increase_amount": 1500.0,
                        "decrease_amount": 500.0,
                    }
                ),
                Command.create(
                    {
                        "adjustment_type_id": adj_p13.id,
                        "nature": "temp_prior",
                        "increase_amount": 800.0,
                        "decrease_amount": 300.0,
                    }
                ),
            ],
            reserve_line_ids=[
                Command.create(
                    {
                        "reserve_type": "capitalization",
                        "origin_year": "2024",
                        "pending_or_generated": 2000.0,
                        "applied_or_added": 1500.0,
                        "reserve_allocated": 1500.0,
                    }
                ),
                Command.create(
                    {
                        "reserve_type": "leveling",
                        "origin_year": "2025",
                        "pending_or_generated": 3000.0,
                        "applied_or_added": 1000.0,
                        "reserve_allocated": 2000.0,
                    }
                ),
            ],
        )
        report.button_calculate()
        self.assertAlmostEqual(report.balance_diff, 0.0, places=2)
        self.assertEqual(
            report.participation_out_ids[0].valuation_effect_bi,
            150.0,
        )
        self.assertEqual(report.reserve_line_ids[0].pending_future, 500.0)

        # Validate Abbreviated ECPN XML against XSD & BOE pages (10, 11, 20B, 21, 02B C)
        act_xml = report.action_open_export_xml_wizard()
        wiz_xml = self.env["l10n.es.aeat.mod200.export.xml.wizard"].browse(
            act_xml["res_id"]
        )
        self.assertTrue(wiz_xml.data)
        wiz_no_xsd = self.env["l10n.es.aeat.mod200.export.xml.wizard"].create(
            {"report_id": report.id, "validate_xsd": False}
        )
        self.assertTrue(wiz_no_xsd._build_xml_bytes())

        boe_ecpn2 = report.generate_full_boe_content().decode("iso-8859-1")
        self.assertIn("<T20010000>", boe_ecpn2)
        self.assertIn("<T20011000>", boe_ecpn2)
        self.assertNotIn("<T20009000>", boe_ecpn2)
        self.assertIn("<T20020B00>", boe_ecpn2)
        self.assertIn("<T20021000>", boe_ecpn2)
        self.assertIn("<T20002B00>C", boe_ecpn2)

        # Normal ECPN in BOE includes page 09; include_did_in_boe=False omits DID00
        report.write({"ecpn_type": "1", "include_did_in_boe": False})
        report.button_recalculate()
        boe_ecpn1 = report.generate_full_boe_content().decode("iso-8859-1")
        self.assertIn("<T20009000>", boe_ecpn1)
        self.assertNotIn("<T200DID00>", boe_ecpn1)

        # Manual override & toggling ecpn_type '1' -> '0' -> '2' on recalculate
        line_cash = report.accounting_line_ids.filtered(
            lambda line: line.page == "04" and line.box_code == "00176"
        )[:1]
        orig_cash = line_cash.computed_amount
        line_cash.write({"manual_override": True, "manual_amount": orig_cash + 10.0})
        report.write({"ecpn_type": "0"})
        report.button_recalculate()
        self.assertFalse(
            report.accounting_line_ids.filtered(
                lambda line: line.page in ("09", "10", "11")
            )
        )
        self.assertAlmostEqual(line_cash.amount, orig_cash + 10.0, places=2)
        report.write({"ecpn_type": "2"})
        report.button_recalculate()
        self.assertTrue(
            report.accounting_line_ids.filtered(lambda line: line.page == "10")
        )

        # Foreign SEPA (mark '2') and non-SEPA international transfer ('X', mark '3')
        country_fr = self.env.ref("base.fr")
        bank_fr = self.env["res.bank"].create(
            {
                "name": "BANQUE TEST",
                "bic": "BNPAFRPP",
                "street": "RUE DE PARIS 1",
                "city": "PARIS",
                "country": country_fr.id,
            }
        )
        pbank_fr = self.env["res.partner.bank"].create(
            {
                "acc_number": "FR7630006000011234567890189",
                "partner_id": self.company.partner_id.id,
                "bank_id": bank_fr.id,
            }
        )
        report.write(
            {
                "partner_bank_id": pbank_fr.id,
                "box_00603": 50000.0,
                "payment_method": "refund_transfer",
            }
        )
        did_sepa = report.get_boe_page_did()
        self.assertEqual(did_sepa[241], "2")

        pbank_us = self.env["res.partner.bank"].create(
            {
                "acc_number": "US99000123456789",
                "partner_id": self.company.partner_id.id,
                "bank_id": bank_fr.id,
            }
        )
        report.write(
            {
                "partner_bank_id": pbank_us.id,
                "payment_method": "refund_foreign",
            }
        )
        self.assertEqual(report.declaration_type, "X")
        did_x = report.get_boe_page_did()
        self.assertEqual(did_x[206], "X")
        self.assertEqual(did_x[241], "3")
        self.assertIn("BNPAFRPP", did_x)

        # Uncalculated XML export error & export_to_boe super fallback
        uncalc_rep = self._create_base_report(year=2027)
        wiz_uncalc = self.env["l10n.es.aeat.mod200.export.xml.wizard"].create(
            {"report_id": uncalc_rep.id}
        )
        with self.assertRaises(exceptions.UserError):
            wiz_uncalc.action_generate_xml()
        boe_wiz = self.env["l10n.es.aeat.report.export_to_boe"].create({})
        self.assertTrue(boe_wiz.action_get_file_from_config(report))
        self.assertEqual(
            boe_wiz.action_get_file_from_config(
                SimpleNamespace(
                    _name="l10n.es.aeat.report",
                    export_config_id=SimpleNamespace(config_line_ids=()),
                )
            ),
            b"",
        )

    def test_07_liquidation_branches_validations_and_posting_modes(self):
        # 1. Fiscal year types ('2' non-calendar 12m, '3' <12m) & MIS smart actions
        rep_noncal = self._create_base_report(
            year=2026,
            date_start=fields.Date.to_date("2025-04-01"),
            date_end=fields.Date.to_date("2026-03-31"),
        )
        rep_noncal._compute_exercise_type()
        self.assertEqual(rep_noncal.exercise_type, "2")
        rep_short = self._create_base_report(
            year=2027,
            date_start=fields.Date.to_date("2027-06-01"),
            date_end=fields.Date.to_date("2027-12-31"),
        )
        rep_short._compute_exercise_type()
        self.assertEqual(rep_short.exercise_type, "3")
        self.assertTrue(rep_short.action_open_mis_pyg()["res_id"])
        rep_short.write({"mis_report_balance_id": False, "mis_report_pyg_id": False})
        with self.assertRaises(exceptions.UserError):
            rep_short.action_open_mis_balance()
        with self.assertRaises(exceptions.UserError):
            rep_short.action_open_mis_pyg()

        # 2. Manual 473 2P / 3P / withholding classification
        self._post_entry(
            "2025-10-20",
            "Pago fraccionado Mod 202 2P",
            [
                (self.acc_473, 2500.0, 0.0, "Mod 202 2P"),
                (self.acc_572, 0.0, 2500.0, "Banco 2P"),
            ],
        )
        self._post_entry(
            "2025-12-20",
            "Pago fraccionado Mod 202 3P",
            [
                (self.acc_473, 1800.0, 0.0, "Mod 202 3P"),
                (self.acc_572, 0.0, 1800.0, "Banco 3P"),
            ],
        )
        self._post_entry(
            "2025-09-01",
            "Regularización menor 473",
            [
                (self.acc_572, 100.0, 0.0, "Devolución 473"),
                (self.acc_473, 0.0, 100.0, "Abono 473"),
            ],
        )
        rep = self._create_base_report(box_01032=2000.0, box_01034=1000.0)
        rep.button_calculate()
        self.assertAlmostEqual(rep.box_00603, 2500.0, places=2)
        self.assertAlmostEqual(rep.box_00605, 1800.0, places=2)
        self.assertAlmostEqual(rep.box_01270, 2000.0, places=2)
        self.assertAlmostEqual(rep.box_01271, 1000.0, places=2)

        # 3. Liquidation branches: manual CIT correction, manual gross tax,
        # minimum net tax floor [00619], and all declaration_type variants
        rep.write(
            {
                "manual_is_correction": True,
                "manual_box_00301": 5000.0,
                "manual_box_00302": 1000.0,
                "manual_quota_integra": True,
                "manual_box_00562": 12000.0,
                "box_00588": 4000.0,
                "box_00619": 10000.0,
            }
        )
        self.assertAlmostEqual(rep.box_00592, 10000.0, places=2)
        rep.write({"use_cct": True})
        self.assertEqual(rep.declaration_type, "G")
        rep.write({"use_cct": False, "payment_method": "income_nrc"})
        self.assertEqual(rep.declaration_type, "I")
        rep.write({"box_00601": 20000.0, "use_cct": True})
        self.assertEqual(rep.declaration_type, "V")
        rep.write({"use_cct": False, "payment_method": "refund_waiver"})
        self.assertEqual(rep.declaration_type, "R")

        # 4. Validation error checks & constraints on adjustments and BIN lines
        rep.write(
            {
                "use_cct": False,
                "payment_method": "refund_transfer",
                "partner_bank_id": False,
                "cnae_code": "XX",
                "box_00656": 999999.0,
                "box_01032": 999999.0,
                "char_00088_microenterprise": True,
                "use_dual_tax_scale": False,
                "beneficial_owner_exempt": False,
                "beneficial_owner_vat": False,
                "participation_in_ids": [
                    Command.create(
                        {
                            "vat": "12345678Z",
                            "name": "SOCIO INCOMPLETO",
                        }
                    )
                ],
            }
        )
        rep.accounting_line_ids[:1].write(
            {"manual_override": True, "manual_amount": 999999.0}
        )
        rep.accounting_line_ids.filtered(
            lambda line: line.page == "05" and line.box_code == "00199"
        ).write({"manual_override": True, "manual_amount": 12345.0})
        self.assertGreaterEqual(rep.error_count, 8)
        self.assertIn("[00199]", rep.validation_summary)
        self.assertIn("[00088]", rep.validation_summary)
        self.assertIn("SOCIO INCOMPLETO", rep.validation_summary)
        with self.assertRaises(exceptions.UserError):
            rep.button_confirm()

        adj_inc_only = self.env["l10n.es.aeat.mod200.adjustment.type"].create(
            {
                "page": "12",
                "code": "INC_ONLY",
                "name": "Increase Only Concept",
                "box_increase": "01815",
                "default_nature": "permanent",
            }
        )
        adj_dec_only = self.env["l10n.es.aeat.mod200.adjustment.type"].create(
            {
                "page": "12",
                "code": "DEC_ONLY",
                "name": "Decrease Only Concept",
                "box_decrease": "01816",
                "default_nature": "temp_current",
            }
        )
        adj_new = self.env["l10n.es.aeat.mod200.adjustment.line"].new(
            {"adjustment_type_id": adj_dec_only.id}
        )
        adj_new._onchange_adjustment_type_id()
        self.assertEqual(adj_new.nature, "temp_current")
        with self.assertRaises(exceptions.ValidationError):
            self.env["l10n.es.aeat.mod200.adjustment.line"].create(
                {
                    "report_id": rep.id,
                    "adjustment_type_id": adj_inc_only.id,
                    "increase_amount": -10.0,
                }
            )
        with self.assertRaises(exceptions.ValidationError):
            self.env["l10n.es.aeat.mod200.adjustment.line"].create(
                {
                    "report_id": rep.id,
                    "adjustment_type_id": adj_dec_only.id,
                    "increase_amount": 100.0,
                }
            )
        with self.assertRaises(exceptions.ValidationError):
            self.env["l10n.es.aeat.mod200.adjustment.line"].create(
                {
                    "report_id": rep.id,
                    "adjustment_type_id": adj_inc_only.id,
                    "decrease_amount": 100.0,
                }
            )
        with self.assertRaises(exceptions.ValidationError):
            self.env["l10n.es.aeat.mod200.bin.line"].create(
                {
                    "report_id": rep.id,
                    "origin_year": "2023",
                    "pending_start": -50.0,
                }
            )
        with self.assertRaises(exceptions.ValidationError):
            self.env["l10n.es.aeat.mod200.bin.line"].create(
                {
                    "report_id": rep.id,
                    "origin_year": "2022",
                    "pending_start": 100.0,
                    "applied_amount": 200.0,
                }
            )

        # 5. Loss-making year (negative taxable base -> Page 15 boxes & 0 allocation)
        # and refund / empty / missing-journal regularization move branches
        rep_loss = self._create_base_report(
            year=2028,
            date_start=fields.Date.to_date("2028-01-01"),
            date_end=fields.Date.to_date("2028-12-31"),
        )
        self._post_entry(
            "2028-06-01",
            "Gasto ejercicio con pérdidas e ingreso fiscal 6301",
            [
                (self.acc_623, 20000.0, 0.0, "Gasto explotación"),
                (self.acc_572, 0.0, 18000.0, "Pago banco"),
                (self.acc_6300, 0.0, 2000.0, "Ingreso impuesto diferido"),
            ],
        )
        rep_loss.button_calculate()
        self.assertGreater(rep_loss.box_00302, 0.0)
        self.assertLess(rep_loss.box_00550, 0.0)
        self.assertTrue(rep_loss.char_00027_negative_bi)
        self.assertEqual(rep_loss.declaration_type, "N")
        self.assertEqual(len(rep_loss.get_boe_page_15()), BOE_PAGE_SIZES["DP200015"])
        self.assertFalse(rep_loss.create_regularization_move())

        # Refund regularization move with accrue_corporate_tax_expense=True
        rep_loss.write(
            {
                "accrue_corporate_tax_expense": True,
                "box_00601": 1500.0,
                "payment_method": "refund_transfer",
            }
        )
        move_refund = rep_loss.create_regularization_move()
        self.assertEqual(move_refund.state, "posted")
        self.assertIn(self.acc_4709, move_refund.line_ids.mapped("account_id"))

        rep_no_journal = self._create_base_report(year=2029, journal_id=False)
        rep_no_journal.journal_id = False
        with self.assertRaises(exceptions.UserError):
            rep_no_journal.create_regularization_move()
