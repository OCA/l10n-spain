# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tools import mute_logger

from .common import SpfeTestCommon

SAMPLE_SEND_OK_DS = (
    b'<?xml version="1.0" encoding="UTF-8"?>\n'
    b"<DocumentStatus xmlns="
    b'"urn:oasis:names:specification:ubl:schema:xsd:DocumentStatus-2"\n'
    b"    xmlns:cac="
    b'"urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"\n'
    b"    xmlns:cbc="
    b'"urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
    b"    <cbc:ID>A-SPFETEST0001</cbc:ID>\n"
    b"    <cbc:IssueDate>2026-10-20</cbc:IssueDate>\n"
    b"    <cac:DocumentResponse>\n"
    b"        <cac:Response>\n"
    b"            <cbc:ResponseCode>200</cbc:ResponseCode>\n"
    b"            <cbc:Description>Todas las facturas correctas</cbc:Description>\n"
    b"        </cac:Response>\n"
    b"        <cac:DocumentReference>\n"
    b"            <cbc:ID>%(inv_name)s</cbc:ID>\n"
    b"            <cbc:IssueDate>2026-10-20</cbc:IssueDate>\n"
    b"            <cbc:ReferencedDocumentInternalAddress>"
    b"LOCGENV1:O:TESTLOCATOR123=="
    b"</cbc:ReferencedDocumentInternalAddress>\n"
    b"            <cbc:DocumentStatusCode>200</cbc:DocumentStatusCode>\n"
    b"            <cbc:DocumentDescription>Factura Ok</cbc:DocumentDescription>\n"
    b"            <cac:IssuerParty>\n"
    b"                <cac:PartyTaxScheme>\n"
    b"                    <cbc:CompanyID>B12345674</cbc:CompanyID>\n"
    b"                    <cac:TaxScheme/>\n"
    b"                </cac:PartyTaxScheme>\n"
    b"            </cac:IssuerParty>\n"
    b"        </cac:DocumentReference>\n"
    b"    </cac:DocumentResponse>\n"
    b"</DocumentStatus>"
)


def _build_mock_multipart_response(inner_xml_bytes, cid="respuesta0.xml"):
    return _build_mock_multipart_response_multi([(cid, inner_xml_bytes)])


def _build_mock_multipart_response_multi(parts):
    boundary = "mock_spfe_boundary"
    soap = (
        b'<soapenv:Envelope xmlns:soapenv="http://www.w3.org/2003/05/soap-envelope">'
        b"<soapenv:Header/><soapenv:Body/></soapenv:Envelope>"
    )
    chunks = [
        (
            f"--{boundary}\r\n"
            f"Content-Type: application/soap+xml; charset=UTF-8\r\n"
            f"Content-ID: <root@aeat>\r\n\r\n"
        ).encode(),
        soap,
    ]
    for cid, xml_bytes in parts:
        chunks.extend(
            [
                (
                    f"\r\n--{boundary}\r\n"
                    f"Content-Type: application/xml; charset=UTF-8\r\n"
                    f"Content-ID: <{cid}>\r\n\r\n"
                ).encode(),
                xml_bytes,
            ]
        )
    chunks.append(f"\r\n--{boundary}--\r\n".encode())
    headers = {
        "Content-Type": (
            f'multipart/related; type="application/soap+xml"; boundary="{boundary}"'
        )
    }
    return 200, headers, b"".join(chunks)


