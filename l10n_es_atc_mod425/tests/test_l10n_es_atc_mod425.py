# Copyright 2025 Tecnativa - Carlos Lopez
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl


import logging
import os
import re
import shutil
import subprocess
import zipfile
from contextlib import contextmanager
from io import BytesIO
from typing import ClassVar
from unittest.mock import patch

import requests
from freezegun import freeze_time
from lxml import etree

from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tests import Form, tagged

from odoo.addons.l10n_es_aeat.tests.test_l10n_es_aeat_mod_base import (
    TestL10nEsAeatModBase,
)
from odoo.addons.l10n_es_atc.models import l10n_es_atc_report

_logger = logging.getLogger("atc.425")


@tagged("post_install", "-at_install")
class TestL10nEsAtcMod425Base(TestL10nEsAeatModBase):
    # Set 'debug' attribute to True to easy debug this test
    # Do not forget to include '--log-handler aeat:DEBUG' in Odoo command line
    debug = False
    # The keys carry the module of the chart template that defines the taxes:
    # without one, `_get_taxes` takes a key with capitals (igic_ISP7) for an
    # old tax code and looks for another XML-ID
    taxes_sale: ClassVar[dict] = {
        # tax code: (base, tax_amount)
        "l10n_es.account_tax_template_igic_r_3": (2000, 60),
        "l10n_es.account_tax_template_igic_r_3//neg": (-200, -6),
        "l10n_es.account_tax_template_igic_r_7": (2200, 154),
        "l10n_es.account_tax_template_igic_r_7//neg": (-220, -15.4),
        "l10n_es.account_tax_template_igic_r_9_5": (2400, 228),
        "l10n_es.account_tax_template_igic_r_9_5//neg": (-240, -22.8),
        "l10n_es.account_tax_template_igic_r_15": (2600, 390),
        "l10n_es.account_tax_template_igic_r_15//neg": (-260, -39),
        "l10n_es.account_tax_template_igic_r_20": (2800, 560),
        "l10n_es.account_tax_template_igic_r_20//neg": (-280, -56),
        "l10n_es.account_tax_template_igic_r_0": (1500, 0),
        "l10n_es.account_tax_template_igic_s_ISP0": (1600, 0),
        "l10n_es.account_tax_template_igic_ex_0": (1700, 0),
        "l10n_es.account_tax_template_igic_re_ex": (1800, 0),
        "l10n_es.account_tax_template_igic_cmino": (1900, 0),
    }
    taxes_purchase: ClassVar[dict] = {
        # tax code: (base, tax_amount)
        "l10n_es.account_tax_template_igic_p_ex": (100, 0),
        "l10n_es.account_tax_template_igic_sop_0": (200, 0),
        "l10n_es.account_tax_template_igic_sop_3": (300, 9),
        "l10n_es.account_tax_template_igic_sop_3//neg": (-30, -0.9),
        "l10n_es.account_tax_template_igic_sop_7": (400, 28),
        "l10n_es.account_tax_template_igic_sop_7//neg": (-40, -2.8),
        "l10n_es.account_tax_template_igic_sop_9_5": (500, 47.5),
        "l10n_es.account_tax_template_igic_sop_9_5//neg": (-50, -4.75),
        "l10n_es.account_tax_template_igic_sop_15": (600, 90),
        "l10n_es.account_tax_template_igic_sop_15//neg": (-60, -9),
        "l10n_es.account_tax_template_igic_sop_20": (700, 140),
        "l10n_es.account_tax_template_igic_sop_20//neg": (-70, -14),
        "l10n_es.account_tax_template_igic_sop_0_inv": (110, 0),
        "l10n_es.account_tax_template_igic_sop_3_inv": (120, 3.6),
        "l10n_es.account_tax_template_igic_sop_7_inv": (130, 9.1),
        "l10n_es.account_tax_template_igic_sop_9_5_inv": (140, 13.3),
        "l10n_es.account_tax_template_igic_sop_15_inv": (150, 22.5),
        "l10n_es.account_tax_template_igic_sop_20_inv": (160, 32),
        "l10n_es.account_tax_template_igic_sop_i_0": (210, 0),
        "l10n_es.account_tax_template_igic_sop_i_3": (220, 6.6),
        "l10n_es.account_tax_template_igic_sop_i_7": (230, 16.1),
        "l10n_es.account_tax_template_igic_sop_i_9_5": (240, 22.8),
        "l10n_es.account_tax_template_igic_sop_i_15": (250, 37.5),
        "l10n_es.account_tax_template_igic_sop_i_20": (260, 52),
        "l10n_es.account_tax_template_igic_sop_i_0_inv": (270, 0),
        "l10n_es.account_tax_template_igic_sop_i_3_inv": (280, 8.4),
        "l10n_es.account_tax_template_igic_sop_i_7_inv": (290, 20.3),
        "l10n_es.account_tax_template_igic_sop_i_9_5_inv": (310, 29.45),
        "l10n_es.account_tax_template_igic_sop_i_15_inv": (320, 48),
        "l10n_es.account_tax_template_igic_sop_i_20_inv": (330, 66),
        "l10n_es.account_tax_template_igic_ISP0": (340, 0),
        "l10n_es.account_tax_template_igic_ISP3": (350, 0),
        "l10n_es.account_tax_template_igic_ISP7": (360, 0),
        "l10n_es.account_tax_template_igic_ISP95": (370, 0),
        "l10n_es.account_tax_template_igic_ISP15": (380, 0),
        "l10n_es.account_tax_template_igic_ISP20": (390, 0),
        "l10n_es.account_tax_template_igic_p_re0": (410, 0),
        "l10n_es.account_tax_template_igic_p_re03": (420, 1.26),
        "l10n_es.account_tax_template_igic_p_re07": (430, 3.01),
        "l10n_es.account_tax_template_igic_p_re095": (440, 4.18),
        "l10n_es.account_tax_template_igic_p_re15": (450, 6.75),
        "l10n_es.account_tax_template_igic_p_re20": (460, 9.2),
    }
    taxes_result: ClassVar[dict] = {
        # IGIC Tipo cero - Base imponible 0%
        "1": (3 * 1500),  # account_tax_template_igic_r_0
        # IGIC Tipo cero - Cuota 0%
        "3": 0,  # account_tax_template_igic_r_0
        # IGIC Tipo reducido - Base imponible 3%
        "4": (3 * 2000) - 3 * 200,  # account_tax_template_igic_r_3
        # IGIC Tipo reducido - Cuota 3%
        "6": (3 * 60) - 3 * 6,  # account_tax_template_igic_r_3
        # IGIC Tipo general - Base imponible 7%
        "7": (3 * 2200) - 3 * 220,  # account_tax_template_igic_r_7
        # IGIC Tipo general - Cuota 7%
        "9": (3 * 154) - 3 * 15.4,  # account_tax_template_igic_r_7
        # IGIC Tipo incrementado - Base imponible 9,5%
        "10": (3 * 2400) - 3 * 240,  # account_tax_template_igic_r_9_5
        # IGIC Tipo incrementado - Cuota 9,5%
        "12": (3 * 228) - 3 * 22.8,  # account_tax_template_igic_r_9_5
        # IGIC Tipo incrementado - Base imponible 15%
        "13": (3 * 2600) - 3 * 260,  # account_tax_template_igic_r_15
        # IGIC Tipo incrementado - Cuota 15%
        "15": (3 * 390) - 3 * 39,  # account_tax_template_igic_r_15
        # IGIC Tipo especial - Base imponible 20%
        "16": (3 * 2800) - 3 * 280,  # account_tax_template_igic_r_20
        # IGIC Tipo especial - Cuota 20%
        "18": (3 * 560) - 3 * 56,  # account_tax_template_igic_r_20
        # Modificación bases y cuotas - Base imponible (Ventas). Supplier
        # refunds go to [88] and must not be accrued here
        "70": (
            (-1)
            * (
                (1500)  # account_tax_template_igic_r_0
                + (2000 - 200)  # account_tax_template_igic_r_3
                + (2200 - 220)  # account_tax_template_igic_r_7
                + (2400 - 240)  # account_tax_template_igic_r_9_5
                + (2600 - 260)  # account_tax_template_igic_r_15
                + (2800 - 280)  # account_tax_template_igic_r_20
            )
        ),
        # Modificación bases y cuotas - Cuota (Ventas). Supplier refunds go
        # to [89] and must not be accrued here
        "71": (
            (-1)
            * (
                (0)  # account_tax_template_igic_r_0
                + (60 - 6)  # account_tax_template_igic_r_3
                + (154 - 15.4)  # account_tax_template_igic_r_7
                + (228 - 22.8)  # account_tax_template_igic_r_9_5
                + (390 - 39)  # account_tax_template_igic_r_15
                + (560 - 56)  # account_tax_template_igic_r_20
            )
        ),
        # IGIC deducible en operaciones interiores bienes y servicios corrientes - Base
        "80": (
            (3 * 300 - 3 * 30)  # account_tax_template_igic_sop_3
            + (3 * 400 - 3 * 40)  # account_tax_template_igic_sop_7
            + (3 * 500 - 3 * 50)  # account_tax_template_igic_sop_9_5
            + (3 * 600 - 3 * 60)  # account_tax_template_igic_sop_15
            + (3 * 700 - 3 * 70)  # account_tax_template_igic_sop_20
            # account_tax_template_igic_ISP0
            + (3 * 340)
            # account_tax_template_igic_ISP3
            + (3 * 350)
            # account_tax_template_igic_ISP7
            + (3 * 360)
            # account_tax_template_igic_ISP95
            + (3 * 370)
            # account_tax_template_igic_ISP15
            + (3 * 380)
            # account_tax_template_igic_ISP20
            + (3 * 390)
            # account_tax_template_igic_p_re0
            + (3 * 410)
            # account_tax_template_igic_p_re03
            + (3 * 420)
            # account_tax_template_igic_p_re07
            + (3 * 430)
            # account_tax_template_igic_p_re095
            + (3 * 440)
            # account_tax_template_igic_p_re15
            + (3 * 450)
            # account_tax_template_igic_p_re20
            + (3 * 460)
        ),
        # IGIC deducible en operaciones interiores bienes y servicios corrientes - Cuota
        "81": (
            (3 * 9 - 3 * 0.9)  # account_tax_template_igic_sop_3
            + (3 * 28 - 3 * 2.8)  # account_tax_template_igic_sop_7
            + (3 * 47.5 - 3 * 4.75)  # account_tax_template_igic_sop_9_5
            + (3 * 90 - 3 * 9)  # account_tax_template_igic_sop_15
            + (3 * 140 - 3 * 14)  # account_tax_template_igic_sop_20
            # account_tax_template_igic_ISP3
            + (3 * 10.5)
            # account_tax_template_igic_ISP7
            + (3 * 25.2)
            # account_tax_template_igic_ISP95
            + (3 * 35.15)
            # account_tax_template_igic_ISP15
            + (3 * 57)
            # account_tax_template_igic_ISP20
            + (3 * 78)
            # account_tax_template_igic_p_re03
            + (3 * 1.26)
            # account_tax_template_igic_p_re07
            + (3 * 3.01)
            # account_tax_template_igic_p_re095
            + (3 * 4.18)
            # account_tax_template_igic_p_re15
            + (3 * 6.75)
            # account_tax_template_igic_p_re20
            + (3 * 9.2)
        ),
        # IGIC deducible en operaciones interiores bienes de inversión - Base
        "82": (
            # account_tax_template_igic_sop_0_inv
            (3 * 110)
            # account_tax_template_igic_sop_3_inv
            + (3 * 120)
            # account_tax_template_igic_sop_7_inv
            + (3 * 130)
            # account_tax_template_igic_sop_9_5_inv
            + (3 * 140)
            # account_tax_template_igic_sop_15_inv
            + (3 * 150)
            # account_tax_template_igic_sop_20_inv
            + (3 * 160)
        ),
        # IGIC deducible en operaciones interiores bienes de inversión - Cuota
        "83": (
            # account_tax_template_igic_sop_0_inv
            (3 * 0)
            # account_tax_template_igic_sop_3_inv
            + (3 * 3.6)
            # account_tax_template_igic_sop_7_inv
            + (3 * 9.1)
            # account_tax_template_igic_sop_9_5_inv
            + (3 * 13.3)
            # account_tax_template_igic_sop_15_inv
            + (3 * 22.5)
            # account_tax_template_igic_sop_20_inv
            + (3 * 32)
        ),
        # IGIC deducible por importaciones de bienes corrientes - Base
        "84": (
            # account_tax_template_igic_sop_i_0
            (3 * 210)
            # account_tax_template_igic_sop_i_3
            + (3 * 220)
            # account_tax_template_igic_sop_i_7
            + (3 * 230)
            # account_tax_template_igic_sop_i_9_5
            + (3 * 240)
            # account_tax_template_igic_sop_i_15
            + (3 * 250)
            # account_tax_template_igic_sop_i_20
            + (3 * 260)
        ),
        # IGIC deducible por importaciones de bienes corrientes - Cuota
        "85": (
            # account_tax_template_igic_sop_i_0
            (3 * 0)
            # account_tax_template_igic_sop_i_3
            + (3 * 6.6)
            # account_tax_template_igic_sop_i_7
            + (3 * 16.1)
            # account_tax_template_igic_sop_i_9_5
            + (3 * 22.8)
            # account_tax_template_igic_sop_i_15
            + (3 * 37.5)
            # account_tax_template_igic_sop_i_20
            + (3 * 52)
        ),
        # IGIC deducible por importaciones de bienes de inversión - Base
        "86": (
            # account_tax_template_igic_sop_i_0_inv
            (3 * 270)
            # account_tax_template_igic_sop_i_3_inv
            + (3 * 280)
            # account_tax_template_igic_sop_i_7_inv
            + (3 * 290)
            # account_tax_template_igic_sop_i_9_5_inv
            + (3 * 310)
            # account_tax_template_igic_sop_i_15_inv
            + (3 * 320)
            # account_tax_template_igic_sop_i_20_inv
            + (3 * 330)
        ),
        # IGIC deducible por importaciones de bienes de inversión - Cuota
        "87": (
            # account_tax_template_igic_sop_i_0_inv
            (3 * 0)
            # account_tax_template_igic_sop_i_3_inv
            + (3 * 8.4)
            # account_tax_template_igic_sop_i_7_inv
            + (3 * 20.3)
            # account_tax_template_igic_sop_i_9_5_inv
            + (3 * 29.45)
            # account_tax_template_igic_sop_i_15_inv
            + (3 * 48)
            # account_tax_template_igic_sop_i_20_inv
            + (3 * 66)
        ),
        # Rectificación de deducciones - Base
        "88": (
            # account_tax_template_igic_sop_0
            (-1)
            * (
                (200)
                # account_tax_template_igic_sop_3
                + (300 - 30)
                # account_tax_template_igic_sop_7
                + (400 - 40)
                # account_tax_template_igic_sop_9_5
                + (500 - 50)
                # account_tax_template_igic_sop_15
                + (600 - 60)
                # account_tax_template_igic_sop_20
                + (700 - 70)
                # account_tax_template_igic_sop_0_inv
                + (110)
                # account_tax_template_igic_sop_3_inv
                + (120)
                # account_tax_template_igic_sop_7_inv
                + (130)
                # account_tax_template_igic_sop_9_5_inv
                + (140)
                # account_tax_template_igic_sop_15_inv
                + (150)
                # account_tax_template_igic_sop_20_inv
                + (160)
                # account_tax_template_igic_ISP0 to igic_ISP20
                + (340 + 350 + 360 + 370 + 380 + 390)
                # account_tax_template_igic_sop_i_3 to igic_sop_i_20
                + (220 + 230 + 240 + 250 + 260)
                # account_tax_template_igic_sop_i_3_inv to igic_sop_i_20_inv
                + (280 + 290 + 310 + 320 + 330)
                # account_tax_template_igic_p_re0 to igic_p_re20
                + (410 + 420 + 430 + 440 + 450 + 460)
            )
        ),
        # Rectificación de deducciones - Cuota
        "89": (
            # account_tax_template_igic_sop_0
            (-1)
            * (
                (0)
                # account_tax_template_igic_sop_3
                + (9 - 0.9)
                # account_tax_template_igic_sop_7
                + (28 - 2.8)
                # account_tax_template_igic_sop_9_5
                + (47.5 - 4.75)
                # account_tax_template_igic_sop_15
                + (90 - 9)
                # account_tax_template_igic_sop_20
                + (140 - 14)
                # account_tax_template_igic_sop_0_inv
                + (0)
                # account_tax_template_igic_sop_3_inv
                + (3.6)
                # account_tax_template_igic_sop_7_inv
                + (9.1)
                # account_tax_template_igic_sop_9_5_inv
                + (13.3)
                # account_tax_template_igic_sop_15_inv
                + (22.5)
                # account_tax_template_igic_sop_20_inv
                + (32)
                # account_tax_template_igic_ISP3 to igic_ISP20
                + (10.5 + 25.2 + 35.15 + 57 + 78)
                # account_tax_template_igic_sop_i_3 to igic_sop_i_20
                + (6.6 + 16.1 + 22.8 + 37.5 + 52)
                # account_tax_template_igic_sop_i_3_inv to igic_sop_i_20_inv
                + (8.4 + 20.3 + 29.45 + 48 + 66)
                # account_tax_template_igic_p_re0 to igic_p_re20
                + (0 + 1.26 + 3.01 + 4.18 + 6.75 + 9.2)
            )
        ),
    }

    # The chart is the one of the base: 20.0 merged the Canary templates into
    # es_common, so es_pymes already carries the IGIC taxes this declaration
    # reads. Odoo core ships them archived and activates them (archiving the
    # IVA ones) when the company gets a Canary province, as a Canary user does.
    @classmethod
    def _chart_of_accounts_create(cls):
        res = super()._chart_of_accounts_create()
        cls.company.sudo().write(
            {
                "country_id": cls.env.ref("base.es").id,
                "state_id": cls.env.ref("base.state_es_gc").id,
            }
        )
        return res

    # The fixtures put taxes of every regime on the same invoice, which no
    # fiscal position of a Canary company allows (each one keeps only its own
    # taxes): the invoices are entered without one.
    @classmethod
    def _invoice_sale_create(cls, dt, extra_vals=None):
        return super()._invoice_sale_create(
            dt, dict(extra_vals or {}, fiscal_position_id=False)
        )

    @classmethod
    def _invoice_purchase_create(cls, dt, extra_vals=None):
        return super()._invoice_purchase_create(
            dt, dict(extra_vals or {}, fiscal_position_id=False)
        )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Create model
        cls.model425 = cls.env["l10n.es.atc.mod425.report"].create(
            {
                "name": "9990000000425",
                "company_id": cls.company.id,
                "company_vat": "123456789",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": 2026,
                "period_type": "0A",
                "date_start": "2026-01-01",
                "date_end": "2026-12-31",
                "journal_id": cls.journal_misc.id,
            }
        )
        # Cities and company data are administrator data, and the tests run as
        # the BaseCommon test user since 20.0
        cls.palmas_city = (
            cls.env["res.city"]
            .sudo()
            .create(
                {
                    "name": "Las Palmas de Gran Canaria",
                    "code": "35016",
                    "state_id": cls.env.ref("base.state_es_gc").id,
                    "country_id": cls.env.ref("base.es").id,
                }
            )
        )
        cls.palmas_zip = (
            cls.env["res.city.zip"]
            .sudo()
            .create(
                {
                    "name": "35001",
                    "city_id": cls.palmas_city.id,
                }
            )
        )

    @contextmanager
    def _atc_program(self):
        """Replace only the externals of the file generation: the download of
        the ATC program and the java process. The fake program writes the XML it
        receives as the declaration file, so the tests read what the ATC gets.
        Yields the arguments of each run and the jar java was given.
        """
        zip_content = BytesIO()
        with zipfile.ZipFile(zip_content, "w") as zip_file:
            zip_file.writestr("M425/lib/pa-mod425.jar", b"ATC program")
        response = requests.Response()
        response.status_code = 200
        response._content = zip_content.getvalue()
        runs = []

        def java(cmd, **kwargs):
            # The ATC program gets each value as a /<letter>:<value> argument
            run = {arg[1]: arg[3:] for arg in cmd if re.match(r"/[A-Z]:", arg)}
            with open(cmd[cmd.index("-cp") + 1], "rb") as jar_file:
                run["jar"] = jar_file.read()
            runs.append(run)
            extension = "dec" if run["S"] == "T" else "pdf"
            shutil.copy(run["E"], os.path.join(run["T"], f"{run['P']}.{extension}"))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        externals = l10n_es_atc_report
        with (
            patch.object(externals.requests, "head", return_value=response),
            patch.object(externals.requests, "get", return_value=response),
            patch.object(externals.subprocess, "run", side_effect=java),
        ):
            yield runs

    def _generated_files(self):
        return self.env["ir.attachment"].search(
            [
                ("res_model", "=", self.model425._name),
                ("res_id", "=", self.model425.id),
            ]
        )


