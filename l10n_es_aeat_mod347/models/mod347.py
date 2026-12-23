# Copyright 2004-2011 Pexego Sistemas Informáticos. (http://pexego.es)
# Copyright 2012 NaN·Tic  (http://www.nan-tic.com)
# Copyright 2013 Acysos (http://www.acysos.com)
# Copyright 2013 Joaquín Pedrosa Gutierrez (http://gutierrezweb.es)
# Copyright 2016 Tecnativa - Antonio Espinosa
# Copyright 2016 Tecnativa - Angel Moya <odoo@tecnativa.com>
# Copyright 2018 PESOL - Angel Moya <info@pesol.es>
# Copyright 2019 Tecnativa - Carlos Dauden
# Copyright 2014-2022 Tecnativa - Pedro M. Baeza
# Copyright 2023 FactorLibre - Alejandro Ji Cheung
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import datetime
from calendar import monthrange

from odoo import api, exceptions, fields, models
from odoo.fields import Command, Domain
from odoo.tools import float_compare

KEY_TAX_MAPPING = {
    "A": "l10n_es_aeat_mod347.aeat_mod347_map_a",
    "B": "l10n_es_aeat_mod347.aeat_mod347_map_b",
}


class L10nEsAeatMod347Report(models.Model):
    _inherit = "l10n.es.aeat.report"
    _name = "l10n.es.aeat.mod347.report"
    _description = "AEAT 347 Report"
    _period_yearly = True
    _period_quarterly = False
    _period_monthly = False
    _aeat_number = "347"

    @api.depends(
        "partner_record_ids",
        "partner_record_ids.amount",
        "partner_record_ids.cash_amount",
        "partner_record_ids.real_estate_transmissions_amount",
    )
    def _compute_totals(self):
        """Calculates the total_* fields from the line values."""
        for record in self:
            record.total_partner_records = len(record.partner_record_ids)
            record.total_amount = sum(record.mapped("partner_record_ids.amount"))
            record.total_cash_amount = sum(
                record.mapped("partner_record_ids.cash_amount")
            )
            record.total_real_estate_transmissions_amount = sum(
                record.mapped("partner_record_ids.real_estate_transmissions_amount")
            )

    @api.depends("real_estate_record_ids", "real_estate_record_ids.amount")
    def _compute_totals_real_estate(self):
        """Calculates the total_* fields from the line values."""
        for record in self:
            record.total_real_estate_records = len(record.real_estate_record_ids)
            record.total_real_estate_amount = sum(
                record.mapped("real_estate_record_ids.amount")
            )

    number = fields.Char(default="347")
    operations_limit = fields.Float(
        string="Invoiced Limit (1)",
        digits="Account",
        default=3005.06,
        help="The declaration will include partners with the total of "
        "operations over this limit",
    )
    received_cash_limit = fields.Float(
        string="Received cash Limit (2)",
        digits="Account",
        default=6000.00,
        help="The declaration will show the total of cash operations over this limit",
    )
    total_partner_records = fields.Integer(
        compute="_compute_totals",
        string="Partners records",
        store=True,
    )
    total_amount = fields.Float(
        compute="_compute_totals",
        string="Amount",
        store=True,
    )
    total_cash_amount = fields.Float(
        compute="_compute_totals",
        string="Cash Amount",
        store=True,
    )
    total_real_estate_transmissions_amount = fields.Float(
        compute="_compute_totals",
        string="Real Estate Transmissions Amount",
        store=True,
    )
    total_real_estate_records = fields.Integer(
        compute="_compute_totals_real_estate",
        string="Real estate records",
        store=True,
    )
    total_real_estate_amount = fields.Float(
        compute="_compute_totals_real_estate",
        string="Real Estate Amount",
        store=True,
    )
    partner_record_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod347.partner_record",
        inverse_name="report_id",
        string="Partner Records",
    )
    real_estate_record_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod347.real_estate_record",
        inverse_name="report_id",
        string="Real Estate Records",
    )

    def _error_count(self, record_model):
        records_error_group = record_model._read_group(
            domain=Domain.AND(
                [Domain("check_ok", "=", False), Domain("report_id", "in", self.ids)]
            ),
            groupby=["report_id"],
            aggregates=["__count"],
        )
        return {rec[0].id: rec[1] for rec in records_error_group}

    def _compute_error_count(self):
        ret_val = super()._compute_error_count()
        partner_records_error_dict = self._error_count(self._get_partner_record_model())
        real_estate_record_error_dict = self._error_count(
            self._get_real_estate_record_model()
        )

        for report in self:
            report.error_count += partner_records_error_dict.get(
                report.id, 0
            ) + real_estate_record_error_dict.get(report.id, 0)
        return ret_val

    def _record_error_description(self, record):
        """Name and NIF of a record in the confirmation error, leaving the NIF
        out when it is missing so no literal False is shown."""
        if record.partner_vat:
            return self.env._(
                "- %(name)s %(vat)s",
                name=record.partner_id.name,
                vat=record.partner_vat,
            )
        return self.env._("- %(name)s", name=record.partner_id.name)

    def button_confirm(self):
        """Different check out in report"""
        for item in self:
            # Browse partner record lines to check if all are correct (all
            # fields filled)
            partner_errors = []
            for partner_record in item.partner_record_ids:
                if not partner_record.check_ok:
                    partner_errors.append(
                        self._record_error_description(partner_record)
                    )
            real_state_errors = []
            for real_estate_record in item.real_estate_record_ids:
                if not real_estate_record.check_ok:
                    real_state_errors.append(
                        self._record_error_description(real_estate_record)
                    )
            error = self.env._(
                "Please review partner and real estate records, "
                "some of them are in red color:\n\n"
            )
            if partner_errors:
                error += self.env._("Partner record errors:\n")
                error += "\n".join(partner_errors)
                error += "\n\n"
            if real_state_errors:
                error += self.env._("Real estate record errors:\n")
                error += "\n".join(real_state_errors)
            if partner_errors or real_state_errors:
                raise exceptions.ValidationError(error)
        return super().button_confirm()

    def button_send_mails(self):
        self.partner_record_ids.filtered(
            lambda x: x.state == "pending"
        ).send_email_direct()

    def _get_key_tax_mapping(self):
        """XML-IDs of the tax map lines of the keys A and B. Hook for the
        declarations that inherit this one with their own map."""
        return KEY_TAX_MAPPING

    def _get_not_included_field(self):
        """Name of the partner and move flag that leaves them out of the
        declaration. Hook for the declarations that inherit this one."""
        return "not_in_mod347"

    def _get_partner_record_model(self):
        return self.env[self._fields["partner_record_ids"].comodel_name]

    def _get_real_estate_record_model(self):
        return self.env[self._fields["real_estate_record_ids"].comodel_name]

    def btn_list_records(self):
        return {
            "domain": "[('report_id','in'," + str(self.ids) + ")]",
            "name": self.env._("Partner records"),
            "view_mode": "list,form",
            "res_model": self._get_partner_record_model()._name,
            "context": dict(self.env.context, default_report_id=self.id),
            "type": "ir.actions.act_window",
        }

    def _account_move_line_domain(self, taxes):
        """Return domain for searching move lines.

        :param: taxes: Taxes to look for in move lines.
        """
        not_included = self._get_not_included_field()
        return Domain.AND(
            [
                Domain(f"partner_id.{not_included}", "=", False),
                Domain(f"move_id.{not_included}", "=", False),
                Domain("date", ">=", self.date_start),
                Domain("date", "<=", self.date_end),
                Domain.OR(
                    [
                        # The 'non_deductible_tax' line gets the taxes of its
                        # account, not the ones of the bill lines
                        Domain("tax_ids", "in", taxes.ids)
                        & Domain("display_type", "!=", "non_deductible_tax"),
                        Domain("tax_line_id", "in", taxes.ids),
                        # Private part of a bill line with a deductible
                        # percentage: its base and its tax are amounts of the
                        # operation too
                        Domain(
                            "display_type",
                            "in",
                            ["non_deductible_product_total", "non_deductible_tax"],
                        )
                        & Domain(
                            "move_id.line_ids",
                            "any",
                            Domain("display_type", "=", "non_deductible_product")
                            & Domain("tax_ids", "in", taxes.ids),
                        ),
                    ]
                ),
                Domain("parent_state", "=", "posted"),
            ]
        )

    @api.model
    def _get_partner_347_identification(self, partner):
        country_code, _, vat = partner._parse_aeat_vat_info()
        if country_code == "ES":
            return {
                "partner_vat": vat,
                # Odoo Spanish states codes use car license plates approach
                # (CR, A, M...), instead of ZIP (01, 02...), so we need to
                # convert them, but fallbacking in existing one if not found.
                "partner_state_code": self.SPANISH_STATES.get(
                    partner.state_id.code, partner.state_id.code
                ),
                "partner_country_code": country_code,
            }
        return {
            "community_vat": vat,
            "partner_state_code": 99,
            "partner_country_code": country_code,
        }

    def _create_partner_records(self, key, map_ref, partner_record=None):
        sign = -1 if key == "B" else 1
        partner_record_obj = self._get_partner_record_model()
        map_line = self.env.ref(map_ref)
        taxes = map_line.get_taxes_for_company(self.company_id)
        domain = self._account_move_line_domain(taxes)
        if partner_record:
            domain = domain & Domain("partner_id", "=", partner_record.partner_id.id)
        groups = self.env["account.move.line"]._read_group(
            domain=domain,
            aggregates=["balance:sum"],
            groupby=["partner_id"],
        )
        filtered_groups = list(
            filter(lambda d: abs(d[1]) > self.operations_limit, groups)
        )
        for group in filtered_groups:
            partner = group[0]
            vals = {
                "report_id": self.id,
                "partner_id": partner.id,
                "representative_vat": "",
                "operation_key": key,
                "amount": sign * group[1],
            }
            vals.update(self._get_partner_347_identification(partner))
            move_groups = self.env["account.move.line"]._read_group(
                domain=domain & Domain("partner_id", "=", partner.id),
                aggregates=["balance:sum"],
                groupby=["move_id"],
            )
            vals["move_record_ids"] = [
                Command.create(
                    {
                        "move_id": move_group[0].id,
                        "amount": sign * move_group[1],
                    },
                )
                for move_group in move_groups
            ]
            if partner_record:
                vals["move_record_ids"][0:0] = [
                    Command.delete(x) for x in partner_record.move_record_ids.ids
                ]
                partner_record.write(vals)
            else:
                partner_record_obj.create(vals)

    def _create_cash_moves(self):
        move_line_obj = self.env["account.move.line"]
        company_domain = Domain("company_id", "child_of", self.company_id.id)
        cash_journals = self.env["account.journal"].search(
            Domain("type", "=", "cash") & company_domain
        )
        if not cash_journals:
            return
        domain = Domain.AND(
            [
                company_domain,
                Domain("account_id.account_type", "=", "asset_receivable"),
                Domain("journal_id", "in", cash_journals.ids),
                Domain("date", ">=", self.date_start),
                Domain("date", "<=", self.date_end),
                Domain(f"partner_id.{self._get_not_included_field()}", "=", False),
            ]
        )
        cash_groups = move_line_obj._read_group(
            domain=domain,
            aggregates=["balance:sum"],
            groupby=["partner_id"],
        )
        for cash_group in cash_groups:
            partner = cash_group[0]
            partner_record_obj = self._get_partner_record_model()
            # Received minus paid back: a net refund is not cash received
            amount = -cash_group[1]
            if amount > self.received_cash_limit:
                move_lines = move_line_obj.search(
                    domain & Domain("partner_id", "=", partner.id)
                )
                partner_record = partner_record_obj.search(
                    Domain.AND(
                        [
                            Domain("partner_id", "=", partner.id),
                            Domain("operation_key", "=", "B"),
                            Domain("report_id", "=", self.id),
                        ]
                    )
                )
                if partner_record:
                    partner_record.write(
                        {
                            "cash_record_ids": [Command.set(move_lines.ids)],
                            "cash_amount": amount,
                        }
                    )
                else:
                    vals = {
                        "report_id": self.id,
                        "partner_id": partner.id,
                        "representative_vat": "",
                        "operation_key": "B",
                        "amount": 0,
                        "cash_amount": amount,
                        "cash_record_ids": [Command.set(move_lines.ids)],
                    }
                    vals.update(self._get_partner_347_identification(partner))
                    partner_record_obj.create(vals)

    def calculate(self):
        for report in self:
            # Delete previous partner records
            report.partner_record_ids.unlink()
            key_tax_mapping = report._get_key_tax_mapping()
            report._create_partner_records("A", key_tax_mapping["A"])
            report._create_partner_records("B", key_tax_mapping["B"])
            report._create_cash_moves()
            self.env.flush_all()
            report.partner_record_ids.calculate_quarter_totals()
        return True


