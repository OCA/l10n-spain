# Copyright 2014-2023 Binhex - Nicolás Ramos (http://binhex.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).


import re
from decimal import ROUND_HALF_UP, Decimal

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.l10n_es_aeat.models.spanish_states_mapping import SPANISH_STATES
from odoo.addons.l10n_es_atc.models.l10n_es_atc_report import ATC_JAR_URL

ATC_JAR_URL["415"] = (
    "https://www3.gobiernodecanarias.org/tributos/atc/documents/d/"
    "agencia-tributaria-canaria/m415v6111e25-zip-1"
)

# Exercise of the official JAR in ATC_JAR_URL: the program is published
# per exercise and rewrites the year of the declaration to its own, so
# generating an .dec/PDF for another exercise with it is refused.
ATC_MOD415_JAR_EXERCISE = 2025

KEY_TAX_MAPPING = {
    "A": "l10n_es_atc_mod415.atc_mod415_map_a",
    "B": "l10n_es_atc_mod415.atc_mod415_map_b",
}

# Administration code of the ATC by province of the declarant address.
# The JAR validates it against the municipality of the declarant, so the
# island administrations (Lanzarote, Fuerteventura, La Gomera...) are
# entered with the atc_administration_code override field.
ATC_ADMINISTRATION_CODE_BY_PROVINCE = {
    "35": "35601",  # Las Palmas
    "38": "38600",  # Santa Cruz de Tenerife
}

# Minimum amount of the cash field the JAR accepts (IMPORTE_MINIMO_METALICO)
ATC_CASH_MINIMUM = 6000.00


def _ter_text(value, size):
    """Alphabetic BOC field: upper case, latin-1, blank filled."""
    text = str(value or "").upper().replace("\r", " ").replace("\n", " ")
    text = text.encode("iso-8859-1", "replace").decode("iso-8859-1")
    return text.ljust(size)[:size]


def _ter_clean_vat(value):
    text = re.sub(r"[^A-Z0-9]", "", str(value or "").upper())
    if text.startswith("ES") and len(text) > 9:
        text = text[2:]
    return text


def _ter_nif(value):
    return _ter_clean_vat(value).rjust(9)[:9]


