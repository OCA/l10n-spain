# Copyright 2026 SDi - Ángel Moya
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import base64
import hmac
import json
import uuid

from odoo import api, models
from odoo.exceptions import ValidationError

from odoo.addons.payment.const import SENSITIVE_KEYS
from odoo.addons.payment.logging import get_payment_logger

# `Ds_MerchantParameters` is a Base64 blob that, once decoded, contains the
# card identifier, expiry date and brand: masking the whole key hides it.
REDSYS_SENSITIVE_KEYS = {"Ds_MerchantParameters", "Ds_Signature"}
SENSITIVE_KEYS.update(REDSYS_SENSITIVE_KEYS)  # Also mask them in `payment` logs.
_logger = get_payment_logger(__name__, sensitive_keys=REDSYS_SENSITIVE_KEYS)


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    # === COMPUTE METHODS === #

    @api.depends("code")
    def _compute_feature_support_fields(self):
        """Override of `payment` to enable tokenization for Redsys."""
        res = super()._compute_feature_support_fields()
        for provider in self.filtered(lambda p: p.code == "redsys"):
            provider.support_tokenization = True
        return res

    # === BUSINESS METHODS === #

    def _redsys_generate_unique_reference(self, prefix="ref"):
        """Generate a unique reference suitable for Redsys (4-12 alphanumeric chars).

        :param str prefix: A short prefix to identify the operation type.
        :return: A unique alphanumeric reference.
        :rtype: str
        """
        self.ensure_one()
        suffix = uuid.uuid4().hex[:8]
        reference = f"{prefix[:3].upper()}{suffix}".upper()
        return reference[:12]

    def _redsys_send_rest_request(self, merchant_parameters):
        """Send a signed request to the Redsys REST API and return its response.

        :param dict merchant_parameters: The merchant parameters to send.
        :return: The decoded merchant parameters of the response.
        :rtype: dict
        :raise ValidationError: If the request fails or the response is invalid.
        """
        self.ensure_one()
        order = merchant_parameters["DS_MERCHANT_ORDER"]
        encoded_parameters = base64.b64encode(
            json.dumps(merchant_parameters).encode()
        ).decode()
        return self._send_api_request(
            "POST",
            "trataPeticionREST",
            data={
                "Ds_SignatureVersion": "HMAC_SHA256_V1",
                "Ds_MerchantParameters": encoded_parameters,
                "Ds_Signature": self._redsys_calculate_signature(
                    encoded_parameters, order, self.redsys_secret_key
                ),
            },
            reference=order,
            redsys_order=order,
        )

    def _build_request_url(self, endpoint, **kwargs):
        """Override of `payment` to build the Redsys REST API URL."""
        if self.code != "redsys":
            return super()._build_request_url(endpoint, **kwargs)
        if self.state == "enabled":
            return f"https://sis.redsys.es/sis/rest/{endpoint}"
        return f"https://sis-t.redsys.es:25443/sis/rest/{endpoint}"

    def _parse_response_content(self, response, *, redsys_order=None, **kwargs):
        """Override of `payment` to check the signature of the Redsys response and
        decode its merchant parameters.

        :param requests.Response response: The response to parse.
        :param str redsys_order: The order of the request, used to sign it.
        :return: The decoded merchant parameters of the response.
        :rtype: dict
        :raise ValidationError: If the response is an error or is invalid.
        """
        if self.code != "redsys":
            return super()._parse_response_content(response, **kwargs)
        try:
            content = response.json()
        except ValueError as error:
            raise ValidationError(
                self.env._(
                    "Could not parse the response from the Redsys REST API: %s",
                    str(error),
                )
            ) from error

        encoded_response = content.get("Ds_MerchantParameters")
        if encoded_response:
            expected_signature = self._redsys_calculate_signature(
                encoded_response, redsys_order, self.redsys_secret_key
            )
            if not hmac.compare_digest(
                content.get("Ds_Signature") or "", expected_signature
            ):
                raise ValidationError(
                    self.env._(
                        "The response from the Redsys REST API failed signature "
                        "verification."
                    )
                )
            try:
                return json.loads(base64.b64decode(encoded_response).decode())
            except ValueError as error:
                # Wrapped in a dict so that the logger masks it by key.
                _logger.error(
                    "Could not decode Ds_MerchantParameters from Redsys response: %s",
                    {"Ds_MerchantParameters": encoded_response},
                )
                raise ValidationError(
                    self.env._(
                        "Could not parse the response from the Redsys REST API: %s",
                        str(error),
                    )
                ) from error

        # Errors come as plain JSON objects (e.g. {"errorCode": "SIS0051"}).
        # Named arguments: `_()` would render a dict as the list of its keys.
        raise ValidationError(
            self.env._(
                "Redsys REST API error %(code)s: %(description)s",
                code=content.get("errorCode", "?"),
                description=content.get("errorCodeDescription")
                or content.get("error", "unknown error"),
            )
        )
