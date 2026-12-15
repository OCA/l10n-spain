# Copyright 2026 SDi - Ángel Moya
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import base64
import json
from unittest.mock import Mock, patch

import requests

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.payment import utils as payment_utils
from odoo.addons.payment.tests.common import PaymentCommon

PROVIDER_LOGGER = "odoo.addons.payment_redsys_token.models.payment_provider"
TX_LOGGER = "odoo.addons.payment_redsys_token.models.payment_transaction"
MASKED_CARD = "416598******0370"
SEND_PATH = (
    "odoo.addons.payment_redsys_token.models.payment_provider."
    "PaymentProvider._redsys_send_rest_request"
)


@tagged("post_install", "-at_install")
class TestRedsysToken(PaymentCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.provider = cls._prepare_provider(
            "redsys",
            update_values={
                "redsys_merchant_code": "999008881",
                "redsys_merchant_terminal": "001",
                "redsys_secret_key": "sq7HjrUOBfKmC576ILgskD5srU870gJ7",
            },
        )

    # === HELPERS === #

    def _create_token(self, ref, partner=None, **values):
        return self.env["payment.token"].create(
            {
                "provider_id": self.provider.id,
                "payment_method_id": self.payment_method_id,
                "partner_id": (partner or self.partner).id,
                "provider_ref": ref,
                **values,
            }
        )

    def _create_token_tx(self, token, operation="offline", suffix=""):
        return self._create_transaction(
            flow="direct",
            operation=operation,
            reference=f"TX-{token.provider_ref}-{operation}{suffix}",
            token_id=token.id,
            tokenize=False,
        )

    def _payment_data(self, tx, code="0000", **values):
        return {
            "Ds_Order": tx.reference,
            "Ds_Amount": str(
                payment_utils.to_minor_currency_units(tx.amount, tx.currency_id)
            ),
            "Ds_Currency": tx.currency_id.iso_numeric,
            "Ds_Response": code,
            **values,
        }

    def _signed_response(self, reference, payload):
        encoded = base64.b64encode(json.dumps(payload).encode()).decode()
        signature = self.provider._redsys_calculate_signature(
            encoded, reference, self.provider.redsys_secret_key
        )
        return Mock(
            **{
                "json.return_value": {
                    "Ds_MerchantParameters": encoded,
                    "Ds_Signature": signature,
                }
            }
        )

    # === PROVIDER AND MERCHANT PARAMETERS === #

    def test_tokenization_support(self):
        self.provider._compute_feature_support_fields()
        self.assertTrue(self.provider.support_tokenization)

    def test_merchant_parameters(self):
        payment_tx = self._create_transaction(flow="redirect", reference="TX-PAY")
        params = payment_tx._redsys_prepare_merchant_parameters()
        self.assertIn("DS_MERCHANT_EMV3DS", params)
        self.assertNotIn("DS_MERCHANT_IDENTIFIER", params)

        tokenize_tx = self._create_transaction(
            flow="redirect", reference="TX-PAY-SAVE", tokenize=True
        )
        params = tokenize_tx._redsys_prepare_merchant_parameters()
        self.assertEqual(params["DS_MERCHANT_TRANSACTIONTYPE"], "0")
        self.assertEqual(params["DS_MERCHANT_IDENTIFIER"], "REQUIRED")
        self.assertEqual(params["DS_MERCHANT_COF_INI"], "S")

        validation_tx = self._create_transaction(
            flow="redirect", operation="validation", tokenize=True
        )
        params = validation_tx._redsys_prepare_merchant_parameters()
        self.assertEqual(params["DS_MERCHANT_TRANSACTIONTYPE"], "7")
        self.assertEqual(params["DS_MERCHANT_IDENTIFIER"], "REQUIRED")
        self.assertEqual(params["DS_MERCHANT_COF_INI"], "S")

        token = self._create_token("REF-MIT", redsys_cof_txnid="2006031152000")
        params = self._create_token_tx(token)._redsys_prepare_merchant_parameters()
        self.assertEqual(params["DS_MERCHANT_IDENTIFIER"], "REF-MIT")
        self.assertEqual(params["DS_MERCHANT_COF_TXNID"], "2006031152000")
        self.assertEqual(params["DS_MERCHANT_EXCEP_SCA"], "MIT")
        self.assertEqual(params["DS_MERCHANT_DIRECTPAYMENT"], "true")
        self.assertNotIn("DS_MERCHANT_EMV3DS", params)

        # With the customer present, the payment goes through 3-D Secure.
        tx = self._create_token_tx(token, "online_token")
        params = tx._redsys_prepare_merchant_parameters()
        self.assertEqual(params["DS_MERCHANT_IDENTIFIER"], "REF-MIT")
        self.assertIn("DS_MERCHANT_EMV3DS", params)
        self.assertNotIn("DS_MERCHANT_EXCEP_SCA", params)
        self.assertNotIn("DS_MERCHANT_DIRECTPAYMENT", params)

    # === TOKENS === #

    def test_extract_token_values(self):
        tx = self._create_transaction(
            flow="redirect", operation="validation", tokenize=True
        )
        values = tx._extract_token_values(
            {
                "Ds_Merchant_Identifier": "REF-NEW",
                "Ds_Merchant_Cof_Txnid": "2006031152000",
                "Ds_Card_Last4": "9123",
                "Ds_ExpiryDate": "3412",
            }
        )
        self.assertEqual(values["provider_ref"], "REF-NEW")
        self.assertEqual(values["redsys_cof_txnid"], "2006031152000")
        self.assertEqual(values["payment_details"], "•••• 9123")
        self.assertEqual(values["redsys_expiry_date"], "3412")

        values = tx._extract_token_values(
            {"Ds_Merchant_Identifier": "REF-NEW", "Ds_Card_Number": MASKED_CARD}
        )
        self.assertEqual(values["redsys_card_last4"], "0370")
        self.assertEqual(values["payment_details"], "416598••••••0370")

        self.assertEqual(tx._extract_token_values({}), {})

    def test_token_expiry(self):
        token = self._create_token("REF-EXP", redsys_expiry_date="3412")
        self.assertFalse(token._redsys_is_expired())
        self.assertIn("(exp. 3412)", token.display_name)
        expired = self._create_token("REF-EXPIRED", redsys_expiry_date="2001")
        self.assertTrue(expired._redsys_is_expired())
        self.assertEqual(
            self.env["payment.token"]._get_available_tokens(
                [self.provider.id], self.partner.id
            ),
            token,
        )
        for expiry_date in ("3413", "1"):
            token.redsys_expiry_date = expiry_date
            self.assertFalse(token._redsys_is_expired())

    def test_archive_token(self):
        token = self._create_token("REF-DEL")
        with patch(SEND_PATH, return_value={"Ds_Response": "0000"}) as send:
            token.action_archive()
        self.assertFalse(token.active)
        self.assertEqual(send.call_args.args[0]["DS_MERCHANT_TRANSACTIONTYPE"], "44")

        token = self._create_token("REF-DEL-KO")
        with patch(SEND_PATH, return_value={"Ds_Response": "0916"}):
            with self.assertRaises(UserError):
                token.action_archive()
        self.assertTrue(token.active)

        with (
            patch(SEND_PATH) as send,
            patch.object(
                self.env.registry["payment.token"],
                "_can_be_deleted",
                lambda self: False,
            ),
        ):
            with self.assertRaises(UserError):
                token.action_archive()
        send.assert_not_called()

        # Deleting an active token also deletes it on Redsys.
        with patch(SEND_PATH, return_value={"Ds_Response": "0000"}) as send:
            token.unlink()
        send.assert_called_once()

    # === REST CHARGE === #

    def test_send_payment_request(self):
        token = self._create_token("REF-CHARGE")
        tx = self._create_token_tx(token)
        # Every code from 0000 to 0099 means the payment is authorized.
        response = self._signed_response(
            tx.reference, self._payment_data(tx, "0001", Ds_Card_Number=MASKED_CARD)
        )
        with patch("requests.request", return_value=response) as request:
            tx._charge_with_token()
        self.assertTrue(request.call_args.args[1].endswith("/rest/trataPeticionREST"))
        self.assertEqual(
            request.call_args.kwargs["data"]["Ds_SignatureVersion"], "HMAC_SHA256_V1"
        )
        self.assertEqual(tx.state, "done")
        self.assertEqual(token.redsys_card_last4, "0370")
        self.assertEqual(token.payment_details, "416598••••••0370")

    def test_send_payment_request_with_unusable_token(self):
        token = self._create_token("REF-INACTIVE")
        tx = self._create_token_tx(token)
        token.with_context(redsys_card_unusable=True).active = False
        tx._charge_with_token()
        self.assertEqual(tx.state, "error")

        token = self._create_token("REF-EXPIRED", redsys_expiry_date="2001")
        tx = self._create_token_tx(token)
        with patch(SEND_PATH) as send:
            tx._charge_with_token()
        self.assertEqual(tx.state, "error")
        # An expired card is archived without asking Redsys to delete it.
        self.assertFalse(token.active)
        send.assert_not_called()

    @mute_logger(PROVIDER_LOGGER)
    def test_rest_request_errors(self):
        params = {"DS_MERCHANT_ORDER": "REF0001"}
        tampered = self._signed_response("REF0001", {"Ds_Response": "0000"})
        tampered.json.return_value["Ds_Signature"] = "tampered"
        http_error = Mock(
            text="Bad Request",
            **{"raise_for_status.side_effect": requests.exceptions.HTTPError()},
        )
        for kwargs in (
            {"side_effect": requests.exceptions.ConnectionError()},
            {"return_value": http_error},
            {
                "return_value": Mock(
                    **{"json.side_effect": json.JSONDecodeError("", "", 0)}
                )
            },
            {"return_value": tampered},
            {"return_value": Mock(**{"json.return_value": {"errorCode": "SIS0051"}})},
            {"return_value": Mock(**{"json.return_value": {}})},
        ):
            with patch("requests.request", **kwargs):
                with self.assertRaises(ValidationError):
                    self.provider._redsys_send_rest_request(params)

    def test_undecodable_response_is_masked_in_log(self):
        """The raw `Ds_MerchantParameters` blob carries card data and must
        never reach the logs."""
        blob = "not-valid-base64!!!"
        signature = self.provider._redsys_calculate_signature(
            blob, "REF0001", self.provider.redsys_secret_key
        )
        content = {"Ds_MerchantParameters": blob, "Ds_Signature": signature}
        response = Mock(text=json.dumps(content), **{"json.return_value": content})
        with (
            patch("requests.request", return_value=response),
            self.assertLogs("odoo.addons", level="INFO") as logs,
            self.assertRaises(ValidationError),
        ):
            self.provider._redsys_send_rest_request({"DS_MERCHANT_ORDER": "REF0001"})
        self.assertNotIn(blob, " ".join(logs.output))

    def test_online_token_payment_redirects_to_redsys(self):
        token = self._create_token("REF-ONLINE")
        tx = self._create_token_tx(token, "online_token")
        with patch("requests.request") as request:
            tx._charge_with_token()
        request.assert_not_called()
        self.assertEqual(tx.state, "draft")
        processing_values = tx._get_processing_values()
        self.assertIn("realizarPago", processing_values["redirect_form_html"])

    def test_rest_response_errors(self):
        token = self._create_token("REF-KO")
        tx = self._create_token_tx(token, "online_token")
        tx._process("redsys", self._payment_data(tx, "0190"))
        self.assertEqual(tx.state, "error")
        self.assertTrue(token.active)
        tx = self._create_token_tx(token)
        tx._process("redsys", self._payment_data(tx, "0184"))
        self.assertEqual(tx.state, "error")
        self.assertFalse(token.active)

    # === CARD DETAILS FROM NOTIFICATIONS === #

    def test_card_details_from_notification(self):
        token = self._create_token("REF-CARD")
        archived = self._create_token("REF-CARD", active=False)
        kept = self._create_token("REF-KEPT", payment_details="•••• 1111")
        for tok in (token, kept):
            self._create_token_tx(tok)._apply_updates(
                {
                    "Ds_Response": "0000",
                    "Ds_Merchant_Identifier": tok.provider_ref,
                    "Ds_Card_Number": MASKED_CARD,
                }
            )
        self.assertEqual(token.payment_details, "416598••••••0370")
        self.assertEqual(archived.redsys_card_last4, "0370")
        self.assertEqual(kept.payment_details, "•••• 1111")
        self.assertEqual(kept.redsys_card_last4, "0370")

        # Unmasked numbers and failed payments never touch the token.
        for ref, card_number, code in (
            ("REF-FULL", "4165980000000370", "0000"),
            ("REF-FAIL", MASKED_CARD, "0180"),
        ):
            tok = self._create_token(ref)
            self._create_token_tx(tok)._apply_updates(
                {
                    "Ds_Response": code,
                    "Ds_Merchant_Identifier": ref,
                    "Ds_Card_Number": card_number,
                }
            )
            self.assertFalse(tok.redsys_card_last4)

    @mute_logger(TX_LOGGER)
    def test_card_details_error_does_not_break_payment(self):
        token = self._create_token("REF-BOOM")
        tx = self._create_token_tx(token)
        with patch.object(
            self.env.registry["payment.token"], "write", side_effect=Exception
        ):
            tx._apply_updates(
                {
                    "Ds_Response": "0000",
                    "Ds_Merchant_Identifier": "REF-BOOM",
                    "Ds_Card_Number": MASKED_CARD,
                }
            )
        self.assertEqual(tx.state, "done")
