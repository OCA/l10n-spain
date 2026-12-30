# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
"""Schema-driven BOE record builder for AEAT Modelo 200 (DR200e25)."""

import re

from unidecode import unidecode

from odoo import models

from ..models.mod200_accounting_map import recompute_subtotals
from ..models.mod200_aeat_spec import (
    BIN_YEAR_POSITIONS,
    BOE_PAGE_CODES,
    BOE_PAGE_LAYOUTS,
    BOE_PAGE_SIZES,
    CAP_RESERVE_POSITIONS,
    LEV_RESERVE_ADD_POSITIONS,
    LEV_RESERVE_DOT_POSITIONS,
)

SEPA_COUNTRIES = {
    "AT",
    "BE",
    "BG",
    "CH",
    "CY",
    "CZ",
    "DE",
    "DK",
    "EE",
    "FI",
    "FR",
    "GB",
    "GI",
    "GR",
    "HR",
    "HU",
    "IE",
    "IS",
    "IT",
    "LI",
    "LT",
    "LU",
    "LV",
    "MC",
    "MT",
    "NL",
    "NO",
    "PL",
    "PT",
    "RO",
    "SE",
    "SI",
    "SK",
    "SM",
    "VA",
}


def format_boe_str(value, length, align="<", fill=" "):
    """Format an ISO-8859-1 uppercase BOE alphanumeric string of exact byte length."""
    if value is None or value is False:
        text = ""
    else:
        text = re.sub(r"[\r\n\t]+", " ", str(value).upper())
        text = "".join(unidecode(ch) if ch not in ("Ñ", "Ç") else ch for ch in text)
        text = re.sub(r"[^A-Z0-9 \.,\-_&'/:;@\(\)ÑÇ]", " ", text)
    raw = text.encode("iso-8859-1", errors="replace")[:length]
    fill_b = fill.encode("iso-8859-1")
    raw = raw.ljust(length, fill_b) if align == "<" else raw.rjust(length, fill_b)
    assert len(raw) == length
    return raw.decode("iso-8859-1")


def format_boe_num(value, length, decimals=0, signed=False):
    """Format a BOE numeric field:

    - signed=False ('Num'): right-aligned zero-padded unsigned number.
    - signed=True ('N'): 15 integers (or 'N' + 14 integers when < 0) + 2 decimals.
    """
    num = round(float(value or 0.0), decimals)
    is_neg = num < -1e-9
    abs_num = abs(num)
    scaled = int(round(abs_num * (10**decimals)))
    if signed:
        prefix = "N" if is_neg else "0"
        digits_len = length - 1
        body = f"{scaled:0{digits_len}d}"[-digits_len:]
        res = prefix + body
    else:
        res = f"{scaled:0{length}d}"[-length:]
    assert len(res) == length
    return res


def format_date_yyyymmdd(dt):
    if not dt:
        return "00000000"
    return f"{dt.year:04d}{dt.month:02d}{dt.day:02d}"


def build_page_from_pos_map(sheet_name, pos_values, complementary=False):
    """Build an exact-size BOE page string using BOE_PAGE_LAYOUTS[sheet_name]."""
    layout = BOE_PAGE_LAYOUTS[sheet_name]
    page_code = BOE_PAGE_CODES[sheet_name]
    total_fields = len(layout)
    chunks = []
    for idx, (_num, pos, lon, tipo, decimals, _box) in enumerate(layout):
        if idx == 0:
            val_str = "<T"
        elif idx == 1:
            val_str = "200"
        elif idx == 2:
            val_str = format_boe_str(page_code, 5)
        elif idx == 3:
            val_str = ">"
        elif idx == 4:
            val_str = "C" if complementary else " "
        elif idx == total_fields - 1:
            val_str = f"</T200{page_code}>"
        else:
            has_val = pos in pos_values
            raw_val = pos_values.get(pos)
            if tipo == "N":
                val_str = format_boe_num(
                    raw_val or 0.0, lon, decimals=decimals, signed=True
                )
            elif tipo == "Num":
                if raw_val is None or raw_val == "":
                    val_str = "0" * lon
                elif (
                    isinstance(raw_val, str)
                    and raw_val.isdigit()
                    and len(raw_val) == lon
                ):
                    val_str = raw_val
                else:
                    val_str = format_boe_num(
                        raw_val, lon, decimals=decimals, signed=False
                    )
            else:
                val_str = format_boe_str(raw_val if has_val else "", lon)
        assert len(val_str.encode("iso-8859-1")) == lon, (
            f"Size mismatch on {sheet_name} pos {pos}: "
            f"expected {lon}, got {len(val_str)}"
        )
        chunks.append(val_str)

    page_str = "".join(chunks)
    page_byte_len = len(page_str.encode("iso-8859-1"))
    assert page_byte_len == BOE_PAGE_SIZES[sheet_name], (
        f"Total page size mismatch for {sheet_name}: "
        f"expected {BOE_PAGE_SIZES[sheet_name]}, got {page_byte_len}"
    )
    return page_str