class TestSpfeWebservices(SpfeTestCommon):
    def test_01_pre_validation_send_events_and_cancel(self):
        """Lifecycle: PRE validate -> SendInvoice -> SETTLEMENT -> Cancel."""
        inv = self._create_spfe_invoice()
        inv.action_post()

        ds_xml = SAMPLE_SEND_OK_DS % {b"inv_name": inv.name.encode()}
        ds_body = ds_xml.split(b"?>", 1)[-1].strip()
        soap_val_resp = (
            b'<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">'
            b"<env:Header/><env:Body>" + ds_body + b"</env:Body></env:Envelope>"
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=(
                200,
                {"Content-Type": "application/soap+xml"},
                soap_val_resp,
            ),
        ):
            inv.action_spfe_validate_pre()
        self.assertEqual(inv.spfe_state, "validated_pre")

        # SendInvoiceSOAP (ebMS 3.0 multipart)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            inv.action_spfe_send_invoice()
        self.assertEqual(inv.spfe_state, "sent")
        self.assertEqual(inv.spfe_locator, "LOCGENV1:O:TESTLOCATOR123==")

        # Supplier event: SETTLEMENT
        ev_wiz = self.env["l10n.es.spfe.event.wizard"].create(
            {
                "move_id": inv.id,
                "response_code": "SETTLEMENT",
                "effective_date": "2026-10-25",
                "due_date": "2026-11-20",
                "financing_arrangement": True,
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            ev_wiz.with_context(today="2026-10-26").action_send_event()
        self.assertEqual(inv.spfe_supplier_status, "settled")

        # CancelInvoiceSOAP
        cancel_wiz = self.env["l10n.es.spfe.cancel.wizard"].create(
            {
                "move_id": inv.id,
                "effective_date": "2026-10-26",
                "reason": "Error material de emisión",
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            cancel_wiz.action_confirm_cancel()
        self.assertEqual(inv.spfe_state, "cancelled")

    def test_02_sync_download_vendor_bill_and_customer_payment_event(self):
        """Query filter + Download by LOC imports vendor bill + PAYMENT / REJECTION."""
        sample_out = self._create_spfe_invoice()
        sample_out.action_post()
        sample_ubl_xml = self.env["base.ubl"].spfe_generate_invoice_ubl_xml(sample_out)
        # Simulate another supplier issuing an invoice to our company
        sample_ubl_xml = (
            sample_ubl_xml.replace(sample_out.name.encode(), b"PROV/2026/0099")
            .replace(b"B12345674", b"G87846952")
            .replace(b"Acysos SPFE Test S.L.", b"Proveedor Externo S.L.")
        )

        query_ds = (
            b'<?xml version="1.0" encoding="UTF-8"?>\n'
            b"<DocumentStatus xmlns="
            b'"urn:oasis:names:specification:ubl:schema:xsd:DocumentStatus-2"\n'
            b"    xmlns:cac="
            b'"urn:oasis:names:specification:ubl:schema:xsd:'
            b'CommonAggregateComponents-2"\n'
            b"    xmlns:cbc="
            b'"urn:oasis:names:specification:ubl:schema:xsd:'
            b'CommonBasicComponents-2">\n'
            b"    <cbc:ID>QUERY-001</cbc:ID>\n"
            b"    <cbc:IssueDate>2026-10-25</cbc:IssueDate>\n"
            b"    <cac:DocumentResponse>\n"
            b"        <cac:Response>\n"
            b"            <cac:Status>\n"
            b"                <cbc:StatusReasonCode>200</cbc:StatusReasonCode>\n"
            b"                <cbc:StatusReason>OK</cbc:StatusReason>\n"
            b"            </cac:Status>\n"
            b"        </cac:Response>\n"
            b"        <cac:DocumentReference><cbc:ID/></cac:DocumentReference>\n"
            b"    </cac:DocumentResponse>\n"
            b"    <cac:AdditionalDocumentResponse>\n"
            b"        <cac:Response>"
            b"<cbc:ResponseCode>ACCEPTED</cbc:ResponseCode>"
            b"</cac:Response>\n"
            b"        <cac:DocumentReference>\n"
            b"            <cbc:ID>PROV/2026/0099</cbc:ID>\n"
            b"            <cbc:IssueDate>2026-10-20</cbc:IssueDate>\n"
            b"            <cbc:ReferencedDocumentInternalAddress>"
            b"LOCGENV1:C:INCOMINGLOC99=="
            b"</cbc:ReferencedDocumentInternalAddress>\n"
            b"            <cac:IssuerParty>\n"
            b"                <cac:PartyTaxScheme>"
            b"<cbc:CompanyID>G87846952</cbc:CompanyID>"
            b"<cac:TaxScheme/></cac:PartyTaxScheme>\n"
            b"            </cac:IssuerParty>\n"
            b"        </cac:DocumentReference>\n"
            b"    </cac:AdditionalDocumentResponse>\n"
            b"</DocumentStatus>"
        )

        responses = [
            _build_mock_multipart_response(query_ds),
            _build_mock_multipart_response_multi(
                [("respuesta0.xml", query_ds), ("factura1.xml", sample_ubl_xml)]
            ),
        ]
        sync_wiz = self.env["l10n.es.spfe.sync.wizard"].create(
            {
                "company_id": self.company.id,
                "role": "AccountingCustomerParty",
                "date_filter": "IssueDate",
                "date_start": "2026-10-06",
                "date_end": "2026-10-31",
                "download_and_import_bills": True,
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            side_effect=responses,
        ):
            action = sync_wiz.action_sync_spfe_invoices()

        bill = self.env["account.move"].search(
            [("spfe_locator", "=", "LOCGENV1:C:INCOMINGLOC99==")], limit=1
        )
        self.assertTrue(bill)
        self.assertEqual(bill.move_type, "in_invoice")
        self.assertEqual(action["res_model"], "account.move")
        dl_sub = self.env["l10n.es.spfe.submission"].search(
            [("operation_type", "=", "download_loc")], limit=1
        )
        self.assertIn('name="Role"', dl_sub.request_soap_xml)

        # Communicate customer PAYMENT event on imported bill
        ok_ds = (SAMPLE_SEND_OK_DS % {b"inv_name": (bill.ref or "").encode()}).replace(
            b"B12345674", b"G87846952"
        )
        pay_wiz = self.env["l10n.es.spfe.event.wizard"].create(
            {
                "move_id": bill.id,
                "response_code": "PAYMENT",
                "effective_date": "2026-10-25",
                "due_date": "2026-11-20",
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ok_ds),
        ):
            pay_wiz.with_context(today="2026-10-26").action_send_event()
        self.assertEqual(bill.spfe_customer_status, "paid")

    def test_03_soap_fault_raises_user_error(self):
        """SOAP 1.2 Fault from AEAT raises descriptive UserError."""
        inv = self._create_spfe_invoice()
        inv.action_post()
        fault_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>\n'
            b'<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">\n'
            b"    <env:Body>\n"
            b"        <env:Fault>\n"
            b"            <env:Code><env:Value>env:Sender</env:Value></env:Code>\n"
            b"            <env:Reason>\n"
            b'                <env:Text xml:lang="es">'
            b"Estructura XML no valida</env:Text>\n"
            b"            </env:Reason>\n"
            b"        </env:Fault>\n"
            b"    </env:Body>\n"
            b"</env:Envelope>"
        )
        with (
            patch.object(
                type(self.env["l10n.es.spfe.soap"]),
                "_post_spfe_http",
                return_value=(
                    400,
                    {"Content-Type": "application/soap+xml"},
                    fault_xml,
                ),
            ),
            self.assertRaises(UserError),
        ):
            inv.action_spfe_send_invoice()

    def _reconcile_invoice_with_entry(self, inv):
        rec_line = inv.line_ids.filtered(
            lambda ln: ln.account_id.account_type == "asset_receivable"
        )
        liq_acc = self.env["account.account"].search(
            [
                ("company_ids", "in", self.company.id),
                ("account_type", "in", ("asset_cash", "asset_current")),
            ],
            limit=1,
        )
        misc_journal = self.env["account.journal"].search(
            [("company_id", "=", self.company.id), ("type", "=", "general")],
            limit=1,
        )
        entry = (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "entry",
                    "journal_id": misc_journal.id,
                    "date": "2026-10-25",
                    "line_ids": [
                        Command.create(
                            {
                                "name": "Cobro banco",
                                "account_id": liq_acc.id,
                                "debit": inv.amount_total,
                                "credit": 0.0,
                            }
                        ),
                        Command.create(
                            {
                                "name": "Cobro cliente",
                                "account_id": rec_line[0].account_id.id,
                                "partner_id": inv.partner_id.id,
                                "debit": 0.0,
                                "credit": inv.amount_total,
                            }
                        ),
                    ],
                }
            )
        )
        entry.action_post()
        cpart = entry.line_ids.filtered(
            lambda ln: ln.account_id == rec_line[0].account_id
        )
        (rec_line | cpart).reconcile()
        return rec_line

    def test_04_auto_and_manual_full_payment_reconciliation(self):
        """Auto SETTLEMENT/CANCELSETTLEMENT on reconcile + manual banner mode."""
        inv = self._create_spfe_invoice()
        inv.action_post()
        ds_xml = SAMPLE_SEND_OK_DS % {b"inv_name": inv.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            inv.action_spfe_send_invoice()

        # Registered SPFE invoice cannot be reset to draft
        with self.assertRaises(UserError):
            inv.button_draft()

        # 1. Automatic mode (default True): reconcile queues pending -> cron sends
        rec_line = self._reconcile_invoice_with_entry(inv)
        self.assertEqual(inv.payment_state, "paid")
        self.assertTrue(inv.spfe_payment_pending)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            self.env["l10n.es.spfe.submission"]._cron_send_pending_spfe_invoices()
        self.assertEqual(inv.spfe_supplier_status, "settled")
        self.assertFalse(inv.spfe_payment_pending)

        # Unreconcile -> cron sends CANCELSETTLEMENT
        rec_line.remove_move_reconcile()
        self.assertTrue(inv.spfe_payment_pending)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            self.env["l10n.es.spfe.submission"]._cron_send_pending_spfe_invoices()
        self.assertEqual(inv.spfe_supplier_status, "none")
        self.assertFalse(inv.spfe_payment_pending)

        # 2. Manual mode (spfe_auto_send_payment=False): banner pending -> manual send
        self.company.spfe_auto_send_payment = False
        self._reconcile_invoice_with_entry(inv)
        self.assertTrue(inv.spfe_payment_pending)
        self.assertEqual(inv.spfe_supplier_status, "none")
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_xml),
        ):
            inv.action_spfe_send_payment_status()
        self.assertEqual(inv.spfe_supplier_status, "settled")
        self.assertFalse(inv.spfe_payment_pending)

    def _reconcile_bill_with_entry(self, bill):
        pay_line = bill.line_ids.filtered(
            lambda ln: ln.account_id.account_type == "liability_payable"
        )
        liq_acc = self.env["account.account"].search(
            [
                ("company_ids", "in", self.company.id),
                ("account_type", "in", ("asset_cash", "asset_current")),
            ],
            limit=1,
        )
        misc_journal = self.env["account.journal"].search(
            [("company_id", "=", self.company.id), ("type", "=", "general")],
            limit=1,
        )
        entry = (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "entry",
                    "journal_id": misc_journal.id,
                    "date": "2026-10-25",
                    "line_ids": [
                        Command.create(
                            {
                                "name": "Pago proveedor",
                                "account_id": pay_line[0].account_id.id,
                                "partner_id": bill.partner_id.id,
                                "debit": bill.amount_total,
                                "credit": 0.0,
                            }
                        ),
                        Command.create(
                            {
                                "name": "Banco",
                                "account_id": liq_acc.id,
                                "debit": 0.0,
                                "credit": bill.amount_total,
                            }
                        ),
                    ],
                }
            )
        )
        entry.action_post()
        cpart = entry.line_ids.filtered(
            lambda ln: ln.account_id == pay_line[0].account_id
        )
        (pay_line | cpart).reconcile()
        return pay_line

    def test_05_cron_query_vendor_payments_and_prepaid_send(self):
        """Test vendor PAYMENT/CANCELPAYMENT, prepaid send, cron retry & QUERYBYID."""
        tax_in = self.env["account.tax"].search(
            [
                ("company_id", "=", self.company.id),
                ("type_tax_use", "=", "purchase"),
                ("amount", "=", 21.0),
            ],
            limit=1,
        )
        # Manual vendor bill not registered in SPFE must NOT queue PAYMENT
        manual_bill = self._create_spfe_invoice(
            move_type="in_invoice",
            ref="MANUAL-2026-01",
            partner_bank_id=False,
            lines=[
                {
                    "product_id": self.product.id,
                    "name": "Compra manual fuera de SPFE",
                    "quantity": 1.0,
                    "price_unit": 25.0,
                    "tax_ids": [Command.set(tax_in.ids)],
                }
            ],
        )
        manual_bill.action_post()
        self._reconcile_bill_with_entry(manual_bill)
        self.assertFalse(manual_bill.spfe_payment_pending)

        # A. SPFE vendor bill auto PAYMENT + CANCELPAYMENT via cron
        bill = self._create_spfe_invoice(
            move_type="in_invoice",
            ref="SUP-2026-88",
            spfe_state="sent",
            partner_bank_id=False,
            lines=[
                {
                    "product_id": self.product.id,
                    "name": "Compra SPFE",
                    "quantity": 1.0,
                    "price_unit": 50.0,
                    "tax_ids": [Command.set(tax_in.ids)],
                }
            ],
        )
        bill.action_post()
        ok_bill_ds = (SAMPLE_SEND_OK_DS % {b"inv_name": b"SUP-2026-88"}).replace(
            b"B12345674", b"A12345674"
        )
        pay_line = self._reconcile_bill_with_entry(bill)
        self.assertTrue(bill.spfe_payment_pending)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ok_bill_ds),
        ):
            self.env["l10n.es.spfe.submission"]._cron_send_pending_spfe_invoices()
        self.assertEqual(bill.spfe_customer_status, "paid")

        pay_line.remove_move_reconcile()
        self.assertTrue(bill.spfe_payment_pending)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ok_bill_ds),
        ):
            self.env["l10n.es.spfe.submission"]._cron_send_pending_spfe_invoices()
        self.assertEqual(bill.spfe_customer_status, "none")

        # Vendor bill missing supplier reference raises UserError if forced
        bill.ref = False
        self.assertFalse(bill.spfe_payment_pending)
        with self.assertRaises(UserError):
            bill._build_auto_spfe_event_dict("PAYMENT")
        bill.ref = "SUP-2026-88"

        # Posted credit note via reversal_move_ids marks CorrectedInvoice
        bill_refund = self._create_spfe_invoice(
            move_type="in_refund",
            ref="SUP-2026-88-R",
            reversed_entry_id=bill.id,
            partner_bank_id=False,
            lines=[
                {
                    "product_id": self.product.id,
                    "name": "Abono parcial SPFE",
                    "quantity": 1.0,
                    "price_unit": 10.0,
                    "tax_ids": [Command.set(tax_in.ids)],
                }
            ],
        )
        bill_refund.action_post()
        self.assertTrue(bill._has_spfe_posted_refunds())
        self.assertTrue(
            bill._build_auto_spfe_event_dict("PAYMENT")["is_corrected_invoice"]
        )

        # B. Prepaid invoice sent -> queues SETTLEMENT -> cron failure & retry
        inv = self._create_spfe_invoice()
        inv.action_post()
        self._reconcile_invoice_with_entry(inv)
        ds_inv = SAMPLE_SEND_OK_DS % {b"inv_name": inv.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_inv),
        ):
            inv.action_spfe_send_invoice()
        self.assertEqual(inv.spfe_state, "sent")
        self.assertTrue(inv.spfe_payment_pending)

        with (
            mute_logger("odoo.addons.l10n_es_spfe.models.account_move"),
            patch.object(
                type(self.env["l10n.es.spfe.soap"]),
                "_post_spfe_http",
                side_effect=UserError("Temporary network glitch"),
            ),
        ):
            self.env["l10n.es.spfe.submission"]._cron_send_pending_spfe_invoices()
        self.assertTrue(inv.spfe_payment_pending)
        self.assertIn("Temporary network glitch", inv.spfe_last_error)

        # action_post with spfe_auto_send=True does NOT block HTTP synchronously
        self.company.spfe_auto_send = True
        inv_cron = self._create_spfe_invoice()
        inv_cron.action_post()
        self.assertEqual(inv_cron.spfe_state, "not_sent")

        ds_cron = SAMPLE_SEND_OK_DS % {b"inv_name": inv_cron.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            side_effect=[
                _build_mock_multipart_response(ds_cron),
                _build_mock_multipart_response(ds_inv),
            ],
        ):
            self.env["l10n.es.spfe.submission"]._cron_send_pending_spfe_invoices()
        self.assertEqual(inv_cron.spfe_state, "sent")
        self.assertEqual(inv.spfe_supplier_status, "settled")
        self.company.spfe_auto_send = False

        # C. Query status (QUERYBYID) & Download by ID (DOWNLOADBYID)
        inv_q = self._create_spfe_invoice()
        inv_q.action_post()
        ds_q = SAMPLE_SEND_OK_DS % {b"inv_name": inv_q.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            side_effect=[
                _build_mock_multipart_response(ds_q),
                _build_mock_multipart_response(ok_bill_ds),
            ],
        ):
            (inv_q | bill).action_spfe_query_status()
        self.assertEqual(inv_q.spfe_state, "sent")

        ubl_q = self.env["base.ubl"].spfe_generate_invoice_ubl_xml(inv_q)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response_multi(
                [("respuesta0.xml", ds_q), ("factura0.xml", ubl_q)]
            ),
        ):
            inv_q.action_spfe_download_by_id()
        self.assertTrue(inv_q.spfe_ubl_attachment_id)

    def test_06_wizard_agency_and_error_branches(self):
        """Cover error branches in wizards, tax agency URLs, and submission codes."""
        agency = self.company._get_spfe_tax_agency()
        self.company.spfe_use_seal_certificate = True
        conn_pre_seal = agency._get_spfe_connection_info(self.company, "send")
        self.assertIn("prewww10.aeat.es", conn_pre_seal["url"])
        self.company.spfe_test = False
        conn_prod_seal = agency._get_spfe_connection_info(self.company, "send")
        self.assertIn("www10.agenciatributaria.gob.es", conn_prod_seal["url"])
        self.company.spfe_use_seal_certificate = False
        conn_prod_cert = agency._get_spfe_connection_info(self.company, "send")
        self.assertIn("www1.agenciatributaria.gob.es", conn_prod_cert["url"])
        with self.assertRaises(UserError):
            agency._get_spfe_connection_info(self.company, "validate_pre")
        with self.assertRaises(UserError):
            agency._get_spfe_connection_info(self.company, "unknown_key")
        self.company.spfe_test = True

        sub_model = self.env["l10n.es.spfe.submission"]
        self.assertEqual(sub_model._map_response_code_to_state("406"), "partial")
        self.assertEqual(sub_model._map_response_code_to_state("400"), "rejected")
        self.assertEqual(sub_model._map_response_code_to_state("500"), "error")

        draft_inv = self._create_spfe_invoice()
        with self.assertRaises(UserError):
            draft_inv.action_spfe_query_status()
        with self.assertRaises(UserError):
            draft_inv.action_spfe_download_by_id()
        with self.assertRaises(UserError):
            draft_inv.action_open_spfe_event_wizard()
        with self.assertRaises(UserError):
            draft_inv.action_open_spfe_cancel_wizard()
        with self.assertRaises(UserError):
            draft_inv.action_spfe_send_payment_status()

        # Cron isolates invalid/failing moves via savepoint and marks rejected
        no_zip_partner = self.env["res.partner"].create(
            {
                "name": "Cliente Sin CP S.L.",
                "vat": "ESA12345674",
                "street": "Calle 3",
                "city": "Madrid",
                "country_id": self.country_es.id,
            }
        )
        bad_inv = self._create_spfe_invoice(partner=no_zip_partner)
        bad_inv.action_post()
        good_inv = self._create_spfe_invoice()
        good_inv.action_post()
        self.company.spfe_auto_send = True
        ds_good = SAMPLE_SEND_OK_DS % {b"inv_name": good_inv.name.encode()}
        with (
            mute_logger("odoo.addons.l10n_es_spfe.models.spfe_submission"),
            patch.object(
                type(self.env["l10n.es.spfe.soap"]),
                "_post_spfe_http",
                return_value=_build_mock_multipart_response(ds_good),
            ),
        ):
            sub_model._cron_send_pending_spfe_invoices()
        self.assertEqual(good_inv.spfe_state, "sent")
        self.assertEqual(bad_inv.spfe_state, "rejected")
        self.assertTrue(bad_inv.spfe_last_error)
        self.company.spfe_auto_send = False

        draft_inv.action_post()
        act_url = draft_inv.action_spfe_generate_ubl_xml()
        self.assertEqual(act_url["type"], "ir.actions.act_url")

        # Rejection response (400) from SendInvoiceSOAP
        rej_ds = SAMPLE_SEND_OK_DS.replace(
            b"<cbc:ResponseCode>200</cbc:ResponseCode>",
            b"<cbc:ResponseCode>400</cbc:ResponseCode>",
        ).replace(
            b"<cbc:DocumentStatusCode>200</cbc:DocumentStatusCode>",
            b"<cbc:DocumentStatusCode>400</cbc:DocumentStatusCode>",
        ) % {b"inv_name": draft_inv.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(rej_ds),
        ):
            draft_inv.action_spfe_send_invoice()
        self.assertEqual(draft_inv.spfe_state, "rejected")

        # Cancel & Event wizard 400 rejections return display_notification & keep audit
        rej_good_ds = SAMPLE_SEND_OK_DS.replace(
            b"<cbc:ResponseCode>200</cbc:ResponseCode>",
            b"<cbc:ResponseCode>400</cbc:ResponseCode>",
        ).replace(
            b"<cbc:DocumentStatusCode>200</cbc:DocumentStatusCode>",
            b"<cbc:DocumentStatusCode>400</cbc:DocumentStatusCode>",
        ) % {b"inv_name": good_inv.name.encode()}
        cancel_wiz = self.env["l10n.es.spfe.cancel.wizard"].create(
            {
                "move_id": good_inv.id,
                "effective_date": "2026-10-26",
                "reason": "Intento rechazo",
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(rej_good_ds),
        ):
            res_cancel = cancel_wiz.action_confirm_cancel()
        self.assertEqual(res_cancel["tag"], "display_notification")
        self.assertEqual(good_inv.spfe_state, "sent")

        # Event wizard validations + 400 rejection notification
        ev_wiz = self.env["l10n.es.spfe.event.wizard"].create(
            {
                "move_id": draft_inv.id,
                "response_code": "PAYMENT",
                "effective_date": "2026-10-25",
            }
        )
        ev_wiz._onchange_move_id_defaults()
        self.assertEqual(ev_wiz.response_code, "SETTLEMENT")
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(rej_ds),
        ):
            res_ev = ev_wiz.with_context(today="2026-10-26").action_send_event()
        self.assertEqual(res_ev["tag"], "display_notification")
        ev_wiz.response_code = "PAYMENT"
        with self.assertRaises(UserError):
            ev_wiz.action_send_event()
        ev_wiz.response_code = "DEFAULT"
        ev_wiz.effective_date = "2099-01-01"
        with self.assertRaises(UserError):
            ev_wiz.with_context(today="2026-10-26").action_send_event()
        ev_wiz.effective_date = "2026-10-25"
        ev_wiz.reception_date = "2026-10-01"
        with self.assertRaises(UserError):
            ev_wiz.with_context(today="2026-10-26").action_send_event()

    def test_07_cron_incoming_bills_and_supplier_auto_post(self):
        """Test automatic incoming bill sync cron and supplier auto-post validation."""
        tax_in21 = self.env["account.tax"].search(
            [
                ("company_id", "=", self.company.id),
                ("type_tax_use", "=", "purchase"),
                ("amount", "=", 21.0),
                ("spfe_is_surcharge", "=", False),
                ("spfe_is_withholding", "=", False),
            ],
            limit=1,
        )
        auto_supp = (
            self.env["res.partner"]
            .with_company(self.company)
            .create(
                {
                    "name": "Proveedor AutoPost S.L.",
                    "vat": "ESG87846952",
                    "street": "Calle Mayor 10",
                    "city": "Madrid",
                    "zip": "28001",
                    "country_id": self.country_es.id,
                    "spfe_auto_post_bills": True,
                    "spfe_purchase_tax_id": tax_in21.id,
                }
            )
        )
        self.assertTrue(auto_supp.spfe_auto_post_bills)

        sample_out = self._create_spfe_invoice()
        sample_out.action_post()
        base_ubl = self.env["base.ubl"].spfe_generate_invoice_ubl_xml(sample_out)
        ubl_ok = (
            base_ubl.replace(sample_out.name.encode(), b"AUTO/2026/0001")
            .replace(b"B12345674", b"G87846952")
            .replace(b"Acysos SPFE Test S.L.", b"Proveedor AutoPost S.L.")
        )
        query_ds_1 = (
            b'<?xml version="1.0" encoding="UTF-8"?>\n'
            b"<DocumentStatus xmlns="
            b'"urn:oasis:names:specification:ubl:schema:xsd:DocumentStatus-2"\n'
            b"    xmlns:cac="
            b'"urn:oasis:names:specification:ubl:schema:xsd:'
            b'CommonAggregateComponents-2"\n'
            b"    xmlns:cbc="
            b'"urn:oasis:names:specification:ubl:schema:xsd:'
            b'CommonBasicComponents-2">\n'
            b"    <cbc:ID>Q-AUTO-1</cbc:ID>\n"
            b"    <cbc:IssueDate>2026-10-25</cbc:IssueDate>\n"
            b"    <cac:DocumentResponse>\n"
            b"        <cac:Response><cac:Status>"
            b"<cbc:StatusReasonCode>200</cbc:StatusReasonCode>"
            b"</cac:Status></cac:Response>\n"
            b"        <cac:DocumentReference><cbc:ID/></cac:DocumentReference>\n"
            b"    </cac:DocumentResponse>\n"
            b"    <cac:AdditionalDocumentResponse>\n"
            b"        <cac:Response>"
            b"<cbc:ResponseCode>ACCEPTED</cbc:ResponseCode>"
            b"</cac:Response>\n"
            b"        <cac:DocumentReference>\n"
            b"            <cbc:ID>AUTO/2026/0001</cbc:ID>\n"
            b"            <cbc:IssueDate>2026-10-20</cbc:IssueDate>\n"
            b"            <cbc:ReferencedDocumentInternalAddress>"
            b"LOCGENV1:C:AUTOPOST01=="
            b"</cbc:ReferencedDocumentInternalAddress>\n"
            b"            <cac:IssuerParty><cac:PartyTaxScheme>"
            b"<cbc:CompanyID>G87846952</cbc:CompanyID>"
            b"<cac:TaxScheme/></cac:PartyTaxScheme></cac:IssuerParty>\n"
            b"        </cac:DocumentReference>\n"
            b"    </cac:AdditionalDocumentResponse>\n"
            b"</DocumentStatus>"
        )

        self.company.spfe_auto_download_bills = True
        sub_model = self.env["l10n.es.spfe.submission"]
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            side_effect=[
                _build_mock_multipart_response(query_ds_1),
                _build_mock_multipart_response_multi(
                    [("respuesta0.xml", query_ds_1), ("factura1.xml", ubl_ok)]
                ),
            ],
        ):
            sub_model._cron_download_incoming_spfe_bills()

        self.assertTrue(self.company.spfe_last_bill_sync_date)
        bill_ok = self.env["account.move"].search(
            [("spfe_locator", "=", "LOCGENV1:C:AUTOPOST01==")], limit=1
        )
        self.assertEqual(bill_ok.state, "posted")
        self.assertAlmostEqual(bill_ok.amount_total, sample_out.amount_total, places=2)

        # Mismatched PayableAmount stays safely in draft with chatter explanation
        ubl_mismatch = ubl_ok.replace(b"AUTO/2026/0001", b"AUTO/2026/0002").replace(
            b"<cbc:PayableAmount",
            b'<cbc:PrepaidAmount currencyID="EUR">5.00</cbc:PrepaidAmount>'
            b"<cbc:PayableAmount",
        )
        query_ds_2 = query_ds_1.replace(b"AUTO/2026/0001", b"AUTO/2026/0002").replace(
            b"LOCGENV1:C:AUTOPOST01==", b"LOCGENV1:C:AUTOPOST02=="
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            side_effect=[
                _build_mock_multipart_response(query_ds_2),
                _build_mock_multipart_response_multi(
                    [("respuesta0.xml", query_ds_2), ("factura1.xml", ubl_mismatch)]
                ),
            ],
        ):
            sub_model._cron_download_incoming_spfe_bills()

        bill_bad = self.env["account.move"].search(
            [("spfe_locator", "=", "LOCGENV1:C:AUTOPOST02==")], limit=1
        )
        self.assertEqual(bill_bad.state, "draft")
        self.assertTrue(
            any("PayableAmount" in (msg.body or "") for msg in bill_bad.message_ids)
        )

        # Transient network error in cron is isolated via savepoint
        with (
            mute_logger("odoo.addons.l10n_es_spfe.models.spfe_submission"),
            patch.object(
                type(self.env["l10n.es.spfe.soap"]),
                "_post_spfe_http",
                side_effect=UserError("SPFE temporary outage"),
            ),
        ):
            sub_model._cron_download_incoming_spfe_bills()

    def test_08_company_and_move_validation_branches(self):
        """Cover company helpers, payment mode fallback, and move guard branches."""
        # Company sender VAT, empty legal form, and extra Spanish tax auto-mapping
        self.company.spfe_sender_vat = " b99887766 "
        self.assertEqual(self.company._get_spfe_sender_party_id(), "B99887766")
        self.company.spfe_sender_vat = False
        prev_legal = self.company.spfe_company_legal_form
        self.company.spfe_company_legal_form = False
        self.company._get_spfe_legal_form_text()
        self.company.spfe_company_legal_form = prev_legal

        wth_rent = self.env["account.tax"].create(
            {
                "name": "IRPF 19% Alquiler Test",
                "description": "Retención alquiler 115",
                "amount": -19.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "l10n_es_type": "retencion",
                "spfe_withholding_type": False,
                "company_id": self.company.id,
            }
        )
        ns_tax = self.env["account.tax"].create(
            {
                "name": "IVA No Sujeto Art 7",
                "amount": 0.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "l10n_es_type": "no_sujeto",
                "company_id": self.company.id,
            }
        )
        self.company.action_configure_spfe_spanish_taxes()
        self.assertEqual(wth_rent.spfe_withholding_type, "06")
        self.assertEqual(ns_tax.unece_categ_code, "O")

        # Payment term due date, VAT key normalization, and payment mode IBAN fallback
        pterm = self.env["account.payment.term"].create(
            {"name": "15 Days SPFE", "company_id": self.company.id}
        )
        inv_pt = self._create_spfe_invoice(
            invoice_payment_term_id=pterm.id, partner_bank_id=False
        )
        self.assertEqual(inv_pt._get_spfe_due_date(), inv_pt.invoice_date_due)
        self.assertEqual(inv_pt._normalize_spfe_vat_key("ES-B12345674"), "B12345674")
        self.assertEqual(inv_pt._get_spfe_payment_means_info(), ("10", False))
        pm_30 = self.env["account.payment.method"].search(
            [("payment_type", "=", "inbound")], limit=1
        )
        unece_30 = self.env["unece.code.list"].search(
            [("type", "=", "payment_means"), ("code", "=", "30")], limit=1
        )
        if pm_30 and unece_30:
            pm_30.unece_id = unece_30.id
            bank_journal = self.env["account.journal"].search(
                [("company_id", "=", self.company.id), ("type", "=", "bank")],
                limit=1,
            )
            pmode = self.env["account.payment.mode"].create(
                {
                    "name": "Transfer SPFE",
                    "company_id": self.company.id,
                    "payment_method_id": pm_30.id,
                    "bank_account_link": "variable",
                }
            )
            inv_pt.payment_mode_id = pmode.id
            self.assertEqual(inv_pt._get_spfe_payment_means_info(), ("1", False))
            if bank_journal:
                bank_journal.bank_account_id = self.company_bank.id
                pmode.variable_journal_ids = [Command.set(bank_journal.ids)]
                self.assertEqual(inv_pt._get_spfe_payment_means_info()[0], "30")

        # Address & invoice readiness guards + non-customer move guards
        with self.assertRaises(UserError):
            inv_pt._check_spfe_invoice_ready()
        no_street = self.env["res.partner"].create(
            {
                "name": "Sin Calle S.L.",
                "vat": "ESA12345674",
                "zip": "28001",
                "city": "Madrid",
                "country_id": self.country_es.id,
            }
        )
        inv_nostreet = self._create_spfe_invoice(partner=no_street)
        inv_nostreet.action_post()
        with self.assertRaises(UserError):
            inv_nostreet._check_spfe_party_addresses()

        inv_supl_only = self._create_spfe_invoice(
            lines=[
                {
                    "product_id": self.product.id,
                    "name": "Solo suplido",
                    "quantity": 1.0,
                    "price_unit": 10.0,
                    "spfe_collection_line_type": "SUPL",
                    "tax_ids": [Command.clear()],
                }
            ]
        )
        inv_supl_only.action_post()
        with self.assertRaises(UserError):
            inv_supl_only._check_spfe_invoice_ready()

        bill_guard = self._create_spfe_invoice(
            move_type="in_invoice", partner_bank_id=False
        )
        bill_guard.action_post()
        for method in (
            "action_spfe_generate_ubl_xml",
            "action_spfe_validate_pre",
            "action_spfe_send_invoice",
            "action_spfe_query_status",
        ):
            with self.assertRaises(UserError):
                getattr(bill_guard, method)()

        # Multi-invoice UBL generation returns False; PRE error & window actions
        inv_pt.action_post()
        inv_second = self._create_spfe_invoice()
        inv_second.action_post()
        self.assertFalse((inv_pt | inv_second).action_spfe_generate_ubl_xml())

        rej_pre = SAMPLE_SEND_OK_DS.replace(
            b"<cbc:ResponseCode>200</cbc:ResponseCode>",
            b"<cbc:ResponseCode>400</cbc:ResponseCode>",
        ).replace(
            b"<cbc:DocumentStatusCode>200</cbc:DocumentStatusCode>",
            b"<cbc:DocumentStatusCode>400</cbc:DocumentStatusCode>",
        ) % {b"inv_name": inv_pt.name.encode()}
        soap_rej = (
            b'<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">'
            b"<env:Header/><env:Body>"
            + rej_pre.split(b"?>", 1)[-1].strip()
            + b"</env:Body></env:Envelope>"
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=(200, {"Content-Type": "application/soap+xml"}, soap_rej),
        ):
            inv_pt.action_spfe_validate_pre()
        self.assertTrue(inv_pt.spfe_last_error)

        ok_pt = SAMPLE_SEND_OK_DS % {b"inv_name": inv_pt.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ok_pt),
        ):
            inv_pt.action_spfe_send_invoice()
        with self.assertRaises(UserError):
            inv_pt.action_spfe_validate_pre()
        with self.assertRaises(UserError):
            inv_pt._send_spfe_batch(self.company)
        self.assertEqual(
            inv_pt.action_open_spfe_cancel_wizard()["res_model"],
            "l10n.es.spfe.cancel.wizard",
        )
        self.assertEqual(
            inv_pt.action_open_spfe_event_wizard()["res_model"],
            "l10n.es.spfe.event.wizard",
        )

        # Download by ID without DocumentStatus updates existing attachment
        ubl_pt = self.env["base.ubl"].spfe_generate_invoice_ubl_xml(inv_pt)
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response_multi(
                [("factura0.xml", ubl_pt)]
            ),
        ):
            inv_pt.action_spfe_download_by_id()

    def test_09_wizard_guards_sync_dedup_and_autopost_edges(self):
        """Cover event/cancel/sync wizard edge cases and manual bill deduplication."""
        # Cancel wizard on unsent invoice & missing DocumentStatus
        inv = self._create_spfe_invoice()
        inv.action_post()
        cwiz = self.env["l10n.es.spfe.cancel.wizard"].create(
            {"move_id": inv.id, "effective_date": "2026-10-26", "reason": "Test"}
        )
        with self.assertRaises(UserError):
            cwiz.action_confirm_cancel()

        # Event wizard customer role validations
        empty_ev = self.env["l10n.es.spfe.event.wizard"].new({})
        empty_ev._onchange_move_id_defaults()
        bill = self._create_spfe_invoice(
            move_type="in_invoice", ref="B-EV-01", partner_bank_id=False
        )
        bill.action_post()
        ev_bill = self.env["l10n.es.spfe.event.wizard"].create(
            {"move_id": bill.id, "response_code": "SETTLEMENT"}
        )
        ev_bill._onchange_move_id_defaults()
        self.assertEqual(ev_bill.response_code, "PAYMENT")
        ev_bill.response_code = "SETTLEMENT"
        with self.assertRaises(UserError):
            ev_bill.action_send_event()
        ev_bill.response_code = "PAYMENT"
        ev_bill.effective_date = False
        with self.assertRaises(UserError):
            ev_bill.action_send_event()
        ev_bill.effective_date = "2026-10-25"
        ev_bill.due_date = False
        with self.assertRaises(UserError):
            ev_bill.with_context(today="2026-10-26").action_send_event()
        ev_bill.response_code = "REJECTION"
        ev_bill.effective_date = "2026-10-19"
        with self.assertRaises(UserError):
            ev_bill.with_context(today="2026-10-26").action_send_event()
        # BR-RECHAZO-3 v0.2: same-day rejection (effective_date == invoice_date) valid
        ev_bill.effective_date = "2026-10-20"
        ev_bill.with_context(today="2026-10-26")._validate_event_inputs()
        ev_bill.effective_date = "2026-10-25"
        with (
            patch.object(
                type(self.env["l10n.es.spfe.soap"]),
                "_post_spfe_http",
                return_value=_build_mock_multipart_response_multi([]),
            ),
            self.assertRaises(UserError),
        ):
            ev_bill.with_context(today="2026-10-26").action_send_event()

        # Sync wizard: invalid dates, empty attachments, supplier query action,
        # and deduplication linking an existing manual vendor bill
        swiz_bad = self.env["l10n.es.spfe.sync.wizard"].create(
            {
                "company_id": self.company.id,
                "date_start": "2026-10-31",
                "date_end": "2026-10-01",
            }
        )
        with self.assertRaises(UserError):
            swiz_bad.action_sync_spfe_invoices()

        swiz_sup = self.env["l10n.es.spfe.sync.wizard"].create(
            {
                "company_id": self.company.id,
                "role": "AccountingSupplierParty",
                "date_filter": "IssueDate",
                "date_start": "2026-10-06",
                "date_end": "2026-10-31",
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response_multi([]),
        ):
            self.assertTrue(swiz_sup.action_sync_spfe_invoices())

        ds_sup = SAMPLE_SEND_OK_DS % {b"inv_name": inv.name.encode()}
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_sup),
        ):
            act_sub = swiz_sup.action_sync_spfe_invoices()
        self.assertEqual(act_sub["res_model"], "l10n.es.spfe.submission")

        # Existing manual vendor bill is linked instead of duplicated on sync
        ubl_bill = (
            self.env["base.ubl"]
            .spfe_generate_invoice_ubl_xml(inv)
            .replace(inv.name.encode(), b"B-EV-01")
            .replace(b"B12345674", b"A12345674")
            .replace(b"Acysos SPFE Test S.L.", b"Cliente Nacional S.A.")
        )
        q_dedup = SAMPLE_SEND_OK_DS.replace(
            b"LOCGENV1:O:TESTLOCATOR123==", b"LOCGENV1:C:DEDUPLOC01=="
        ).replace(b"B12345674", b"A12345674") % {b"inv_name": b"B-EV-01"}
        swiz_in = self.env["l10n.es.spfe.sync.wizard"].create(
            {
                "company_id": self.company.id,
                "role": "AccountingCustomerParty",
                "date_start": "2026-10-06",
                "date_end": "2026-10-31",
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            side_effect=[
                _build_mock_multipart_response(q_dedup),
                _build_mock_multipart_response_multi([("factura1.xml", ubl_bill)]),
            ],
        ):
            swiz_in.action_sync_spfe_invoices()
        self.assertEqual(bill.spfe_locator, "LOCGENV1:C:DEDUPLOC01==")

    def test_10_spfe_v02_anexo_ii_rate_limits_and_rules_url(self):
        """Test SPFE v0.2 Anexo II rules, query rate limits, 8030/8052 & SPFEVALI."""
        # 1. SPFEVALI active validation rules URL action
        rules_act = self.company.action_open_spfe_validation_rules()
        self.assertEqual(rules_act["type"], "ir.actions.act_url")
        self.assertIn("IDETAB=SPFEVALI", rules_act["url"])

        # 2. BR-PAGO-8 / BR-COBRO-5 / BR-IMPAGO-5: negative BT-115 refunds
        neg_out = self._create_spfe_invoice(
            move_type="out_refund", spfe_state="sent", spfe_refund_mode="I"
        )
        neg_out.action_post()
        self.assertTrue(neg_out._has_spfe_negative_payable())
        self.assertFalse(neg_out._get_pending_spfe_payment_action())
        ev_neg_out = self.env["l10n.es.spfe.event.wizard"].create(
            {
                "move_id": neg_out.id,
                "response_code": "SETTLEMENT",
                "effective_date": "2026-10-25",
            }
        )
        with self.assertRaises(UserError):
            ev_neg_out.with_context(today="2026-10-26")._validate_event_inputs()

        neg_in = self._create_spfe_invoice(
            move_type="in_refund",
            ref="NEG-SUP-01",
            spfe_state="sent",
            partner_bank_id=False,
        )
        neg_in.action_post()
        ev_neg_in = self.env["l10n.es.spfe.event.wizard"].create(
            {"move_id": neg_in.id, "response_code": "PAYMENT"}
        )
        ev_neg_in._onchange_move_id_defaults()
        self.assertEqual(ev_neg_in.response_code, "REJECTION")

        # 3. BR-PAGO-9 / BR-COBRO-6 / BR-IMPAGO-6 & BR-PAGO-5 / BR-PAGO-6
        bill_ok = self._create_spfe_invoice(
            move_type="in_invoice", ref="POS-SUP-01", partner_bank_id=False
        )
        bill_ok.action_post()
        ev_alt = self.env["l10n.es.spfe.event.wizard"].create(
            {
                "move_id": bill_ok.id,
                "response_code": "PAYMENT",
                "effective_date": "2026-10-25",
                "due_date": "2026-11-20",
                "shipment_date": "2026-10-21",
                "reception_date": "2026-10-22",
            }
        )
        with self.assertRaises(UserError):
            ev_alt.with_context(today="2026-10-26")._validate_event_inputs()
        ev_alt._onchange_shipment_date()
        self.assertFalse(ev_alt.reception_date)
        ev_alt.reception_date = "2026-10-22"
        ev_alt._onchange_reception_date()
        self.assertFalse(ev_alt.shipment_date)

        ev_alt.is_negative_invoice = True
        with self.assertRaises(UserError):
            ev_alt.with_context(today="2026-10-26")._validate_event_inputs()
        ev_alt.is_negative_invoice = False
        bill_ok.spfe_invoice_type = "384"
        ev_alt.is_corrected_invoice = True
        with self.assertRaises(UserError):
            ev_alt.with_context(today="2026-10-26")._validate_event_inputs()

        # 4. Sync wizard 8052 (>60 days IssueDate) & 8030 (cross-month RegistrationDate)
        SyncWiz = self.env["l10n.es.spfe.sync.wizard"]
        wiz_8052 = SyncWiz.create(
            {
                "company_id": self.company.id,
                "date_filter": "IssueDate",
                "date_start": "2026-10-01",
                "date_end": "2026-12-15",
            }
        )
        with self.assertRaises(UserError):
            wiz_8052.action_sync_spfe_invoices()

        wiz_8030 = SyncWiz.create(
            {
                "company_id": self.company.id,
                "date_filter": "RegistrationDate",
                "date_start": "2026-10-28",
                "date_end": "2026-11-02",
            }
        )
        with self.assertRaises(UserError):
            wiz_8030.action_sync_spfe_invoices()

        # Month rollover window in cron & 10-minute 4028 margin on today's timestamp
        sub_model = self.env["l10n.es.spfe.submission"]
        self.company.spfe_last_bill_sync_date = "2026-10-31"
        w_start, w_end, w_next = sub_model._compute_cron_bill_sync_window(
            self.company, neg_out.invoice_date.replace(month=11, day=1)
        )
        self.assertEqual((w_start.month, w_end.month, w_next.month), (10, 10, 11))

        today_wiz = SyncWiz.create(
            {
                "company_id": self.company.id,
                "date_filter": "RegistrationDate",
                "download_and_import_bills": True,
            }
        )
        self.assertTrue(today_wiz._get_registration_end_timestamp().endswith("Z"))

        # 5. Max 1 query per hour per company and role (CatalogoServicios v0.1.7)
        self.company.write(
            {
                "spfe_last_customer_query_dt": False,
                "spfe_last_supplier_query_dt": False,
            }
        )
        ds_ok = SAMPLE_SEND_OK_DS % {b"inv_name": neg_out.name.encode()}
        wiz_rate = SyncWiz.with_context(spfe_enforce_rate_limit=True).create(
            {
                "company_id": self.company.id,
                "role": "AccountingSupplierParty",
                "date_filter": "RegistrationDate",
                "date_start": "2026-10-06",
                "date_end": "2026-10-31",
            }
        )
        with patch.object(
            type(self.env["l10n.es.spfe.soap"]),
            "_post_spfe_http",
            return_value=_build_mock_multipart_response(ds_ok),
        ):
            wiz_rate.action_sync_spfe_invoices()
        self.assertTrue(self.company.spfe_last_supplier_query_dt)
        with self.assertRaises(UserError):
            wiz_rate.action_sync_spfe_invoices()

        # Cron skips silently when customer role was queried < 1h ago
        self.company._record_spfe_query_timestamp("AccountingCustomerParty")
        sub_model.with_context(
            spfe_enforce_rate_limit=True
        )._cron_download_company_bills(self.company)