class TestL10nEsAeatMod425(TestL10nEsAtcMod425Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Purchase invoices
        cls._invoice_purchase_create("2026-01-01")
        cls._invoice_purchase_create("2026-01-02")
        purchase = cls._invoice_purchase_create("2026-01-03")
        cls._invoice_refund(purchase, "2026-01-18")
        # Sale invoices
        cls._invoice_sale_create("2026-01-11")
        cls._invoice_sale_create("2026-01-12")
        sale = cls._invoice_sale_create("2026-01-13")
        cls._invoice_refund(sale, "2026-01-14")

    def _check_tax_lines(self):
        for field, result in iter(self.taxes_result.items()):
            _logger.debug(f"Checking tax line: {field}")
            lines = self.model425.tax_line_ids.filtered(
                lambda x, field=field: x.field_number == int(field)
            )
            self.assertAlmostEqual(
                sum(lines.mapped("amount")),
                result,
                2,
                f"Incorrect result in field {field}",
            )

    @classmethod
    def _accounts_search(cls):
        _logger.debug("Searching accounts")
        codes = {
            "472000",
            "473000",
            "477000",
            "475100",
            "475000",
            "600000",
            "700000",
            "430000",
            "410000",
            "475700",
            "477700",
        }
        for code in codes:
            cls.accounts[code] = cls.env["account.account"].search(
                [("company_ids", "in", cls.company.id), ("code", "=", code)]
            )
        return True

    def _set_f425_fields(self):
        company = self.model425.company_id.sudo()
        company.street = "Test street"
        self.model425.company_vat = "A58818501"
        company.atc_public_way = "CL"
        self.model425.main_activity_code = (
            "1"  # 1 - Actividades sujetas al Impuesto sobre Actividades Económicas
        )
        self.model425.main_activity_iae = (
            "1011"  # 1011 - EXPLOTACIÓN EXTENSIVA GANADO BOVINO
        )
        self.model425.main_regime_code = "1"  # 1 - Régimen ordinario
        self.model425.first_representative_name = "Primer Representante"
        self.model425.first_representative_vat = "B12345674"
        self.model425.first_representative_notary = "01"
        self.model425.first_representative_date = "2026-01-01"
        with Form(company) as company_form:
            company_form.zip_id = self.palmas_zip

    def test_model_425(self):
        _logger.debug("Calculate ATC 425 0A 2026")
        self.model425.button_calculate()
        self.assertEqual(self.model425.state, "calculated")
        # Fill manual fields
        if self.debug:
            self._print_tax_lines(self.model425.tax_line_ids)
        self._check_tax_lines()
        # Check result
        _logger.debug("Checking results")
        self.assertAlmostEqual(self.model425.casilla_74, 24600, 2)
        self.assertAlmostEqual(self.model425.casilla_79, 2505.60, 2)
        self.assertAlmostEqual(self.model425.casilla_94, 1801.90, 2)
        self.assertAlmostEqual(self.model425.casilla_95, 703.70, 2)
        self.assertAlmostEqual(self.model425.casilla_120, 24600, 2)
        self.assertAlmostEqual(self.model425.casilla_115, 703.70, 2)
        # Manual boxes entered after the calculation
        self.model425.casilla_90 = 10
        self.assertAlmostEqual(self.model425.casilla_113, 693.70, 2)
        self.assertAlmostEqual(self.model425.casilla_115, 693.70, 2)
        self.model425.casilla_72 = 100
        self.assertAlmostEqual(self.model425.casilla_74, 24500, 2)
        self.assertAlmostEqual(self.model425.casilla_120, 24500, 2)
        # Confirmed only with the data the ATC program needs
        with self.assertRaisesRegex(
            UserError, r".*Please set the Public Way in the company.*"
        ):
            self.model425.button_confirm()
        self._set_f425_fields()
        # [118] and [119] as the ATC program checks them
        self.model425.casilla_118 = 1
        with self.assertRaisesRegex(UserError, r"only apply when \[115\] minus"):
            self.model425.button_confirm()
        self.model425.casilla_116 = 800
        self.model425._atc_validate_fields()
        self.model425.casilla_119 = 1
        with self.assertRaisesRegex(UserError, r"can't be filled in together"):
            self.model425.button_confirm()
        self.model425.casilla_114 = 1000
        self.model425.casilla_118 = self.model425.casilla_119 = 0
        with self.assertRaisesRegex(UserError, r"\[115\] is negative"):
            self.model425.button_confirm()
        self.model425.casilla_114 = self.model425.casilla_116 = 0
        self.model425.button_confirm()
        self.assertEqual(self.model425.state, "done")
        self.model425.button_unpost()
        self.assertEqual(self.model425.state, "cancelled")
        self.model425.button_recover()
        self.assertEqual(self.model425.state, "draft")
        self.assertEqual(self.model425.calculation_date, False)
        self.model425.button_cancel()
        self.assertEqual(self.model425.state, "cancelled")

    @freeze_time("2027-01-15")
    def test_model_425_declaration_old_traveler_boxes(self):
        """The travelers boxes entered in a report before the ATC removed them
        do not change the total nor reach the file."""
        self.model425.write({"casilla_77": 100, "casilla_78": 7})
        self.model425.button_calculate()
        self.assertAlmostEqual(self.model425.casilla_79, 2505.60, 2)
        self._set_f425_fields()
        self.model425.button_confirm()
        with self._atc_program():
            self.model425.action_generar_mod425()
        dec_node = etree.fromstring(self._generated_files().raw.content)
        self.assertTrue(dec_node.xpath("//DEV"))
        self.assertFalse(dec_node.xpath("//CRV"))

    @freeze_time("2027-01-15")
    def test_model_425_declaration_dec(self):
        """The telematic file is the XML of the declaration run through the ATC
        program: accrued base 24600 (TBA 2460000) and quota 2505.60, deductible
        1801.90 and result 703.70, in cents.
        """
        self.model425.button_calculate()
        self._check_tax_lines()
        # check configuration
        with self.assertRaisesRegex(UserError, r".*The company .* has no street.*"):
            self.model425.action_generar_mod425()
        with self.assertRaisesRegex(UserError, r".*Please set the code in the city.*"):
            self.model425.action_generar_mod425()
        with self.assertRaisesRegex(
            UserError, r".*Please set the Public Way in the company.*"
        ):
            self.model425.action_generar_mod425()
        self._set_f425_fields()
        self.assertEqual(self.model425.output_type, "T")
        # The file to file is generated from the confirmed declaration
        with self.assertRaisesRegex(UserError, "Confirm the declaration"):
            self.model425.action_generar_mod425()
        self.model425.button_confirm()
        with self._atc_program() as runs:
            action = self.model425.action_generar_mod425()
        self.assertEqual(runs[0]["S"], "T")
        self.assertEqual(runs[0]["jar"], b"ATC program")
        generated = self._generated_files()
        self.assertEqual(generated.name, "modelo425.dec")
        self.assertEqual(action["type"], "ir.actions.act_url")
        self.assertEqual(action["url"], f"/web/content/{generated.id}?download=true")
        dec_node = etree.fromstring(generated.raw.content)
        self.assertEqual(dec_node.tag, "DEC")
        self.assertEqual(dec_node.attrib["MOD"], "425")
        self.assertEqual(dec_node.attrib["ANY"], "2026")
        self.assertEqual(dec_node.attrib["PER"], "0A")
        act_node = dec_node.xpath("//EST/ACT")
        self.assertEqual(len(act_node), 1)
        act_node = act_node[0]
        self.assertEqual(act_node.attrib["CLA"], "1")
        self.assertEqual(act_node.attrib["EPI"], "1011")
        self.assertEqual(act_node.attrib["REG"], "1")
        rep_node = dec_node.xpath("//REP")
        self.assertEqual(len(rep_node), 1)
        rep_node = rep_node[0]
        self.assertEqual(rep_node.attrib["TIP"], "PJ")
        self.assertEqual(rep_node.attrib["NOT"], "01")
        self.assertEqual(rep_node.attrib["FPO"], "01/01/2026")
        person_node = rep_node.xpath("//OTP/PER")
        self.assertEqual(len(person_node), 1)
        person_node = person_node[0]
        self.assertEqual(person_node.attrib["NIF"], "B12345674")
        self.assertEqual(person_node.attrib["NRS"], "Primer Representante".upper())
        otp_node = dec_node.xpath("//IDE/OTP")
        self.assertEqual(len(otp_node), 1)
        otp_node = otp_node[0]
        self.assertEqual(otp_node.attrib["NIF"], "A58818501")
        self.assertEqual(otp_node.attrib["PAI"], "ES")
        igi_dev_node = dec_node.xpath("//REG//DEV")
        self.assertEqual(len(igi_dev_node), 1)
        self.assertEqual(igi_dev_node[0].attrib["TBA"], "2460000")
        self.assertEqual(igi_dev_node[0].attrib["TCU"], "250560")
        mbc_node = igi_dev_node[0].xpath("MBC")
        self.assertEqual(len(mbc_node), 1)
        self.assertEqual(mbc_node[0].attrib["BAS"], "-1230000")
        self.assertEqual(mbc_node[0].attrib["CUO"], "-125280")
        igi_ded_node = dec_node.xpath("//REG//DED")
        self.assertEqual(len(igi_ded_node), 1)
        self.assertEqual(igi_ded_node[0].attrib["TOT"], "180190")
        liq_node = dec_node.xpath("//LIQ")
        self.assertEqual(len(liq_node), 1)
        self.assertEqual(liq_node[0].attrib["SUT"], "70370")
        self.assertEqual(liq_node[0].attrib["RLI"], "70370")
        res_node = dec_node.xpath("//OPE")
        self.assertEqual(len(res_node), 1)
        self.assertEqual(res_node[0].attrib["TOT"], "2460000")

    @freeze_time("2027-01-15")
    def test_model_425_substitutive_declaration(self):
        """A substitutive annual summary carries the SUS mark and the number of
        the declaration it replaces, the attributes of the schema of the 425,
        which has no complementary declaration."""
        report_form = Form(self.model425)
        report_form.statement_type = "S"
        report_form.previous_number = "4250000000001"
        report_form.save()
        self.model425.button_calculate()
        self._set_f425_fields()
        self.model425.button_confirm()
        with self._atc_program():
            self.model425.action_generar_mod425()
        dec_node = etree.fromstring(self._generated_files().raw.content)
        self.assertEqual(dec_node.attrib["SUS"], "X")
        self.assertEqual(dec_node.attrib["NJA"], "4250000000001")
        self.assertNotIn("COM", dec_node.attrib)

    @freeze_time("2027-01-15")
    def test_model_425_declaration_pdf(self):
        """A draft is a PDF made by the same program with output type B."""
        self.model425.button_calculate()
        self._set_f425_fields()
        self.model425.output_type = "B"
        with self._atc_program() as runs:
            self.model425.action_generar_mod425()
        self.assertEqual(runs[0]["S"], "B")
        self.assertEqual(self._generated_files().name, "modelo425.pdf")


@tagged("post_install", "-at_install")
class TestL10nEsAtcMod425Map(TestL10nEsAtcMod425Base):
    """The map follows the tags of the model 420 boxes that Odoo core puts on
    the IGIC taxes, so a tax that Odoo core adds or moves is caught here. The
    annual summary keeps the boxes 1 to 18 of the 420 and renumbers the rest."""

    # 420 box: 425 box. The reverse charge output IGIC (19, 20) is entered by
    # hand in the boxes 75 and 76
    boxes = {
        **{box: box for box in range(1, 19)},
        19: False,
        20: False,
        21: 70,
        22: 71,
        **{box: box + 54 for box in range(26, 36)},
    }

    def test_map_follows_the_core_tags(self):
        self.model425.button_calculate()
        map_lines = self.model425.tax_line_ids.map_line_id
        taxes = (
            self.env["account.tax"]
            .with_context(active_test=False)
            .search([("company_id", "=", self.company.id)])
        )
        missing = []

        def check(tax, document, tags):
            for tag in tags:
                box = re.search(r"mod420\[(\d+)\]", tag.name)
                if not box:
                    continue
                box = self.boxes[int(box[1])]
                if box and not map_lines.filtered(
                    lambda line, box=box: (
                        line.field_number == box
                        and line.move_type in (document, "all")
                        and tax in line.get_taxes_for_company(self.company)
                    )
                ):
                    missing.append(f"{tax.name} {document} [{box}]")

        for tax in taxes:
            for document, field in (
                ("regular", "invoice_repartition_line_ids"),
                ("refund", "refund_repartition_line_ids"),
            ):
                check(tax, document, tax[field].tag_ids)
                # The base line of a group (the imports of a customs
                # declaration) has the group in its taxes, not its children
                if tax.amount_type == "group":
                    check(
                        tax,
                        document,
                        tax.children_tax_ids[field]
                        .filtered(lambda line: line.repartition_type == "base")
                        .tag_ids,
                    )
        self.assertFalse(missing)

    def test_model_425_reduced_rate_5(self):
        """Sales and purchases at the 5 % reduced rate are in the summary."""
        for xmlid, create in (
            ("igic_r_5", self._invoice_sale_create),
            ("igic_sop_5", self._invoice_purchase_create),
        ):
            create(
                "2026-02-10",
                {
                    "invoice_line_ids": [
                        Command.create(
                            {
                                "name": xmlid,
                                "account_id": self.accounts[
                                    "700000" if xmlid.startswith("igic_r") else "600000"
                                ].id,
                                "price_unit": 1000,
                                "tax_ids": self._get_taxes(
                                    f"l10n_es.account_tax_template_{xmlid}"
                                ).ids,
                            }
                        )
                    ]
                },
            )
        self.model425.button_calculate()
        boxes = {
            box: sum(
                self.model425.tax_line_ids.filtered(
                    lambda x, box=box: x.field_number == box
                ).mapped("amount")
            )
            for box in (4, 6, 80, 81)
        }
        self.assertEqual(boxes, {4: 1000, 6: 50, 80: 1000, 81: 50})
        self.assertAlmostEqual(self.model425.casilla_74, 1000, 2)
        self.assertAlmostEqual(self.model425.casilla_79, 50, 2)
