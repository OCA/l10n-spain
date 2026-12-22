# Copyright 2004-2011 - Pexego Sistemas Informáticos. (http://pexego.es)
# Copyright 2013 - Top Consultant Software Creations S.L.
#                - (http://www.topconsultant.es/)
# Copyright 2014-2021 Tecnativa - Pedro M. Baeza
# Copyright 2016 - Tecnativa - Angel Moya <odoo@tecnativa.com>
# Copyright 2017 - Tecnativa - Luis M. Ontalba <luis.martinez@tecnativa.com>
# Copyright 2017 - ForgeFlow, S.L.
#                  <contact@forgeflow.com>
# Copyright 2018 - Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import math

from odoo import api, exceptions, fields, models
from odoo.tools import float_is_zero, float_round


class Mod349(models.Model):
    _inherit = "l10n.es.aeat.report"
    _name = "l10n.es.aeat.mod349.report"
    _description = "AEAT Model 349 Report"
    _period_monthly = True
    _period_quarterly = True
    _period_yearly = True
    _aeat_number = "349"

    frequency_change = fields.Boolean()
    total_partner_records = fields.Integer(
        compute="_compute_report_regular_totals",
        string="Partners records",
        store=True,
    )
    total_partner_records_amount = fields.Float(
        compute="_compute_report_regular_totals",
        string="Partners records amount",
        store=True,
    )
    total_partner_refunds = fields.Integer(
        compute="_compute_report_refund_totals",
        string="Partners refunds",
        store=True,
    )
    total_partner_refunds_amount = fields.Float(
        compute="_compute_report_refund_totals",
        string="Partners refunds amount",
        store=True,
    )
    partner_record_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod349.partner_record",
        inverse_name="report_id",
        string="Partner records",
    )
    partner_record_detail_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod349.partner_record_detail",
        inverse_name="report_id",
        string="Partner record details",
    )
    partner_refund_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod349.partner_refund",
        inverse_name="report_id",
        string="Partner refund IDS",
    )
    partner_refund_detail_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod349.partner_refund_detail",
        inverse_name="report_id",
        string="Partner refund details",
    )
    number = fields.Char(default="349")

    def _compute_error_count(self):
        ret_val = super()._compute_error_count()
        partner_records_error_dict = {
            report.id: count
            for report, count in self.env[
                "l10n.es.aeat.mod349.partner_record"
            ]._read_group(
                domain=[
                    ("partner_record_ok", "=", False),
                    ("report_id", "in", self.ids),
                ],
                groupby=["report_id"],
                aggregates=["__count"],
            )
        }
        for report in self:
            report.error_count += partner_records_error_dict.get(report.id, 0)
        return ret_val

    @api.depends("partner_record_ids", "partner_record_ids.total_operation_amount")
    def _compute_report_regular_totals(self):
        for report in self:
            report.total_partner_records = len(report.partner_record_ids)
            report.total_partner_records_amount = sum(
                report.mapped("partner_record_ids.total_operation_amount")
            )

    @api.depends("partner_refund_ids", "partner_refund_ids.total_operation_amount")
    def _compute_report_refund_totals(self):
        for report in self:
            report.total_partner_refunds = len(report.partner_refund_ids)
            report.total_partner_refunds_amount = sum(
                report.mapped("partner_refund_ids.total_operation_amount")
            )

    def _create_349_details(self, move_lines):
        for move_line in move_lines:
            if move_line.move_id.move_type in ("in_refund", "out_refund"):
                # Check for refunds if the origin invoice period is different
                # from the declaration
                origin_invoice = move_line.move_id.reversed_entry_id
                if origin_invoice and (
                    origin_invoice.date < self.date_start
                    or origin_invoice.date > self.date_end
                ):
                    self._create_349_refund_detail(move_line)
                    continue
            self._create_349_record_detail(move_line)

    def _create_349_record_detail(self, move_line):
        types = move_line.move_id.mapped("line_ids.account_id.account_type")
        sign = 1 if "liability_payable" in types else -1
        return self.env["l10n.es.aeat.mod349.partner_record_detail"].create(
            {
                "report_id": self.id,
                "move_line_id": move_line.id,
                "amount_untaxed": sign * move_line.balance,
            }
        )

    def _create_349_refund_detail(self, move_line):
        types = move_line.move_id.mapped("line_ids.account_id.account_type")
        sign = 1 if "asset_receivable" in types else -1
        return self.env["l10n.es.aeat.mod349.partner_refund_detail"].create(
            {
                "report_id": self.id,
                "refund_line_id": move_line.id,
                "amount_untaxed": sign * move_line.balance,
            }
        )

    def _create_349_invoice_records(self):
        """creates partner records in 349"""
        rec_obj = self.env["l10n.es.aeat.mod349.partner_record"]
        detail_obj = self.env["l10n.es.aeat.mod349.partner_record_detail"]
        data = {}
        for record_detail in self.partner_record_detail_ids:
            move_line = record_detail.move_line_id
            partner = move_line.partner_id
            op_key = move_line.l10n_es_aeat_349_operation_key
            partner_dict = data.setdefault(partner, {})
            op_key_dict = partner_dict.setdefault(
                op_key,
                {"record_details": detail_obj},
            )
            op_key_dict["record_details"] += record_detail
        for partner in list(data.keys()):
            for op_key in list(data[partner].keys()):
                record_created = rec_obj.create(
                    {
                        "report_id": self.id,
                        "partner_id": partner.id,
                        "partner_vat": partner.vat,
                        "operation_key": op_key,
                        "country_id": partner.country_id.id,
                    }
                )
                for record_detail in data[partner][op_key]["record_details"]:
                    record_detail.partner_record_id = record_created
        rounding = self.env.user.company_id.currency_id.rounding
        self.partner_record_ids.filtered(
            lambda r: float_is_zero(
                r.total_operation_amount, precision_rounding=rounding
            )
        ).unlink()
        return True

    def _create_349_refund_records(self):
        """Creates restitution records in 349"""
        self.ensure_one()
        detail_obj = self.env["l10n.es.aeat.mod349.partner_record_detail"]
        obj = self.env["l10n.es.aeat.mod349.partner_refund"]
        refund_detail_obj = self.env["l10n.es.aeat.mod349.partner_refund_detail"]
        move_line_obj = self.env["account.move.line"]
        taxes = self._get_taxes()
        data = {}
        # This is for avoiding to find same lines several times
        visited_details = self.env["l10n.es.aeat.mod349.partner_record_detail"]
        visited_move_lines = self.env["account.move.line"]
        groups = {}
        for refund_detail in self.partner_refund_detail_ids:
            move_line = refund_detail.refund_line_id
            origin_invoice = move_line.move_id.reversed_entry_id
            key = (origin_invoice, move_line.l10n_es_aeat_349_operation_key)
            groups.setdefault(key, refund_detail_obj)
            groups[key] += refund_detail
        for (origin_invoice, op_key), refund_details in groups.items():
            refund_detail = next(iter(refund_details), None)
            move_line = refund_detail.refund_line_id
            partner = move_line.partner_id
            op_key = move_line.l10n_es_aeat_349_operation_key
            if not origin_invoice:
                # TODO: Instead continuing, generate an empty record and a msg
                continue
            # Fetch the latest presentation made for this move
            original_details = detail_obj.search(
                [
                    ("report_id.state", "!=", "cancelled"),
                    ("move_line_id.move_id", "=", origin_invoice.id),
                    ("partner_record_id.operation_key", "=", op_key),
                    ("id", "not in", visited_details.ids),
                ],
                order="report_id desc",
            )
            # we add all of them to visited, as we don't want to repeat
            visited_details |= original_details
            if original_details:
                original_amls = move_line_obj.search(
                    [
                        ("tax_ids", "in", taxes.ids),
                        ("l10n_es_aeat_349_operation_key", "=", op_key),
                        ("move_id", "=", origin_invoice.id),
                    ]
                )
                # There's at least one previous 349 declaration report
                report = original_details.mapped("report_id")[:1]
                original_details = original_details.filtered(
                    lambda d, report=report: d.report_id == report
                )
                origin_amount = (
                    original_details.partner_record_id.total_operation_amount
                )
                period_type = report.period_type
                year = str(report.year)
                # If there are intermediate periods between the original
                # period and the period where the rectification is taking
                # place, it's necessary to check if there is any rectification
                # of the original period in between these periods. This
                # happens in this way because the right original_amount
                # will be the value of the total_operation_amount
                # corresponding to the last period found in between the periods
                last_refund_detail = refund_detail_obj.search(
                    [
                        ("report_id.date_start", ">", report.date_end),
                        ("report_id.date_end", "<", self.date_start),
                        ("move_id", "in", origin_invoice.reversal_move_ids.ids),
                    ],
                    order="date desc",
                    limit=1,
                )
                if last_refund_detail:
                    origin_amount = last_refund_detail.refund_id.total_operation_amount
            else:
                # There's no previous 349 declaration report in Odoo
                original_amls = move_line_obj.search(
                    [
                        ("tax_ids", "in", taxes.ids),
                        ("l10n_es_aeat_349_operation_key", "=", op_key),
                        ("move_id", "=", origin_invoice.id),
                    ]
                )
                origin_amount = abs(
                    sum((original_amls - visited_move_lines).mapped("balance"))
                )
                visited_move_lines |= original_amls
                # We have to guess the period type, as we don't have that info
                # through move lines. Inferred from:
                # * current record period scheme (monthly/quarterly/yearly)
                # * date of the move line
                if original_amls:
                    original_move = original_amls[:1]
                    year = str(original_move.date.year)
                    month = f"{original_move.date.month:02d}"
                else:
                    continue  # We can't find information to attach to
                if self.period_type == "0A":
                    period_type = "0A"
                elif self.period_type in ("1T", "2T", "3T", "4T"):
                    period_type = f"{math.ceil(int(month) / 3.0)}T"
                else:
                    period_type = month
            key = (partner, op_key, period_type, year)
            if key in data and not original_details:
                # Without a previous declaration, each origin invoice adds its
                # own amount to the period
                data[key]["original_amount"] += origin_amount
            # A rectification of key C keeps the substitute declared
            declared_records = original_details.partner_record_id
            key_vals = data.setdefault(
                key,
                {
                    "original_amount": origin_amount,
                    "refund_details": refund_detail_obj,
                    "substitute": declared_records.substitute_partner_id[:1],
                },
            )
            key_vals["refund_details"] += refund_details
        for key, key_vals in data.items():
            partner, op_key, period_type, year = key
            partner_refund = obj.create(
                {
                    "report_id": self.id,
                    "partner_id": partner.id,
                    "partner_vat": partner.vat,
                    "operation_key": op_key,
                    "country_id": partner.country_id.id,
                    "total_origin_amount": key_vals["original_amount"],
                    "period_type": period_type,
                    "year": year,
                    "substitute_partner_id": key_vals["substitute"].id,
                }
            )
            key_vals["refund_details"].write({"refund_id": partner_refund.id})

    def _account_move_line_domain(self, taxes):
        """Return domain for searching move lines.

        :param: taxes: Taxes to look for in move lines.
        """
        return [
            ("company_id", "child_of", self.company_id.id),
            ("parent_state", "=", "posted"),
            ("date", ">=", self.date_start),
            ("date", "<=", self.date_end),
            ("tax_ids", "in", taxes.ids),
        ]

    @api.model
    def _get_taxes(self):
        """Obtain all the taxes to be considered for 349: the ones with an operation
        key, given by the 349 tags of Odoo core."""
        taxes = (
            self.env["account.tax"]
            .with_context(active_test=False)
            .search(
                [
                    # The taxes the company can use: its own and its parents' ones
                    ("company_id", "parent_of", self.company_id.id),
                    ("l10n_es_aeat_349_operation_key", "!=", False),
                ]
            )
        )
        if not taxes:
            raise exceptions.UserError(
                self.env._(
                    "No tax with a 349 operation key was found. Update the "
                    "chart of accounts to get the 349 tags of the taxes."
                )
            )
        return taxes

    def _cleanup_report(self):
        """Remove previous partner records and partner refunds in report."""
        self.ensure_one()
        self.partner_record_ids.unlink()
        self.partner_refund_ids.unlink()
        self.partner_record_detail_ids.unlink()
        self.partner_refund_detail_ids.unlink()

    def _get_349_substitutes(self):
        """Substitutes entered in the records of key C, by the values that
        identify each record, to keep them when the report is computed again."""
        self.ensure_one()
        return {
            (record._name, record.partner_id, *record._get_349_record_key()): (
                record.substitute_partner_id
            )
            for record in [*self.partner_record_ids, *self.partner_refund_ids]
            if record.substitute_partner_id
        }

    def _set_349_substitutes(self, substitutes):
        self.ensure_one()
        for record in [*self.partner_record_ids, *self.partner_refund_ids]:
            key = (record._name, record.partner_id, *record._get_349_record_key())
            if key in substitutes:
                record.substitute_partner_id = substitutes[key]

    def calculate(self):
        """Computes the records in report."""
        self.ensure_one()
        substitutes = self._get_349_substitutes()
        self._cleanup_report()
        taxes = self._get_taxes()
        # Get all the account moves
        move_lines = self.env["account.move.line"].search(
            self._account_move_line_domain(taxes)
        )
        # If the type of presentation is complementary, remove records that
        # already exist in other presentations
        if self.statement_type == "C":
            prev_details = self.partner_record_detail_ids.search(
                [
                    ("move_line_id", "in", move_lines.ids),
                    ("report_id", "!=", self.id),
                ]
            )
            move_lines -= prev_details.mapped("move_line_id")
            prev_details = self.partner_refund_detail_ids.search(
                [
                    ("refund_line_id", "in", move_lines.ids),
                    ("report_id", "!=", self.id),
                ]
            )
            move_lines -= prev_details.mapped("refund_line_id")
        self._create_349_details(move_lines)
        self._create_349_invoice_records()
        self._create_349_refund_records()
        self._set_349_substitutes(substitutes)
        self.env.flush_all()
        return True

    def button_recover(self):
        """Clean children records in this state for allowing things like
        cancelling an invoice that is inside this report.
        """
        self._cleanup_report()
        return super().button_recover()

    def _check_report_lines(self):
        """Checks if all the fields of all the report lines
        (partner records and partner refund) are filled
        """
        for item in self:
            for partner_record in item.partner_record_ids:
                if not partner_record.partner_record_ok:
                    raise exceptions.UserError(
                        self.env._(
                            "All partner records fields (country, VAT number "
                            "and, in key C, the substitute) must be filled."
                        )
                    )
            for partner_record in item.partner_refund_ids:
                if not partner_record.partner_refund_ok:
                    raise exceptions.UserError(
                        self.env._(
                            "All partner refunds fields (country, VAT number "
                            "and, in key C, the substitute) must be filled."
                        )
                    )

    def _check_names(self):
        """Checks that names are correct (not formed by only one string)"""
        for item in self:
            # Check Full name (contact_name)
            if not item.contact_name or len(item.contact_name.split(" ")) < 2:
                raise exceptions.UserError(
                    self.env._("Contact name (Full name) must have name and surname")
                )

    def button_confirm(self):
        """Checks if all the fields of the report are correctly filled"""
        self._check_names()
        self._check_report_lines()
        return super().button_confirm()


