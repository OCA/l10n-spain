# Copyright 2026 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import hashlib
import io
import zipfile
from unittest import mock

from odoo_test_helper import FakeModelLoader

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.l10n_es_atc.models import l10n_es_atc_report
from odoo.addons.l10n_es_atc.models.l10n_es_atc_report import (
    ATC_JAR_SHA256,
    ATC_JAR_URL,
)

JAR_FILENAME = "test-atc.jar"


@tagged("post_install", "-at_install")
class TestAtcJarSecurity(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # l10n.es.atc.report is abstract: test it through a concrete fake model
        cls.loader = FakeModelLoader(cls.env, cls.__module__)
        cls.loader.backup_registry()
        cls.addClassCleanup(cls.loader.restore_registry)
        from .models import L10nEsAtcTestReport

        cls.loader.update_registry((L10nEsAtcTestReport,))
        ATC_JAR_URL["999"] = "https://atc.example/test.zip"
        ATC_JAR_SHA256["999"] = hashlib.sha256(b"official jar").hexdigest()
        cls.addClassCleanup(ATC_JAR_URL.pop, "999", None)
        cls.addClassCleanup(ATC_JAR_SHA256.pop, "999", None)
        cls.report = cls.env["l10n.es.atc.test.report"]

    def _get_jar(self, official=b"official jar"):
        """Get the JAR with the official download mocked."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zip_file:
            zip_file.writestr(f"dist/{JAR_FILENAME}", official)
        with mock.patch.object(l10n_es_atc_report, "requests") as requests:
            requests.get.return_value.content = buf.getvalue()
            jar = self.report._get_or_download_atc_jar(JAR_FILENAME)
        return jar, requests.get

    def test_jar_hash_verified(self):
        # A JAR planted with the expected name is discarded and the official
        # one is downloaded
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
        # A tampered cached JAR no longer matches the hash: re-downloaded
        jar.raw = b"tampered jar"
        jar, get = self._get_jar()
        get.assert_called_once()
        self.assertEqual(jar.raw, b"official jar")
        # A file changed on the server is refused until an administrator
        # accepts its hash
        jar.unlink()
        new_hash = hashlib.sha256(b"new jar").hexdigest()
        with self.assertRaisesRegex(UserError, new_hash):
            self._get_jar(official=b"new jar")
        self.env["ir.config_parameter"].set_param(
            f"l10n_es_atc.jar_sha256.{JAR_FILENAME}", new_hash
        )
        self.assertEqual(self._get_jar(official=b"new jar")[0].raw, b"new jar")

    def test_make_cmd_without_shell(self):
        self.env["ir.config_parameter"].set_param(
            "l10n_es_atc.java_parameters", "-Xmx64M; touch /tmp/atc"
        )
        jar, _get = self._get_jar()
        keys = ["xml_path", "errores_path", "control_path"]
        dir_paths = dict.fromkeys(keys + ["resultado_path", "servicio_path"], "/tmp")
        cmd = self.report._atc_make_cmd(dir_paths, "m999", JAR_FILENAME, "Main")
        # Each token is a separate argument, so no shell command is injected
        jar_path = jar._full_path(jar.store_fname)
        self.assertEqual(
            cmd[:6], ["java", "-Xmx64M;", "touch", "/tmp/atc", "-cp", jar_path]
        )
