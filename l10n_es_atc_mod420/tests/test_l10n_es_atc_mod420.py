# Copyright 2023 Binhex - Nicolás Ramos
# Copyright 2024 Binhex - Christian Ramos
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl


import logging
import re
from datetime import datetime
from unittest.mock import patch

import requests
from freezegun import freeze_time
from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from odoo.addons.l10n_es_aeat.tests.test_l10n_es_aeat_mod_base import (
    TestL10nEsAeatModBase,
)

_logger = logging.getLogger("atc.420")


@tagged("post_install", "-at_install")
class TestL10nEsAtcMod420Base(TestL10nEsAeatModBase):
    # Set 'debug' attribute to True to easy debug this test
    # Do not forget to include '--log-handler atc:DEBUG' in Odoo command line
    debug = False
    taxes_sale = {
        # tax code: (base, tax_amount)
        "l10n_es_igic.account_tax_template_igic_r_3": (2000, 60),
        "l10n_es_igic.account_tax_template_igic_r_3//neg": (-200, -6),
        "l10n_es_igic.account_tax_template_igic_r_7": (2200, 154),
        "l10n_es_igic.account_tax_template_igic_r_7//neg": (-220, -15.4),
        "l10n_es_igic.account_tax_template_igic_r_9_5": (2400, 228),
        "l10n_es_igic.account_tax_template_igic_r_9_5//neg": (-240, -22.8),
        "l10n_es_igic.account_tax_template_igic_r_15": (2600, 390),
        "l10n_es_igic.account_tax_template_igic_r_15//neg": (-260, -39),
        "l10n_es_igic.account_tax_template_igic_r_20": (2800, 560),
        "l10n_es_igic.account_tax_template_igic_r_20//neg": (-280, -56),
        "l10n_es_igic.account_tax_template_igic_r_0": (1500, 0),
        "l10n_es_igic.account_tax_template_igic_s_ISP0": (1600, 0),
        "l10n_es_igic.account_tax_template_igic_ex_0": (1700, 0),
        "l10n_es_igic.account_tax_template_igic_re_ex": (1800, 0),
        "l10n_es_igic.account_tax_template_igic_cmino": (1900, 0),
    }
    taxes_purchase = {
        # tax code: (base, tax_amount)
        "l10n_es_igic.account_tax_template_igic_p_ex": (100, 0),
        "l10n_es_igic.account_tax_template_igic_sop_0": (200, 0),
        "l10n_es_igic.account_tax_template_igic_sop_3": (300, 9),
        "l10n_es_igic.account_tax_template_igic_sop_3//neg": (-30, -0.9),
        "l10n_es_igic.account_tax_template_igic_sop_7": (400, 28),
        "l10n_es_igic.account_tax_template_igic_sop_7//neg": (-40, -2.8),
        "l10n_es_igic.account_tax_template_igic_sop_9_5": (500, 47.5),
        "l10n_es_igic.account_tax_template_igic_sop_9_5//neg": (-50, -4.75),
        "l10n_es_igic.account_tax_template_igic_sop_15": (600, 90),
        "l10n_es_igic.account_tax_template_igic_sop_15//neg": (-60, -9),
        "l10n_es_igic.account_tax_template_igic_sop_20": (700, 140),
        "l10n_es_igic.account_tax_template_igic_sop_20//neg": (-70, -14),
        "l10n_es_igic.account_tax_template_igic_sop_0_inv": (110, 0),
        "l10n_es_igic.account_tax_template_igic_sop_3_inv": (120, 3.6),
        "l10n_es_igic.account_tax_template_igic_sop_7_inv": (130, 9.1),
        "l10n_es_igic.account_tax_template_igic_sop_9_5_inv": (140, 13.3),
        "l10n_es_igic.account_tax_template_igic_sop_15_inv": (150, 22.5),
        "l10n_es_igic.account_tax_template_igic_sop_20_inv": (160, 32),
        "l10n_es_igic.account_tax_template_igic_sop_i_0": (210, 0),
        "l10n_es_igic.account_tax_template_igic_sop_i_3": (220, 6.6),
        "l10n_es_igic.account_tax_template_igic_sop_i_7": (230, 16.1),
        "l10n_es_igic.account_tax_template_igic_sop_i_9_5": (240, 22.8),
        "l10n_es_igic.account_tax_template_igic_sop_i_15": (250, 37.5),
        "l10n_es_igic.account_tax_template_igic_sop_i_20": (260, 52),
        "l10n_es_igic.account_tax_template_igic_sop_i_0_inv": (270, 0),
        "l10n_es_igic.account_tax_template_igic_sop_i_3_inv": (280, 8.4),
        "l10n_es_igic.account_tax_template_igic_sop_i_7_inv": (290, 20.3),
        "l10n_es_igic.account_tax_template_igic_sop_i_9_5_inv": (310, 29.45),
        "l10n_es_igic.account_tax_template_igic_sop_i_15_inv": (320, 48),
        "l10n_es_igic.account_tax_template_igic_sop_i_20_inv": (330, 66),
        "l10n_es_igic.account_tax_template_igic_ISP0": (340, 0),
        "l10n_es_igic.account_tax_template_igic_ISP3": (350, 10.5),
        "l10n_es_igic.account_tax_template_igic_ISP7": (360, 25.2),
        "l10n_es_igic.account_tax_template_igic_ISP95": (370, 35.15),
        "l10n_es_igic.account_tax_template_igic_ISP15": (380, 57),
        "l10n_es_igic.account_tax_template_igic_ISP20": (390, 78),
        "l10n_es_igic.account_tax_template_igic_p_re0": (410, 0),
        "l10n_es_igic.account_tax_template_igic_p_re03": (420, 1.26),
        "l10n_es_igic.account_tax_template_igic_p_re07": (430, 3.01),
        "l10n_es_igic.account_tax_template_igic_p_re095": (440, 4.18),
        "l10n_es_igic.account_tax_template_igic_p_re15": (450, 6.75),
        "l10n_es_igic.account_tax_template_igic_p_re20": (460, 9.2),
    }
    taxes_result = {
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
        # Operaciones con inversión del sujeto pasivo - Base imponible
        "19": (
            (3 * 340)  # account_tax_template_igic_ISP0,
            + (3 * 350)  # account_tax_template_igic_ISP3,
            + (3 * 360)  # account_tax_template_igic_ISP7,
            + (3 * 370)  # account_tax_template_igic_ISP95,
            + (3 * 380)  # account_tax_template_igic_ISP15,
            + (3 * 390)  # account_tax_template_igic_ISP20,
        ),
        # Operaciones con inversión del sujeto pasivo - Cuota
        "20": (
            (3 * 0)  # account_tax_template_igic_ISP0,
            + (3 * 10.5)  # account_tax_template_igic_ISP3,
            + (3 * 25.2)  # account_tax_template_igic_ISP7,
            + (3 * 35.15)  # account_tax_template_igic_ISP95,
            + (3 * 57)  # account_tax_template_igic_ISP15,
            + (3 * 78)  # account_tax_template_igic_ISP20,
        ),
        # Modificación bases y cuotas - Base imponible (Ventas + Compras)
        "21": (
            (-1)
            * (
                (1500)  # account_tax_template_igic_r_0
                + (2000 - 200)  # account_tax_template_igic_r_3
                + (2200 - 220)  # account_tax_template_igic_r_7
                + (2400 - 240)  # account_tax_template_igic_r_9_5
                + (2600 - 260)  # account_tax_template_igic_r_15
                + (2800 - 280)  # account_tax_template_igic_r_20
                + 340  # account_tax_template_igic_ISP0,
                + 350  # account_tax_template_igic_ISP3,
                + 360  # account_tax_template_igic_ISP7,
                + 370  # account_tax_template_igic_ISP95,
                + 380  # account_tax_template_igic_ISP15,
                + 390  # account_tax_template_igic_ISP20,
            )
        ),
        # Modificación bases y cuotas - Cuota (Ventas + Compras)
        "22": (
            (-1)
            * (
                (0)  # account_tax_template_igic_r_0
                + (60 - 6)  # account_tax_template_igic_r_3
                + (154 - 15.4)  # account_tax_template_igic_r_7
                + (228 - 22.8)  # account_tax_template_igic_r_9_5
                + (390 - 39)  # account_tax_template_igic_r_15
                + (560 - 56)  # account_tax_template_igic_r_20
                + 0  # account_tax_template_igic_ISP0,
                + 10.5  # account_tax_template_igic_ISP3,
                + 25.2  # account_tax_template_igic_ISP7,
                + 35.15  # account_tax_template_igic_ISP95,
                + 57  # account_tax_template_igic_ISP15,
                + 78  # account_tax_template_igic_ISP20,
            )
        ),
        # IGIC deducible en operaciones interiores bienes y servicios corrientes - Base
        "26": (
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
        "27": (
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
        "28": (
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
        "29": (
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
        "30": (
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
        "31": (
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
        "32": (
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
        "33": (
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
        "34": (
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
                + 340  # account_tax_template_igic_ISP0,
                + 350  # account_tax_template_igic_ISP3,
                + 360  # account_tax_template_igic_ISP7,
                + 370  # account_tax_template_igic_ISP95,
                + 380  # account_tax_template_igic_ISP15,
                + 390  # account_tax_template_igic_ISP20,
                # account_tax_template_igic_sop_i_3 to igic_sop_i_20
                + (220 + 230 + 240 + 250 + 260)
                # account_tax_template_igic_sop_i_3_inv to igic_sop_i_20_inv
                + (280 + 290 + 310 + 320 + 330)
                # account_tax_template_igic_p_re0 to igic_p_re20
                + (410 + 420 + 430 + 440 + 450 + 460)
            )
        ),
        # Rectificación de deducciones - Cuota
        "35": (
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
                + 0  # account_tax_template_igic_ISP0,
                + 10.5  # account_tax_template_igic_ISP3,
                + 25.2  # account_tax_template_igic_ISP7,
                + 35.15  # account_tax_template_igic_ISP95,
                + 57  # account_tax_template_igic_ISP15,
                + 78  # account_tax_template_igic_ISP20,
                # account_tax_template_igic_sop_i_3 to igic_sop_i_20
                + (6.6 + 16.1 + 22.8 + 37.5 + 52)
                # account_tax_template_igic_sop_i_3_inv to igic_sop_i_20_inv
                + (8.4 + 20.3 + 29.45 + 48 + 66)
                # account_tax_template_igic_p_re0 to igic_p_re20
                + (0 + 1.26 + 3.01 + 4.18 + 6.75 + 9.2)
            )
        ),
    }

    @classmethod
    def _chart_of_accounts_create(cls):
        _logger.debug("Creating chart of account")
        cls.company = cls.env["res.company"].create(
            {"name": "Canary test company", "currency_id": cls.env.ref("base.EUR").id}
        )
        cls.env["account.chart.template"].try_loading(
            "es_canary_pymes", company=cls.company, install_demo=False
        )
        cls.env.ref("base.group_multi_company").write({"users": [(4, cls.env.uid)]})
        cls.env.user.write(
            {"company_ids": [(4, cls.company.id)], "company_id": cls.company.id}
        )
        cls.with_context(company_id=cls.company.id)
        return True

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Create model
        cls.model420 = cls.env["l10n.es.atc.mod420.report"].create(
            {
                "name": "9990000000420",
                "company_id": cls.company.id,
                "company_vat": "1234567890",
                "contact_name": "Test owner",
                "statement_type": "N",
                "support_type": "T",
                "contact_phone": "911234455",
                "year": 2017,
                "period_type": "1T",
                "date_start": "2017-01-01",
                "date_end": "2017-03-31",
                "journal_id": cls.journal_misc.id,
                "counterpart_account_id": cls.env["account.account"]
                .search(
                    [("company_ids", "in", [cls.company.id]), ("code", "=", "475800")]
                )
                .id,
            }
        )
        cls.palmas_city = cls.env["res.city"].create(
            {
                "name": "Las Palmas de Gran Canaria",
                "code": "35016",
                "state_id": cls.env.ref("base.state_es_gc").id,
                "country_id": cls.env.ref("base.es").id,
            }
        )
        cls.palmas_zip = cls.env["res.city.zip"].create(
            {
                "name": "35001",
                "city_id": cls.palmas_city.id,
            }
        )


class TestL10nEsAeatMod420(TestL10nEsAtcMod420Base):
    @classmethod
    def setUpClass(cls):
        cls._super_send = requests.Session.send
        super().setUpClass()
        # Purchase invoices
        cls._invoice_purchase_create("2017-01-01")
        cls._invoice_purchase_create("2017-01-02")
        purchase = cls._invoice_purchase_create("2017-01-03")
        cls._invoice_refund(purchase, "2017-01-18")
        # Sale invoices
        cls._invoice_sale_create("2017-01-11")
        cls._invoice_sale_create("2017-01-12")
        sale = cls._invoice_sale_create("2017-01-13")
        cls._invoice_refund(sale, "2017-01-14")

    @classmethod
    def _request_handler(cls, s, r, /, **kw):
        """Don't block external requests."""
        return cls._super_send(s, r, **kw)

    def _check_tax_lines(self):
        for field, result in iter(self.taxes_result.items()):
            _logger.debug(f"Checking tax line: {field}")
            lines = self.model420.tax_line_ids.filtered(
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
            "475800",
            "477700",
        }
        for code in codes:
            cls.accounts[code] = cls.env["account.account"].search(
                [("company_ids", "in", [cls.company.id]), ("code", "=", code)]
            )
        return True

    def _set_f420_fields(self):
        self.model420.company_id.street = "Test street"
        self.model420.company_vat = "A58818501"
        self.model420.company_id.atc_public_way = "CL"
        with Form(self.model420.company_id) as company_form:
            company_form.zip_id = self.palmas_zip
        self.model420.year = datetime.now().year

    @freeze_time("2025-01-01")
    def test_model_420(self):
        _logger.debug("Calculate ATC 420 1T 2017")
        self.model420.button_calculate()
        # Test default counterpart.
        self.assertEqual(
            self.model420.counterpart_account_id.id, self.accounts["475800"].id
        )
        self.assertEqual(self.model420.state, "calculated")
        # Fill manual fields
        if self.debug:
            self._print_tax_lines(self.model420.tax_line_ids)
        self._check_tax_lines()
        # Check result
        _logger.debug("Checking results")
        devengado = sum(
            self.taxes_result.get(b, 0.0)
            for b in ("3", "6", "9", "12", "15", "18", "20", "22", "24")
        )
        deducir = sum(
            self.taxes_result.get(b, 0.0)
            for b in ("27", "29", "31", "33", "35", "36", "37", "38", "39")
        )
        self.model420.write(
            {
                "regularizacion_cuotas": 150,
                "a_deducir": 50,
                "cuotas_compensar": 100,
            }
        )
        subtotal = round(devengado - deducir, 3)
        result = round(subtotal + 150 - 50 - 100, 3)
        self.assertAlmostEqual(self.model420.total_devengado, devengado, 2)
        self.assertAlmostEqual(self.model420.total_deducir, deducir, 2)
        self.assertAlmostEqual(self.model420.resultado_autoliquidacion, result, 2)

        self.assertEqual(self.model420.result_type, "I")

        self.model420.button_post()
        self.assertTrue(self.model420.move_id)
        self.assertEqual(self.model420.move_id.ref, self.model420.name)
        self.assertEqual(
            self.model420.move_id.journal_id,
            self.model420.journal_id,
        )
        self.assertEqual(
            self.model420.move_id.line_ids.mapped("partner_id"),
            self.env.ref("l10n_es_atc.res_partner_atc"),
        )
        codes = self.model420.move_id.mapped("line_ids.account_id.code")
        self.assertIn("475800", codes)
        self.assertIn("477700", codes)
        self.assertIn("472700", codes)
        self.model420.button_unpost()
        self.assertFalse(self.model420.move_id)
        self.assertEqual(self.model420.state, "cancelled")
        self.model420.button_recover()
        self.assertEqual(self.model420.state, "draft")
        self.assertEqual(self.model420.calculation_date, False)
        self.model420.button_cancel()
        self.assertEqual(self.model420.state, "cancelled")

    @freeze_time("2025-01-01")
    def test_model_420_declaration_xml(self):
        """
        Test the generation of the .xml file
        Devengado (DEV) = 291730
        Deducible (DED) = 213345
        Resultado (TIP) = I
        Resultado (IMP) = 78385
        Resultado (FPA) = 5
        """
        self.model420.button_calculate()
        self._check_tax_lines()
        self.assertEqual(self.model420.result_type, "I")
        self._set_f420_fields()
        report_name = "l10n_es_atc_mod420.mod420_report_xml"
        xml_data = self.env["ir.actions.report"]._render_qweb_xml(
            report_name, self.model420.ids
        )[0]
        # Parse the XML data and check the values
        doc = etree.XML(xml_data)
        dec_node = doc.xpath("//DEC")
        self.assertEqual(len(dec_node), 1)
        dec_node = dec_node[0]
        self.assertEqual(dec_node.attrib["MOD"], "420")
        self.assertEqual(dec_node.attrib["ANY"], "2025")
        self.assertEqual(dec_node.attrib["PER"], "1T")
        otp_node = dec_node.xpath("//IDE/OTP")
        self.assertEqual(len(otp_node), 1)
        otp_node = otp_node[0]
        self.assertEqual(otp_node.attrib["NIF"], "A58818501")
        self.assertEqual(otp_node.attrib["PAI"], "ES")
        igi_dev_node = dec_node.xpath("//IGI_DEV")
        self.assertEqual(len(igi_dev_node), 1)
        self.assertEqual(igi_dev_node[0].attrib["TOT"], "291730")
        igi_ded_node = dec_node.xpath("//IGI_DED")
        self.assertEqual(len(igi_ded_node), 1)
        self.assertEqual(igi_ded_node[0].attrib["TOT"], "180190")
        liq_node = dec_node.xpath("//LIQ")
        self.assertEqual(len(liq_node), 1)
        self.assertEqual(liq_node[0].attrib["DIF"], "111540")
        self.assertEqual(liq_node[0].attrib["RLI"], "111540")
        res_node = dec_node.xpath("//RES")
        self.assertEqual(len(res_node), 1)
        self.assertEqual(res_node[0].attrib["TIP"], "I")
        self.assertEqual(res_node[0].attrib["IMP"], "111540")
        self.assertEqual(res_node[0].attrib["FPA"], "5")

    @freeze_time("2025-01-01")
    def test_model_420_declaration_pdf(self):
        """
        Test the generation of the .pdf file
        set the output_type to B (Borrador)
        set the payment_type to 1 - Efectivo
        """
        self.model420.button_calculate()
        self._check_tax_lines()
        self.assertEqual(self.model420.result_type, "I")
        # check configuration
        with self.assertRaisesRegex(UserError, r".*The company .* has no street.*"):
            self.model420.action_generar_mod420()
        with self.assertRaisesRegex(UserError, r".*Please set the code in the city.*"):
            self.model420.action_generar_mod420()
        with self.assertRaisesRegex(
            UserError, r".*Please set the Public Way in the company.*"
        ):
            self.model420.action_generar_mod420()
        self._set_f420_fields()
        self.model420.output_type = "B"
        self.model420.payment_type = "1"  # Efectivo
        # In oca-ci, we have an issue: https://github.com/OCA/oca-ci/issues/94
        # Read the ROADMAP for more information.
        # Therefore, we always expect an error.
        # TODO: Remove the next line once the issue is fixed.
        with self.assertRaisesRegex(
            UserError, r".*Declaracion no generada. Revisa si el XML es válido.*"
        ):
            self.model420.with_context(
                test_l10n_es_atc_report=True
            ).action_generar_mod420()

    @freeze_time("2025-01-01")
    def test_model_420_declaration_dec(self):
        """
        Test the generation of the .dec file
        set the output_type to T (Telematic)
        set the payment_type to 5 - Pago telemático
        """
        self.model420.button_calculate()
        self._check_tax_lines()
        self.assertEqual(self.model420.result_type, "I")
        # check configuration
        with self.assertRaisesRegex(UserError, r".*The company .* has no street.*"):
            self.model420.action_generar_mod420()
        with self.assertRaisesRegex(UserError, r".*Please set the code in the city.*"):
            self.model420.action_generar_mod420()
        with self.assertRaisesRegex(
            UserError, r".*Please set the Public Way in the company.*"
        ):
            self.model420.action_generar_mod420()
        self._set_f420_fields()
        self.model420.output_type = "T"
        # Set a payment_type different from 5 (Pago telemático); an error is expected.
        self.model420.payment_type = "1"  # Efectivo
        with self.assertRaisesRegex(
            UserError, r".*payment type is not compatible with the output type.*"
        ):
            self.model420.action_generar_mod420()
        self.model420.payment_type = "5"  # Pago telemático
        # In oca-ci, we have an issue: https://github.com/OCA/oca-ci/issues/94
        # Read the ROADMAP for more information.
        # Therefore, we always expect an error.
        # TODO: Remove the next line once the issue is fixed.
        with self.assertRaisesRegex(
            UserError, r".*Declaracion no generada. Revisa si el XML es válido.*"
        ):
            self.model420.with_context(
                test_l10n_es_atc_report=True
            ).action_generar_mod420()


@tagged("post_install", "-at_install")
class TestL10nEsAtcMod420CoreTaxes(TestL10nEsAtcMod420Base):
    """IGIC taxes of the Odoo core chart that were in no box of the model."""

    taxes_sale = {}
    taxes_purchase = {
        # tax code: (base, tax_amount)
        "l10n_es_igic.account_tax_template_igic_sop_7_s": (1000, 70),
        "l10n_es_igic.account_tax_template_igic_ISP5": (1100, 55),
        "l10n_es_igic.account_tax_template_igic_p_re05": (1200, 6),
        "l10n_es_igic.account_tax_template_igic_sop_i_5": (1300, 65),
        "l10n_es_igic.account_tax_template_igic_sop_i_5_inv": (1400, 70),
    }

    def _check_boxes(self, expected):
        for field, amount in expected.items():
            lines = self.model420.tax_line_ids.filtered(
                lambda x, field=field: x.field_number == field
            )
            self.assertAlmostEqual(
                sum(lines.mapped("amount")), amount, 2, f"Incorrect field {field}"
            )

    def test_core_taxes(self):
        purchase = self._invoice_purchase_create("2017-01-10")
        self.model420.button_calculate()
        invoice_boxes = {
            19: 1100,  # reverse charge
            20: 55,
            26: 1000 + 1100 + 1200,  # current goods and services
            27: 70 + 55 + 6,
            30: 1300,  # imports of current goods
            31: 65,
            32: 1400,  # imports of investment goods
            33: 70,
        }
        self._check_boxes(invoice_boxes)
        self.assertAlmostEqual(self.model420.total_deducir, 266, 2)
        # The refund goes to the modification and rectification boxes
        self._invoice_refund(purchase, "2017-01-20")
        self.model420.button_calculate()
        self._check_boxes(
            {
                **invoice_boxes,
                21: -1100,
                22: -55,
                34: -(1000 + 1100 + 1200 + 1300 + 1400),
                35: -(70 + 55 + 6 + 65 + 70),
            }
        )
        self.assertAlmostEqual(self.model420.total_deducir, 0, 2)

    def test_grouped_import(self):
        """The base of the grouped imports (customs declaration) is reported."""
        taxes = {"l10n_es_igic.account_tax_template_igic_sop_i_7_group": (1000, 70)}
        with patch.object(self.__class__, "taxes_purchase", taxes):
            invoice = self._invoice_purchase_create("2017-01-10")
        self.model420.button_calculate()
        self._check_boxes({30: 1000, 31: 70, 34: 0, 35: 0})
        self._invoice_refund(invoice, "2017-01-20")
        self.model420.button_calculate()
        self._check_boxes({30: 1000, 31: 70, 34: -1000, 35: -70})

    def test_map_follows_core_tags(self):
        """Every IGIC tax is in the boxes that Odoo core tags on it."""
        # Odoo core keeps the refunds of reverse charge purchases in the boxes of
        # the invoices (19, 20). This model has them in the modification ones.
        refund_boxes = {19: 21, 20: 22}
        map_lines = self.env.ref("l10n_es_atc_mod420.atc_mod420_map").map_line_ids
        taxes = (
            self.env["account.tax"]
            .with_context(active_test=False)
            .search([("company_id", "=", self.company.id)])
        )
        missing = []
        checked = 0
        for tax in taxes:
            for move_type, repartition_lines in (
                ("regular", tax.invoice_repartition_line_ids),
                ("refund", tax.refund_repartition_line_ids),
            ):
                for tag in repartition_lines.tag_ids:
                    match = re.search(r"mod420\[(\d+)\]", tag.name)
                    if not match:
                        continue
                    checked += 1
                    box = int(match[1])
                    if move_type == "refund":
                        box = refund_boxes.get(box, box)
                    lines = map_lines.filtered(
                        lambda x, box=box, move_type=move_type: x.field_number == box
                        and x.move_type in (move_type, "all")
                    )
                    if not any(
                        tax in line.get_taxes_for_company(self.company)
                        for line in lines
                    ):
                        missing.append(f"{tax.name} ({move_type}): [{box}]")
        self.assertTrue(checked)
        self.assertFalse(missing)
