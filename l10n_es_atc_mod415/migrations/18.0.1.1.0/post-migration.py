# Copyright 2026 Binhex - Rolando Pérez Rebollo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    """Rewrite the old default subject and auto_delete of the 415 email."""
    template = env.ref(
        "l10n_es_atc_mod415.email_template_415", raise_if_not_found=False
    )
    if not template:
        return
    for lang_code, _ in env["res.lang"].get_installed():
        tmpl = template.with_context(lang=lang_code)
        subject = tmpl.subject
        if not subject:
            continue
        new_subject = subject.replace(
            "{{user.company_id.name}}", "{{object.report_id.company_id.name}}"
        )
        if new_subject != subject:
            tmpl.write({"subject": new_subject})
    if template.auto_delete:
        template.auto_delete = False