class L10nEsAeatMod347PartnerRecord(models.Model):
    _name = "l10n.es.aeat.mod347.partner_record"
    _inherit = ["mail.thread", "mail.activity.mixin", "portal.mixin"]
    _description = "Partner Record"
    _rec_name = "partner_vat"
    _order = "check_ok asc,id"

    @api.model
    def _default_record_id(self):
        return self.env.context.get("report_id", False)

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod347.report",
        string="AEAT 347 Report",
        ondelete="cascade",
        default=lambda self: self._default_record_id(),
    )
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Salesperson",
        tracking=True,
        default=lambda self: self.env.user,
        copy=False,
    )
    state = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("sent", "Sent"),
            ("confirmed", "Confirmed"),
            ("exception", "Exception"),
        ],
        default="pending",
        tracking=True,
    )
    operation_key = fields.Selection(
        selection=[
            (
                "A",
                "A - Adquisiciones de bienes y servicios superiores al límite (1)",
            ),
            ("B", "B - Entregas de bienes y servicios superiores al límite (1)"),
            ("C", "C - Cobros por cuenta de terceros superiores al límite (3)"),
            (
                "D",
                (
                    "D - Adquisiciones efectuadas por Entidades Públicas "
                    "(...) superiores al límite (1)"
                ),
            ),
            (
                "E",
                (
                    "E - Subvenciones, auxilios y ayudas satisfechas por Ad. "
                    "Públicas superiores al límite (1)"
                ),
            ),
            ("F", "F - Ventas agencia viaje"),
            ("G", "G - Compras agencia viaje"),
        ],
    )
    partner_id = fields.Many2one(comodel_name="res.partner", required=True)
    partner_vat = fields.Char(string="VAT number", size=9)
    representative_vat = fields.Char(
        string="L.R. VAT number", size=9, help="Legal Representative VAT number"
    )
    community_vat = fields.Char(
        string="Community vat number",
        size=17,
        help="VAT number for professionals established in other state "
        "member without national VAT",
    )
    partner_country_code = fields.Char(string="Country Code", size=2)
    partner_state_code = fields.Char(string="State Code", size=2)
    first_quarter = fields.Float(
        string="First quarter operations",
        digits="Account",
        help="Total amount of first quarter in, out and refund invoices "
        "for this partner",
        tracking=True,
    )
    first_quarter_real_estate_transmission = fields.Float(
        string="First quarter real estate",
        digits="Account",
        help="Total amount of first quarter real estate transmissions for this partner",
    )
    second_quarter = fields.Float(
        string="Second quarter operations",
        digits="Account",
        help="Total amount of second quarter in, out and refund invoices "
        "for this partner",
        tracking=True,
    )
    second_quarter_real_estate_transmission = fields.Float(
        string="Second quarter real estate",
        digits="Account",
        help="Total amount of second quarter real estate transmissions "
        "for this partner",
    )
    third_quarter = fields.Float(
        string="Third quarter operations",
        digits="Account",
        help="Total amount of third quarter in, out and refund invoices "
        "for this partner",
        tracking=True,
    )
    third_quarter_real_estate_transmission = fields.Float(
        string="Third quarter real estate",
        digits="Account",
        help="Total amount of third quarter real estate transmissions for this partner",
    )
    fourth_quarter = fields.Float(
        string="Fourth quarter operations",
        digits="Account",
        help="Total amount of fourth quarter in, out and refund invoices "
        "for this partner",
        tracking=True,
    )
    fourth_quarter_real_estate_transmission = fields.Float(
        string="Fourth quarter real estate",
        digits="Account",
        help="Total amount of fourth quarter real estate transmissions "
        "for this partner",
    )
    amount = fields.Float(
        string="Operations amount",
        digits="Account",
        tracking=True,
    )
    cash_amount = fields.Float(
        string="Received cash amount",
        digits="Account",
    )
    real_estate_transmissions_amount = fields.Float(
        string="Real Estate Transmisions amount",
        digits="Account",
    )
    insurance_operation = fields.Boolean(
        help="Only for insurance companies. Set to identify insurance "
        "operations aside from the rest.",
    )
    cash_basis_operation = fields.Boolean(
        help="Only for cash basis operations. Set to identify cash basis "
        "operations aside from the rest.",
    )
    tax_person_operation = fields.Boolean(
        help="Only for taxable person operations. Set to identify taxable "
        "person operations aside from the rest.",
    )
    related_goods_operation = fields.Boolean(
        help="Only for related goods operations. Set to identify related "
        "goods operations aside from the rest.",
    )
    bussiness_real_estate_rent = fields.Boolean(
        help="Set to identify real estate rent operations aside from the rest."
        " You'll need to fill in the real estate info only when you are "
        "the one that receives the money.",
    )
    origin_year = fields.Integer(
        help="Origin cash operation year",
    )
    move_record_ids = fields.One2many(
        comodel_name="l10n.es.aeat.mod347.move.record",
        inverse_name="partner_record_id",
        string="Move records",
    )
    cash_record_ids = fields.Many2many(
        comodel_name="account.move.line",
        string="Cash payments",
        readonly=True,
    )
    check_ok = fields.Boolean(
        compute="_compute_check_ok",
        string="Record is OK",
        store=True,
        help="Checked if this record is OK",
    )
    error_text = fields.Char(compute="_compute_check_ok", store=True)
    bdns_number = fields.Char(
        string="BDNS Call Number",
        help="Reference of Call of the subsidy or assistance in National Grands "
        "Database (BDNS).",
    )
    visible_bdns_number = fields.Boolean(compute="_compute_visible_bdns_number")

    @api.depends(
        "partner_country_code",
        "partner_state_code",
        "partner_vat",
        "community_vat",
        "operation_key",
        "bdns_number",
    )
    def _compute_check_ok(self):
        for record in self:
            errors = []
            if not record.partner_country_code:
                errors.append(self.env._("Without country code"))
            if not record.partner_state_code:
                errors.append(self.env._("Without state code"))
            if record.partner_state_code and not record.partner_state_code.isdigit():
                errors.append(self.env._("State code can only contain digits"))
            if not (record.partner_vat or record.partner_country_code != "ES"):
                errors.append(self.env._("VAT must be defined for Spanish Contacts"))
            if (record.operation_key == "E" and not record.bdns_number) or (
                record.operation_key == "E"
                and record.bdns_number
                and len(record.bdns_number) != 6
            ):
                # BDSN can have a maximum of 6 digits
                errors.append(
                    self.env._(
                        "BDNS Call Number is mandatory for operation key E and it must"
                        " have 6 digits"
                    )
                )
            record.check_ok = not bool(errors)
            record.error_text = ", ".join(errors)

    @api.depends("operation_key", "report_id.year")
    def _compute_visible_bdns_number(self):
        for record in self:
            record.visible_bdns_number = (
                record.operation_key == "E" and record.report_id.year >= 2025
            )

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        """Loads some partner data when the selected partner changes."""
        if self.partner_id:
            self.update(self.report_id._get_partner_347_identification(self.partner_id))

    @api.depends("move_record_ids.move_id.date", "report_id.year")
    def calculate_quarter_totals(self):
        def calc_amount_by_quarter(records, year, month_start):
            day_start = 1
            month_end = month_start + 2
            day_end = monthrange(year, month_end)[1]
            date_start = datetime.date(year, month_start, day_start)
            date_end = datetime.date(year, month_end, day_end)
            return sum(
                records.filtered(
                    lambda x: date_start <= x.move_id.date <= date_end
                ).mapped("amount")
            )

        for record in self:
            year = record.report_id.year
            moves = record.move_record_ids
            record.first_quarter = calc_amount_by_quarter(moves, year, 1)
            record.second_quarter = calc_amount_by_quarter(moves, year, 4)
            record.third_quarter = calc_amount_by_quarter(moves, year, 7)
            record.fourth_quarter = calc_amount_by_quarter(moves, year, 10)

    def action_exception(self):
        self.write({"state": "exception"})

    def get_confirm_url(self):
        self.ensure_one()
        return self._notify_get_action_link("controller", controller="/mod347/accept")

    def get_reject_url(self):
        self.ensure_one()
        return self._notify_get_action_link("controller", controller="/mod347/reject")

    @api.model
    def _get_partner_report_email_template(self):
        return self.env.ref("l10n_es_aeat_mod347.email_template_347")

    def action_confirm(self):
        self.write({"state": "confirmed"})

    def action_send(self):
        self.ensure_one()
        template = self._get_partner_report_email_template()
        compose_form = self.env.ref("mail.email_compose_message_wizard_form")
        ctx = {
            "default_model": self._name,
            "default_res_ids": self.ids,
            "default_use_template": bool(template),
            "default_template_id": template and template.id or False,
            "default_composition_mode": "comment",
            "mark_invoice_as_sent": True,
        }
        return {
            "name": self.env._("Compose Email"),
            "type": "ir.actions.act_window",
            "view_mode": "form",
            "res_model": "mail.compose.message",
            "views": [(compose_form.id, "form")],
            "view_id": compose_form.id,
            "target": "new",
            "context": ctx,
        }

    def button_print(self):
        return self.env.ref("l10n_es_aeat_mod347.347_partner").report_action(self)

    def button_recompute(self):
        self.ensure_one()
        if self.operation_key not in ("A", "B"):
            return
        prev_amount = self.amount
        self.report_id._create_partner_records(
            self.operation_key,
            self.report_id._get_key_tax_mapping()[self.operation_key],
            partner_record=self,
        )
        self.calculate_quarter_totals()
        if float_compare(self.amount, prev_amount, 2) != 0:
            self.action_pending()

    def send_email_direct(self):
        template = self._get_partner_report_email_template()
        for rec in self:
            address_id = rec.partner_id.address_get(["invoice"])["invoice"]
            address = self.env["res.partner"].browse(address_id)
            if address.email:
                template.send_mail(rec.id)
                rec.state = "sent"

    def action_pending(self):
        self.write({"state": "pending"})

    def _message_add_suggested_recipients(self, force_primary_email=False):
        """Add the invoicing partner to the suggested recipients sending an
        email.
        """
        suggested = super()._message_add_suggested_recipients(
            force_primary_email=force_primary_email
        )
        for record in self:
            if record.partner_id:
                invoice_address_id = record.partner_id.address_get(["invoice"])[
                    "invoice"
                ]
                if invoice_address_id:
                    invoice_partner = self.env["res.partner"].browse(invoice_address_id)
                    suggested[record.id]["partners"] |= invoice_partner
        return suggested


