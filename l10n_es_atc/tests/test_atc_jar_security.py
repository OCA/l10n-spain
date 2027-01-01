# Copyright 2026 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import hashlib
import io
import zipfile
from unittest import mock

from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.l10n_es_atc.models import l10n_es_atc_report
from odoo.addons.l10n_es_atc.models.l10n_es_atc_report import ATC_JAR_URL

JAR_FILENAME = "test-atc.jar"


@tagged("post_install", "-at_install")
class TestAtcJarSecurity(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ATC_JAR_URL["999"] = "https://atc.example/test.zip"
        cls.addClassCleanup(ATC_JAR_URL.pop, "999", None)
        # Test the abstract model as a report of a fake model number
        cls.report = cls.env["l10n.es.atc.report"]
        cls.startClassPatcher(
            mock.patch.object(type(cls.report), "_aeat_number", "999")
        )

    def _get_jar(self, official=b"official jar"):
        """Get the JAR with the official download mocked."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zip_file:
            zip_file.writestr(f"dist/{JAR_FILENAME}", official)
        with mock.patch.object(l10n_es_atc_report, "requests") as requests:
            requests.get.return_value.content = buf.getvalue()
            requests.head.return_value.headers = {}
            jar = self.report._get_or_download_atc_jar(JAR_FILENAME)
        return jar, requests.get

    def test_jar_hash_verified(self):
        # A JAR planted with the expected name is discarded: with no trusted
        # hash stored, the official one is downloaded and its hash saved
        planted = self.env["ir.attachment"].create(
            {
                "name": JAR_FILENAME,
                "raw": b"planted jar",
                "res_model": self.report._name,
                "res_id": 0,
            }
        )
        jar, get = self._get_jar()
        get.assert_called_once()
        self.assertFalse(planted.exists())
        self.assertEqual(jar.raw, b"official jar")
        self.assertEqual(
            self.env["ir.config_parameter"].get_param(
                f"l10n_es_atc.jar_sha256.{JAR_FILENAME}"
            ),
            hashlib.sha256(b"official jar").hexdigest(),
        )
        # A tampered cached JAR no longer matches the hash: re-downloaded
        jar.raw = b"tampered jar"
        jar, get = self._get_jar()
        get.assert_called_once()
        self.assertEqual(jar.raw, b"official jar")

    def test_make_cmd_without_shell(self):
        self.env["ir.config_parameter"].set_param(
            "l10n_es_atc.java_parameters", "-Xmx64M; touch /tmp/atc"
        )
        jar, _get = self._get_jar()
        keys = ["xml_path", "errores_path", "control_path"]
        dir_paths = dict.fromkeys(keys + ["resultado_path", "servicio_path"], "/tmp")
        with mock.patch.object(l10n_es_atc_report, "requests") as requests:
            requests.head.return_value.headers = {}
            cmd = self.report._atc_make_cmd(dir_paths, "m999", JAR_FILENAME, "Main")
        # Each token is a separate argument, so no shell command is injected
        jar_path = jar._full_path(jar.store_fname)
        self.assertEqual(
            cmd[:6], ["java", "-Xmx64M;", "touch", "/tmp/atc", "-cp", jar_path]
        )
        # The second input file is passed as its own /A: argument, on request
        additional = self.report._atc_make_tmp_dir("m999")["additional_path"]
        self.assertTrue(additional.endswith("_adicional.txt"))
        cmd_with_additional = self.report._atc_make_cmd(
            dir_paths, "m999", JAR_FILENAME, "Main", additional_path=additional
        )
        self.assertIn(f"/A:{additional}", cmd_with_additional)
        self.assertFalse(any(arg.startswith("/A:") for arg in cmd))
