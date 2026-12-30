# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo.tools.sql import column_exists, create_column


def migrate(cr, version):
    """Fill the new column here, as computing it would set the default of the
    special prorate back on the lines where the user changed it."""
    if column_exists(cr, "account_move_line", "with_vat_prorate_special"):
        return
    create_column(cr, "account_move_line", "with_vat_prorate_special", "boolean")
    cr.execute(
        """
        UPDATE account_move_line aml
        SET with_vat_prorate_special = TRUE
        FROM account_move am
        WHERE aml.move_id = am.id AND am.with_special_vat_prorate
        """
    )
