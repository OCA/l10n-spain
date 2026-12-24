# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestAtcFormatAmount(BaseCommon):
    def test_format_amount_one_digit(self):
        report = self.env["l10n.es.atc.report"]
        self.assertEqual(report._format_amount(0.05), "05")
        self.assertEqual(report._format_amount(-0.05), "-05")
        self.assertEqual(report._format_amount(1234.56), "123456")
        self.assertEqual(report._format_amount(-1.23), "-123")

    def test_format_amount_zero_omitted(self):
        # Zero: omit the attribute (the JAR accepts it; QWeb omits falsy values).
        report = self.env["l10n.es.atc.report"]
        self.assertIs(report._format_amount(0), False)

    def test_amount_to_cents(self):
        report = self.env["l10n.es.atc.report"]
        self.assertEqual(report._amount_to_cents(0), 0)
        self.assertIsInstance(report._amount_to_cents(0), int)
        self.assertEqual(report._amount_to_cents(0.05), 5)
        self.assertEqual(report._amount_to_cents(-1.23), -123)
