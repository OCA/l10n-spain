# Copyright 2017 Ignacio Ibeas <ignacio@acysos.com>
# Copyright 2017 Studio73 - Pablo Fuentes <pablo@studio73.es>
# Copyright 2017 Studio73 - Jordi Tolsà <jordi@studio73.es>
# Copyright 2018 Javi Melendez <javimelex@gmail.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    sii_enabled = fields.Boolean(string="Enable SII")
    sii_test = fields.Boolean(string="Is it the SII test environment?")
    sii_description_method = fields.Selection(
        string="SII Description Method",
        selection=[("auto", "Automatic"), ("fixed", "Fixed"), ("manual", "Manual")],
        default="manual",
        help="Method for the SII invoices description, can be one of these:\n"
        "- Automatic: the description will be the join of the invoice "
        "  lines description\n"
        "- Fixed: the description write on the below field 'SII "
        "  Description'\n"
        "- Manual (by default): It will be necessary to manually enter "
        "  the description on each invoice\n\n"
        "For all the options you can append a header text using the "
        "below fields 'SII Sale header' and 'SII Purchase header'",
    )
    sii_description = fields.Char(
        string="SII Description",
        size=500,
        help="The description for invoices. Only used when the field SII "
        "Description Method is 'Fixed'.",
    )
    sii_header_customer = fields.Char(
        string="SII Customer header",
        size=500,
        help="An optional header description for customer invoices. "
        "Applied on all the SII description methods",
    )
    sii_header_supplier = fields.Char(
        string="SII Supplier header",
        size=500,
        help="An optional header description for supplier invoices. "
        "Applied on all the SII description methods",
    )
    sii_method = fields.Selection(
        string="Method",
        selection=[("auto", "Automatic"), ("manual", "Manual")],
        default="auto",
        help="By default, the invoice is sent/queued in validation process. "
        "With manual method, there's a button to send the invoice.",
    )
    sii_start_date = fields.Date(
        help="If this field is set, the sii won't be enabled on invoices with lower "
        "invoice date. If not set, the sii can be enabled on all invoice dates"
    )

    send_mode = fields.Selection(
        selection=[
            ("auto", "On validate"),
            ("fixed", "At fixed time"),
            ("delayed", "With delay"),
        ],
        default="delayed",
    )
    sent_time = fields.Float()
    delay_time = fields.Float()
    sii_period = fields.Selection(
        selection=[
            ("monthly", "Monthly"),
            ("quarterly", "Quarterly"),
        ],
        default="monthly",
    )

    def _get_sii_sending_tz(self):
        """Timezone in which the fixed sending time (``sent_time``) is expressed.
        As it's a company setting, the company's timezone has priority, so the
        sending time doesn't depend on the user posting the invoice. Falls back
        to the user's timezone, and to Europe/Madrid if none of them is set."""
        self.ensure_one()
        tz_name = (
            self.partner_id.tz
            or self.env.context.get("tz")
            or self.env.user.tz
            or "Europe/Madrid"
        )
        try:
            return pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            return pytz.timezone("Europe/Madrid")

    def _get_sii_sending_time(self):
        if self.send_mode == "fixed":
            # Next occurrence of the local sending time, computed on the local
            # date and localized on that date, so the UTC offset of the sending
            # day is used (DST changes, offsets with minutes).
            tz = self._get_sii_sending_tz()
            minutes = round(self.sent_time * 60) % (24 * 60)
            sending_time = time(*divmod(minutes, 60))
            now = datetime.now(pytz.utc)
            local_date = now.astimezone(tz).date()
            send_date = tz.localize(datetime.combine(local_date, sending_time))
            if send_date < now:
                send_date = tz.localize(
                    datetime.combine(local_date + timedelta(days=1), sending_time)
                )
            # Datetime fields are stored as naive UTC
            return send_date.astimezone(pytz.utc).replace(tzinfo=None)
        else:
            delay_time = (
                0.0
                if self.send_mode == "auto" or not self.delay_time
                else self.delay_time
            )
            return datetime.now() + timedelta(hours=delay_time)
