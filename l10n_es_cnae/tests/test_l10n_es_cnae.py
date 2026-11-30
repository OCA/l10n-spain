# Copyright 2024 Manuel Regidor <manuel.regidor@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3).

import csv

from odoo.tools import file_open

from odoo.addons.base.tests.common import BaseCommon


class TestL10nEsCnae(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("es_ES")

    def test_create_spanish_industries(self):
        wizard = self.env["res.partner.industry.eu.nace.wizard"].create({})
        wizard.create_spanish_industries()
        partner_industry = self.env["res.partner.industry"]
        with file_open("l10n_es_cnae/data/res.partner.industry.csv", "r") as csvfile:
            reader = csv.reader(csvfile, delimiter=",", quotechar='"')
            for row in reader:
                nace = partner_industry.with_context(lang="es_ES").search(
                    [("full_name", "=", f"{row[2]} - {row[4]}")],
                    limit=1,
                )
                self.assertTrue(nace, f"Spanish CNAE {row[2]} not found")
                self.assertEqual(nace.name, row[4])
