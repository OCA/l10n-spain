# Copyright 2026 Binhex - Christian Ramos (http://binhex.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import hashlib
import io
import os
import shutil
import zipfile
from unittest import mock

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.l10n_es_atc.models import l10n_es_atc_report
from odoo.addons.l10n_es_atc.models.l10n_es_atc_report import ATC_JAR_URL
from odoo.addons.l10n_es_atc_mod415.tests.test_l10n_es_atc_mod415 import (
    TestL10nEsAtcMod415Base,
)


def _amount16(field):
    """Parse a signed 16-char BOC amount field back to euros."""
    sign = -1 if field[0] == "N" else 1
    return sign * int(field[1:]) / 100.0


def _amount15(field):
    return int(field) / 100.0


@tagged("post_install", "-at_install")
class TestL10nEsAtcMod415Ter(TestL10nEsAtcMod415Base):
    """TER/ADICIONAL builder and ATC JAR wiring for the 415 (ticket 05).

    The expected layouts come from the BOC 41/2015 record designs and the
    official JAR validations (design-atc-jar.md sections 4 and 7), not from
    the implementation under test.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.declarant_vat = "B12345674"
        # Company address data for the ADICIONAL record
        cls.company_partner = cls.company.partner_id
        cls.company_partner.write(
            {
                "street": "Calle de Prueba 10",
                "zip": "35001",
                "city": "Las Palmas de Gran Canaria",
                "state_id": cls.env.ref("base.state_es_gc").id,
                "phone": "928000000",
            }
        )
        cls.company.write({"atc_public_way": "CL", "representative_vat": "12345678Z"})
        cls.palmas_city = cls.env["res.city"].create(
            {
                "name": "Las Palmas de Gran Canaria",
                "code": "35016",
                "state_id": cls.env.ref("base.state_es_gc").id,
                "country_id": cls.env.ref("base.es").id,
            }
        )
        cls.company_partner.city_id = cls.palmas_city
        cls.partner_a = cls.env["res.partner"].create(
            {"name": "Supplier A SL", "vat": "ESB87654323"}
        )
        cls.partner_b = cls.env["res.partner"].create(
            {"name": "Customer B SA", "vat": "ES12345678Z"}
        )
        cls.partner_rent = cls.env["res.partner"].create(
            {"name": "Tenant Renter SL", "vat": "ESB29805314"}
        )
        cls.partner_foreign = cls.env["res.partner"].create(
            {
                "name": "Foreign Customer",
                "country_id": cls.env.ref("base.fr").id,
            }
        )

    def setUp(self):
        super().setUp()
        self.report = self.env["l10n.es.atc.mod415.report"].create(
            {
                "name": "9990000000415",
                "company_id": self.company.id,
                "company_vat": self.declarant_vat,
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": 2025,
                "date_start": "2025-01-01",
                "date_end": "2025-12-31",
            }
        )

    def _record(self, partner, **vals):
        vals.setdefault("partner_vat", (partner.vat or "").removeprefix("ES"))
        vals.setdefault("partner_country_code", "ES")
        vals.setdefault("partner_state_code", "35")
        return self.env["l10n.es.atc.mod415.partner_record"].create(
            {
                "report_id": self.report.id,
                "partner_id": partner.id,
                "operation_key": "A",
                **vals,
            }
        )

    def _lines(self):
        return self.report._get_ter_content().splitlines()

    def _type2(self, partner_vat):
        lines = [
            line
            for line in self._lines()
            if line[0] == "2" and line[18:27].strip() == partner_vat
        ]
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    def test_atc_make_tmp_dir_additional_path(self):
        # The 415 report inherits the ATC runner only in the last
        # commit of this PR; the abstract model carries the method.
        dir_paths = self.env["l10n.es.atc.report"]._atc_make_tmp_dir("modelo415")
        self.assertTrue(dir_paths["additional_path"].endswith("_adicional.txt"))

    def test_ter_record_lengths_and_type1_totals(self):
        self._record(
            self.partner_a,
            amount=10000.0,
            first_quarter=10000.0,
        )
        self._record(
            self.partner_b,
            operation_key="B",
            amount=6420.0,
            third_quarter=6420.0,
            cash_amount=6420.0,
            origin_year=2025,
        )
        lines = self._lines()
        self.assertEqual([len(line) for line in lines], [246, 356, 356])
        type1 = lines[0]
        self.assertEqual(type1[0:4], "1415")
        self.assertEqual(type1[4:8], "2025")
        self.assertEqual(type1[8:17], self.declarant_vat)
        # Key A: 1 record, 1000000 cents; key B: 1 record, 642000 cents
        self.assertEqual(int(type1[57:66]), 1)
        self.assertAlmostEqual(_amount16(type1[66:82]), 10000.0)
        self.assertEqual(int(type1[82:91]), 1)
        self.assertAlmostEqual(_amount16(type1[91:107]), 6420.0)
        self.assertEqual(int(type1[107:116]), 0)
        # Cash of the B record: amount in quarters, origin exercise 2025
        type2_b = self._type2("12345678Z")
        self.assertAlmostEqual(_amount15(type2_b[113:128]), 6420.0)
        self.assertEqual(type2_b[160:164], "2025")
        self.assertAlmostEqual(_amount16(type2_b[97:113]), 6420.0)
        self.assertAlmostEqual(_amount16(type2_b[260:276]), 6420.0)

    def test_ter_rents_go_to_rents_fields_with_type3(self):
        general = self._record(
            self.partner_rent,
            operation_key="B",
            amount=3000.0,
            first_quarter=3000.0,
        )
        rent = self._record(
            self.partner_rent,
            operation_key="B",
            amount=6420.0,
            second_quarter=6420.0,
            bussiness_real_estate_rent=True,
        )
        self.assertTrue(general and rent)
        self.env["l10n.es.atc.mod415.real_estate_record"].create(
            {
                "report_id": self.report.id,
                "partner_id": self.partner_rent.id,
                "partner_vat": rent.partner_vat,
                "amount": 6420.0,
                "situation": "1",
                "reference": "1234567890123456789012345",
                "address_type": "CL",
                "address": "Calle del Local",
                "number_type": "NUM",
                "number": 5,
                "city": "Las Palmas de Gran Canaria",
                "township": "Las Palmas de Gran Canaria",
                "township_code": "35016",
                "state_code": "35",
                "postal_code": "35001",
            }
        )
        lines = self._lines()
        self.assertEqual([len(line) for line in lines], [246, 356, 309])
        type2 = lines[1]
        # Rents are not into the operations amount, but in rents fields
        self.assertAlmostEqual(_amount16(type2[97:113]), 3000.0)
        self.assertAlmostEqual(_amount16(type2[128:144]), 6420.0)
        self.assertAlmostEqual(_amount16(type2[164:180]), 3000.0)
        self.assertAlmostEqual(_amount16(type2[228:244]), 6420.0)
        # Type 1 amount of key B adds operations + rents + transmissions
        self.assertEqual(int(lines[0][82:91]), 1)
        self.assertAlmostEqual(_amount16(lines[0][91:107]), 9420.0)
        # Type 3 record
        type3 = lines[2]
        self.assertEqual(type3[90], "S")
        self.assertEqual(type3[91:116], "1234567890123456789012345")
        self.assertAlmostEqual(_amount16(type3[75:90]), 6420.0)

    def test_ter_excludes_declarant_and_merges_duplicates(self):
        self._record(
            self.partner_a,
            amount=1000.0,
            first_quarter=1000.0,
        )
        self._record(
            self.partner_a,
            amount=2000.0,
            second_quarter=2000.0,
        )
        self_record_partner = self.env["res.partner"].create(
            {"name": "The Company Itself", "vat": f"ES{self.declarant_vat}"}
        )
        self._record(
            self_record_partner,
            amount=9999.0,
            first_quarter=9999.0,
        )
        lines = self._lines()
        type2_lines = [line for line in lines if line[0] == "2"]
        self.assertEqual(len(type2_lines), 1)
        self.assertAlmostEqual(_amount16(type2_lines[0][97:113]), 3000.0)
        self.assertEqual(int(lines[0][57:66]), 1)
        self.assertAlmostEqual(_amount16(lines[0][66:82]), 3000.0)

    def test_ter_cash_below_limit_and_cash_only_record(self):
        self._record(
            self.partner_a,
            amount=7000.0,
            first_quarter=7000.0,
            cash_amount=4049.95,
            origin_year=2025,
        )
        self._record(
            self.partner_b,
            operation_key="B",
            amount=0.0,
            cash_amount=8000.0,
            origin_year=2025,
        )
        line_a = self._type2("B87654323")
        # Cash under 6000 is not emitted
        self.assertAlmostEqual(_amount15(line_a[113:128]), 0.0)
        self.assertEqual(line_a[160:164], "0000")
        line_b = self._type2("12345678Z")
        # Cash-only record of the current exercise: the cash goes to the
        # operations amount and its quarters, with its origin exercise
        self.assertAlmostEqual(_amount15(line_b[113:128]), 8000.0)
        self.assertEqual(line_b[160:164], "2025")
        self.assertAlmostEqual(_amount16(line_b[97:113]), 8000.0)
        quarters = sum(
            _amount16(line_b[start : start + 16]) for start in (164, 212, 260, 308)
        )
        self.assertAlmostEqual(quarters, 8000.0)

    def test_ter_flags_foreign_negative_and_transmissions(self):
        self._record(
            self.partner_foreign,
            operation_key="B",
            partner_vat="",
            partner_country_code="FR",
            partner_state_code="99",
            amount=5000.0,
            first_quarter=5000.0,
            tax_person_operation=True,
            real_estate_transmissions_amount=2000.0,
            first_quarter_real_estate_transmission=2000.0,
        )
        self._record(
            self.partner_b,
            operation_key="B",
            amount=-5350.0,
            first_quarter=-5350.0,
            exempt_operation=True,
        )
        foreign = [line for line in self._lines() if line[0] == "2"][0]
        self.assertEqual(foreign[18:27], " " * 9)
        self.assertEqual(foreign[76:78], "FR")
        self.assertEqual(foreign[79], "X")  # reverse charge
        self.assertAlmostEqual(_amount16(foreign[144:160]), 2000.0)
        self.assertAlmostEqual(_amount16(foreign[196:212]), 2000.0)
        negative = self._type2("12345678Z")
        self.assertEqual(negative[97], "N")
        self.assertAlmostEqual(_amount16(negative[97:113]), -5350.0)
        self.assertEqual(negative[80], "X")  # exempt art. 13

    def test_ter_cash_basis_operation_has_no_quarters(self):
        self._record(
            self.partner_a,
            amount=9000.0,
            first_quarter=9000.0,
            cash_basis_operation=True,
        )
        line = self._type2("B87654323")
        self.assertEqual(line[78], "X")
        self.assertAlmostEqual(_amount16(line[81:97]), 9000.0)
        for start in (164, 212, 260, 308):
            self.assertAlmostEqual(_amount16(line[start : start + 16]), 0.0)

    def test_ter_quarters_mismatch_raises(self):
        self._record(
            self.partner_a,
            amount=1000.0,
            first_quarter=500.0,
        )
        with self.assertRaisesRegex(UserError, "B87654323"):
            self.report._get_ter_content()

    def test_adicional_record(self):
        self.report.write(
            {
                "representative_name": "Representative Test",
                "representative_position": "Administrador",
                "address_number_type": "NUM",
                "address_number": "10",
            }
        )
        content = self.report._get_ter_adicional_content()
        lines = content.splitlines()
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertEqual(len(line), 322)
        self.assertEqual(line[0:4], "1415")
        self.assertEqual(line[4:8], "2025")
        self.assertEqual(line[8:17], self.declarant_vat)
        # Administration code computed from the company province (35)
        self.assertEqual(line[17:22], "35601")
        self.assertEqual(line[62:64], "CL")
        self.assertIn("CALLE DE PRUEBA", line[64:89])
        self.assertEqual(line[89:92], "NUM")
        self.assertEqual(line[92:97], "00010")
        # Municipality code from the company city, zero filled
        self.assertEqual(line[191:196], "35016")
        self.assertEqual(line[196:198], "35")
        self.assertEqual(line[198:203], "35001")
        self.assertEqual(line[243:252], "12345678Z")
        self.assertIn("REPRESENTATIVE TEST", line[252:292])
        self.assertIn("ADMINISTRADOR", line[292:322])

    def test_adicional_administration_code_override(self):
        self.report.atc_administration_code = "35004"
        line = self.report._get_ter_adicional_content().splitlines()[0]
        self.assertEqual(line[17:22], "35004")

    def test_adicional_numeric_fields_zero_filled(self):
        city = self.env["res.city"].create(
            {
                "name": "Short code city",
                "code": "3501",
                "state_id": self.env.ref("base.state_es_gc").id,
                "country_id": self.env.ref("base.es").id,
            }
        )
        self.company_partner.write({"city_id": city.id, "zip": "3501"})
        line = self.report._get_ter_adicional_content().splitlines()[0]
        self.assertEqual(line[191:196], "03501")
        self.assertEqual(line[196:198], "35")
        self.assertEqual(line[198:203], "03501")

    def test_ter_names_are_formatted_like_the_jar(self):
        self.company.name = "Compañía García & Cía, S.L."
        partner = self.env["res.partner"].create(
            {"name": "José García y Asociados (S.L.)", "vat": "ES12345678Z"}
        )
        self._record(partner, amount=4000.0, first_quarter=4000.0)
        lines = self._lines()
        type1 = lines[0]
        type2 = self._type2("12345678Z")
        self.assertEqual(type1[17:57], "COMPAÑIA GARCIA  CIA, S.L.".ljust(40))
        self.assertEqual(type2[27:67], "JOSE GARCIA Y ASOCIADOS S.L.".ljust(40))
        for name in (type1[17:57], type2[27:67]):
            self.assertRegex(name, r"^[0-9A-ZÑ ,.-]+$")

    def test_ter_previous_number_for_complementary_and_substitutive(self):
        self._record(self.partner_a, amount=4000.0, first_quarter=4000.0)
        for statement_type in ("C", "S"):
            self.report.write(
                {
                    "statement_type": statement_type,
                    "previous_number": "4155214408362",
                }
            )
            type1 = self._lines()[0]
            self.assertEqual(type1[232], statement_type)
            self.assertEqual(type1[233:246], "4155214408362")

    def test_atc_messages_require_city_and_previous_number(self):
        messages = self.report._atc_get_messages()
        self.assertFalse(
            [m for m in messages if "Please set the code in the city" in m]
        )
        self.assertFalse([m for m in messages if "previous declaration number" in m])
        self.company_partner.city_id = False
        self.report.write(
            {
                "statement_type": "C",
                "previous_number": "4155214408362",
            }
        )
        messages = self.report._atc_get_messages()
        self.assertTrue([m for m in messages if "Please set the code in the city" in m])
        self.report.flush_recordset()
        self.env.cr.execute(
            "UPDATE l10n_es_atc_mod415_report SET previous_number = NULL "
            "WHERE id = %s",
            [self.report.id],
        )
        self.report.invalidate_recordset(["previous_number"])
        messages = self.report._atc_get_messages()
        self.assertIn(
            "- Please set the previous declaration number in the report",
            messages,
        )

    def test_action_rejects_wrong_exercise(self):
        self.report.year = 2024
        with self.assertRaisesRegex(UserError, "2025"):
            self.report.action_generar_mod415()

    def test_action_rejects_output_type_i(self):
        # The 415 ATC JAR has no "Imprimir autoliquidación final" mode;
        # "I" is inherited from l10n_es_atc but must be rejected here.
        self.report.output_type = "I"
        with self.assertRaisesRegex(UserError, "autoliquidación"):
            self.report.action_generar_mod415()

    def test_jar_url_registered(self):
        self.assertEqual(
            ATC_JAR_URL.get("415"),
            "https://www3.gobiernodecanarias.org/tributos/atc/documents/d/"
            "agencia-tributaria-canaria/m415v6111e25-zip-1",
        )

    def _jar_zip_content(self, jar_bytes=b"official jar bytes"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zip_file:
            zip_file.writestr("dist/pa-mod415.jar", jar_bytes)
        return buf.getvalue()

    def _clean_jar_cache(self):
        def _clean():
            self.env["ir.attachment"].search(
                [
                    ("name", "=", "pa-mod415.jar"),
                    ("res_model", "=", self.report._name),
                ]
            ).unlink()
            self.env["ir.config_parameter"].sudo().search(
                [("key", "=", "l10n_es_atc.jar_sha256.pa-mod415.jar")]
            ).unlink()

        self.addCleanup(_clean)

    def test_jar_download_with_fake_zip(self):
        self._clean_jar_cache()
        with mock.patch.object(l10n_es_atc_report, "requests") as requests:
            requests.get.return_value.content = self._jar_zip_content()
            requests.head.return_value.headers = {}
            jar = self.report._get_or_download_atc_jar("pa-mod415.jar")
        self.assertEqual(jar.raw, b"official jar bytes")

    def test_atc_make_cmd_additional_argument(self):
        self._clean_jar_cache()
        with mock.patch.object(l10n_es_atc_report, "requests") as requests:
            requests.get.return_value.content = self._jar_zip_content()
            requests.head.return_value.headers = {}
            dir_paths = self.report._atc_make_tmp_dir("modelo415")
            cmd = self.report._atc_make_cmd(
                dir_paths,
                "modelo415",
                "pa-mod415.jar",
                "org.grecasa.ext.pa.mod415.MIModelo415",
                additional_path=dir_paths["additional_path"],
            )
            # Exact argument-list element, without quotes (no shell)
            self.assertIn(f"/A:{dir_paths['additional_path']}", cmd)
            self.assertIn("/S:T", cmd)
            cmd = self.report._atc_make_cmd(
                dir_paths,
                "modelo415",
                "pa-mod415.jar",
                "org.grecasa.ext.pa.mod415.MIModelo415",
            )
            self.assertFalse(any(arg.startswith("/A:") for arg in cmd))

    def test_action_generar_mod415_invocation(self):
        self.report.write(
            {
                "representative_name": "Representative Test",
                "representative_position": "Administrador",
            }
        )
        self._clean_jar_cache()
        self._record(self.partner_a, amount=10000.0, first_quarter=10000.0)
        run_result = mock.Mock(returncode=0, stdout="", stderr="")
        with (
            mock.patch.object(l10n_es_atc_report, "requests") as requests,
            mock.patch.object(
                l10n_es_atc_report.subprocess, "run", return_value=run_result
            ) as run,
        ):
            requests.get.return_value.content = self._jar_zip_content(b"fake jar")
            requests.head.return_value.headers = {}
            with self.assertRaisesRegex(UserError, "Declaracion no generada"):
                self.report.with_context(
                    test_l10n_es_atc_report=True
                ).action_generar_mod415()
        cmd = run.call_args.args[0]
        self.assertIsInstance(cmd, list)
        self.assertIn("/S:T", cmd)
        additional = [arg for arg in cmd if arg.startswith("/A:")]
        self.assertEqual(len(additional), 1)
        self.assertTrue(additional[0].endswith("_adicional.txt"))

    def test_real_jar_when_available(self):
        jar_path = os.environ.get("ATC_MOD415_JAR_PATH")
        if not shutil.which("java") or not jar_path or not os.path.exists(jar_path):
            self.skipTest("Needs java and ATC_MOD415_JAR_PATH with the real JAR")
        self._record(self.partner_a, amount=10000.0, first_quarter=10000.0)
        self.report.write(
            {
                "representative_name": "Representative Test",
                "representative_position": "Administrador",
            }
        )
        with open(jar_path, "rb") as jar_file:
            jar_bytes = jar_file.read()
        self._clean_jar_cache()
        # The secured runner only executes a cached JAR whose SHA-256
        # matches the trusted hash of the official download.
        self.env["ir.config_parameter"].sudo().set_param(
            "l10n_es_atc.jar_sha256.pa-mod415.jar",
            hashlib.sha256(jar_bytes).hexdigest(),
        )
        self.env["ir.attachment"].create(
            {
                "name": "pa-mod415.jar",
                "raw": jar_bytes,
                "res_model": self.report._name,
                "res_id": 0,
                "company_id": False,
            }
        )
        with mock.patch.object(l10n_es_atc_report, "requests") as requests:
            requests.head.return_value.headers = {}
            action = self.report.action_generar_mod415()
        attachment = self.env["ir.attachment"].browse(
            int(action["url"].split("/")[2].split("?")[0])
        )
        self.assertEqual(attachment.name, "modelo415.dec")
        self.assertTrue(attachment.raw)
