# Copyright 2019 Tecnativa - Carlos Dauden
# Copyright 2017 Tecnativa - Pedro M. Baeza
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models
from odoo.tools import ormcache

AEAT_IDENTIFICATION_TYPE = [
    ("03", "Passport"),
    ("05", "Residential certificate"),
    ("06", "Another document"),
]


class ResPartner(models.Model):
    _inherit = "res.partner"

    aeat_anonymous_cash_customer = fields.Boolean(
        string="AEAT - Anonymous customer",
        help="Check this for anonymous cash customer. AEAT communication",
    )
    aeat_identification_type = fields.Selection(
        string="AEAT Identification type",
        help=(
            "Used to specify an identification type to send to AEAT. Normally for "
            "sending national and export invoices to AEAT where the customer country "
            "is not Spain, it would calculate an identification type of 04 if the VAT "
            "field is filled and 06 if it was not. This field is to specify "
            "types of 03 through 05, in the event that the customer doesn't identify "
            "with a foreign VAT and instead with their passport "
            "or residential certificate. If there is no value it will work as before."
        ),
        selection=AEAT_IDENTIFICATION_TYPE,
    )
    aeat_identification = fields.Char(help="Identification for AEAT purposes")
    # There are other options (but these options are managed automatically
    #   on _parse_aeat_vat_info):
    # 02 - NIF - VAT
    # 04 - Official document from the original country
    # 07 - Not registered on census
    aeat_simplified_invoice = fields.Boolean(
        string="Simplified invoices in AEAT?",
        help="Checking this mark, invoices done to this partner will be "
        "sent to AEAT as simplified invoices.",
    )
    aeat_sending_enabled = fields.Boolean(
        compute="_compute_aeat_sending_enabled",
    )
    real_estate_ids = fields.One2many("l10n.es.aeat.real_estate", "partner_id")

    def _compute_aeat_sending_enabled(self):
        self.aeat_sending_enabled = False

    def _map_aeat_country_code(self, country_code, extended=False):
        """Map country codes according the fiscal conditions.

        :arg boolean extended: If True, it means you want to convert also special
          territories like Overseas France. That ones are not considered for
          intracommunity operations, but they need to use FR country code for
          identification purposes.
        :return: The mapped country code if exists, or the same country code if not.
        """
        country_code_map = {"EL": "GR"}
        if extended:
            country_code_map.update(
                {
                    "RE": "FR",
                    "GP": "FR",
                    "MQ": "FR",
                    "GF": "FR",
                    "PF": "FR",
                    "BL": "FR",
                    "MF": "FR",
                    "PM": "FR",
                    "WF": "FR",
                }
            )
        return country_code_map.get(country_code, country_code)

    def _map_aeat_country_iso_code(self, country_id):
        """Map country ISO code according to AEAT code"""
        code = country_id.code
        country_iso_code_map = {"GR": "EL"}
        return country_iso_code_map.get(code, code)

    @ormcache("self.env")
    def _get_aeat_europe_codes(self):
        europe = self.env.ref("base.europe", raise_if_not_found=False)
        if not europe:
            europe = self.env["res.country.group"].search(
                [("name", "=", "Europe")], limit=1
            )
        return europe.country_ids.mapped("code") + ["XI"]

    def _parse_aeat_vat_info(self):
        """Return tuple with split info (country_code, identifier_type and
        vat_number) from vat and country partner
        """
        self.ensure_one()
        vat_number = self.vat or ""
        prefix = vat_number[:2].upper()
        aeat_country_code = self._map_aeat_country_code(prefix)
        if aeat_country_code in self._get_aeat_europe_codes():
            # Return mapped vats like Greece. Take into account mapped countries
            country_code = aeat_country_code
            vat_number = vat_number[2:]
            identifier_type = (
                "02" if self.simple_vat_check(country_code, vat_number) else "04"
            )
        else:
            if self.country_id.code:
                country_code = self.country_id.code
            elif self.env["res.country"].search([("code", "=", prefix)]):
                country_code = prefix
            else:
                country_code = ""
            if (
                self._map_aeat_country_code(country_code)
                in self._get_aeat_europe_codes()
            ):
                # An EU country alone doesn't mean `vat_number` is really a
                # valid intra-community VAT (e.g. an Italian "codice
                # fiscale" for an individual isn't a "partita IVA" and the
                # SII rejects it under IDType 02 with error 1104).
                identifier_type = (
                    "02" if self.simple_vat_check(country_code, vat_number) else "04"
                )
            else:
                country_code = self._map_aeat_country_code(country_code, extended=True)
                identifier_type = "04"
        if country_code == "ES":
            identifier_type = ""
        return (
            country_code,
            self.aeat_identification_type or identifier_type,
            self.aeat_identification if self.aeat_identification_type else vat_number,
        )

    @api.model
    def _normalize_aeat_identifier(self, identifier):
        """Return an AEAT identifier without separators and uppercased.

        AEAT identifies a partner by the alphanumeric characters of its
        identifier only: spaces, dots, dashes or underscores are irrelevant,
        and the comparison is case-insensitive. The SII and Veri*Factu
        declarations already apply this rule to the identifier returned by
        ``_parse_aeat_vat_info``.
        """
        return "".join(e for e in (identifier or "") if e.isalnum()).upper()

    def _has_valid_aeat_identification(self, allow_alternative_identification=True):
        """Check whether a partner has a valid identification for AEAT reports."""
        self.ensure_one()
        if self.vat or not allow_alternative_identification:
            return bool(self.vat)
        _country_code, identifier_type, _vat_number = self._parse_aeat_vat_info()
        req_vat_identif_types = [option[0] for option in AEAT_IDENTIFICATION_TYPE] + [
            ""
        ]
        return bool(
            identifier_type not in req_vat_identif_types
            or (self.aeat_identification_type and self.aeat_identification)
        )
