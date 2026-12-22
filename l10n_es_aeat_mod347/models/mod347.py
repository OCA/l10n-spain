# Copyright 2004-2011 Pexego Sistemas Informáticos. (http://pexego.es)
# Copyright 2012 NaN·Tic  (http://www.nan-tic.com)
# Copyright 2013 Acysos (http://www.acysos.com)
# Copyright 2013 Joaquín Pedrosa Gutierrez (http://gutierrezweb.es)
# Copyright 2016 Tecnativa - Antonio Espinosa
# Copyright 2016 Tecnativa - Angel Moya <odoo@tecnativa.com>
# Copyright 2018 PESOL - Angel Moya <info@pesol.es>
# Copyright 2019-2026 Tecnativa - Carlos Dauden
# Copyright 2014-2022 Tecnativa - Pedro M. Baeza
# Copyright 2023 FactorLibre - Alejandro Ji Cheung
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import datetime
from calendar import monthrange
from collections import defaultdict

from odoo import Command, api, exceptions, fields, models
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
        help="The declaration will show the total of cash operations over "
        "this limit",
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
        records_error_group = record_model.read_group(
            domain=[("check_ok", "=", False), ("report_id", "in", self.ids)],
            fields=["report_id"],
            groupby=["report_id"],
        )
        return {
            rec["report_id"][0]: rec["report_id_count"] for rec in records_error_group
        }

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

    def _get_isp_taxes(self, taxes, map_line):
        """Reverse charge taxes of the map line, whose operations the
        recipient must declare apart with the ISP mark."""
        # IGIC templates carry no l10n_es_type: resolve the map xmlids with "isp"
        return (
            taxes.filtered(lambda tax: tax.l10n_es_type == "sujeto_isp")
            | self.company_id._get_taxes_from_xmlids(
                [
                    xmlid
                    for xmlid in map_line.tax_xmlid_ids.mapped("name")
                    if "isp" in xmlid.lower()
                ]
            )
        ) & taxes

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
        return [
            (f"partner_id.{not_included}", "=", False),
            (f"move_id.{not_included}", "=", False),
            ("date", ">=", self.date_start),
            ("date", "<=", self.date_end),
            "|",
            ("tax_ids", "in", taxes.ids),
            ("tax_line_id", "in", taxes.ids),
            ("parent_state", "=", "posted"),
        ]

    @api.model
    def _get_partner_nif_key(self, partner):
        """Country code and normalized NIF of a partner, or False without
        NIF."""
        identification = self._get_partner_347_identification(partner)
        vat = partner._normalize_aeat_identifier(
            identification.get("partner_vat") or identification.get("community_vat")
        )
        if not vat:
            return False
        return (identification.get("partner_country_code") or "", vat)

    @api.model
    def _get_partner_group_key(self, partner):
        """Key of the person of a partner in the declaration. Partners with
        the same NIF are one person (Decreto 268/2011 art. 141.Uno.1 and
        142.1.b); partners without NIF (foreigners, consumers) keep grouping
        by commercial partner."""
        nif_key = self._get_partner_nif_key(partner)
        if nif_key:
            return ("nif",) + nif_key
        return ("partner", partner.id)

    @api.model
    def _get_group_main_partner(self, amounts):
        """Partner shown by a merged record: the one with the largest
        absolute amount, the lowest id on a tie."""
        return max(
            amounts,
            key=lambda partner, values=amounts: (abs(values[partner]), -partner.id),
        )

    def _read_group_by_nif(self, domain):
        """Group the balances of the move lines by the NIF group of their
        partner."""
        partner_obj = self.env["res.partner"]
        groups = self.env["account.move.line"].read_group(
            domain,
            ["partner_id", "balance"],
            ["partner_id"],
        )
        partner_groups = defaultdict(
            lambda: {
                "partners": partner_obj.browse(),
                "balances": {},
                "balance": 0.0,
                "domains": [],
            }
        )
        for group in groups:
            partner = partner_obj.browse(group["partner_id"][0])
            group_key = self._get_partner_group_key(partner)
            partner_group = partner_groups[group_key]
            partner_group["partners"] |= partner
            partner_group["balances"][partner] = (
                partner_group["balances"].get(partner, 0.0) + group["balance"]
            )
            partner_group["balance"] += group["balance"]
            partner_group["domains"].append(group["__domain"])
        return partner_groups

    def _get_group_move_amounts(self, partner_group, sign):
        """Amount of every move of a NIF group, from the domains of its
        partners."""
        move_amounts = defaultdict(float)
        for partner_domain in partner_group["domains"]:
            move_groups = self.env["account.move.line"].read_group(
                partner_domain,
                ["move_id", "balance"],
                ["move_id"],
            )
            for move_group in move_groups:
                move_amounts[move_group["move_id"][0]] += sign * move_group["balance"]
        return dict(move_amounts)

    def _get_rent_partners(self, partner_record, record_key, partner_groups):
        """Commercial partners of a NIF group whose rents are recalculated,
        with the ones of the existing records of the group."""
        rent_partners = partner_record.partner_id
        group = partner_groups.get(record_key)
        if group:
            rent_partners |= group["partners"]
        rent_partners |= self.partner_record_ids.filtered(
            lambda r: r.operation_key == "B"
            and self._get_partner_group_key(r.partner_id) == record_key
        ).partner_id
        rent_partners |= self.real_estate_record_ids.filtered(
            lambda r: self._get_partner_group_key(r.partner_id) == record_key
        ).partner_id
        return rent_partners

    @api.model
    def _get_partner_347_identification(self, partner):
        country_code, _, vat = partner._parse_aeat_vat_info()
        vat = partner._normalize_aeat_identifier(vat)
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
        else:
            return {
                "community_vat": vat,
                "partner_state_code": 99,
                "partner_country_code": country_code,
            }

    def _real_estate_move_line_domain(self, taxes, partners=None):
        """Return domain for searching the customer invoice lines with a real
        estate, with the same exclusions as the partner records."""
        domain = self._account_move_line_domain(taxes) + [
            ("move_type", "in", ("out_invoice", "out_refund")),
            ("display_type", "=", "product"),
            ("l10n_es_aeat_real_estate_id", "!=", False),
        ]
        if partners is not None:
            domain += [("partner_id", "in", partners.ids)]
        return domain

    def _get_line_amounts_with_taxes(self, lines, taxes):
        """Amounts of the invoice lines with their taxes, as the tax lines of
        the invoice distribute them.

        :return: iterator of (line, amount with the taxes given, amount with
            all the taxes, withholdings included, which is the amount to
            receive)
        """
        line_ids = set(lines.ids)
        for move in lines.move_id:
            sign = -move.direction_sign
            for base_line in move._get_rounded_base_and_tax_lines()[0]:
                line = base_line["record"]
                if line.id not in line_ids:
                    continue
                taxes_data = base_line["tax_details"]["taxes_data"]
                tax_amount = sum(
                    tax_data["tax_amount"]
                    for tax_data in taxes_data
                    if tax_data["tax"] in taxes
                )
                total_tax_amount = sum(
                    tax_data["tax_amount"] for tax_data in taxes_data
                )
                yield (
                    line,
                    -line.balance + sign * tax_amount,
                    -line.balance + sign * total_tax_amount,
                )

    def _get_real_estate_rents(self, taxes, partners=None):
        """Rents of the customer invoice lines with a real estate per partner,
        VAT included like the partner records: the base plus the taxes of the
        B mapping, as the tax lines of the invoice distribute them, so the
        rent part of an invoice fully leased is the whole invoice.

        :return: {partner: {"moves": {move_id: amount},
                            "real_estates": {real_estate: amount}}}
        """
        lines = self.env["account.move.line"].search(
            self._real_estate_move_line_domain(taxes, partners)
        )
        rents = defaultdict(
            lambda: {"moves": defaultdict(float), "real_estates": defaultdict(float)}
        )
        for line, amount, _total in self._get_line_amounts_with_taxes(lines, taxes):
            rent = rents[line.partner_id]
            rent["moves"][line.move_id.id] += amount
            rent["real_estates"][line.l10n_es_aeat_real_estate_id] += amount
        return rents

    def _get_real_estate_rent_shares(self, moves):
        """Share of the rents in the amount to receive of each customer
        invoice, to split the cash payments of the invoice.

        :return: {move: share}, only the moves with rents
        """
        lines = self.env["account.move.line"].search(
            [
                ("move_id", "in", moves.ids),
                ("move_type", "in", ("out_invoice", "out_refund")),
                ("display_type", "=", "product"),
                ("l10n_es_aeat_real_estate_id", "!=", False),
            ]
        )
        rents = defaultdict(float)
        for line, _amount, total in self._get_line_amounts_with_taxes(
            lines, self.env["account.tax"]
        ):
            rents[line.move_id] += total
        return {
            move: rent / move.amount_total_signed
            for move, rent in rents.items()
            if move.amount_total_signed
        }

    def _create_real_estate_records(self, taxes, partners=None):
        """Create again the calculated real estate records, of the partners
        given or of all, one per NIF group and real estate with its rents,
        whatever their amount, keeping the manual ones and leaving out the
        groups and real estates they declare already, by the real estate
        or by its cadastral reference. The merged record shows the partner
        with the largest absolute rent, the lowest id on a tie.

        :return: the rents of every NIF group, with their moves and real
            estates summed
        """
        real_estate_record_obj = self._get_real_estate_record_model()
        partner_obj = self.env["res.partner"]
        currency = self.company_id.currency_id
        self.real_estate_record_ids.filtered(
            lambda r: r.calculated and (partners is None or r.partner_id in partners)
        ).unlink()
        manual_records = self.real_estate_record_ids
        manual_estates = {
            (self._get_partner_group_key(r.partner_id), r.real_estate_id)
            for r in manual_records
        }
        manual_references = {
            (self._get_partner_group_key(r.partner_id), r.reference)
            for r in manual_records
        }
        rents = defaultdict(
            lambda: {
                "partners": partner_obj.browse(),
                "moves": defaultdict(float),
                "real_estates": defaultdict(float),
                "estate_partners": defaultdict(lambda: defaultdict(float)),
            }
        )
        for partner, rent in self._get_real_estate_rents(taxes, partners).items():
            group_key = self._get_partner_group_key(partner)
            group = rents[group_key]
            group["partners"] |= partner
            for move_id, amount in rent["moves"].items():
                group["moves"][move_id] += amount
            for real_estate, amount in rent["real_estates"].items():
                group["real_estates"][real_estate] += amount
                group["estate_partners"][real_estate][partner] += amount
        vals_list = []
        for group_key, rent in rents.items():
            for real_estate, amount in rent["real_estates"].items():
                if (
                    currency.is_zero(amount)
                    or (group_key, real_estate) in manual_estates
                    or (
                        real_estate.reference
                        and (group_key, real_estate.reference) in manual_references
                    )
                ):
                    continue
                partner = self._get_group_main_partner(
                    rent["estate_partners"][real_estate]
                )
                partner_vat = self._get_partner_347_identification(partner).get(
                    "partner_vat"
                )
                vals_list.append(
                    {
                        "report_id": self.id,
                        "partner_id": partner.id,
                        "partner_vat": partner_vat,
                        "real_estate_id": real_estate.id,
                        "calculated": True,
                        "amount": currency.round(amount),
                        **real_estate_record_obj._prepare_real_estate_vals(real_estate),
                    }
                )
        real_estate_record_obj.create(vals_list)
        return rents

    def _get_isp_move_amounts(self, domain, isp_taxes, sign):
        """Amount of the reverse charge lines of every move of the domain,
        per move, the base only as their two quota lines cancel."""
        if not isp_taxes:
            return {}
        amounts = defaultdict(float)
        for line in self.env["account.move.line"].search(domain):
            if line.tax_line_id in isp_taxes or line.tax_ids & isp_taxes:
                amounts[line.move_id.id] += line.balance
        currency = self.company_id.currency_id
        return {
            move_id: currency.round(sign * amount)
            for move_id, amount in amounts.items()
        }

    def _split_isp_records_data(self, records_data, vals, move_amounts, isp_amounts):
        """Add the reverse charge record of the group to its records, taking
        its amount and moves out of the general one."""
        currency = self.company_id.currency_id
        isp_amount = currency.round(sum(isp_amounts.values()))
        if not isp_amount:
            return
        isp_moves = {
            move_id: amount
            for move_id, amount in isp_amounts.items()
            if not currency.is_zero(amount)
        }
        records_data[(False, True)] = (
            {**vals, "amount": isp_amount, "tax_person_operation": True},
            isp_moves,
        )
        vals["amount"] = currency.round(vals["amount"] - isp_amount)
        for move_id, amount in isp_moves.items():
            remaining = currency.round(move_amounts.get(move_id, 0.0) - amount)
            if remaining:
                move_amounts[move_id] = remaining
            else:
                move_amounts.pop(move_id, None)

    def _unlink_unsplit_records(self, partner_records, records_data):
        """Drop the records of a split that the records_data no longer
        carries: their operations merged into the general one."""
        if (True, False) not in records_data:
            partner_records.filtered(
                lambda r: r.bussiness_real_estate_rent and r.move_record_ids
            ).unlink()
        if (False, True) not in records_data:
            partner_records.filtered(
                lambda r: r.tax_person_operation and r.move_record_ids
            ).unlink()

    def _create_partner_records(self, key, map_ref, partner_record=None):
        """Create the partner records of the operation key, or rewrite the ones
        of the person of partner_record. Partners sharing a NIF are one person
        for the operations limit and their amounts add up
        (Decreto 268/2011 art. 141.Uno.1 and 142.1.b); the record shows the
        partner with the largest absolute amount, the lowest id on a tie.
        The rents of the real estates of a B person go to their own partner
        record, which the AEAT asks to declare aside, and to the real estate
        records. The reverse charge acquisitions of an A person go to their
        own record with the ISP mark."""
        self.ensure_one()
        sign = -1 if key == "B" else 1
        partner_record_obj = self._get_partner_record_model()
        currency = self.company_id.currency_id
        map_line = self.env.ref(map_ref)
        taxes = map_line.get_taxes_for_company(self.company_id)
        # Only the recipient marks the reverse charge operations (BOE pos. 282)
        isp_taxes = self._get_isp_taxes(taxes, map_line) if key == "A" else taxes[:0]
        domain = self._account_move_line_domain(taxes)
        partner_groups = self._read_group_by_nif(domain)
        record_key = None
        if partner_record:
            record_key = self._get_partner_group_key(partner_record.partner_id)
            partner_groups = {
                group_key: partner_group
                for group_key, partner_group in partner_groups.items()
                if group_key == record_key
            }
        filtered_groups = [
            (group_key, partner_group)
            for group_key, partner_group in partner_groups.items()
            if abs(partner_group["balance"]) > self.operations_limit
        ]
        if partner_record and not filtered_groups:
            # The person has no operations above the limit any more: its
            # records lose them and keep only their cash, if any
            records = self.partner_record_ids.filtered(
                lambda r: self._get_partner_group_key(r.partner_id) == record_key
                and r.operation_key == key
            )
            records.move_record_ids.unlink()
            records.write({"amount": 0})
        rents = {}
        if key == "B":
            rent_partners = None
            if partner_record:
                rent_partners = self._get_rent_partners(
                    partner_record, record_key, partner_groups
                )
            rents = self._create_real_estate_records(taxes, rent_partners)
        for group_key, partner_group in filtered_groups:
            partner = self._get_group_main_partner(partner_group["balances"])
            vals = {
                "report_id": self.id,
                "partner_id": partner.id,
                "representative_vat": "",
                "operation_key": key,
                "amount": sign * partner_group["balance"],
                "tax_person_operation": False,
            }
            vals.update(self._get_partner_347_identification(partner))
            move_amounts = self._get_group_move_amounts(partner_group, sign)
            # The reverse charge quota lines cancel, so a move nets to its base
            isp_move_amounts = self._get_isp_move_amounts(
                domain + [("partner_id", "in", partner_group["partners"].ids)],
                isp_taxes,
                sign,
            )
            # Values and move amounts of the general, rent and reverse charge records
            records_data = {(False, False): (vals, move_amounts)}
            rent = rents.get(group_key)
            rent_amount = currency.round(sum(rent["moves"].values())) if rent else 0
            if rent_amount:
                rent_move_amounts = {
                    move_id: currency.round(amount)
                    for move_id, amount in rent["moves"].items()
                    if not currency.is_zero(amount)
                }
                records_data[(True, False)] = (
                    {**vals, "amount": rent_amount, "bussiness_real_estate_rent": True},
                    rent_move_amounts,
                )
                vals["amount"] = currency.round(vals["amount"] - rent_amount)
                for move_id, amount in rent_move_amounts.items():
                    remaining = currency.round(move_amounts.get(move_id, 0.0) - amount)
                    if remaining:
                        move_amounts[move_id] = remaining
                    else:
                        move_amounts.pop(move_id, None)
            self._split_isp_records_data(
                records_data, vals, move_amounts, isp_move_amounts
            )
            partner_records = partner_record_obj
            if partner_record:
                partner_records = self.partner_record_ids.filtered(
                    lambda r, gkey=group_key: r.operation_key == key
                    and self._get_partner_group_key(r.partner_id) == gkey
                )
            for (is_rent, is_isp), (record_vals, amounts) in records_data.items():
                record = partner_record or partner_record_obj
                if partner_records:
                    # The record of the person with these flags, recomputed first
                    record = partner_records.filtered(
                        lambda r, rent=is_rent, isp=is_isp: (
                            r.bussiness_real_estate_rent == rent
                            and r.tax_person_operation == isp
                        )
                    )
                    record = (record & partner_record) or record[:1]
                    if not record and len(records_data) == 1:
                        # The split is gone: its record becomes the general one
                        record = (partner_records & partner_record) or (
                            partner_records[:1]
                        )
                        record_vals["bussiness_real_estate_rent"] = False
                if not amounts and not record.cash_amount:
                    # All the operations are rents or reverse charge
                    partner_records -= record
                    record.unlink()
                    continue
                record_vals["move_record_ids"] = [
                    Command.delete(move_record.id)
                    for move_record in record.move_record_ids
                ] + [
                    Command.create({"move_id": move_id, "amount": amount})
                    for move_id, amount in amounts.items()
                ]
                if record:
                    record.write(record_vals)
                else:
                    partner_record_obj.create(record_vals)
            self._unlink_unsplit_records(partner_records, records_data)

    def _create_cash_moves(self, partners=None):
        """Put the cash payments in the B partner records of the NIF groups
        of the partners given, splitting their cash again, or of all. The
        cash of partners sharing a NIF adds up for the received-cash limit;
        a record created only for cash shows the partner with the largest
        absolute cash, the lowest id on a tie."""
        partner_obj = self.env["res.partner"]
        move_line_obj = self.env["account.move.line"]
        group_keys = None
        if partners is not None:
            group_keys = {self._get_partner_group_key(partner) for partner in partners}
            self.partner_record_ids.filtered(
                lambda r: r.operation_key == "B"
                and self._get_partner_group_key(r.partner_id) in group_keys
            ).write({"cash_record_ids": [Command.clear()], "cash_amount": 0})
        company_domain = [("company_id", "child_of", self.company_id.id)]
        cash_journals = self.env["account.journal"].search(
            [("type", "=", "cash")] + company_domain,
        )
        if not cash_journals:
            return
        cash_domain = company_domain + [
            ("account_id.account_type", "=", "asset_receivable"),
            ("journal_id", "in", cash_journals.ids),
            ("date", ">=", self.date_start),
            ("date", "<=", self.date_end),
            (f"partner_id.{self._get_not_included_field()}", "=", False),
        ]
        cash_groups = move_line_obj.read_group(
            cash_domain, ["partner_id", "balance"], ["partner_id"]
        )
        cash_groups_by_key = defaultdict(
            lambda: {
                "partners": partner_obj.browse(),
                "balances": {},
                "balance": 0.0,
            }
        )
        for cash_group in cash_groups:
            partner = partner_obj.browse(cash_group["partner_id"][0])
            group_key = self._get_partner_group_key(partner)
            if group_keys is not None and group_key not in group_keys:
                continue
            group = cash_groups_by_key[group_key]
            group["partners"] |= partner
            group["balances"][partner] = (
                group["balances"].get(partner, 0.0) + cash_group["balance"]
            )
            group["balance"] += cash_group["balance"]
        currency = self.company_id.currency_id
        partner_record_obj = self._get_partner_record_model()
        for group_key, cash_group in cash_groups_by_key.items():
            partner = self._get_group_main_partner(cash_group["balances"])
            amount = abs(cash_group["balance"])
            move_lines = move_line_obj.search(
                cash_domain + [("partner_id", "in", cash_group["partners"].ids)]
            )
            # Each record carries the cash of its operations: the rent one,
            # the share of the rents in the invoices paid. The limit applies
            # to the cash left after the excluded invoices are left out.
            split_cash = self._split_cash_lines(move_lines, amount)
            declarable_cash = currency.round(
                sum(cash_amount for _lines, cash_amount in split_cash.values())
            )
            if declarable_cash <= self.received_cash_limit:
                continue
            for is_rent, (lines, cash_amount) in split_cash.items():
                if currency.is_zero(cash_amount):
                    continue
                partner_record = self.partner_record_ids.filtered(
                    lambda r, gkey=group_key, rent=is_rent: r.operation_key == "B"
                    and r.bussiness_real_estate_rent == rent
                    and self._get_partner_group_key(r.partner_id) == gkey
                )[:1]
                cash_vals = {
                    "cash_record_ids": [Command.set(lines.ids)],
                    "cash_amount": cash_amount,
                }
                if partner_record:
                    partner_record.write(cash_vals)
                else:
                    vals = {
                        "report_id": self.id,
                        "partner_id": partner.id,
                        "representative_vat": "",
                        "operation_key": "B",
                        "amount": 0,
                        "bussiness_real_estate_rent": is_rent,
                        **cash_vals,
                    }
                    vals.update(self._get_partner_347_identification(partner))
                    partner_record_obj.create(vals)

    def _split_cash_lines(self, move_lines, amount):
        """Split the cash payment lines of a partner between the general
        record and the rent one, by the share of the rents in the invoices
        each payment is reconciled with. The cash tied to invoices excluded
        from the declaration is left out.

        :param amount: the cash amount of the lines
        :return: {is_rent: (lines, amount)}
        """
        currency = self.company_id.currency_id
        not_included = self._get_not_included_field()
        partials = move_lines.matched_debit_ids | move_lines.matched_credit_ids
        shares = self._get_real_estate_rent_shares(
            (partials.debit_move_id | partials.credit_move_id).move_id
        )
        lines = {False: move_lines.browse(), True: move_lines.browse()}
        rent_amount = 0.0
        excluded_amount = 0.0
        for line in move_lines:
            line_rent = 0.0
            line_excluded = 0.0
            for partial in line.matched_debit_ids | line.matched_credit_ids:
                invoice_line = (partial.debit_move_id | partial.credit_move_id) - line
                if invoice_line.move_id[not_included]:
                    line_excluded += partial.amount
                    continue
                line_rent += partial.amount * shares.get(invoice_line.move_id, 0.0)
            line_excluded = currency.round(line_excluded)
            # A refund of an excluded invoice goes out, so it adds back to
            # the declarable cash instead of reducing it.
            excluded_amount += -line_excluded if line.balance > 0 else line_excluded
            if not currency.is_zero(line_rent):
                lines[True] |= line
            if (
                currency.compare_amounts(
                    currency.round(abs(line.balance) - line_excluded), line_rent
                )
                > 0
            ):
                lines[False] |= line
            # Received, or paid back for a refund
            rent_amount += line_rent if line.balance < 0 else -line_rent
        if sum(move_lines.mapped("balance")) > 0:
            rent_amount = -rent_amount
        rent_amount = currency.round(rent_amount)
        amount = currency.round(amount - excluded_amount)
        return {
            False: (lines[False], currency.round(amount - rent_amount)),
            True: (lines[True], rent_amount),
        }

    def calculate(self):
        for report in self:
            # Delete previous partner records, the calculated real estate
            # records are created again with the B ones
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
        default=_default_record_id,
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
                "A - Adquisiciones de bienes y servicios superiores al " "límite (1)",
            ),
            ("B", "B - Entregas de bienes y servicios superiores al límite (1)"),
            ("C", "C - Cobros por cuenta de terceros superiores al límite (3)"),
            (
                "D",
                "D - Adquisiciones efectuadas por Entidades Públicas "
                "(...) superiores al límite (1)",
            ),
            (
                "E",
                "E - Subvenciones, auxilios y ayudas satisfechas por Ad. "
                "Públicas superiores al límite (1)",
            ),
            ("F", "F - Ventas agencia viaje"),
            ("G", "G - Compras agencia viaje"),
        ],
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner", string="Partner", required=True
    )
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
        help="Total amount of first quarter real estate transmissions "
        "for this partner",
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
        help="Total amount of third quarter real estate transmissions "
        "for this partner",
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
        ctx = dict(
            default_model=self._name,
            default_res_ids=self.ids,
            default_use_template=bool(template),
            default_template_id=template and template.id or False,
            default_composition_mode="comment",
            mark_invoice_as_sent=True,
        )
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
        """Recompute the record, and the general and rent B records of the
        person (the NIF group) together, as they split its operations and its
        cash. When the record is gone, because the operations of its side
        are, open the other one, or the declaration when none is left."""
        self.ensure_one()
        key = self.operation_key
        if key not in ("A", "B"):
            return
        report = self.report_id
        partner = self.partner_id
        group_key = report._get_partner_group_key(partner)

        def partner_records():
            return report.partner_record_ids.filtered(
                lambda r: r.operation_key == key
                and report._get_partner_group_key(r.partner_id) == group_key
            )

        prev_amounts = {
            record.id: (record.amount, record.cash_amount)
            for record in partner_records()
        }
        report._create_partner_records(
            key, report._get_key_tax_mapping()[key], partner_record=self
        )
        if key == "B":
            report._create_cash_moves(partners=partner)
        partner_records().filtered(
            lambda r: not r.move_record_ids and not r.cash_amount
        ).unlink()

        def changed(record):
            amount, cash_amount = prev_amounts.get(record.id, (0.0, 0.0))
            return float_compare(record.amount, amount, 2) or float_compare(
                record.cash_amount, cash_amount, 2
            )

        records = partner_records()
        records.calculate_quarter_totals()
        records.filtered(changed).action_pending()
        if not self.exists():
            return (records[:1] or report).get_formview_action()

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

    def message_get_suggested_recipients(self):
        """Add the invoicing partner to the suggested recipients sending an
        email.
        """
        recipients = super().message_get_suggested_recipients()
        partner_obj = self.env["res.partner"]
        for record in self:
            partner = partner_obj.browse(
                record.partner_id.address_get(["invoice"])["invoice"]
            )
            record._message_add_suggested_recipient(
                recipients,
                partner=partner,
            )
        return recipients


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
        default=_default_record_id,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Partner",
        required=True,
    )
    partner_vat = fields.Char(
        string="VAT number",
        size=32,
    )
    representative_vat = fields.Char(
        string="L.R. VAT number",
        size=32,
        default=_default_representative_vat,
        help="Legal Representative VAT number",
    )
    amount = fields.Float(digits="Account")
    real_estate_id = fields.Many2one(
        comodel_name="l10n.es.aeat.real_estate",
        string="Real Estate",
        ondelete="set null",
        domain="[('owned_by_company', '=', True)]",
        help="Real estate the record data are taken from.",
    )
    calculated = fields.Boolean(
        readonly=True,
        help="Created by the calculation from the customer invoice lines with "
        "a real estate. Calculating again creates these records again and "
        "keeps the manual ones, leaving out the partners and real estates "
        "they declare already.",
    )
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

    @api.depends("state_code", "situation")
    def _compute_check_ok(self):
        for record in self:
            errors = []
            # The AEAT gives no province code to a real estate abroad
            if not record.state_code and record.situation != "4":
                errors.append(self.env._("Without state code"))
            record.check_ok = not bool(errors)
            record.error_text = ", ".join(errors)

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        """Loads some partner data when the selected partner changes."""
        if self.partner_id:
            vals = self.report_id._get_partner_347_identification(self.partner_id)
            self.partner_vat = vals.get("partner_vat")
            # The province of a real estate chosen is kept
            if not self.real_estate_id:
                self.state_code = vals["partner_state_code"]

    @api.onchange("real_estate_id")
    def _onchange_real_estate_id(self):
        if self.real_estate_id:
            self.update(self._prepare_real_estate_vals(self.real_estate_id))

    @api.model
    def _prepare_real_estate_vals(self, real_estate):
        """Values of the record taken from the real estate."""
        location = real_estate._get_mod347_location()
        return {
            "situation": real_estate._get_mod347_situation(),
            "reference": real_estate.reference,
            "address_type": real_estate.address_type,
            "address": real_estate.address,
            "number_type": real_estate.number_type,
            "number": real_estate.number,
            "number_calification": real_estate.number_calification,
            "block": real_estate.block,
            "portal": real_estate.portal,
            "stairway": real_estate.stairway,
            "floor": real_estate.floor,
            "door": real_estate.door,
            "complement": real_estate.complement,
            "city": location["locality"] or False,
            "township": location["municipality"] or False,
            "township_code": location["municipality_code"] or False,
            "state_code": location["province_code"] or False,
            "postal_code": location["zip"] or False,
        }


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
        default=_default_partner_record,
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