class L10nEsAeatMod200ReportBoe(models.Model):
    _inherit = "l10n.es.aeat.mod200.report"

    def _get_active_character_positions(self):
        self.ensure_one()
        positions = set(self.character_ids.mapped("boe_pos"))
        flag_map = {
            193: self.char_00006_erd,
            181: self.char_00023_large_company,
            218: self.char_00026_inactive,
            219: self.char_00027_negative_bi,
            221: self.char_00039_mercantile_group,
            190: self.char_00066_patrimonial,
            226: self.char_00071_new_entity,
            235: self.char_00073_social_purposes,
            228: self.char_00083_startup,
            227: self.char_00088_microenterprise,
        }
        for pos, active in flag_map.items():
            if active:
                positions.add(pos)
            elif pos == 219:
                positions.discard(pos)
        return positions

    def get_boe_page_01(self):
        self.ensure_one()
        active_chars = self._get_active_character_positions()
        phone_1 = re.sub(r"\D", "", self.contact_phone or "")[:9]
        phone_2 = re.sub(r"\D", "", self.phone_2 or "")[:9]
        mobile = re.sub(r"\D", "", self.contact_mobile or "")[:9]
        cnae = re.sub(r"\D", "", self.cnae_code or "0000")[:4].zfill(4)
        prev_num = re.sub(r"\D", "", self.previous_number or "")[:13].zfill(13)

        pos_map = {
            13: self.declaration_type or "N",
            14: self.company_vat or "",
            23: self.company_id.name or "",
            103: self.year,
            107: "0A",
            109: self.date_start.year,
            113: self.date_start.month,
            115: self.date_start.day,
            117: self.date_end.year,
            121: self.date_end.month,
            123: self.date_end.day,
            125: int(self.exercise_type or "1"),
            126: cnae,
            130: 1 if self.has_agri_livestock else 0,
            131: phone_1,
            140: phone_2,
            149: 1 if self.is_rectificative else 0,
            150: prev_num if self.is_rectificative else "0" * 13,
            163: 1
            if (self.is_rectificative and self.rectificative_reason == "rectification")
            else 0,
            164: 1
            if (self.is_rectificative and self.rectificative_reason == "discrepancy")
            else 0,
            165: 1 if (self.is_rectificative and self.cancel_direct_debit) else 0,
            241: 1 if self.prior_turnover_bracket == "1" else 0,
            242: 1 if self.prior_turnover_bracket == "2" else 0,
            243: 1 if self.prior_turnover_bracket == "3" else 0,
            285: self.contact_name or "",
            335: int(phone_1) if phone_1.isdigit() else 0,
            344: int(mobile) if mobile.isdigit() else 0,
            353: self.contact_email or "",
        }
        for cpos in range(166, 241):
            pos_map[cpos] = 1 if cpos in active_chars else 0
        return build_page_from_pos_map("DP200001", pos_map)

    def get_boe_page_01b(self):
        self.ensure_one()
        fgroup = (
            self.fiscal_group_number.strip().zfill(7)
            if self.fiscal_group_number and self.fiscal_group_number.strip()
            else ""
        )
        pos_map = {
            13: fgroup,
            20: self.dominant_entity_vat or "",
            44: self.parent_entity_vat or "",
            59: self.parent_entity_name or "",
            99: self.mercantile_group_name or "",
            139: self.parent_country_id.code if self.parent_country_id else "",
            141: self.parent_tin or "",
            156: int(self.balance_type or "3"),
            157: int(self.ecpn_type or "0"),
            158: int(self.pyg_type or "3"),
            159: 0,
            160: 0,
            161: 0,
            162: self.permanent_staff_avg,
            171: self.non_permanent_staff_avg,
        }
        return build_page_from_pos_map("DP200001B", pos_map)

    def get_boe_pages_02(self):
        """Return DP200002 pages (1 main page + complementary pages if needed)."""
        self.ensure_one()
        # AEAT only accepts RPTE., tax domicile, and province of administrators
        # when character [00021] (pos 180) or [00046] (pos 207) is checked.
        admin_details = bool({180, 207} & self._get_active_character_positions())
        admins = list(self.administrator_ids)
        p_outs = list(self.participation_out_ids)
        p_ins = list(self.participation_in_ids)
        num_pages = max(
            1,
            (len(admins) + 4) // 5,
            (len(p_outs) + 2) // 3,
            (len(p_ins) + 5) // 6,
        )
        pages = []
        admin_offsets = [13, 83, 153, 223, 293]
        pout_offsets = [363, 653, 943]
        pin_offsets = [1403, 1481, 1559, 1637, 1715, 1793]

        for p_idx in range(num_pages):
            pos_map = {}
            for slot, base in enumerate(admin_offsets):
                a_idx = p_idx * 5 + slot
                if a_idx < len(admins):
                    adm = admins[a_idx]
                    pos_map[base] = adm.vat or ""
                    pos_map[base + 9] = adm.person_type or "F"
                    pos_map[base + 11] = adm.name or ""
                    if admin_details:
                        pos_map[base + 10] = 1 if adm.is_representative else 0
                        pos_map[base + 51] = adm.fiscal_address or ""
                        pos_map[base + 68] = adm.province_code or ""

            for slot, base in enumerate(pout_offsets):
                o_idx = p_idx * 3 + slot
                if o_idx < len(p_outs):
                    po = p_outs[o_idx]
                    pos_map[base] = po.vat or ""
                    pos_map[base + 15] = po.name or ""
                    pos_map[base + 45] = po.province_country_code or ""
                    pos_map[base + 47] = po.percentage
                    pos_map[base + 52] = po.nominal_value
                    pos_map[base + 69] = po.book_value
                    pos_map[base + 86] = po.dividend_income
                    pos_map[base + 103] = po.val_corr_pyg
                    pos_map[base + 120] = po.rev_impairment_dt16
                    pos_map[base + 137] = po.elim_impairment_13_2b
                    pos_map[base + 154] = po.elim_impairment_15k
                    pos_map[base + 171] = po.fair_value_adj_15l
                    pos_map[base + 188] = po.valuation_effect_bi
                    pos_map[base + 205] = po.pending_fiscal_balance
                    pos_map[base + 222] = po.investee_capital
                    pos_map[base + 239] = po.investee_reserves
                    pos_map[base + 256] = po.investee_other_equity
                    pos_map[base + 273] = po.investee_last_result

            for slot, base in enumerate(pin_offsets):
                i_idx = p_idx * 6 + slot
                if i_idx < len(p_ins):
                    pi = p_ins[i_idx]
                    pos_map[base] = pi.vat or ""
                    pos_map[base + 15] = 1 if pi.is_representative else 0
                    pos_map[base + 16] = pi.person_type or "F"
                    pos_map[base + 17] = pi.name or ""
                    pos_map[base + 54] = pi.province_country_code or ""
                    pos_map[base + 56] = pi.nominal_value
                    pos_map[base + 73] = pi.percentage

            if p_idx == 0:
                pos_map[1233] = sum(p.nominal_value for p in p_outs)
                pos_map[1250] = sum(p.book_value for p in p_outs)
                pos_map[1267] = sum(p.dividend_income for p in p_outs)
                pos_map[1284] = sum(p.val_corr_pyg for p in p_outs)
                pos_map[1301] = sum(p.rev_impairment_dt16 for p in p_outs)
                pos_map[1318] = sum(p.elim_impairment_13_2b for p in p_outs)
                pos_map[1335] = sum(p.elim_impairment_15k for p in p_outs)
                pos_map[1352] = sum(p.fair_value_adj_15l for p in p_outs)
                pos_map[1369] = sum(p.valuation_effect_bi for p in p_outs)
                pos_map[1386] = sum(p.pending_fiscal_balance for p in p_outs)
                pos_map[1871] = self.minor_shareholders_pct
                pos_map[1876] = self.special_shareholders_pct

            pages.append(
                build_page_from_pos_map("DP200002", pos_map, complementary=(p_idx > 0))
            )
        return pages

    def get_boe_pages_02b(self):
        self.ensure_one()
        reps = list(self.legal_representative_ids)
        num_pages = max(1, (len(reps) + 2) // 3)
        rep_offsets = [2317, 2382, 2447]
        pages = []
        for p_idx in range(num_pages):
            pos_map = {}
            if p_idx == 0:
                pos_map[2213] = 1 if self.beneficial_owner_exempt else 0
                if not self.beneficial_owner_exempt and (
                    self.beneficial_owner_name or self.beneficial_owner_vat
                ):
                    pos_map[2214] = int(self.beneficial_owner_id_type or "1")
                    pos_map[2215] = self.beneficial_owner_vat or ""
                    pos_map[2233] = self.beneficial_owner_name or ""
                    # Issuing country must be blank when ID type is Spanish NIF/NIE (1)
                    if (self.beneficial_owner_id_type or "1") != "1":
                        pos_map[2273] = (
                            self.beneficial_owner_id_country_id.code
                            if self.beneficial_owner_id_country_id
                            else ""
                        )
                    pos_map[2275] = format_date_yyyymmdd(
                        self.beneficial_owner_birthdate
                    )
                    pos_map[2283] = (
                        self.beneficial_owner_residence_country_id.code
                        if self.beneficial_owner_residence_country_id
                        else "ES"
                    )
                    pos_map[2285] = (
                        self.beneficial_owner_nationality_id.code
                        if self.beneficial_owner_nationality_id
                        else "ES"
                    )
                pos_map[2287] = self.secretary_name or ""
                pos_map[2308] = self.secretary_vat or ""

            for slot, base in enumerate(rep_offsets):
                r_idx = p_idx * 3 + slot
                if r_idx < len(reps):
                    rep = reps[r_idx]
                    pos_map[base] = rep.name or ""
                    pos_map[base + 36] = rep.vat or ""
                    pos_map[base + 45] = format_date_yyyymmdd(rep.power_date)
                    pos_map[base + 53] = rep.notary or ""

            pages.append(
                build_page_from_pos_map("DP200002B", pos_map, complementary=(p_idx > 0))
            )
        return pages

    def _get_accounting_box_map(self):
        self.ensure_one()
        bmap = {
            (line.page, line.box_code): line.amount for line in self.accounting_line_ids
        }
        if bmap:
            recompute_subtotals(bmap)
        return bmap

    def get_boe_accounting_page(self, page_two_digit):
        self.ensure_one()
        sheet_name = f"DP2000{page_two_digit}"
        bmap = self._get_accounting_box_map()
        pos_map = {}
        for _num, pos, _lon, _tipo, _dec, box in BOE_PAGE_LAYOUTS[sheet_name]:
            if box:
                pos_map[pos] = bmap.get((page_two_digit, box), 0.0)
        return build_page_from_pos_map(sheet_name, pos_map)

    def get_boe_page_12(self):
        self.ensure_one()
        pos_map = {
            13: self.box_00500,
            30: self.box_00301,
            47: self.box_00302,
            64: self.box_00004,
            81: self.box_00501,
        }
        for line in self.adjustment_line_ids.filtered(lambda line: line.page == "12"):
            atype = line.adjustment_type_id
            if atype.pos_increase and line.increase_amount:
                pos_map[atype.pos_increase] = (
                    pos_map.get(atype.pos_increase, 0.0) + line.increase_amount
                )
            if atype.pos_decrease and line.decrease_amount:
                pos_map[atype.pos_decrease] = (
                    pos_map.get(atype.pos_decrease, 0.0) + line.decrease_amount
                )
        return build_page_from_pos_map("DP200012", pos_map)

    def get_boe_page_13(self):
        self.ensure_one()
        pos_map = {
            1560: self.box_00417,
            1577: self.box_00418,
        }
        for line in self.adjustment_line_ids.filtered(lambda line: line.page == "13"):
            atype = line.adjustment_type_id
            if atype.pos_increase and line.increase_amount:
                pos_map[atype.pos_increase] = (
                    pos_map.get(atype.pos_increase, 0.0) + line.increase_amount
                )
            if atype.pos_decrease and line.decrease_amount:
                pos_map[atype.pos_decrease] = (
                    pos_map.get(atype.pos_decrease, 0.0) + line.decrease_amount
                )
        return build_page_from_pos_map("DP200013", pos_map)

    def _format_boe_tax_rate_00558(self):
        """Format box [00558] per Note 1 of DP200014:

        - Single rate 25% -> '2500'
        - Dual rate 17%/20% -> '1720'
        """
        self.ensure_one()
        r1 = int(round(self.tax_rate))
        r2 = int(round(self.tax_rate_second)) if self.use_dual_tax_scale else 0
        return f"{r1:02d}{r2:02d}"[:4]

    def get_boe_page_14(self):
        self.ensure_one()
        pos_map = {
            13: self.box_00550,
            64: self.box_01032,
            115: self.box_00547,
            166: self.box_00552,
            183: self.box_01033,
            200: self.box_01034,
            217: self.box_01330,
            438: self._format_boe_tax_rate_00558(),
            646: self.box_00562,
            663: self.box_01038,
            680: self.box_00567,
            697: self.box_00568,
            714: self.box_00563,
            731: self.box_00815,
            765: self.box_00576,
            782: self.box_00569,
            799: self.box_00570,
            816: self.box_01344,
            833: self.box_01280,
            850: self.box_00572,
            867: self.box_00571,
            884: self.box_00573,
            901: self.box_00575,
            952: self.box_00582,
        }
        # Pos 30 (base taxed at general rate) is only admitted for SOCIMI
        # characters [00012] (208), [00064] (209), and [00057] (210).
        if {208, 209, 210} & self._get_active_character_positions():
            pos_map[30] = self.box_00550
        return build_page_from_pos_map("DP200014", pos_map)

    def get_boe_page_14b(self):
        self.ensure_one()
        pos_map = {
            13: self.box_00583,
            30: self.box_00585,
            47: self.box_00584,
            64: self.box_00588,
            81: self.box_01039,
            98: self.box_02314,
            115: self.box_02315,
            132: self.box_00565,
            149: self.box_00590,
            183: self.box_00082,
            200: self.box_01040,
            217: self.box_01041,
            234: self.box_00619,
            251: self.box_00592,
            268: " ",
            269: self.box_01785,
            303: self.box_01787,
            337: self.box_01789,
            371: self.box_01791,
            405: self.box_01793,
            439: self.box_01795,
            473: self.box_00597,
            507: self.box_01798,
            541: self.box_01766,
            558: self.box_01784,
            575: self.box_00599,
            609: self.box_00601,
            643: self.box_00603,
            677: self.box_00605,
            711: self.box_00611,
            745: self.box_00615,
            813: self.box_00617,
            847: self.box_00083,
            864: self.box_00083,
            898: self.box_01042,
            915: self.box_01042,
            949: self.box_01893,
            966: self.box_01893,
            1000: self.box_00032,
            1017: self.box_00032,
            1051: self.box_01586,
            1085: self.box_01578,
            1119: self.box_01584,
            1153: self.box_00621,
            1187: self.box_00866,
            1408: self.rectif_prev_to_pay_a if self.cancel_direct_debit else 0.0,
            1425: self.rectif_prev_cancelled_b if self.cancel_direct_debit else 0.0,
        }
        return build_page_from_pos_map("DP200014B", pos_map)

    def get_boe_page_15(self):
        self.ensure_one()
        pos_map = {
            1798: self.box_00670,
            1815: self.box_00547,
            1832: self.box_00671,
        }
        for line in self.bin_line_ids:
            triplets = BIN_YEAR_POSITIONS.get(line.origin_year)
            if triplets and len(triplets) == 3:
                pos_map[triplets[0][0]] = line.pending_start
                pos_map[triplets[1][0]] = line.applied_amount
                pos_map[triplets[2][0]] = line.pending_end
        if self.box_00550 < 0:
            pos_map[1849] = abs(self.box_00550)
            pos_map[1866] = abs(self.box_00550)
        return build_page_from_pos_map("DP200015", pos_map)

    def get_boe_page_20(self):
        """Build DP200020 (Art. 16 LIS financial expenses deductibility limit)."""
        self.ensure_one()
        bmap = self._get_accounting_box_map()
        operating = bmap.get(("07", "00296"), 0.0)
        amortization = bmap.get(("07", "00284"), 0.0)
        subsidies = bmap.get(("07", "00285"), 0.0)
        impairment = bmap.get(("07", "00287"), 0.0)
        dividends = bmap.get(("08", "00298"), 0.0)
        expenses = abs(bmap.get(("08", "00305"), 0.0))
        incomes = max(0.0, bmap.get(("08", "00301"), 0.0))
        net = round(max(0.0, expenses - incomes), 2)
        limit = round(
            max(
                0.0,
                0.3 * (operating - amortization - subsidies - impairment + dividends),
            ),
            2,
        )
        total_limit = max(limit, 1000000.0)
        deductible = min(net, total_limit)
        non_deductible = round(net - deductible, 2)
        unused = round(max(0.0, limit - net), 2)
        pos_map = {
            98: expenses,
            115: expenses,
            132: incomes,
            149: net,
            166: limit,
            183: operating,
            200: amortization,
            217: subsidies,
            234: impairment,
            251: dividends,
            302: total_limit,
            319: deductible,
            336: non_deductible,
            387: non_deductible,
            1492: deductible,
            1526: non_deductible,
            1577: deductible,
            1611: non_deductible,
            1917: unused,
            1951: unused,
            1968: unused,
            2002: unused,
        }
        return build_page_from_pos_map("DP200020", pos_map)

    def get_boe_page_20b(self):
        self.ensure_one()
        perm_lines = self.adjustment_line_ids.filtered(
            lambda line: line.nature == "permanent"
        )
        tcur_lines = self.adjustment_line_ids.filtered(
            lambda line: line.nature == "temp_current"
        )
        tpri_lines = self.adjustment_line_ids.filtered(
            lambda line: line.nature == "temp_prior"
        )
        pos_map = {
            13: sum(self.adjustment_line_ids.mapped("pending_start_increase")),
            30: sum(self.adjustment_line_ids.mapped("pending_start_decrease")),
            47: sum(perm_lines.mapped("increase_amount")),
            64: sum(perm_lines.mapped("decrease_amount")),
            81: sum(tcur_lines.mapped("increase_amount")),
            98: sum(tcur_lines.mapped("decrease_amount")),
            115: sum(tpri_lines.mapped("increase_amount")),
            132: sum(tpri_lines.mapped("decrease_amount")),
            149: self.box_00417,
            166: self.box_00418,
            183: sum(self.adjustment_line_ids.mapped("pending_end_increase")),
            200: sum(self.adjustment_line_ids.mapped("pending_end_decrease")),
        }
        cap_lines = self.reserve_line_ids.filtered(
            lambda line: line.reserve_type == "capitalization"
        )
        if cap_lines:
            for line in cap_lines:
                slots = CAP_RESERVE_POSITIONS.get(line.origin_year, [])
                if len(slots) >= 2:
                    pos_map[slots[0][0]] = line.pending_or_generated
                    pos_map[slots[1][0]] = line.applied_or_added
                if len(slots) >= 3:
                    pos_map[slots[2][0]] = line.pending_future
            pos_map[404] = sum(cap_lines.mapped("pending_or_generated"))
            pos_map[421] = sum(cap_lines.mapped("applied_or_added"))
            pos_map[438] = sum(cap_lines.mapped("pending_future"))
            pos_map[455] = sum(cap_lines.mapped("reserve_allocated"))
        elif self.box_01032 > 0:
            pos_map[353] = self.box_01032
            pos_map[370] = self.box_01032
            pos_map[404] = self.box_01032
            pos_map[421] = self.box_01032
            pos_map[455] = self.box_01032

        lev_lines = self.reserve_line_ids.filtered(
            lambda line: line.reserve_type == "leveling"
        )
        for line in lev_lines:
            add_slots = LEV_RESERVE_ADD_POSITIONS.get(line.origin_year, [])
            if len(add_slots) == 4:
                pos_map[add_slots[0][0]] = (
                    line.applied_or_added if line.origin_year == "2025" else 0.0
                )
                pos_map[add_slots[1][0]] = line.pending_or_generated
                pos_map[add_slots[2][0]] = line.applied_or_added
                pos_map[add_slots[3][0]] = line.pending_future
            dot_slots = LEV_RESERVE_DOT_POSITIONS.get(line.origin_year, [])
            if len(dot_slots) == 4:
                pos_map[dot_slots[0][0]] = line.pending_or_generated
                pos_map[dot_slots[1][0]] = line.reserve_allocated
                pos_map[dot_slots[2][0]] = max(
                    0.0, line.pending_or_generated - line.reserve_allocated
                )
                pos_map[dot_slots[3][0]] = line.reserve_disposed
        return build_page_from_pos_map("DP200020B", pos_map)

    def get_boe_page_20d(self):
        self.ensure_one()
        pos_map = {
            13: max(0.0, self.box_00650),
            30: self.box_00651,
            47: self.box_00652,
            64: self.box_00653,
            81: self.box_00654,
            98: self.box_01270,
            115: self.box_01271,
            132: self.box_01522,
            166: self.box_00656,
            268: self.box_00664,
            285: self.box_00665,
            302: self.box_00666,
        }
        return build_page_from_pos_map("DP200020D", pos_map)

    def get_boe_page_21(self):
        self.ensure_one()
        pos_map = {
            13: self.box_00255 if self.char_00039_mercantile_group else 0.0,
            234: self.box_00255 if self.has_agri_livestock else 0.0,
        }
        return build_page_from_pos_map("DP200021", pos_map)

    def get_boe_page_did(self):
        self.ensure_one()
        iban = ""
        bic = ""
        bank_name = ""
        bank_street = ""
        bank_city = ""
        bank_country = ""
        sepa_mark = 0
        if self.partner_bank_id:
            iban = re.sub(r"\s+", "", (self.partner_bank_id.acc_number or "").upper())[
                :34
            ]
            bank = self.partner_bank_id.bank_id
            if bank:
                bic = (bank.bic or "").strip()[:11]
                bank_name = (bank.name or "")[:70]
                bank_street = (bank.street or "")[:35]
                bank_city = (bank.city or "")[:30]
                bank_country = (bank.country.code if bank.country else "")[:2]
            if iban.startswith("ES"):
                sepa_mark = 1
                bank_country = bank_country or "ES"
            elif iban[:2] in SEPA_COUNTRIES:
                sepa_mark = 2
                bank_country = bank_country or iban[:2]
            elif iban:
                sepa_mark = 3

        dtype = self.declaration_type or "N"
        pos_map = {
            13: "1" if self.use_cct else "0",
            14: self.year,
            18: int(self.exercise_type or "1"),
            19: "0A",
            21: self.date_start.day,
            23: self.date_start.month,
            25: self.date_start.year % 100,
            27: self.date_end.day,
            29: self.date_end.month,
            31: self.date_end.year % 100,
            33: self.company_vat or "",
            42: self.company_id.name or "",
            122: self.box_00552,
            139: self.box_00562,
            156: self.box_01586,
            173: self.box_00621,
            207: dtype if dtype in ("D", "R", "X") else " ",
            208: abs(self.box_00621) if dtype in ("D", "R", "V", "X") else 0.0,
            225: self.box_00866,
            242: sepa_mark if dtype in ("D", "X") else 0,
            243: iban if dtype in ("D", "X") else "",
            277: bic if dtype == "X" else "",
            288: bank_name if dtype == "X" else "",
            358: bank_street if dtype == "X" else "",
            393: bank_city if dtype == "X" else "",
            423: bank_country if dtype == "X" else "",
            425: dtype if dtype in ("I", "U") else " ",
            426: self.box_00621 if dtype in ("I", "U", "G") else 0.0,
            443: iban if dtype == "U" else "",
            562: 1 if dtype == "N" else 0,
        }
        return build_page_from_pos_map("DP200DID", pos_map)

    def has_boe_page_15(self):
        self.ensure_one()
        return bool(self.bin_line_ids or self.box_00550 < 0)

    def has_boe_page_20b(self):
        self.ensure_one()
        return bool(
            self.adjustment_line_ids
            or self.reserve_line_ids
            or self.box_01032
            or self.box_01033
            or self.box_01034
        )

    def has_boe_page_21(self):
        self.ensure_one()
        return bool(self.has_agri_livestock or self.char_00039_mercantile_group)

    def generate_full_boe_content(self):
        """Assemble the complete DR200e25 ISO-8859-1 BOE file in strict page order."""
        self.ensure_one()
        header = (
            f"<T2000{self.year:04d}0A0000>"
            + "<AUX>"
            + (" " * 70)
            + "ODOO"
            + (" " * 4)
            + "G87846952"
            + (" " * 213)
            + "</AUX>"
        )
        assert len(header) == 328
        parts = [
            header,
            self.get_boe_page_01(),
            self.get_boe_page_01b(),
            *self.get_boe_pages_02(),
            *self.get_boe_pages_02b(),
            self.get_boe_accounting_page("03"),
            self.get_boe_accounting_page("04"),
            self.get_boe_accounting_page("05"),
            self.get_boe_accounting_page("06"),
            self.get_boe_accounting_page("07"),
            self.get_boe_accounting_page("08"),
        ]
        if self.ecpn_type != "0":
            if self.ecpn_type == "1":
                parts.append(self.get_boe_accounting_page("09"))
            parts.append(self.get_boe_accounting_page("10"))
            parts.append(self.get_boe_accounting_page("11"))
        parts.extend(
            [
                self.get_boe_page_12(),
                self.get_boe_page_13(),
                self.get_boe_page_14(),
                self.get_boe_page_14b(),
            ]
        )
        if self.has_boe_page_15():
            parts.append(self.get_boe_page_15())
        parts.append(self.get_boe_page_20())
        if self.has_boe_page_20b():
            parts.append(self.get_boe_page_20b())
        parts.append(self.get_boe_page_20d())
        if self.has_boe_page_21():
            parts.append(self.get_boe_page_21())
        if self.include_did_in_boe:
            parts.append(self.get_boe_page_did())
        footer = f"</T2000{self.year:04d}0A0000>"
        assert len(footer) == 18
        parts.append(footer)
        return "".join(parts).encode("iso-8859-1")
