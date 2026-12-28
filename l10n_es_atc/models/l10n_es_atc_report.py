# Copyright 2025 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import contextlib
import hashlib
import logging
import os
import shlex
import subprocess
import tempfile
import zipfile
from email.utils import parsedate_to_datetime
from io import BytesIO

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero, float_round

_logger = logging.getLogger(__name__)

# The URL to download the file
# this should be inherited in the module that uses this model
# the key is the ATC model number
# the value is the URL to download the file
# Example:
# from odoo.addons.l10n_es_atc.models.l10n_es_atc_report import ATC_JAR_URL
# ATC_JAR_URL["420"] = "https://example.com/atc_420.zip"
ATC_JAR_URL = {}


class L10nEsAtcReport(models.AbstractModel):
    _inherit = "l10n.es.aeat.report.tax.mapping"
    _name = "l10n.es.atc.report"
    _description = "ATC Report"

    output_type = fields.Selection(
        selection=[
            ("B", "Imprimir Borrador"),
            ("I", "Imprimir autoliquidación final"),
            ("T", "Presentación telemática"),
        ],
        string="Tipo de salida",
        default="T",
    )

    @api.model
    def _get_sequence_code(self):
        # override the sequence name to atc
        return f"atc{self._aeat_number}-sequence"

    @api.model
    def _prepare_aeat_sequence_vals(self, sequence, aeat_num, company):
        values = super()._prepare_aeat_sequence_vals(sequence, aeat_num, company)
        # change the sequence code for ATC
        values["code"] = "atc.sequence.type"
        return values

    def _register_hook(self, companies=None):
        # This AbstractModel must be inherited by other models
        # and must not define the _aeat_number attribute.
        # Therefore, skip this check in this case.
        if self._name != "l10n.es.atc.report":
            return super()._register_hook(companies=companies)

    def _atc_get_messages(self):
        """
        Get the messages to display to the user in case of errors.
        :return: list of messages
        :rtype: list
        """
        messages = []
        partner_company = self.company_id.partner_id
        if not partner_company.street:
            messages.append(
                self.env._("- The company %s has no street", partner_company.name)
            )
        if not partner_company.zip:
            messages.append(
                self.env._("- The company %s has no zip code", partner_company.name)
            )
        return messages

    def _atc_validate_fields(self):
        """
        Validate the fields to be used in the declaration.
        """
        messages = self._atc_get_messages()
        if messages:
            raise UserError(
                self.env._(
                    "Please fix the following errors:\n%(errors)s",
                    errors="\n".join(messages),
                )
            )

    def button_confirm(self):
        """Check the data of the declaration, as when generating its file."""
        for report in self:
            report._atc_validate_fields()
        return super().button_confirm()

    def button_modelo_sobre(self):
        """Envelope of the ATC for the filing on paper, the same for the
        declarations of every model."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": "/l10n_es_atc/static/src/pdf/caratula_sobre.pdf",
            "target": "self",
        }

    def _atc_get_country_state_code(self, country_state):
        codigo_provincia = self.SPANISH_STATES.get(country_state.code)
        if not codigo_provincia:
            raise UserError(
                self.env._(
                    "The state code is not mapped for state: %s", country_state.code
                )
            )
        return codigo_provincia

    def _atc_run_cmd(self, report_name, filename, jar_filename, main_class):
        """
        Run the command to generate the report
        :param report_name: name of the report to generate
        :param filename: name of the file to generate without extension
        :param jar_filename: jar file name
        :param main_class: main class
        :return: browse_record(ir.attachment)

        The XML is rendered with ``_render_qweb_xml``, added by the OCA module
        ``report_xml``: every declaration module that calls this method must
        depend on it.
        """
        if self.output_type != "B" and self.state not in ("done", "posted"):
            raise UserError(
                self.env._(
                    "Confirm the declaration before generating its final version "
                    "or its file for the telematic filing: before that, only the "
                    "draft can be printed."
                )
            )
        xml_data = self.env["ir.actions.report"]._render_qweb_xml(
            report_name, self.ids
        )[0]
        dir_paths = self._atc_make_tmp_dir(filename)
        with open(dir_paths["xml_path"], "w", encoding="iso-8859-1") as f:
            f.write(xml_data.decode("iso-8859-1"))
        full_filename = (
            f"{filename}.dec" if self.output_type == "T" else f"{filename}.pdf"
        )
        cmd = self._atc_make_cmd(dir_paths, filename, jar_filename, main_class)
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300, check=False
            )
            if result.returncode != 0:
                raise UserError(
                    self.env._(
                        "Error al generar el modelo:\n"
                        "Código de salida: %(returncode)s\n"
                        "STDOUT:\n%(stdout)s\n"
                        "STDERR:\n%(stderr)s",
                        returncode=result.returncode,
                        stdout=result.stdout,
                        stderr=result.stderr,
                    )
                )
        except Exception as e:
            raise UserError(
                self.env._(
                    "Excepción durante la ejecución del comando:\n%(error)s", error=e
                )
            ) from e
        # check if there are errors
        if os.path.exists(dir_paths["errores_path"]):
            errores = ""
            with open(dir_paths["errores_path"], encoding="iso-8859-1") as f:
                errores = f.read()
            if errores:
                raise UserError(
                    self.env._(
                        "No se pudo generar el archivo. Errores encontrados:\n %s",
                        errores,
                    )
                )
        file_content = self._atc_get_report_data(dir_paths, full_filename)
        return self._atc_save_report(file_content, full_filename)

    def _atc_make_tmp_dir(self, file_name):
        """
        Create a temporary directory to store the files
        :param file_name: name of the file to create witout extension
        :return: dict with the paths of the files
        :rtype: dict
        """
        TMP_DIR = tempfile.mkdtemp()
        xml_path = os.path.join(TMP_DIR, f"{file_name}.xml")
        errores_path = os.path.join(TMP_DIR, "FICH_ERRORES.txt")
        control_path = os.path.join(TMP_DIR, "FICH_CONTROL.txt")
        resultado_path = os.path.join(TMP_DIR, "Resultado")
        servicio_path = os.path.join(TMP_DIR, "Servicio")
        os.makedirs(resultado_path, exist_ok=True)
        os.makedirs(servicio_path, exist_ok=True)
        return {
            "xml_path": xml_path,
            "errores_path": errores_path,
            "control_path": control_path,
            "resultado_path": resultado_path,
            "servicio_path": servicio_path,
        }

    def _atc_make_cmd(self, dir_paths, filename, jar_filename, main_class):
        """
        Make the command to run the java program
        :param dir_paths: dict with the paths of the files
        :param filename: name of the file to generate without extension
        :param jar_filename: jar file name
        :param main_class: main class the jar file
        :return: list with the command to run
        """
        irc_param = self.env["ir.config_parameter"].sudo()
        java_param = irc_param.get_str("l10n_es_atc.java_parameters")
        xml_path = dir_paths["xml_path"]
        errores_path = dir_paths["errores_path"]
        control_path = dir_paths["control_path"]
        resultado_path = dir_paths["resultado_path"]
        servicio_path = dir_paths["servicio_path"]
        jar_attachment = self._get_or_download_atc_jar(jar_filename)
        if jar_attachment.store_fname:
            jar_path = jar_attachment._full_path(jar_attachment.store_fname)
        else:
            # With the attachments stored in the database there is no file to
            # hand to java: write the jar next to the declaration files
            jar_path = os.path.join(os.path.dirname(xml_path), jar_filename)
            with open(jar_path, "wb") as jar_file:
                jar_file.write(jar_attachment.raw.content)
        # Build an argument list and run it without a shell (see _atc_run_cmd).
        # java_param is split into individual tokens so its value cannot inject
        # extra shell commands, and the paths are passed verbatim as arguments.
        cmd = [
            "java",
            *shlex.split(java_param or ""),
            "-cp",
            jar_path,
            main_class,
            f"/E:{xml_path}",
            f"/R:{errores_path}",
            f"/F:{control_path}",
            f"/S:{self.output_type}",
            f"/T:{resultado_path}",
            f"/P:{filename}",
            "/N:N",
            f"/W:{servicio_path}",
        ]
        return cmd

    def _atc_jar_sha256(self, content):
        """Return the SHA-256 hex digest of the given binary content."""
        return hashlib.sha256(content).hexdigest()

    def _atc_jar_sha256_param_key(self, jar_filename):
        """Config parameter key that stores the trusted hash of a JAR.

        Only members of ``base.group_system`` can read or write
        ``ir.config_parameter``, so this value cannot be tampered with by a
        regular user. It is written exclusively by this model right after a
        successful download from the official ATC URL.
        """
        return f"l10n_es_atc.jar_sha256.{jar_filename}"

    def _get_or_download_atc_jar(self, jar_filename, timeout=60):
        """
        Get the ATC jar file from the database or download it from the server.

        Security: a cached JAR is executed only when its content matches the
        trusted SHA-256 stored in ``ir.config_parameter``. When no trusted
        hash exists yet, every cached attachment is ignored and the JAR is
        re-downloaded from the official URL, so a JAR planted by a user (for
        example an ``ir.attachment`` with the expected name) is never run.

        :param timeout: max timeout for the request"""
        url = ATC_JAR_URL.get(self._aeat_number)
        if not url:
            raise UserError(
                self.env._(
                    "Please configure the JAR URL for %s "
                    "by inheriting the variable `ATC_JAR_URL`.",
                    self._aeat_number,
                )
            )
        irc_param = self.env["ir.config_parameter"].sudo()
        param_key = self._atc_jar_sha256_param_key(jar_filename)
        trusted_hash = irc_param.get_str(param_key)
        Attachment = self.env["ir.attachment"].sudo()
        attachment = None
        if trusted_hash:
            # Trust only a cached attachment whose content matches the hash
            # saved on the last official download. Any other same-named
            # attachment (e.g. one planted by a user) is discarded here.
            candidates = Attachment.search(
                [
                    ("name", "=", jar_filename),
                    ("res_model", "=", self._name),
                ]
            )
            attachment = candidates.filtered(
                lambda a: self._atc_jar_sha256(a.raw.content) == trusted_hash
            )[:1]
        if attachment:
            # Check if there's a newer version available using HEAD request
            try:
                response = requests.head(url, timeout=timeout)
                response.raise_for_status()
                last_modified_header = response.headers.get("last-modified")
                if last_modified_header:
                    server_date = parsedate_to_datetime(last_modified_header)
                    if server_date and server_date.replace(
                        tzinfo=None
                    ) > attachment.create_date.replace(tzinfo=None):
                        # Server version is newer, force re-download.
                        attachment = None

            except Exception as error:
                # If we can't check for updates,
                # log error but continue with existing attachment
                _logger.debug(
                    "Could not check for JAR updates from %s: %s",
                    url,
                    error,
                    exc_info=True,
                )
            if attachment:
                return attachment
        # No trusted hash, no matching cached JAR, or a newer version exists:
        # download a fresh copy from the official URL.
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
        except Exception as error:
            raise UserError(
                self.env._(
                    "Error downloading the jar file from: %(url)s\n%(error)s",
                    url=url,
                    error=error,
                )
            ) from error
        content = response.content
        if not content:
            raise UserError(
                self.env._(
                    "The HTTP response from %(url)s is empty (no content)", url=url
                )
            )
        jar_content = None
        with (
            contextlib.suppress(zipfile.BadZipFile),
            zipfile.ZipFile(BytesIO(content)) as zip_file,
        ):
            for file_name in zip_file.namelist():
                if file_name.endswith(jar_filename):
                    jar_content = zip_file.read(file_name)
                    break
        if not jar_content:
            raise UserError(
                self.env._(
                    "The jar file: %(jar_filename)s "
                    "is not present in the zip file downloaded from: %(url)s",
                    jar_filename=jar_filename,
                    url=url,
                )
            )
        # Save the jar file in the database and record its trusted hash.
        # Remove any previous cached copy (same name and res_model) so the
        # cache does not accumulate stale duplicates.
        Attachment.search(
            [("name", "=", jar_filename), ("res_model", "=", self._name)]
        ).unlink()
        attachment = Attachment.create(
            {
                "name": jar_filename,
                "raw": jar_content,
                # Scope the JAR to this model so finding and deleting old copies
                # never touches same-named attachments from elsewhere
                "res_model": self._name,
                "res_id": 0,
                "company_id": False,
            }
        )
        irc_param.set_str(param_key, self._atc_jar_sha256(jar_content))
        return attachment

    def _atc_get_report_data(self, dir_paths, file_name):
        """
        Get the report data from the file
        :param dir_paths: dict with the paths of the files
        :param file_name: name of the file to get
        :return: content of the file
        :rtype: str
        """
        resultado_path = dir_paths["resultado_path"]
        file_path = os.path.join(resultado_path, file_name)
        if not os.path.exists(file_path):
            raise UserError(
                self.env._(
                    "Declaracion no generada. Revisa si el XML es válido y "
                    "los parámetros correctos."
                )
            )
        file_content = ""
        with open(file_path, "rb") as f:
            file_content = f.read()
        return file_content

    def _atc_save_report(self, file_content, file_name):
        """
        Save the file in the database
        :param file_content: content of the file to save
        :param file_name: name of the file to save
        :return: browse_record(ir.attachment)
        """
        Attachment = self.env["ir.attachment"]
        attachment = Attachment.search(
            [
                ("name", "=", file_name),
                ("res_model", "=", self._name),
                ("res_id", "=", self.id),
            ],
            limit=1,
        )
        if attachment:
            attachment.write({"raw": file_content})
        else:
            attachment = Attachment.create(
                {
                    "name": file_name,
                    "type": "binary",
                    "raw": file_content,
                    "res_model": self._name,
                    "res_id": self.id,
                }
            )
        return attachment

    def _get_amount_by_fields(self, fields):
        report_data = []
        for field_base, field_amount in fields:
            line_vals = self._get_amount_by_field(field_base, field_amount)
            if float_is_zero(line_vals["base"], precision_digits=2):
                continue
            report_data.append(line_vals)
        return report_data

    def _get_amount_by_field(self, field_base, field_amount):
        """
        Get the amount by field base and field amount
        :param field_base: number of field to calculate the amount
        :param field_amount: number of field to calculate the amount
        :return: dict with base, amount and amount_by_tax
            amount_by_tax is a dict with the tax id as key
            and a dict with base, amount and percentage as value
            {
                tax_id: {
                    "base": base,
                    "amount": amount,
                    "percentage": percentage,
                }
            }
        :rtype: dict
        """
        base_tax_lines = self.tax_line_ids.filtered(
            lambda x: x.field_number == field_base
        )
        tax_lines = self.tax_line_ids.filtered(lambda x: x.field_number == field_amount)
        data_total = {
            "base": 0,
            "amount": 0,
            "amount_by_tax": {},
        }
        default_tax_data = {
            "base": 0,
            "amount": 0,
            "percentage": 0,
        }
        for base_tax in base_tax_lines:
            map_line = base_tax.map_line_id
            taxes = base_tax.move_line_ids.tax_ids
            for tax in taxes:
                base_aml = base_tax.move_line_ids.filtered(
                    lambda x, tax=tax: tax in x.tax_ids
                )
                base = map_line._get_amount_from_moves(base_aml)
                data_total["base"] += base
                data_total["amount_by_tax"].setdefault(tax, dict(default_tax_data))
                data_total["amount_by_tax"][tax]["base"] += self._amount_to_cents(base)
        for tax_line in tax_lines:
            map_line = tax_line.map_line_id
            taxes = tax_line.move_line_ids.tax_line_id
            for tax in taxes:
                tax_aml = tax_line.move_line_ids.filtered(
                    lambda x, tax=tax: x.tax_line_id == tax
                )
                amount = map_line._get_amount_from_moves(tax_aml)
                data_total["amount"] += amount
                data_total["amount_by_tax"].setdefault(tax, dict(default_tax_data))
                data_total["amount_by_tax"][tax]["amount"] += self._amount_to_cents(
                    amount
                )
                data_total["amount_by_tax"][tax]["percentage"] = self._amount_to_cents(
                    tax.amount
                )
        # format amount
        data_total.update(
            {
                "base": self._amount_to_cents(data_total["base"]),
                "amount": self._amount_to_cents(data_total["amount"]),
            }
        )
        return data_total

    def _amount_to_cents(self, amount):
        """Return the amount in cents (int) with 2-decimal rounding."""
        return int(float_round(amount * 100, 2))

    def _format_amount(self, amount):
        """Cents string with >= 2 digits for the ATC XML; False (omitted) for zero."""
        value = self._amount_to_cents(amount)
        if not value:
            return False
        sign = "-" if value < 0 else ""
        return f"{sign}{abs(value):02d}"
