# Copyright 2026 SDi - Ángel Moya
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import UserError


class PaymentToken(models.Model):
    _inherit = "payment.token"

    redsys_cof_txnid = fields.Char(
        string="Redsys COF Transaction ID",
        help="Identifier of the original COF operation returned by Redsys.",
        readonly=True,
    )
    redsys_expiry_date = fields.Char(
        string="Card Expiry Date",
        help="Expiry date of the card as returned by Redsys (format AAMM).",
        readonly=True,
    )
    redsys_card_last4 = fields.Char(
        string="Card Last 4 Digits",
        readonly=True,
    )
    redsys_card_brand = fields.Char(
        string="Card Brand Code",
        readonly=True,
    )

    # === COMPUTE METHODS === #

    @api.depends("payment_details", "create_date", "redsys_expiry_date")
    def _compute_display_name(self):
        """Override of `payment` to include the expiry date for Redsys tokens."""
        redsys_tokens = self.filtered(
            lambda t: t.provider_code == "redsys" and t.redsys_expiry_date
        )
        res = super(PaymentToken, self - redsys_tokens)._compute_display_name()
        for token in redsys_tokens:
            base_name = token._build_display_name(should_pad=False)
            token.display_name = f"{base_name} (exp. {token.redsys_expiry_date})"
        return res

    # === BUSINESS METHODS === #

    def _get_available_tokens(self, *args, **kwargs):
        """Override of `payment` to leave out the Redsys tokens of expired cards."""
        tokens = super()._get_available_tokens(*args, **kwargs)
        return tokens.filtered(
            lambda t: t.provider_code != "redsys" or not t._redsys_is_expired()
        )

    def _can_be_deleted(self):
        """Return whether the token can be safely deleted.

        This method is meant to be overridden by other modules (e.g. contract,
        subscription) to enforce business rules such as "the partner must keep
        at least one active token".

        :return: True if the token can be deleted, False otherwise.
        :rtype: bool
        """
        self.ensure_one()
        return True

    def _get_deletion_error_message(self):
        """Return the error message to display when the token cannot be deleted.

        Modules overriding `_can_be_deleted` can also override this method to provide
        a context-specific message.

        :return: The error message.
        :rtype: str
        """
        self.ensure_one()
        return self.env._(
            "This payment method cannot be removed. Please ensure you have at "
            "least one active payment method available."
        )

    def _redsys_is_expired(self):
        """Return whether the card associated with this token has expired.

        :return: True if the card is expired, False otherwise.
        :rtype: bool
        """
        self.ensure_one()
        if not self.redsys_expiry_date or len(self.redsys_expiry_date) != 4:
            return False
        try:
            # Redsys returns YYMM (e.g. "3412" = year 34, month 12).
            expiry_year = int(self.redsys_expiry_date[:2])
            expiry_month = int(self.redsys_expiry_date[2:4])
            # assume years 00-49 are 20YY, 50-99 are 19YY.
            full_year = 2000 + expiry_year if expiry_year < 50 else 1900 + expiry_year
            expiry_date = datetime(full_year, expiry_month, 1)
            now = datetime.now()
            current_month = datetime(now.year, now.month, 1)
            return expiry_date < current_month
        except ValueError:
            return False

    def _redsys_unlink_token(self):
        """Request Redsys to delete the token reference.

        :return: None
        :raise UserError: If the deletion request fails.
        """
        self.ensure_one()
        if self.provider_code != "redsys":
            return

        # Build the request payload.
        provider = self.provider_id
        merchant_parameters = {
            "DS_MERCHANT_ORDER": provider._redsys_generate_unique_reference("unlink"),
            "DS_MERCHANT_MERCHANTCODE": provider.redsys_merchant_code,
            "DS_MERCHANT_TERMINAL": provider.redsys_merchant_terminal,
            "DS_MERCHANT_TRANSACTIONTYPE": "44",
            "DS_MERCHANT_IDENTIFIER": self.provider_ref,
            # Required by Redsys, although irrelevant for an unlink.
            "DS_MERCHANT_CURRENCY": provider._get_validation_currency().iso_numeric,
        }
        response = provider._redsys_send_rest_request(merchant_parameters)
        # Redsys may return 0000 even if the reference was already deleted.
        if response.get("Ds_Response") not in ("0000",):
            raise UserError(
                self.env._(
                    "Redsys could not delete the payment method. Response: %s",
                    response.get("Ds_Response"),
                )
            )

    def _handle_archiving(self):
        """Override of `payment` to delete the card reference on Redsys.

        Archiving is how Odoo removes a saved payment method, both from the
        portal and from the backend. Redsys tokens are first checked against
        `_can_be_deleted()` and then deleted on Redsys, so the card can no
        longer be charged.

        Tokens whose card is no longer usable (expired or rejected by Redsys)
        are archived by this module with the `redsys_card_unusable` context
        key, which skips both steps.

        :return: None
        :raise UserError: If the token cannot be deleted or Redsys refuses the
            deletion.
        """
        res = super()._handle_archiving()
        if self.env.context.get("redsys_card_unusable"):
            return res
        for token in self.filtered(lambda t: t.provider_code == "redsys"):
            if not token._can_be_deleted():
                raise UserError(token._get_deletion_error_message())
            token._redsys_unlink_token()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_redsys_token(self):
        """Delete on Redsys the active tokens deleted without being archived."""
        self.filtered("active")._handle_archiving()