def _ter_amount(value, size=16, sign=True):
    """Amount field in euro cents, zero filled.

    Signed fields (16) are sign (space or N) plus 15 digits; the cash
    amount (15) has no sign.
    """
    cents = int(
        (Decimal(str(value or 0)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )
    if sign:
        body = str(abs(cents)).rjust(size - 1, "0")[-size + 1 :]
        return ("N" if cents < 0 else " ") + body
    return str(abs(cents)).rjust(size, "0")[-size:]


def _ter_int(value, size):
    digits = re.sub(r"\D", "", str(value or ""))
    return digits.rjust(size, "0")[-size:]


class L10nEsAtcMod415Report(models.Model):
    _inherit = ["l10n.es.aeat.mod347.report", "l10n.es.atc.report"]
    _name = "l10n.es.atc.mod415.report"
    _description = "ATC 415 Report"
    _period_yearly = True
    _period_quarterly = False
    _period_monthly = False
    _aeat_number = "415"

    number = fields.Char(default="415")
    partner_record_ids = fields.One2many(
        comodel_name="l10n.es.atc.mod415.partner_record",
        inverse_name="report_id",
        string="Partner Records",
    )
    real_estate_record_ids = fields.One2many(
        comodel_name="l10n.es.atc.mod415.real_estate_record",
        inverse_name="report_id",
        string="Real Estate Records",
    )
    # Representative of the declarant (ADICIONAL record). Its NIF is the
    # representative_vat inherited from the AEAT report, computed from
    # the company. The JAR requires name and position whenever the
    # declarant NIF is a CIF.
    representative_name = fields.Char(
        size=40,
        help="Name and surnames of the representative of the declarant",
    )
    representative_position = fields.Char(
        size=30,
        help="Position of the representative in the declarant entity",
    )
    # ATC administration code: computed from the company province and
    # overridable (the JAR checks it against the company municipality).
    atc_administration_code = fields.Char(
        size=5,
        compute="_compute_atc_administration_code",
        store=True,
        readonly=False,
        help="Administration code of the ATC for the company address. "
        "Computed from the province; set it manually for the island "
        "administrations.",
    )
    # Address parts of the ADICIONAL record that cannot be taken from the
    # company partner (street name and number are parsed from its street).
    address_number_type = fields.Char(
        size=3,
        default="NUM",
        help="Number type of the company address (NUM, KM, SN)",
    )
    address_number = fields.Char(
        size=5,
        help="Number of the company address. Empty: parsed from the " "company street",
    )
    address_number_qualifier = fields.Char(size=5)
    address_block = fields.Char(size=3)
    address_portal = fields.Char(size=3)
    address_stairway = fields.Char(size=3)
    address_floor = fields.Char(size=5)
    address_door = fields.Char(size=5)
    address_complement = fields.Char(size=40)
    address_mobile = fields.Char(size=15)
    address_fax = fields.Char(size=15)

    @api.depends("company_id.state_id")
    def _compute_atc_administration_code(self):
        for report in self:
            state = report.company_id.state_id
            province = SPANISH_STATES.get(state.code) if state else None
            report.atc_administration_code = (
                ATC_ADMINISTRATION_CODE_BY_PROVINCE.get(province) or False
            )

    def _ter_name(self, value, size):
        """Alphabetic name field: format as the AEAT exports do (accents
        removed, upper case) and keep only the characters the JAR
        accepts (^[0-9A-ZÑ ,.-]+$)."""
        text = str(value or "")
        if not text:
            return " " * size
        export_model = self.env["l10n.es.aeat.report.export_to_boe"]
        formatted = export_model._format_string(text, len(text))
        if isinstance(formatted, bytes):
            formatted = formatted.decode("iso-8859-1")
        formatted = re.sub(r"[^0-9A-ZÑ ,.-]", "", formatted)
        return formatted[:size].ljust(size)

    def _get_key_tax_mapping(self):
        return KEY_TAX_MAPPING

    def _get_not_included_field(self):
        return "not_in_mod415"

    def _atc_get_messages(self):
        messages = super()._atc_get_messages()
        declarant_vat = _ter_clean_vat(self.company_vat)
        if declarant_vat and not declarant_vat[0].isdigit():
            # CIF declarant: the JAR requires the representative data
            if not self.representative_vat:
                messages.append(
                    self.env._("- Please set the representative VAT in the company")
                )
            if not self.representative_name:
                messages.append(
                    self.env._("- Please set the representative name in the report")
                )
            if not self.representative_position:
                messages.append(
                    self.env._("- Please set the representative position in the report")
                )
        if not self.company_id.city_id.code:
            messages.append(
                self.env._(
                    "- Please set the code in the city: %s",
                    self.company_id.city_id.display_name,
                )
            )
        if self.statement_type in ("C", "S") and not self.previous_number:
            messages.append(
                self.env._("- Please set the previous declaration number in the report")
            )
        if not self.atc_administration_code:
            messages.append(
                self.env._("- Please set the ATC administration code in the report")
            )
        if not self.company_id.atc_public_way:
            messages.append(self.env._("- Please set the Public Way in the company"))
        return messages

    def action_generar_mod415(self):
        """Generate the official .dec (T) or draft PDF (B) with the ATC JAR."""
        self.ensure_one()
        # The 415 JAR is the telematic-only variant: it has no
        # "Imprimir autoliquidación final" (I) output mode. The selection
        # is inherited unchanged from l10n_es_atc, so reject "I" here.
        if self.output_type == "I":
            raise UserError(
                _(
                    "The 415 ATC JAR cannot print the final declaration "
                    "(Imprimir autoliquidación final); choose 'Presentación "
                    "telemática' or 'Imprimir Borrador'."
                )
            )
        if self.year != ATC_MOD415_JAR_EXERCISE:
            raise UserError(
                _(
                    "The available ATC JAR is for the exercise %(exercise)s "
                    "and cannot generate the declaration of %(year)s."
                )
                % {"exercise": ATC_MOD415_JAR_EXERCISE, "year": self.year}
            )
        self._atc_validate_fields()
        attachment = self._atc_run_cmd(
            None,
            "modelo415",
            "pa-mod415.jar",
            "org.grecasa.ext.pa.mod415.MIModelo415",
            additional_content=self._get_ter_adicional_content(),
            input_content=self._get_ter_content(),
        )
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment.id}?download=true",
        }

    # --- TER / ADICIONAL builder (BOC 41/2015) -------------------------
    #
    # Pure Python builder of the fixed-width files the ATC JAR reads.
    # It enforces the JAR validations while building: one type 2 record
    # per NIF/key/flags (the rents of a partner go to the rents fields of
    # its record, with their type 3 annexes), the declarant is never a
    # declarado, cash below 6000 is not emitted and the quarters add up
    # to the annual amounts.

    def _get_ter_content(self):
        """Return the TER flat file (record types 1/2/3) as text."""
        self.ensure_one()
        exercise = str(self.year)
        declarant_nif = _ter_nif(self.company_vat)
        merged = self._get_ter_merged_records()
        lines = [self._get_ter_type1(declarant_nif, exercise, merged)]
        lines += [
            self._get_ter_type2(declarant_nif, exercise, group) for group in merged
        ]
        lines += [
            self._get_ter_type3(declarant_nif, exercise, record)
            for record in self.real_estate_record_ids
        ]
        return "\n".join(lines) + "\n"

    def _get_ter_merged_records(self):
        """Group the partner records into JAR type 2 groups.

        The 347 calculation splits a B partner with rents into a general
        record and a rent record; the JAR wants a single record whose
        rents amount and quarters carry the rent one. Records sharing
        NIF, key, operation flags and cash origin exercise are merged
        the same way, and the declarant itself is left out.
        """
        declarant_vat = _ter_clean_vat(self.company_vat)
        groups = {}
        for record in self.partner_record_ids:
            vat = _ter_clean_vat(record.partner_vat)
            if vat and vat == declarant_vat:
                continue
            cash = record.cash_amount or 0.0
            origin = (
                record.origin_year or self.year
                if round(cash, 2) >= ATC_CASH_MINIMUM
                else 0
            )
            key = (
                vat or f"partner:{record.partner_id.id}",
                record.operation_key or "",
                bool(record.cash_basis_operation),
                bool(record.tax_person_operation),
                bool(record.exempt_operation),
                origin,
            )
            group = groups.get(key)
            if group is None:
                group = {
                    "vat": vat,
                    "name": record.partner_id.name,
                    "operation_key": record.operation_key or "",
                    "representative_vat": record.representative_vat or "",
                    "country_code": record.partner_country_code
                    or record.partner_id.country_id.code
                    or "",
                    "cash_basis_operation": bool(record.cash_basis_operation),
                    "tax_person_operation": bool(record.tax_person_operation),
                    "exempt_operation": bool(record.exempt_operation),
                    "operations": 0.0,
                    "operations_quarters": [0.0] * 4,
                    "rents": 0.0,
                    "rents_quarters": [0.0] * 4,
                    "transmissions": 0.0,
                    "transmissions_quarters": [0.0] * 4,
                    "cash": 0.0,
                    "origin_year": origin,
                    "cash_record_ids": self.env["account.move.line"],
                }
                groups[key] = group
            group["representative_vat"] = (
                group["representative_vat"] or record.representative_vat or ""
            )
            group["cash"] += cash
            group["cash_record_ids"] |= record.cash_record_ids
            operation_fields = (
                ("rents", "rents_quarters")
                if record.bussiness_real_estate_rent
                else ("operations", "operations_quarters")
            )
            group[operation_fields[0]] += record.amount or 0.0
            for index, field_name in enumerate(
                (
                    "first_quarter",
                    "second_quarter",
                    "third_quarter",
                    "fourth_quarter",
                )
            ):
                group[operation_fields[1]][index] += record[field_name] or 0.0
            group["transmissions"] += record.real_estate_transmissions_amount or 0.0
            for index, field_name in enumerate(
                (
                    "first_quarter_real_estate_transmission",
                    "second_quarter_real_estate_transmission",
                    "third_quarter_real_estate_transmission",
                    "fourth_quarter_real_estate_transmission",
                )
            ):
                group["transmissions_quarters"][index] += record[field_name] or 0.0
        merged = list(groups.values())
        for group in merged:
            self._get_ter_adjust_group(group)
        return merged

    def _get_ter_adjust_group(self, group):
        """Apply the JAR cash and flag rules to a merged group, in place."""
        currency = self.company_id.currency_id
        cash = group["cash"]
        group["cash_emitted"] = cash if round(cash, 2) >= ATC_CASH_MINIMUM else 0.0
        group["origin_year"] = (
            (group["origin_year"] or self.year) if group["cash_emitted"] else 0
        )
        # A cash-only record of the current exercise needs a non-zero
        # annual amount in the JAR: the cash goes into the operations
        # amount and into the quarter it was received.
        if (
            group["cash_emitted"]
            and group["origin_year"] == self.year
            and currency.is_zero(group["operations"])
            and currency.is_zero(group["rents"])
            and currency.is_zero(group["transmissions"])
        ):
            group["operations"] = group["cash_emitted"]
            group["operations_quarters"][self._get_ter_cash_quarter(group)] += group[
                "cash_emitted"
            ]
        flags = (
            group["cash_basis_operation"],
            group["tax_person_operation"],
            group["exempt_operation"],
        )
        label = group["vat"] or group["name"]
        if sum(flags) > 1:
            raise UserError(
                _(
                    "The partner record %s combines operation flags the "
                    "ATC JAR does not admit together."
                )
                % label
            )
        if (group["tax_person_operation"] or group["exempt_operation"]) and (
            not currency.is_zero(group["rents"])
        ):
            raise UserError(
                _(
                    "The partner record %s has rents with the reverse "
                    "charge or exempt flag, which the ATC JAR rejects."
                )
                % label
            )
        if group["operation_key"] != "B" and (
            not currency.is_zero(group["transmissions"])
            or any(
                not currency.is_zero(amount)
                for amount in group["transmissions_quarters"]
            )
        ):
            raise UserError(
                _(
                    "The partner record %s has real estate transmissions "
                    "outside key B, which the ATC JAR rejects."
                )
                % label
            )
        if group["cash_basis_operation"]:
            # Cash-basis IGIC operations are declared with the annual
            # amount and no quarters.
            group["operations_quarters"] = [0.0] * 4
            group["rents_quarters"] = [0.0] * 4
            group["transmissions_quarters"] = [0.0] * 4
            return
        for amount, quarters, field_label in (
            (group["operations"], group["operations_quarters"], "operations"),
            (group["rents"], group["rents_quarters"], "rents"),
            (group["transmissions"], group["transmissions_quarters"], "transmissions"),
        ):
            if currency.compare_amounts(sum(quarters), amount):
                raise UserError(
                    _(
                        "The %(field)s quarters of the partner record "
                        "%(name)s (%(vat)s) do not add up to the annual "
                        "amount. Recalculate the declaration before "
                        "generating the file."
                    )
                    % {"field": field_label, "name": group["name"], "vat": label}
                )

    def _get_ter_cash_quarter(self, group):
        """Quarter index (0-3) of the cash receipts of a group."""
        dates = [
            line.date
            for line in group["cash_record_ids"]
            if line.date and line.date.year == self.year
        ]
        if not dates:
            return 3
        return (min(dates).month - 1) // 3

    def _get_ter_type1(self, declarant_nif, exercise, merged):
        totals = {}
        for group in merged:
            count, amount = totals.get(group["operation_key"], (0, 0.0))
            totals[group["operation_key"]] = (
                count + 1,
                amount + group["operations"] + group["rents"] + group["transmissions"],
            )
        line = (
            "1"
            + "415"
            + _ter_int(exercise, 4)
            + declarant_nif
            + self._ter_name(self.company_id.name, 40)
        )
        for key in "ABCDEFG":
            count, amount = totals.get(key, (0, 0.0))
            line += _ter_int(count, 9) + _ter_amount(amount)
        modality = self.statement_type if self.statement_type in ("C", "S") else " "
        if modality in ("C", "S"):
            justificante = _ter_int(self.previous_number, 13)
        else:
            justificante = "0" * 13
        return line + modality + justificante

    def _get_ter_type2(self, declarant_nif, exercise, group):
        cash_basis_amount = (
            group["operations"] if group["cash_basis_operation"] else 0.0
        )
        line = (
            "2"
            + "415"
            + _ter_int(exercise, 4)
            + declarant_nif
            + _ter_text(group["operation_key"], 1)
            + _ter_nif(group["vat"])
            + self._ter_name(group["name"], 40)
            + _ter_nif(group["representative_vat"])
            + _ter_text(group["country_code"], 2)
            + ("X" if group["cash_basis_operation"] else " ")
            + ("X" if group["tax_person_operation"] else " ")
            + ("X" if group["exempt_operation"] else " ")
            + _ter_amount(cash_basis_amount)
            + _ter_amount(group["operations"])
            + _ter_amount(group["cash_emitted"], 15, sign=False)
            + _ter_amount(group["rents"])
            + _ter_amount(group["transmissions"])
            + _ter_int(group["origin_year"], 4)
        )
        for index in range(4):
            line += (
                _ter_amount(group["operations_quarters"][index])
                + _ter_amount(group["rents_quarters"][index])
                + _ter_amount(group["transmissions_quarters"][index])
            )
        return line

    def _get_ter_type3(self, declarant_nif, exercise, record):
        return (
            "3"
            + "415"
            + _ter_int(exercise, 4)
            + declarant_nif
            + _ter_nif(record.partner_vat)
            + self._ter_name(record.partner_id.name, 40)
            + _ter_nif(record.representative_vat)
            + _ter_amount(record.amount, 15)
            + ("S" if record.reference else "N")
            + _ter_text(record.reference, 25)
            + _ter_text(record.address_type, 5)
            + self._ter_name(record.address, 50)
            + _ter_text(record.number_type, 3)
            + _ter_int(record.number, 5)
            + self._ter_name(record.number_calification, 3)
            + self._ter_name(record.block, 3)
            + self._ter_name(record.portal, 3)
            + self._ter_name(record.stairway, 3)
            + self._ter_name(record.floor, 3)
            + self._ter_name(record.door, 3)
            + self._ter_name(record.complement, 40)
            + self._ter_name(record.city, 30)
            + self._ter_name(record.township, 30)
            + _ter_int(record.township_code, 5)
            + _ter_int(record.state_code, 2)
            + _ter_int(record.postal_code, 5)
        )

    def _get_ter_adicional_content(self):
        """Return the ADICIONAL flat file (declarant data) as text."""
        self.ensure_one()
        company = self.company_id
        partner = company.partner_id
        street = partner._get_street_split()
        street_name = street["street_name"] or partner.street or ""
        parsed_number = street["street_number"]
        province = ""
        if partner.state_id:
            province = SPANISH_STATES.get(partner.state_id.code, "") or ""
        municipality_code = partner.city_id.code or ""
        phone = re.sub(r"\D", "", partner.phone or "")
        line = (
            "1"
            + "415"
            + _ter_int(self.year, 4)
            + _ter_nif(self.company_vat)
            + _ter_text(self.atc_administration_code, 5)
            + self._ter_name(company.name, 40)
            + _ter_text(company.atc_public_way, 2)
            + self._ter_name(street_name, 25)
            + _ter_text(self.address_number_type or "NUM", 3)
            + _ter_int(self.address_number or parsed_number, 5)
            + self._ter_name(self.address_number_qualifier, 5)
            + self._ter_name(self.address_block, 3)
            + self._ter_name(self.address_portal, 3)
            + self._ter_name(self.address_stairway, 3)
            + self._ter_name(self.address_floor, 5)
            + self._ter_name(self.address_door, 5)
            + self._ter_name(self.address_complement, 40)
            + self._ter_name(partner.city, 30)
            + _ter_int(municipality_code, 5)
            + _ter_int(province, 2)
            + _ter_int(partner.zip, 5)
            + phone.rjust(10, "0")[-10:]
            + _ter_text(self.address_mobile, 15)
            + _ter_text(self.address_fax, 15)
            + _ter_nif(self.representative_vat)
            + self._ter_name(self.representative_name, 40)
            + self._ter_name(self.representative_position, 30)
        )
        return line + "\n"


