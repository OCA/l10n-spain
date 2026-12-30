# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
from pathlib import Path

from lxml import etree

from odoo import exceptions, fields, models
from odoo.fields import Domain

from ..models.mod200_accounting_map import SUBTOTAL_CHILDREN
from ..models.mod200_aeat_spec import XSD_PAGE_ELEMENTS


class L10nEsAeatMod200ExportXmlWizard(models.TransientModel):
    _name = "l10n.es.aeat.mod200.export.xml.wizard"
    _description = "Export Form 200 Financial Statements to AEAT XML (Sociedades WEB)"

    report_id = fields.Many2one(
        comodel_name="l10n.es.aeat.mod200.report",
        string="Form 200 Return",
        required=True,
        ondelete="cascade",
    )
    validate_xsd = fields.Boolean(
        string="Validate against official mod2002025.xsd schema",
        default=True,
    )
    name = fields.Char(string="Filename", readonly=True)
    data = fields.Binary(string="AEAT XML File", readonly=True)
    state = fields.Selection(
        selection=[("open", "Configure"), ("get", "Download")],
        default="open",
    )

    def _get_xsd_schema_path(self):
        return Path(__file__).resolve().parent.parent / "schemas" / "mod2002025.xsd"

    def _should_skip_dual_xsd_parent(self, page, box_code, box_map):
        """Skip dual-mode XSD parent tags when detailed child tags carry values."""
        key = (page, box_code)
        if key not in SUBTOTAL_CHILDREN:
            return False
        children = SUBTOTAL_CHILDREN[key]
        return any(abs(box_map.get(ch, 0.0)) >= 0.005 for ch in children)

    def _build_xml_bytes(self):
        self.ensure_one()
        report = self.report_id
        if not report.accounting_line_ids:
            raise exceptions.UserError(
                self.env._(
                    "You must calculate the return before exporting the accounting XML."
                )
            )

        box_map = report._get_accounting_box_map()
        root = etree.Element("MOD2002025")
        normal_el = etree.SubElement(root, "Normal")

        def build_section(parent_el, section_tag, pages):
            sec_el = etree.Element(section_tag)
            has_any_page = False
            for page in pages:
                page_el = etree.Element(f"Pagina{page}")
                has_any_val = False
                for xml_tag in XSD_PAGE_ELEMENTS[page]:
                    box_code = xml_tag[1:]
                    if self._should_skip_dual_xsd_parent(page, box_code, box_map):
                        continue
                    val = round(box_map.get((page, box_code), 0.0), 2)
                    if abs(val) >= 0.005:
                        item_el = etree.SubElement(page_el, xml_tag)
                        item_el.text = f"{val:.2f}"
                        has_any_val = True
                if has_any_val:
                    sec_el.append(page_el)
                    has_any_page = True
            if has_any_page:
                parent_el.append(sec_el)

        build_section(normal_el, "Balance", ["03", "04", "05", "06"])
        build_section(normal_el, "CuentaPyG", ["07", "08"])
        if report.ecpn_type != "0":
            ecpn_pages = ["09", "10", "11"] if report.ecpn_type == "1" else ["10", "11"]
            build_section(normal_el, "CambiosPN", ecpn_pages)

        if self.validate_xsd:
            schema_path = self._get_xsd_schema_path()
            schema_doc = etree.parse(str(schema_path))
            xml_schema = etree.XMLSchema(schema_doc)
            if not xml_schema.validate(root):
                err_lines = "\n".join(str(e) for e in xml_schema.error_log)
                raise exceptions.ValidationError(
                    self.env._(
                        "The generated XML failed validation against "
                        "mod2002025.xsd:\n%s",
                        err_lines,
                    )
                )

        # Emit single-line XML (lxml inserts a newline after the XML declaration)
        return (
            etree.tostring(
                root,
                encoding="ISO-8859-1",
                xml_declaration=True,
            )
            .replace(b"\r", b"")
            .replace(b"\n", b"")
        )

    def action_generate_xml(self):
        self.ensure_one()
        xml_bytes = self._build_xml_bytes()
        encoded = base64.encodebytes(xml_bytes)
        file_name = (
            f"{self.report_id.company_vat}_{self.report_id.year}_mod200_contable.xml"
        )

        Attachment = self.env["ir.attachment"]
        Attachment.search(
            Domain.AND(
                [
                    Domain("name", "=", file_name),
                    Domain("res_model", "=", self.report_id._name),
                    Domain("res_id", "=", self.report_id.id),
                ]
            )
        ).unlink()
        Attachment.create(
            {
                "name": file_name,
                "datas": encoded,
                "res_model": self.report_id._name,
                "res_id": self.report_id.id,
                "mimetype": "application/xml",
            }
        )
        self.write({"state": "get", "name": file_name, "data": encoded})
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Export AEAT Accounting XML (Sociedades WEB)"),
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }
