# Copyright 2017 Creu Blanca
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import base64

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_round, html2plaintext


class AccountMove(models.Model):
    _inherit = "account.move"

    facturae = fields.Boolean(compute="_compute_facturae")
    correction_method = fields.Selection(
        selection=[
            ("01", "Rectificación íntegra"),
            ("02", "Rectificación por diferencias"),
            (
                "03",
                "Rectificación por descuento por volumen de operaciones "
                "durante un periodo",
            ),
            ("04", "Autorizadas por la Agencia Tributaria"),
        ],
        compute="_compute_correction_method",
        store=True,
        readonly=False,
    )

    facturae_refund_reason = fields.Selection(
        selection=[
            ("01", "Número de la factura"),
            ("02", "Serie de la factura"),
            ("03", "Fecha expedición"),
            ("04", "Nombre y apellidos/Razón social - Emisor"),
            ("05", "Nombre y apellidos/Razón social - Receptor"),
            ("06", "Identificación fiscal Emisor/Obligado"),
            ("07", "Identificación fiscal Receptor"),
            ("08", "Domicilio Emisor/Obligado"),
            ("09", "Domicilio Receptor"),
            ("10", "Detalle Operación"),
            ("11", "Porcentaje impositivo a aplicar"),
            ("12", "Cuota tributaria a aplicar"),
            ("13", "Fecha/Periodo a aplicar"),
            ("14", "Clase de factura"),
            ("15", "Literales legales"),
            ("16", "Base imponible"),
            ("80", "Cálculo de cuotas repercutidas"),
            ("81", "Cálculo de cuotas retenidas"),
            ("82", "Base imponible modificada por devolución de envases" "/embalajes"),
            ("83", "Base imponible modificada por descuentos y " "bonificaciones"),
            (
                "84",
                "Base imponible modificada por resolución firme, judicial "
                "o administrativa",
            ),
            (
                "85",
                "Base imponible modificada cuotas repercutidas no "
                "satisfechas. Auto de declaración de concurso",
            ),
        ],
        compute="_compute_facturae_refund_reason",
        store=True,
        readonly=False,
    )
    facturae_start_date = fields.Date(
        readonly=True,
    )
    facturae_end_date = fields.Date(
        readonly=True,
    )
    l10n_es_facturae_attachment_ids = fields.One2many(
        "l10n.es.facturae.attachment",
        inverse_name="move_id",
        copy=False,
    )
    facturae_file_reference = fields.Char()
    facturae_receiver_transaction_reference = fields.Char()
    facturae_receiver_contract_reference = fields.Char()
    facturae_withheld_reason = fields.Char(string="Withheld Reason")
    facturae_withheld_percent = fields.Float(string="Withheld Percent")
    facturae_withheld_amount = fields.Monetary(
        compute="_compute_facturae_withheld_amount",
        store=True,
        string="Withheld Amount",
        readonly=False,
    )

    @api.constrains("facturae_start_date", "facturae_end_date")
    def _check_facturae_date(self):
        for record in self:
            if bool(record.facturae_start_date) != bool(record.facturae_end_date):
                raise ValidationError(
                    self.env._(
                        "Facturae start and end dates are both required if one of "
                        "them is filled"
                    )
                )
            if (
                record.facturae_start_date
                and record.facturae_start_date > record.facturae_end_date
            ):
                raise ValidationError(
                    self.env._("Start date cannot be later than end date")
                )

    @api.depends("partner_id.facturae", "move_type")
    def _compute_facturae(self):
        for record in self:
            record.facturae = (
                record.commercial_partner_id.facturae
                and record.move_type
                in [
                    "out_invoice",
                    "out_refund",
                ]
            )

    @api.depends("move_type")
    def _compute_correction_method(self):
        for move in self:
            move.correction_method = "02" if move.move_type == "out_refund" else False

    @api.depends("move_type")
    def _compute_facturae_refund_reason(self):
        for move in self:
            move.facturae_refund_reason = (
                "10" if move.move_type == "out_refund" else False
            )

    @api.depends("amount_untaxed", "facturae_withheld_percent")
    def _compute_facturae_withheld_amount(self):
        for item in self.filtered("facturae"):
            item.facturae_withheld_amount = (
                item.amount_untaxed * item.facturae_withheld_percent
            )

    def get_exchange_rate(self, euro_rate, currency_rate):
        if not euro_rate and not currency_rate:
            return fields.Datetime.now().strftime("%Y-%m-%d")
        if not currency_rate:
            return fields.Datetime.to_datetime(euro_rate.name).strftime("%Y-%m-%d")
        if not euro_rate:
            return fields.Datetime.to_datetime(currency_rate.name).strftime("%Y-%m-%d")
        currency_date = fields.Datetime.to_datetime(currency_rate.name)
        euro_date = fields.Datetime.to_datetime(currency_rate.name)
        if currency_date < euro_date:
            return currency_date.strftime("%Y-%m-%d")
        return euro_date.strftime("%Y-%m-%d")

    def get_refund_reason_string(self):
        return dict(
            self.with_context(lang=None).fields_get(
                allfields=["facturae_refund_reason"]
            )["facturae_refund_reason"]["selection"]
        )[self.facturae_refund_reason]

    def get_correction_method_string(self):
        return dict(
            self.with_context(lang=None).fields_get(allfields=["correction_method"])[
                "correction_method"
            ]["selection"]
        )[self.correction_method]

    def _get_valid_move_statuses(self):
        return ["posted"]

    def validate_facturae_fields(self):
        lines = self.line_ids.filtered(lambda r: r.display_type == "product")
        for line in lines:
            if not line.tax_ids:
                raise ValidationError(
                    self.env._("Taxes not provided in move line " "%s") % line.name
                )
        if self.state not in self._get_valid_move_statuses():
            raise ValidationError(
                self.env._(
                    "You can only create Facturae files for "
                    "moves that have been validated."
                )
            )
        if not self.partner_id.vat:
            raise ValidationError(self.env._("Partner vat not provided"))
        if not self.partner_id.street:
            raise ValidationError(self.env._("Partner street address is not provided"))
        if len(self.partner_id.vat) < 3:
            raise ValidationError(self.env._("Partner vat is too small"))
        if not self.partner_id.state_id:
            raise ValidationError(self.env._("Partner state not provided"))
        if not self.payment_mode_id:
            raise ValidationError(self.env._("Payment mode is required"))
        if self.payment_mode_id.facturae_code:
            partner_bank = self.partner_banks_to_show()[:1]
            if (
                partner_bank
                and partner_bank.bank_id.bic
                and len(partner_bank.bank_id.bic) != 11
            ):
                raise ValidationError(self.env._("Selected account BIC must be 11"))
            if partner_bank and len(partner_bank.acc_number) < 5:
                raise ValidationError(self.env._("Selected account is too small"))
        self.validate_company_facturae_fields(self.company_id)
        return

    def validate_company_facturae_fields(self, company_id):
        if not company_id.partner_id.vat:
            raise ValidationError(self.env._("Company vat not provided"))
        if not company_id.partner_id.street:
            raise ValidationError(self.env._("Company street not provided"))
        if not company_id.partner_id.city:
            raise ValidationError(self.env._("Company city not provided"))
        if not company_id.partner_id.state_id:
            raise ValidationError(self.env._("Company state not provided"))
        if not company_id.partner_id.country_id:
            raise ValidationError(self.env._("Company country not provided"))
        if not company_id.partner_id.zip:
            raise ValidationError(self.env._("Company zip not provided"))
        if len(company_id.vat) < 3:
            raise ValidationError(self.env._("Company vat is too small"))
        return

    def _get_facturae_move_attachments(self):
        result = []
        if self.partner_id.attach_invoice_as_annex:
            content, content_type = self.env["ir.actions.report"]._render(
                "account.account_invoices", self.ids
            )
            result.append(
                {
                    "data": base64.b64encode(content).decode("utf-8"),
                    "content_type": content_type,
                    "encoding": "BASE64",
                    "description": self.env._("Invoice %s") % self.name,
                    "compression": False,
                }
            )
        for attachment in self.l10n_es_facturae_attachment_ids:
            description, content_type = attachment.filename.rsplit(".", 1)
            result.append(
                {
                    "data": attachment.file.decode("utf-8"),
                    "content_type": content_type,
                    "encoding": "BASE64",
                    "description": description,
                    "compression": False,
                }
            )
        return result

    def get_facturae_version(self):
        return (
            self.partner_id.facturae_version
            or self.commercial_partner_id.facturae_version
            or self.company_id.facturae_version
            or "3_2"
        )

    def _get_facturae_tax_info(self):
        """Use the same distributed amounts for invoice and line taxes.

        With global rounding Odoo allocates residual cents across the lines
        of each tax. Computing each line separately loses that allocation.
        """
        self.ensure_one()
        sign = -1 if self.move_type == "out_refund" else 1
        base_lines, _tax_lines = self._get_rounded_base_and_tax_lines()
        totals = {"outputs": {}, "withheld": {}}
        lines = {}
        for base_line in base_lines:
            details = base_line["tax_details"]
            line = base_line["record"]
            values = {"outputs": {}, "withheld": {}}
            if line.display_type == "product":
                values.update(line._facturae_line_prices(details))
                lines[line] = values
            for data in details["taxes_data"]:
                tax = data["tax"]
                withheld = tax.amount < 0
                group = "withheld" if withheld else "outputs"
                base = sign * data["base_amount_currency"]
                amount = sign * data["tax_amount_currency"]
                if withheld:
                    amount = -amount
                values[group][tax] = {"base": base or 0.0, "amount": amount or 0.0}
                total = totals[group].setdefault(tax, {"base": 0.0, "amount": 0.0})
                total["base"] += base
                total["amount"] += amount
        # Normalize floating-point sums and avoid negative zero in the XML.
        for group in totals.values():
            for tax in group.values():
                tax["base"] = self.currency_id.round(tax["base"])
                tax["amount"] = self.currency_id.round(tax["amount"])
        return {
            "lines": lines,
            **totals,
            "total_outputs": self.currency_id.round(
                sum(t["amount"] for t in totals["outputs"].values())
            )
            or 0.0,
            "total_withheld": self.currency_id.round(
                sum(t["amount"] for t in totals["withheld"].values())
            )
            or 0.0,
        }

    def get_facturae_hide_discount(self):
        return (
            self.partner_id.facturae_hide_discount
            or self.commercial_partner_id.facturae_hide_discount
            or self.company_id.facturae_hide_discount
        )

    def get_narration(self):
        self.ensure_one()
        return html2plaintext(self.narration)

    def _get_facturae_headers(self):
        return Markup('xmlns:ds="http://www.w3.org/2000/09/xmldsig#"')

    def _facturae_has_extensions(self):
        return False


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    facturae_receiver_contract_reference = fields.Char()
    facturae_receiver_contract_date = fields.Date()
    facturae_receiver_transaction_reference = fields.Char()
    facturae_receiver_transaction_date = fields.Date()
    facturae_issuer_contract_reference = fields.Char()
    facturae_issuer_contract_date = fields.Date()
    facturae_issuer_transaction_reference = fields.Char()
    facturae_issuer_transaction_date = fields.Date()
    facturae_file_reference = fields.Char()
    facturae_file_date = fields.Date()
    facturae_start_date = fields.Date()
    facturae_end_date = fields.Date()
    facturae_transaction_date = fields.Date()

    @api.constrains("facturae_start_date", "facturae_end_date")
    def _check_facturae_date(self):
        for record in self:
            if bool(record.facturae_start_date) != bool(record.facturae_end_date):
                raise ValidationError(
                    self.env._(
                        "Facturae start and end dates are both required if one of "
                        "them is filled"
                    )
                )
            if (
                record.facturae_start_date
                and record.facturae_start_date > record.facturae_end_date
            ):
                raise ValidationError(
                    self.env._("Start date cannot be later than end date")
                )

    def button_edit_facturae_fields(self):
        self.ensure_one()
        view = self.env.ref("l10n_es_facturae.view_facturae_fields")
        return {
            "name": self.env._("Facturae Configuration"),
            "type": "ir.actions.act_window",
            "view_mode": "form",
            "res_model": self._name,
            "views": [(view.id, "form")],
            "view_id": view.id,
            "target": "new",
            "res_id": self.id,
            "context": self.env.context,
        }

    def _facturae_line_prices(self, details):
        """Keep unit price precision and use the distributed base for the gross."""
        self.ensure_one()
        gross = self.currency_id.round(
            details["total_excluded_currency"]
            + details["delta_total_excluded_currency"]
        )
        show_discount = self.discount and not self.move_id.get_facturae_hide_discount()
        if show_discount:
            unit = self._facturae_get_price_unit()
        elif self.quantity and any(
            t["tax"].price_include for t in details["taxes_data"]
        ):
            unit = details["raw_total_excluded_currency"] / self.quantity
        else:
            unit = self.price_unit * (1 - self.discount / 100)
        precision = 6 if self.move_id.get_facturae_version() == "3_2" else 8
        unit = float_round(unit, precision_digits=precision)
        # RCF06002 checks the product of the exported unit price and quantity.
        # With price-included taxes Odoo can also distribute a cent of base.
        if (
            not show_discount
            and self.quantity
            and self.currency_id.compare_amounts(self.quantity * unit, gross)
        ):
            unit = float_round(gross / self.quantity, precision_digits=precision)
        cost = self.currency_id.round(self.quantity * unit)
        return {
            "unit": unit,
            "cost": cost,
            "gross": gross,
            "discount": self.currency_id.round(cost - gross) if show_discount else 0.0,
        }

    def _facturae_get_price_unit(self):
        # Se añade esta funcionalidad para el caso en el cual algún impuesto de la
        # factura sea con el precio incluido. De esta forma se obtiene siemrpe el
        # precio sin impuestos. Como es el precio unitario lo que se calcula, no se
        # deben tener en cuenta los descuentos que pueda tener la factura
        self.ensure_one()
        if any(tax.price_include for tax in self.tax_ids):
            taxes_res = self.tax_ids.with_context(round_base=False).compute_all(
                self.price_unit,
                rounding_method="round_globally",
                quantity=1.0,
                currency=self.currency_id,
                product=self.product_id,
                partner=self.partner_id,
                is_refund=self.is_refund,
            )
            return taxes_res["total_excluded"]
        return self.price_unit
