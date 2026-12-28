# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
import datetime
import logging
import re

from lxml import etree

from odoo import fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero, split_every

_logger = logging.getLogger(__name__)


class L10nEsSpfeSyncWizard(models.TransientModel):
    _name = "l10n.es.spfe.sync.wizard"
    _description = "Query and Download Invoices from AEAT SPFE"

    company_id = fields.Many2one(
        comodel_name="res.company",
        required=True,
        default=lambda self: self.env.company,
    )
    role = fields.Selection(
        selection=[
            ("AccountingCustomerParty", "Received Invoices (Customer / Recipient)"),
            ("AccountingSupplierParty", "Issued Invoices (Supplier / Issuer)"),
        ],
        required=True,
        default="AccountingCustomerParty",
    )
    date_filter = fields.Selection(
        selection=[
            ("IssueDate", "Invoice Issue Date"),
            ("RegistrationDate", "SPFE Registration Date"),
        ],
        string="Filter By",
        required=True,
        default="IssueDate",
    )
    date_start = fields.Date(
        string="Start Date",
        required=True,
        default=fields.Date.context_today,
    )
    date_end = fields.Date(
        string="End Date",
        required=True,
        default=fields.Date.context_today,
    )
    download_and_import_bills = fields.Boolean(
        string="Download UBL & Create Draft Vendor Bills",
        default=True,
        help="Automatically download UBL 2.5 XML via locator "
        "(DownloadInvoicesByLOCSOAP) and import missing vendor bills.",
    )

    def _validate_sync_date_range(self):
        if self.date_start > self.date_end:
            raise UserError(
                self.env._("Start Date must be earlier than or equal to End Date.")
            )
        if (
            self.date_filter == "IssueDate"
            and (self.date_end - self.date_start).days > 60
        ):
            raise UserError(
                self.env._(
                    "When filtering by Invoice Issue Date, the date range "
                    "cannot exceed 60 days (AEAT SPFE error 8052)."
                )
            )
        if self.date_filter == "RegistrationDate" and (
            (self.date_start.year, self.date_start.month)
            != (self.date_end.year, self.date_end.month)
        ):
            raise UserError(
                self.env._(
                    "When filtering by SPFE Registration Date, Start Date and "
                    "End Date must belong to the same month and year "
                    "(AEAT SPFE error 8030)."
                )
            )

    def _get_registration_end_timestamp(self):
        """Leave a 10-minute margin on today downloads to avoid AEAT 4028."""
        if self.download_and_import_bills:
            cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
                minutes=10
            )
            start_utc = datetime.datetime.combine(
                self.date_start, datetime.time.min, tzinfo=datetime.timezone.utc
            )
            if cutoff.date() == self.date_end and cutoff >= start_utc:
                return cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")
        return f"{self.date_end.isoformat()}T23:59:59Z"

    def action_sync_spfe_invoices(self):
        self.ensure_one()
        self._validate_sync_date_range()
        company = self.company_id
        company._check_spfe_query_rate_limit(self.role)
        _s, _t, comp_vat = company.partner_id._get_spfe_party_tax_info()
        comp_name = company.partner_id.commercial_partner_id.name

        all_items = []
        seq_id = False
        last_sub = False
        recorded_ts = False
        while True:
            props = [
                ("Role", self.role),
                ("InvoiceCompanyID", comp_vat),
                ("InvoiceRegistrationName", comp_name),
                ("DateFilter", self.date_filter),
            ]
            if self.date_filter == "IssueDate":
                props.extend(
                    [
                        ("IssueStartDate", self.date_start.isoformat()),
                        ("IssueEndDate", self.date_end.isoformat()),
                    ]
                )
            else:
                props.extend(
                    [
                        (
                            "RegistrationStartDate",
                            f"{self.date_start.isoformat()}T00:00:00Z",
                        ),
                        (
                            "RegistrationEndDate",
                            self._get_registration_end_timestamp(),
                        ),
                    ]
                )
            if seq_id:
                props.append(("SequenceID", seq_id))

            resp = self.env["l10n.es.spfe.soap"].call_ebms_service(
                company, "query_filter", message_properties=props
            )
            if not recorded_ts:
                company._record_spfe_query_timestamp(self.role)
                recorded_ts = True
            ds_bytes = next(iter(resp["attachments"].values()), None)
            if not ds_bytes:
                break
            st = self.env["base.ubl"].spfe_parse_document_status_xml(ds_bytes)
            last_sub = self.env["l10n.es.spfe.submission"].create(
                {
                    "company_id": company.id,
                    "operation_type": "query_filter",
                    "state": self.env[
                        "l10n.es.spfe.submission"
                    ]._map_response_code_to_state(st["response_code"]),
                    "message_id": resp["message_id"],
                    "response_id": st["id"],
                    "response_code": st["response_code"],
                    "response_description": st["description"],
                    "request_soap_xml": resp["request_soap_xml"].decode("utf-8"),
                    "response_xml": ds_bytes.decode("utf-8"),
                }
            )
            for item in st["items"]:
                self.env["l10n.es.spfe.submission.line"].create(
                    {
                        "submission_id": last_sub.id,
                        "invoice_number": item.get("id"),
                        "issuer_vat": item.get("issuer_vat"),
                        "status_code": item.get("status_code"),
                        "status_description": item.get("description"),
                        "spfe_locator": item.get("locator"),
                    }
                )
                all_items.append(item)
            if not st.get("sequence_id") or len(st["items"]) < 1000:
                break
            seq_id = st["sequence_id"]

        created_moves = self.env["account.move"]
        if (
            self.download_and_import_bills
            and self.role == "AccountingCustomerParty"
            and all_items
        ):
            created_moves = self._download_and_create_bills(company, all_items)

        if created_moves:
            return {
                "type": "ir.actions.act_window",
                "name": self.env._("Imported SPFE Vendor Bills"),
                "res_model": "account.move",
                "view_mode": "list,form",
                "domain": [("id", "in", created_moves.ids)],
            }
        if last_sub:
            return {
                "type": "ir.actions.act_window",
                "name": self.env._("SPFE Query Result"),
                "res_model": "l10n.es.spfe.submission",
                "res_id": last_sub.id,
                "view_mode": "form",
            }
        return True

    def _download_and_create_bills(self, company, items):
        locators_to_fetch = []
        loc_by_inv_key = {}
        loc_by_id = {}
        for item in items:
            loc = item.get("locator")
            if not loc:
                continue
            item_id = item.get("id")
            item_vat = (item.get("issuer_vat") or "").strip().upper()
            if item_id:
                loc_by_inv_key[(item_id, item_vat)] = loc
                loc_by_id[item_id] = loc
            existing = self.env["account.move"].search(
                [("company_id", "=", company.id), ("spfe_locator", "=", loc)],
                limit=1,
            )
            if not existing:
                locators_to_fetch.append(loc)

        created = self.env["account.move"]
        ubl_helper = self.env["base.ubl"]
        _nsmap, ns_braced = ubl_helper._ubl_get_nsmap_namespace("Invoice-2")
        ns = {k: v.strip("{}") for k, v in ns_braced.items()}
        for batch_locs in split_every(100, locators_to_fetch):
            dl_xml = ubl_helper.spfe_generate_download_by_loc_xml(batch_locs)
            resp = self.env["l10n.es.spfe.soap"].call_ebms_service(
                company,
                "download_loc",
                attachments=[("DescargarFacturaPorLOC.xml", dl_xml)],
                message_properties=[("Role", self.role)],
            )
            sub_vals = {
                "company_id": company.id,
                "operation_type": "download_loc",
                "state": "accepted",
                "message_id": resp["message_id"],
                "response_code": "200",
                "request_soap_xml": resp["request_soap_xml"].decode("utf-8"),
            }
            inv_attachments = []
            for att_xml in resp["attachments"].values():
                root = etree.fromstring(att_xml)
                local_name = etree.QName(root).localname
                if local_name == "DocumentStatus":
                    st = ubl_helper.spfe_parse_document_status_xml(att_xml)
                    sub_vals.update(
                        {
                            "state": self.env[
                                "l10n.es.spfe.submission"
                            ]._map_response_code_to_state(st["response_code"]),
                            "response_id": st["id"],
                            "response_code": st["response_code"],
                            "response_description": st["description"],
                            "response_xml": att_xml.decode("utf-8"),
                        }
                    )
                elif local_name == "Invoice":
                    inv_attachments.append((root, att_xml))
            if not sub_vals.get("response_description"):
                sub_vals["response_description"] = self.env._(
                    "Downloaded %(count)s UBL invoices.",
                    count=len(inv_attachments),
                )
            sub = self.env["l10n.es.spfe.submission"].create(sub_vals)
            for inv_root, inv_xml in inv_attachments:
                created |= self._import_single_spfe_ubl_bill(
                    company,
                    sub,
                    inv_root,
                    inv_xml,
                    ns,
                    loc_by_inv_key,
                    loc_by_id if len(locators_to_fetch) == 1 else {},
                )
        return created

    def _import_single_spfe_ubl_bill(
        self, company, sub, inv_root, inv_xml, ns, loc_by_inv_key, loc_by_id
    ):
        ubl_helper = self.env["base.ubl"]
        vals = ubl_helper.spfe_parse_invoice_ubl_to_move_vals(inv_xml, company)
        supp_vat = (
            ubl_helper._spfe_xpath_text(
                inv_root,
                "cac:AccountingSupplierParty/cac:Party/"
                "cac:PartyTaxScheme/cbc:CompanyID",
                ns,
            )
            or ""
        ).upper()
        loc = loc_by_inv_key.get((vals["ref"], supp_vat)) or loc_by_id.get(vals["ref"])
        bill = self.env["account.move"].search(
            [
                ("company_id", "=", company.id),
                ("move_type", "in", ("in_invoice", "in_refund")),
                ("commercial_partner_id", "=", vals["partner_id"]),
                ("ref", "=", vals["ref"]),
                ("spfe_locator", "=", False),
            ],
            limit=1,
        )
        is_new_bill = not bool(bill)
        if bill:
            bill.write({"spfe_state": "sent", "spfe_locator": loc})
        else:
            vals.update({"spfe_state": "sent", "spfe_locator": loc})
            bill = self.env["account.move"].with_company(company).create(vals)
        safe_ref = re.sub(r"[^A-Za-z0-9_.-]", "_", bill.ref or f"bill_{bill.id}")
        att = self.env["ir.attachment"].create(
            {
                "name": f"SPFE_IN_{safe_ref}.xml",
                "type": "binary",
                "datas": base64.b64encode(inv_xml),
                "mimetype": "application/xml",
                "res_model": "account.move",
                "res_id": bill.id,
            }
        )
        bill.spfe_ubl_attachment_id = att.id
        self.env["l10n.es.spfe.submission.line"].create(
            {
                "submission_id": sub.id,
                "move_id": bill.id,
                "invoice_number": bill.ref,
                "invoice_date": bill.invoice_date,
                "issuer_vat": supp_vat,
                "status_code": "200",
                "spfe_locator": loc,
                "payload_xml": inv_xml.decode("utf-8"),
            }
        )
        if is_new_bill:
            self._try_auto_post_spfe_bill(bill, company, inv_root, ns)
        return bill

    def _check_spfe_bill_auto_post_ready(self, bill, inv_root, ns):
        ubl_helper = self.env["base.ubl"]
        prod_lines = bill.invoice_line_ids.filtered(
            lambda ln: ln.display_type == "product"
        )
        if not prod_lines or any(not ln.account_id for ln in prod_lines):
            return self.env._("missing expense account on one or more lines")
        xml_lines = inv_root.xpath("cac:InvoiceLine", namespaces=ns)
        for idx, xml_ln in enumerate(xml_lines):
            pct = float(
                ubl_helper._spfe_xpath_text(
                    xml_ln, "cac:Item/cac:ClassifiedTaxCategory/cbc:Percent", ns
                )
                or "0"
            )
            if not float_is_zero(pct, precision_digits=2) and idx < len(prod_lines):
                vat_taxes = prod_lines[idx].tax_ids.filtered(
                    lambda t: not t.spfe_is_withholding
                )
                if not vat_taxes:
                    return self.env._(
                        "unmapped purchase VAT tax for rate %(pct)s%%", pct=pct
                    )
        tax_excl_txt = ubl_helper._spfe_xpath_text(
            inv_root, "cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", ns
        )
        if tax_excl_txt and bill.currency_id.compare_amounts(
            bill.amount_untaxed, abs(float(tax_excl_txt))
        ):
            return self.env._("untaxed amount does not match UBL TaxExclusiveAmount")
        payable_txt = ubl_helper._spfe_xpath_text(
            inv_root, "cac:LegalMonetaryTotal/cbc:PayableAmount", ns
        )
        prepaid_txt = ubl_helper._spfe_xpath_text(
            inv_root, "cac:LegalMonetaryTotal/cbc:PrepaidAmount", ns
        )
        expected_total = abs(float(payable_txt or "0") + float(prepaid_txt or "0"))
        if payable_txt is None or bill.currency_id.compare_amounts(
            bill.amount_total, expected_total
        ):
            return self.env._("total amount does not match UBL PayableAmount")
        return False

    def _try_auto_post_spfe_bill(self, bill, company, inv_root, ns):
        comm = bill.partner_id.with_company(company).commercial_partner_id
        if bill.state != "draft" or not comm.spfe_auto_post_bills:
            return False
        skip_reason = self._check_spfe_bill_auto_post_ready(bill, inv_root, ns)
        if not skip_reason:
            try:
                with self.env.cr.savepoint():
                    bill.action_post()
                return True
            except Exception as err:  # noqa: BLE001
                _logger.warning(
                    "SPFE auto-post skipped for bill %s: %s", bill.display_name, err
                )
                skip_reason = str(err)
        bill.message_post(
            body=self.env._(
                "SPFE automatic posting skipped (left in draft): %(reason)s.",
                reason=skip_reason,
            )
        )
        return False
