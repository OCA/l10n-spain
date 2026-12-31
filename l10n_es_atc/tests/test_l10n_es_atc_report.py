# Copyright 2026 Binhex - Rolando Pérez Rebollo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestL10nEsAtcReport(BaseCommon):
    def test_format_amount(self):
        report = self.env["l10n.es.atc.report"]
        self.assertEqual(report._format_amount(0.05), "05")
        self.assertEqual(report._format_amount(-0.05), "-05")
        self.assertEqual(report._format_amount(1234.56), "123456")
        self.assertIs(report._format_amount(0), False)