class L10nEsAeatMod347RealStateRecord(models.Model):
    _name = "l10n.es.aeat.mod347.real_estate_record"
    _description = "Real Estate Record"
    _rec_name = "reference"
    _order = "check_ok asc,id"

    @api.model
    def _default_record_id(self):
        return self.env.context.get("report_id", False)

    @api.model
    def _default_representative_vat(self):
        return self.env.context.get("representative_vat", False)

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod347.report",
        string="AEAT 347 Report",
        ondelete="cascade",
        index=1,
        default=lambda self: self._default_record_id(),
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        required=True,
    )
    partner_vat = fields.Char(
        string="VAT number",
        size=32,
    )
    representative_vat = fields.Char(
        string="L.R. VAT number",
        size=32,
        default=lambda self: self._default_representative_vat(),
        help="Legal Representative VAT number",
    )
    amount = fields.Float(digits="Account")
    situation = fields.Selection(
        selection=[
            ("1", "1 - Spain but Basque Country and Navarra"),
            ("2", "2 - Basque Country and Navarra"),
            ("3", "3 - Spain, without catastral reference"),
            ("4", "4 - Foreign"),
        ],
        string="Real estate Situation",
        required=True,
    )
    reference = fields.Char(string="Catastral Reference", size=25)
    address_type = fields.Char(size=5)
    address = fields.Char(size=50)
    number_type = fields.Selection(
        selection=[("NUM", "Number"), ("KM.", "Kilometer"), ("S/N", "Without number")],
    )
    number = fields.Integer()
    number_calification = fields.Selection(
        selection=[("BIS", "Bis"), ("MOD", "Mod"), ("DUP", "Dup"), ("ANT", "Ant")],
    )
    block = fields.Char(size=3)
    portal = fields.Char(size=3)
    stairway = fields.Char(size=3)
    floor = fields.Char(size=3)
    door = fields.Char(size=3)
    complement = fields.Char(
        size=40,
        help="Complement (urbanization, industrial park...)",
    )
    city = fields.Char(size=30)
    township = fields.Char(size=30)
    township_code = fields.Char(size=5)
    state_code = fields.Char(size=2)
    postal_code = fields.Char(size=5)
    check_ok = fields.Boolean(
        compute="_compute_check_ok",
        string="Record is OK",
        store=True,
        help="Checked if this record is OK",
    )
    error_text = fields.Char(string="Errors", compute="_compute_check_ok", store=True)

    @api.depends("state_code")
    def _compute_check_ok(self):
        for record in self:
            errors = []
            if not record.state_code:
                errors.append(self.env._("Without state code"))
            record.check_ok = not bool(errors)
            record.error_text = ", ".join(errors)

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        """Loads some partner data when the selected partner changes."""
        if self.partner_id:
            vals = self.report_id._get_partner_347_identification(self.partner_id)
            if not vals.get("partner_vat") or not vals.get("partner_state_code"):
                raise exceptions.ValidationError(
                    self.env._(
                        "The selected partner doesn't have a VAT or a state code"
                    )
                )
            self.update(
                {
                    "partner_vat": vals.pop("partner_vat"),
                    "state_code": vals.pop("partner_state_code"),
                }
            )


class L10nEsAeatMod347MoveRecord(models.Model):
    _name = "l10n.es.aeat.mod347.move.record"
    _description = "Move Record"

    @api.model
    def _default_partner_record(self):
        return self.env.context.get("partner_record_id", False)

    partner_record_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod347.partner_record",
        string="Partner record",
        required=True,
        ondelete="cascade",
        index=True,
        default=lambda self: self._default_partner_record(),
    )
    move_id = fields.Many2one(
        comodel_name="account.move",
        string="Invoice / Journal entry",
        ondelete="restrict",
    )
    date = fields.Date(
        string="Date",
        related="move_id.date",
        store=True,
        readonly=True,
    )
    amount = fields.Float(
        readonly=True,
    )
