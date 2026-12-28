# Copyright 2026 Tecnativa - Juan Carlos Oñate
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_move
        SET correction_method = '02'
        WHERE move_type = 'out_refund' AND correction_method IS NULL
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_move
        SET facturae_refund_reason = '10'
        WHERE move_type = 'out_refund' AND facturae_refund_reason IS NULL
        """,
    )
