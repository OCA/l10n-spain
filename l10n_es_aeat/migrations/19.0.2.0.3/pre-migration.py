# Copyright 2026 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.set_xml_ids_noupdate_value(
        env,
        "l10n_es_aeat",
        [
            "res_groups_privilege_aeat",
            "group_account_aeat",
            "group_use_aeat_real_estates",
            "l10n_es_aeat_certificate_rule",
            "rule_l10n_es_aeat_real_estate",
        ],
        False,
    )
