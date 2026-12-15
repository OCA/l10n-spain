# Copyright 2026 SDi - Ángel Moya
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import logging
import re

from odoo import models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

# More than 6 consecutive digits: not a masked number (6-digit BIN + hidden rest).
_UNMASKED_DIGITS_RE = re.compile(r"\d{7,}")
_LAST4_RE = re.compile(r"(\d{4})$")
# Redsys response codes meaning that the stored card can no longer be used.
INVALID_TOKEN_CODES = ("0104", "0180", "0184")


def _redsys_masked_card_number(card_number):
    """Return the Redsys masked card number with `*` replaced by `•`.

    Only values that are genuinely masked are accepted (they contain `*` and
    no run of more than 6 consecutive digits), so a full card number is never
    returned.

    :param str card_number: The `Ds_Card_Number` value sent by Redsys.
    :return: The display-ready masked number, or None.
    :rtype: str | None
    """
    if not card_number or not isinstance(card_number, str):
        return None
    card_number = card_number.strip()
    if "*" not in card_number or _UNMASKED_DIGITS_RE.search(card_number):
        return None
    return card_number.replace("*", "•")


def _redsys_card_last4(card_number):
    """Return the last 4 digits of a Redsys masked card number.

    :param str card_number: The `Ds_Card_Number` value sent by Redsys.
    :return: The last 4 digits, or None if the value is not a masked number
        ending in 4 digits.
    :rtype: str | None
    """
    if not _redsys_masked_card_number(card_number):
        return None
    match = _LAST4_RE.search(card_number.strip())
    return match.group(1) if match else None


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    # === BUSINESS METHODS - REDIRECT RENDERING VALUES === #

    def _redsys_prepare_merchant_parameters(self):
        """Override of `payment_redsys` to support tokenization and token payments.

        :return: The merchant parameters.
        :rtype: dict
        """
        self.ensure_one()
        merchant_parameters = super()._redsys_prepare_merchant_parameters()

        if self.operation == "validation":
            # Card validation without charge.
            merchant_parameters.update(
                {"DS_MERCHANT_PAYMETHODS": "C", "DS_MERCHANT_TRANSACTIONTYPE": "7"}
            )
        if self.tokenize:
            # Ask Redsys to store the card (first Credential on File operation).
            merchant_parameters.update(
                {
                    "DS_MERCHANT_IDENTIFIER": "REQUIRED",
                    "DS_MERCHANT_COF_INI": "S",
                    "DS_MERCHANT_COF_TYPE": "R",
                }
            )
        elif self.token_id:
            # Payment with a saved card.
            merchant_parameters.update(
                {
                    "DS_MERCHANT_PAYMETHODS": "C",
                    "DS_MERCHANT_IDENTIFIER": self.token_id.provider_ref,
                    "DS_MERCHANT_COF_TYPE": "R",
                }
            )
            if self.token_id.redsys_cof_txnid:
                merchant_parameters["DS_MERCHANT_COF_TXNID"] = (
                    self.token_id.redsys_cof_txnid
                )
            if self.operation == "offline":
                # The customer is not present: merchant-initiated transaction,
                # charged directly through the REST API without 3-D Secure.
                # With the customer present (`online_token`), the payment is
                # made on the Redsys page, where 3-D Secure applies.
                merchant_parameters.pop("DS_MERCHANT_EMV3DS", None)
                merchant_parameters.update(
                    {
                        "DS_MERCHANT_EXCEP_SCA": "MIT",
                        "DS_MERCHANT_DIRECTPAYMENT": "true",
                    }
                )

        return merchant_parameters

    # === BUSINESS METHODS - TOKEN MANAGEMENT === #

    def _extract_token_values(self, payment_data):
        """Override of `payment` to extract Redsys token values from the payment data.

        :param dict payment_data: The payment data sent by Redsys.
        :return: The create values for the payment token.
        :rtype: dict
        """
        self.ensure_one()
        if self.provider_code != "redsys":
            return super()._extract_token_values(payment_data)

        identifier = payment_data.get("Ds_Merchant_Identifier")
        if not identifier:
            return dict()

        # Build the payment details (masked card number or last 4 digits).
        card_number = payment_data.get("Ds_Card_Number")
        last4 = payment_data.get("Ds_Card_Last4")
        if last4:
            payment_details = f"•••• {last4}"
        else:
            # Redsys does not send Ds_Card_Last4: take them from Ds_Card_Number.
            payment_details = _redsys_masked_card_number(card_number) or ""
            last4 = _redsys_card_last4(card_number)

        return {
            "provider_ref": identifier,
            "payment_method_id": self.payment_method_id.id,
            "payment_details": payment_details,
            "redsys_cof_txnid": payment_data.get("Ds_Merchant_Cof_Txnid"),
            "redsys_expiry_date": payment_data.get("Ds_ExpiryDate"),
            "redsys_card_last4": last4,
            "redsys_card_brand": payment_data.get("Ds_Card_Brand"),
        }

    # === BUSINESS METHODS - CARD DETAILS ON TOKENS === #

    def _apply_updates(self, payment_data):
        """Override of `payment_redsys` to handle the token of the transaction.

        Redsys sends the masked card number (`Ds_Card_Number`) on almost every
        notification, so tokens created before it was stored get their last 4
        digits and payment details filled in on their next charge.

        When a token payment fails because Redsys reports the card is no
        longer valid, the token is archived.
        """
        res = super()._apply_updates(payment_data)
        if self.provider_code != "redsys":
            return res
        self._redsys_update_token_card_details(
            payment_data.get("Ds_Card_Number"),
            payment_data.get("Ds_Merchant_Identifier") or self.token_id.provider_ref,
        )
        if (
            self.state == "error"
            and self.token_id
            and payment_data.get("Ds_Response") in INVALID_TOKEN_CODES
        ):
            self.token_id.with_context(redsys_card_unusable=True).active = False
        return res

    def _redsys_update_token_card_details(self, card_number, identifier):
        """Fill `redsys_card_last4` and `payment_details` of the matching tokens.

        Every token of the same provider whose `provider_ref` is `identifier`
        is updated, archived ones included. `payment_details` is only written
        when empty. Any error is logged and swallowed so the payment
        processing always goes on.

        :param str card_number: The masked `Ds_Card_Number` sent by Redsys.
        :param str identifier: The `Ds_Merchant_Identifier` sent by Redsys.
        :return: None
        """
        self.ensure_one()
        if (
            not card_number
            or not identifier
            or self.state not in ("done", "authorized")
        ):
            return
        try:
            with self.env.cr.savepoint():
                masked = _redsys_masked_card_number(card_number)
                last4 = _redsys_card_last4(card_number)
                if not masked and not last4:
                    _logger.info(
                        "Ignoring a card number that is not masked as expected "
                        "for transaction %s.",
                        self.reference,
                    )
                    return
                tokens = (
                    self.env["payment.token"]
                    .sudo()
                    .with_context(active_test=False)
                    .search(
                        [
                            ("provider_id", "=", self.provider_id.id),
                            ("provider_ref", "=", identifier),
                        ]
                    )
                )
                for token in tokens:
                    vals = {}
                    if last4 and token.redsys_card_last4 != last4:
                        if token.redsys_card_last4:
                            _logger.info(
                                "Last 4 digits of payment token %s changed "
                                "after transaction %s.",
                                token.id,
                                self.reference,
                            )
                        vals["redsys_card_last4"] = last4
                    if masked and not token.payment_details:
                        vals["payment_details"] = masked
                    if vals:
                        token.write(vals)
        except Exception:
            _logger.exception(
                "Could not update the card details of the tokens of "
                "transaction %s; the payment is processed anyway.",
                self.reference,
            )

    # === BUSINESS METHODS - PAYMENT REQUESTS === #

    def _get_specific_processing_values(self, processing_values):
        """Override of `payment` to redirect the customer to Redsys when paying
        with a saved card.

        The customer is present, so the payment must be authenticated with
        3-D Secure: it is made on the Redsys page with the saved card instead
        of being charged directly.

        Note: `self.ensure_one()` from `_get_processing_values`.

        :param dict processing_values: The generic processing values.
        :return: The provider-specific processing values.
        :rtype: dict
        """
        res = super()._get_specific_processing_values(processing_values)
        if self.provider_code != "redsys" or self.operation != "online_token":
            return res
        rendering_values = self._get_specific_rendering_values(processing_values)
        res["redirect_form_html"] = self.env["ir.qweb"]._render(
            self.provider_id._get_redirect_form_view().id, rendering_values
        )
        return res

    def _send_payment_request(self):
        """Override of `payment` to charge offline payments through the Redsys
        REST API.

        Payments with a saved card and the customer present (`online_token`)
        are made on the Redsys page instead (see
        `_get_specific_processing_values`).

        Note: `self.ensure_one()` from :meth:`_charge_with_token`

        :return: None
        """
        self.ensure_one()
        if self.provider_code != "redsys" or self.operation != "offline":
            return super()._send_payment_request()

        # Validate the token state before attempting a charge.
        if not self.token_id or not self.token_id.active:
            raise ValidationError(
                self.env._("The payment token is missing or inactive.")
            )
        if self.token_id._redsys_is_expired():
            self.token_id.with_context(redsys_card_unusable=True).active = False
            raise ValidationError(
                self.env._("The card associated with this payment method has expired.")
            )

        merchant_parameters = self._redsys_prepare_merchant_parameters()
        response = self.provider_id._redsys_send_rest_request(merchant_parameters)
        self._process("redsys", response)