class Mod349PartnerRecord(models.Model):
    """AEAT 349 Model - Partner record
    Shows total amount per operation key (grouped) for each partner
    """

    _name = "l10n.es.aeat.mod349.partner_record"
    _description = "AEAT 349 Model - Partner record"
    _order = "partner_record_ok asc, operation_key asc, id"
    _rec_name = "partner_vat"

    def _selection_operation_key(self):
        return self.env["account.move.line"].fields_get(
            allfields=["l10n_es_aeat_349_operation_key"],
        )["l10n_es_aeat_349_operation_key"]["selection"]

    @api.model
    def _get_aeat_349_country_code(self, partner):
        """Country code of the VAT number of the partner as the 349 expects it"""
        # Get country code from partner in a first place
        country_code = partner._parse_aeat_vat_info()[0]

        # Map country code with _map_aeat_country_code
        # and then to ISO code with _map_aeat_country_iso_code
        country_code = partner._map_aeat_country_code(country_code)
        country = self.env["res.country"].search([("code", "=", country_code)])
        if country:
            country_code = partner._map_aeat_country_iso_code(country)
        return country_code

    @api.model
    def _get_aeat_349_vat(self, partner):
        """Country code and number of the VAT number of the partner, as the 349
        expects them in the substitute of key C"""
        if not partner:
            return ""
        country_code = self._get_aeat_349_country_code(partner)
        return f"{country_code}{partner._parse_aeat_vat_info()[-1]}"

    @api.model
    def _get_aeat_349_substitute_errors(self, record):
        """Errors of the substitute, only filled in records of key C"""
        if record.operation_key != "C":
            return []
        if not record.substitute_partner_id:
            return [self.env._("Without substitute")]
        if self._get_aeat_349_country_code(
            record.substitute_partner_id
        ) != self._get_aeat_349_country_code(record.partner_id):
            return [self.env._("Substitute from another member state")]
        return []

    def _get_349_record_key(self):
        """Values that identify the record in a report, besides its partner"""
        return (self.operation_key,)

    def _get_and_assign_country_code(self, record):
        country_code = self._get_aeat_349_country_code(record.partner_id)

        # If country code is found, and it's not in the VAT, assign it
        if country_code and not record.partner_vat.startswith(country_code):
            vat_number = record.partner_id._parse_aeat_vat_info()[-1]
            record.partner_vat = country_code + vat_number
        return country_code

    def _process_vat(self, record, errors):
        country_code = self._get_and_assign_country_code(record)
        if not country_code:
            errors.append(self.env._("VAT without country code"))
        elif country_code not in record.partner_id._get_aeat_europe_codes():
            europe = self.env.ref("base.europe", raise_if_not_found=False)
            map_european_codes = [
                record.partner_id._map_aeat_country_iso_code(c)
                for c in europe.country_ids
            ]
            if country_code not in map_european_codes:
                errors.append(self.env._("Country code not found in Europe"))
        return errors

    @api.depends(
        "partner_vat", "country_id", "total_operation_amount", "substitute_partner_id"
    )
    def _compute_partner_record_ok(self):
        """Checks if all line fields are filled."""
        for record in self:
            errors = []
            if not record.partner_vat:
                errors.append(self.env._("Without VAT"))
            if not record.country_id:
                errors.append(self.env._("Without Country"))
            if not record.total_operation_amount:
                errors.append(self.env._("Without Total Operation Amount"))
            if record.total_operation_amount and record.total_operation_amount < 0.0:
                errors.append(self.env._("Negative amount"))
            if record.partner_vat:
                errors = self._process_vat(record, errors)
            errors += self._get_aeat_349_substitute_errors(record)
            record.partner_record_ok = bool(not errors)
            record.error_text = ", ".join(errors)

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod349.report",
        string="AEAT 349 Report ID",
        ondelete="cascade",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        required=True,
    )
    partner_vat = fields.Char(string="VAT", size=15, index=True)
    country_id = fields.Many2one(comodel_name="res.country")
    operation_key = fields.Selection(
        selection=_selection_operation_key,
    )
    substitute_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Substitute",
        help="Entrepreneur who replaces the partner as recipient of the goods "
        "sent under a call-off stock arrangement (key C)",
    )
    substitute_vat = fields.Char(compute="_compute_substitute_vat")
    total_operation_amount = fields.Float(
        compute="_compute_total_operation_amount",
        store=True,
    )
    partner_record_ok = fields.Boolean(
        compute="_compute_partner_record_ok",
        string="Partner Record OK",
        help="Checked if partner record is OK",
        store=True,
    )
    error_text = fields.Char(
        compute="_compute_partner_record_ok",
        store=True,
    )
    record_detail_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod349.partner_record_detail",
        inverse_name="partner_record_id",
        string="Partner record detail IDS",
    )

    @api.depends("substitute_partner_id.vat")
    def _compute_substitute_vat(self):
        for record in self:
            record.substitute_vat = self._get_aeat_349_vat(record.substitute_partner_id)

    @api.depends("record_detail_ids")
    def _compute_total_operation_amount(self):
        for record in self:
            record.total_operation_amount = sum(
                record.mapped("record_detail_ids.amount_untaxed")
            )


