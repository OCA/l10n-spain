# Copyright 2026 Binhex - Christian Ramos (http://binhex.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests import tagged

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
        # No res.city on purpose: the module does not depend on
        # base_location, and the builder guards the city_id field.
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