class L10nEsAtcMod415PartnerRecord(models.Model):
    _inherit = "l10n.es.aeat.mod347.partner_record"
    _name = "l10n.es.atc.mod415.partner_record"
    _description = "Partner Record"
    _rec_name = "partner_vat"
    _order = "check_ok asc,id"

    @api.model
    def _default_record_id(self):
        return self.env.context.get("report_id", False)

    report_id = fields.Many2one(
        comodel_name="l10n.es.atc.mod415.report",
        string="Modelo 415",
        ondelete="cascade",
        default=_default_record_id,
    )
    move_record_ids = fields.One2many(
        comodel_name="l10n.es.atc.mod415.move.record",
        inverse_name="partner_record_id",
        string="Move records",
    )
    exempt_operation = fields.Boolean(
        help="Operation exempt under art. 13 of Ley 20/1991 (IGIC). "
        "Set aside from the rest, as the ATC JAR asks for it in the "
        "declared record.",
    )

    @api.model
    def _get_partner_report_email_template(self):
        return self.env.ref("l10n_es_atc_mod415.email_template_415")

    def button_print(self):
        return self.env.ref("l10n_es_atc_mod415.415_partner").report_action(self)

    def get_confirm_url(self):
        self.ensure_one()
        return self._notify_get_action_link("controller", controller="/mod415/accept")

    def get_reject_url(self):
        self.ensure_one()
        return self._notify_get_action_link("controller", controller="/mod415/reject")


class L10nEsAtcMod415RealStateRecord(models.Model):
    _inherit = "l10n.es.aeat.mod347.real_estate_record"
    _name = "l10n.es.atc.mod415.real_estate_record"
    _description = "Real Estate Record"
    _rec_name = "reference"
    _order = "check_ok asc,id"

    @api.model
    def _default_record_id(self):
        return self.env.context.get("report_id", False)

    report_id = fields.Many2one(
        comodel_name="l10n.es.atc.mod415.report",
        string="Modelo 415",
        ondelete="cascade",
        index=1,
        default=_default_record_id,
    )


class L10nEsAtcMod415MoveRecord(models.Model):
    _inherit = "l10n.es.aeat.mod347.move.record"
    _name = "l10n.es.atc.mod415.move.record"
    _description = "Move Record"

    @api.model
    def _default_partner_record(self):
        return self.env.context.get("partner_record_id", False)

    partner_record_id = fields.Many2one(
        comodel_name="l10n.es.atc.mod415.partner_record",
        string="Partner record",
        required=True,
        ondelete="cascade",
        index=True,
        default=_default_partner_record,
    )