class Mod349PartnerRecordDetail(models.Model):
    """AEAT 349 Model - Partner record detail
    Shows detail lines for each partner record.
    """

    _name = "l10n.es.aeat.mod349.partner_record_detail"
    _description = "AEAT 349 Model - Partner record detail"

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod349.report",
        required=True,
        string="AEAT 349 Report ID",
        ondelete="cascade",
    )
    report_type = fields.Selection(
        related="report_id.statement_type",
        readonly=True,
        store=True,
    )
    partner_record_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod349.partner_record",
        default=lambda self: self.env.context.get("partner_record_id"),
        string="Partner record",
        ondelete="set null",
        index=True,
    )
    move_line_id = fields.Many2one(
        comodel_name="account.move.line", string="Journal Item", required=True
    )
    move_id = fields.Many2one(
        comodel_name="account.move",
        string="Invoice",
        related="move_line_id.move_id",
        readonly=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        related="partner_record_id.partner_id",
        readonly=True,
    )
    amount_untaxed = fields.Float()
    date = fields.Date(
        related="move_line_id.move_id.invoice_date",
        readonly=True,
    )


class Mod349PartnerRefund(models.Model):
    _name = "l10n.es.aeat.mod349.partner_refund"
    _description = "AEAT 349 Model - Partner refund"
    _order = "operation_key asc"

    def get_period_type_selection(self):
        report_obj = self.env["l10n.es.aeat.mod349.report"]
        return report_obj.get_period_type_selection()

    def _selection_operation_key(self):
        return self.env["account.move.line"].fields_get(
            allfields=["l10n_es_aeat_349_operation_key"],
        )["l10n_es_aeat_349_operation_key"]["selection"]

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod349.report",
        string="AEAT 349 Report ID",
        ondelete="cascade",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        required=True,
        index=True,
    )
    partner_vat = fields.Char(string="VAT", size=15)
    operation_key = fields.Selection(
        selection=_selection_operation_key,
    )
    country_id = fields.Many2one(comodel_name="res.country")
    total_operation_amount = fields.Float(
        compute="_compute_total_operation_amount",
        string="Total rectified amount",
        store=True,
    )
    total_origin_amount = fields.Float(
        string="Original amount", help="Refund original amount"
    )
    partner_refund_ok = fields.Boolean(
        compute="_compute_partner_refund_ok",
        string="Partner refund OK",
        help="Checked if refund record is OK",
    )
    period_type = fields.Selection(
        selection="get_period_type_selection",
    )
    year = fields.Integer()
    refund_detail_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod349.partner_refund_detail",
        inverse_name="refund_id",
        string="Partner refund detail IDS",
    )
    substitute_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Substitute",
        help="Entrepreneur who replaces the partner as recipient of the goods "
        "sent under a call-off stock arrangement (key C)",
    )
    substitute_vat = fields.Char(compute="_compute_substitute_vat")

    def _get_349_record_key(self):
        """Values that identify the record in a report, besides its partner"""
        return (self.operation_key, self.period_type, self.year)

    @api.depends("substitute_partner_id.vat")
    def _compute_substitute_vat(self):
        record_obj = self.env["l10n.es.aeat.mod349.partner_record"]
        for record in self:
            record.substitute_vat = record_obj._get_aeat_349_vat(
                record.substitute_partner_id
            )

    @api.depends(
        "partner_vat",
        "country_id",
        "total_operation_amount",
        "total_origin_amount",
        "substitute_partner_id",
    )
    def _compute_partner_refund_ok(self):
        """Checks if partner refund line have all fields filled."""
        record_obj = self.env["l10n.es.aeat.mod349.partner_record"]
        for record in self:
            record.partner_refund_ok = bool(
                record.partner_vat
                and record.country_id
                and record.total_operation_amount >= 0.0
                and record.total_origin_amount >= 0.0
                and not record_obj._get_aeat_349_substitute_errors(record)
            )

    @api.depends("refund_detail_ids.amount_untaxed", "total_origin_amount")
    def _compute_total_operation_amount(self):
        for record in self:
            rectified_amount = sum(record.mapped("refund_detail_ids.amount_untaxed"))
            rounding = self.env.user.company_id.currency_id.rounding
            record.total_operation_amount = float_round(
                record.total_origin_amount - rectified_amount,
                precision_rounding=rounding,
            )


class Mod349PartnerRefundDetail(models.Model):
    _name = "l10n.es.aeat.mod349.partner_refund_detail"
    _description = "AEAT 349 Model - Partner refund detail"

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod349.report",
        required=True,
        string="AEAT 349 Report ID",
        ondelete="cascade",
    )
    report_type = fields.Selection(
        related="report_id.statement_type",
        readonly=True,
        store=True,
    )
    refund_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod349.partner_refund",
        string="Partner refund ID",
        ondelete="set null",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        related="refund_id.partner_id",
        readonly=True,
    )
    refund_line_id = fields.Many2one(
        comodel_name="account.move.line", string="Journal Item", required=True
    )
    move_id = fields.Many2one(
        comodel_name="account.move",
        string="Invoice",
        related="refund_line_id.move_id",
        readonly=True,
    )
    amount_untaxed = fields.Float()
    date = fields.Date(
        related="refund_line_id.date",
        readonly=True,
        store=True,  # Necessary for sorting records
    )
