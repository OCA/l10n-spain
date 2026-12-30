# Copyright 2026 Acysos S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
"""Mapping engine from OCA l10n_es_mis_report (MIS Builder) + PGC 2008 to Modelo 200."""

from odoo.addons.mis_builder.models.accounting_none import AccountingNone

from .mod200_aeat_spec import ACCOUNTING_BOX_SPECS

# Parent -> list of child (page, box_code) pairs for bottom-up subtotal calculation.
# Boxes listed here are marked is_subtotal=True when their children carry values
# (or always if they are pure non-XSD subtotals).
SUBTOTAL_CHILDREN = {
    # Page 03 - Balance Sheet: Assets I
    ("03", "00102"): [
        ("03", "00103"),
        ("03", "00104"),
        ("03", "00105"),
        ("03", "00106"),
        ("03", "00107"),
        ("03", "00108"),
        ("03", "00700"),
        ("03", "00109"),
        ("03", "00110"),
    ],
    ("03", "00111"): [("03", "00112"), ("03", "00113"), ("03", "00114")],
    ("03", "00115"): [("03", "00116"), ("03", "00117")],
    ("03", "00118"): [
        ("03", "00119"),
        ("03", "00120"),
        ("03", "00121"),
        ("03", "00122"),
        ("03", "00123"),
        ("03", "00124"),
        ("03", "00125"),
    ],
    ("03", "00126"): [
        ("03", "00127"),
        ("03", "00128"),
        ("03", "00129"),
        ("03", "00130"),
        ("03", "00131"),
        ("03", "00132"),
        ("03", "00133"),
    ],
    ("03", "00101"): [
        ("03", "00102"),
        ("03", "00111"),
        ("03", "00115"),
        ("03", "00118"),
        ("03", "00126"),
        ("03", "00134"),
        ("03", "00135"),
    ],
    ("03", "00141"): [("03", "00142"), ("03", "00143")],
    ("03", "00144"): [("03", "00145"), ("03", "00146")],
    ("03", "00138"): [
        ("03", "00139"),
        ("03", "00140"),
        ("03", "00141"),
        ("03", "00144"),
        ("03", "00147"),
        ("03", "00148"),
        ("03", "00701"),
    ],
    # Page 04 - Balance Sheet: Assets II
    ("04", "00150"): [("04", "00151"), ("04", "00152")],
    ("04", "00149"): [
        ("04", "00150"),
        ("04", "00153"),
        ("04", "00154"),
        ("04", "00155"),
        ("04", "00156"),
        ("04", "00157"),
        ("04", "00158"),
        ("04", "00159"),
    ],
    ("04", "00160"): [
        ("04", "00161"),
        ("04", "00162"),
        ("04", "00163"),
        ("04", "00164"),
        ("04", "00165"),
        ("04", "00166"),
        ("04", "00167"),
    ],
    ("04", "00168"): [
        ("04", "00169"),
        ("04", "00170"),
        ("04", "00171"),
        ("04", "00172"),
        ("04", "00173"),
        ("04", "00174"),
        ("04", "00175"),
    ],
    ("04", "00177"): [("04", "00178"), ("04", "00179")],
    ("03", "00136"): [
        ("03", "00137"),
        ("03", "00138"),
        ("04", "00149"),
        ("04", "00160"),
        ("04", "00168"),
        ("04", "00176"),
        ("04", "00177"),
    ],
    ("04", "00180"): [("03", "00101"), ("03", "00136")],
    # Page 05 - Balance Sheet: Equity and Liabilities I
    ("05", "00187"): [
        ("05", "00188"),
        ("05", "00189"),
        ("05", "00764"),
        ("05", "00765"),
    ],
    ("05", "00191"): [
        ("05", "00192"),
        ("05", "00193"),
        ("05", "00702"),
        ("05", "01001"),
        ("05", "01002"),
        ("05", "00712"),
        ("05", "00766"),
        ("05", "00767"),
    ],
    ("05", "00195"): [("05", "00196"), ("05", "00197")],
    ("05", "00186"): [
        ("05", "00187"),
        ("05", "00190"),
        ("05", "00191"),
        ("05", "00194"),
        ("05", "00195"),
        ("05", "00198"),
        ("05", "00199"),
        ("05", "00200"),
        ("05", "00768"),
        ("05", "00769"),
        ("05", "00201"),
    ],
    ("05", "00202"): [
        ("05", "00203"),
        ("05", "00204"),
        ("05", "00205"),
        ("05", "00206"),
        ("05", "00207"),
    ],
    ("05", "00185"): [
        ("05", "00186"),
        ("05", "00202"),
        ("05", "00208"),
        ("05", "00209"),
    ],
    ("05", "00781"): [("05", "00782"), ("05", "00783"), ("05", "00784")],
    ("05", "00211"): [
        ("05", "00212"),
        ("05", "00213"),
        ("05", "00214"),
        ("05", "00215"),
    ],
    ("05", "00216"): [
        ("05", "00217"),
        ("05", "00218"),
        ("05", "00219"),
        ("05", "00220"),
        ("05", "00221"),
        ("05", "00222"),
    ],
    ("05", "00210"): [
        ("05", "00780"),
        ("05", "00781"),
        ("05", "00211"),
        ("05", "00216"),
        ("05", "00223"),
        ("05", "00224"),
        ("05", "00225"),
        ("05", "00226"),
        ("05", "00227"),
    ],
    # Page 06 - Balance Sheet: Equity and Liabilities II
    ("06", "00786"): [("06", "00787"), ("06", "00788"), ("06", "00789")],
    ("06", "00230"): [("06", "00703"), ("06", "00704")],
    ("06", "00231"): [
        ("06", "00232"),
        ("06", "00233"),
        ("06", "00234"),
        ("06", "00235"),
        ("06", "00236"),
        ("06", "00237"),
    ],
    ("06", "00240"): [("06", "00241"), ("06", "00242")],
    ("06", "00239"): [
        ("06", "00240"),
        ("06", "00243"),
        ("06", "00244"),
        ("06", "00245"),
        ("06", "00246"),
        ("06", "00247"),
        ("06", "00248"),
        ("06", "00249"),
    ],
    ("06", "00228"): [
        ("06", "00785"),
        ("06", "00786"),
        ("06", "00229"),
        ("06", "00230"),
        ("06", "00231"),
        ("06", "00238"),
        ("06", "00239"),
        ("06", "00250"),
        ("06", "00251"),
    ],
    ("06", "00252"): [("05", "00185"), ("05", "00210"), ("06", "00228")],
    # Page 07 - Profit and Loss Statement I
    ("07", "00705"): [("07", "00706"), ("07", "00707"), ("07", "00708")],
    ("07", "00255"): [
        ("07", "00256"),
        ("07", "00257"),
        ("07", "00711"),
        ("07", "00705"),
    ],
    ("07", "00261"): [("07", "00760"), ("07", "00761")],
    ("07", "00262"): [("07", "00762"), ("07", "00763")],
    ("07", "00770"): [("07", "00771"), ("07", "00772")],
    ("07", "00260"): [
        ("07", "00261"),
        ("07", "00262"),
        ("07", "00770"),
        ("07", "00263"),
        ("07", "00264"),
    ],
    ("07", "00266"): [("07", "00267"), ("07", "00268")],
    ("07", "00265"): [("07", "00266"), ("07", "00269")],
    ("07", "00270"): [
        ("07", "00271"),
        ("07", "00790"),
        ("07", "00273"),
        ("07", "00274"),
        ("07", "00275"),
        ("07", "00276"),
        ("07", "00277"),
        ("07", "00278"),
    ],
    ("07", "00280"): [("07", "00253"), ("07", "00254")],
    ("07", "00279"): [
        ("07", "00280"),
        ("07", "00281"),
        ("07", "00282"),
        ("07", "00283"),
        ("07", "00709"),
    ],
    ("07", "00288"): [("07", "00289"), ("07", "00290")],
    ("07", "00291"): [("07", "00292"), ("07", "00293")],
    ("07", "00287"): [("07", "00288"), ("07", "00291"), ("07", "00710")],
    ("07", "00791"): [("07", "00792"), ("07", "00793")],
    ("07", "00296"): [
        ("07", "00255"),
        ("07", "00258"),
        ("07", "00259"),
        ("07", "00260"),
        ("07", "00265"),
        ("07", "00270"),
        ("07", "00279"),
        ("07", "00284"),
        ("07", "00285"),
        ("07", "00286"),
        ("07", "00287"),
        ("07", "00791"),
        ("07", "00294"),
        ("07", "00295"),
    ],
    # Page 08 - Profit and Loss Statement II
    ("08", "00298"): [("08", "00299"), ("08", "00300")],
    ("08", "00301"): [("08", "00302"), ("08", "00303"), ("08", "00794")],
    ("08", "00297"): [("08", "00298"), ("08", "00301"), ("08", "00304")],
    ("08", "00305"): [
        ("08", "00306"),
        ("08", "00307"),
        ("08", "00308"),
        ("08", "00796"),
    ],
    ("08", "00309"): [("08", "00310"), ("08", "00311")],
    ("08", "00314"): [
        ("08", "00315"),
        ("08", "00316"),
        ("08", "00317"),
        ("08", "00318"),
    ],
    ("08", "00319"): [
        ("08", "00320"),
        ("08", "00321"),
        ("08", "00322"),
        ("08", "00323"),
    ],
    ("08", "00313"): [("08", "00314"), ("08", "00319")],
    ("08", "00329"): [("08", "00330"), ("08", "00331"), ("08", "00332")],
    ("08", "00324"): [
        ("08", "00297"),
        ("08", "00305"),
        ("08", "00309"),
        ("08", "00312"),
        ("08", "00313"),
        ("08", "00329"),
    ],
    ("08", "00325"): [("07", "00296"), ("08", "00324")],
    ("08", "00327"): [("08", "00325"), ("08", "00326")],
    ("08", "00500"): [("08", "00327"), ("08", "00328")],
    # Page 09 - Statement of Changes in Equity I (Recognized income and expenses)
    ("09", "00336"): [("09", "00337"), ("09", "00338")],
    ("09", "00345"): [
        ("09", "00336"),
        ("09", "00339"),
        ("09", "00340"),
        ("09", "00341"),
        ("09", "00342"),
        ("09", "00343"),
        ("09", "00344"),
    ],
    ("09", "00346"): [("09", "00347"), ("09", "00348")],
    ("09", "00354"): [
        ("09", "00346"),
        ("09", "00349"),
        ("09", "00350"),
        ("09", "00351"),
        ("09", "00352"),
        ("09", "00353"),
    ],
    ("09", "00355"): [("09", "00500"), ("09", "00345"), ("09", "00354")],
}

# Bottom-up evaluation order so child subtotals are computed before parents.
SUBTOTAL_EVAL_ORDER = [
    ("03", "00102"),
    ("03", "00111"),
    ("03", "00115"),
    ("03", "00118"),
    ("03", "00126"),
    ("03", "00101"),
    ("03", "00141"),
    ("03", "00144"),
    ("03", "00138"),
    ("04", "00150"),
    ("04", "00149"),
    ("04", "00160"),
    ("04", "00168"),
    ("04", "00177"),
    ("03", "00136"),
    ("04", "00180"),
    ("05", "00187"),
    ("05", "00191"),
    ("05", "00195"),
    ("05", "00186"),
    ("05", "00202"),
    ("05", "00185"),
    ("05", "00781"),
    ("05", "00211"),
    ("05", "00216"),
    ("05", "00210"),
    ("06", "00786"),
    ("06", "00230"),
    ("06", "00231"),
    ("06", "00240"),
    ("06", "00239"),
    ("06", "00228"),
    ("06", "00252"),
    ("07", "00705"),
    ("07", "00255"),
    ("07", "00261"),
    ("07", "00262"),
    ("07", "00770"),
    ("07", "00260"),
    ("07", "00266"),
    ("07", "00265"),
    ("07", "00270"),
    ("07", "00280"),
    ("07", "00279"),
    ("07", "00288"),
    ("07", "00291"),
    ("07", "00287"),
    ("07", "00791"),
    ("07", "00296"),
    ("08", "00298"),
    ("08", "00301"),
    ("08", "00297"),
    ("08", "00305"),
    ("08", "00309"),
    ("08", "00314"),
    ("08", "00319"),
    ("08", "00313"),
    ("08", "00329"),
    ("08", "00324"),
    ("08", "00325"),
    ("08", "00327"),
    ("08", "00500"),
    ("09", "00336"),
    ("09", "00345"),
    ("09", "00346"),
    ("09", "00354"),
    ("09", "00355"),
]


def _num(val):
    if val is None or val is AccountingNone:
        return 0.0
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return 0.0


def _sum_prefixes(code_balances, prefixes, negate=False):
    total = 0.0
    for code, bal in code_balances.items():
        if code and any(code.startswith(pref) for pref in prefixes):
            total += bal
    return round(-total if negate else total, 2)


def _populate_balance_assets(balance_type, b_kpi, set_box):
    if balance_type == "1":
        # Normal format
        set_box("03", "00103", b_kpi("es11110"), "es11110")
        set_box("03", "00104", b_kpi("es11120"), "es11120")
        set_box("03", "00105", b_kpi("es11130"), "es11130")
        set_box("03", "00106", b_kpi("es11140"), "es11140")
        set_box("03", "00107", b_kpi("es11150"), "es11150")
        set_box("03", "00108", b_kpi("es11160"), "es11160")
        set_box("03", "00109", b_kpi("es11170"), "es11170")
        set_box("03", "00112", b_kpi("es11210"), "es11210")
        set_box("03", "00113", b_kpi("es11220"), "es11220")
        set_box("03", "00114", b_kpi("es11230"), "es11230")
        set_box("03", "00116", b_kpi("es11310"), "es11310")
        set_box("03", "00117", b_kpi("es11320"), "es11320")
        set_box("03", "00119", b_kpi("es11410"), "es11410")
        set_box("03", "00120", b_kpi("es11420"), "es11420")
        set_box("03", "00121", b_kpi("es11430"), "es11430")
        set_box("03", "00122", b_kpi("es11440"), "es11440")
        set_box("03", "00123", b_kpi("es11450"), "es11450")
        set_box("03", "00124", b_kpi("es11460"), "es11460")
        set_box("03", "00127", b_kpi("es11510"), "es11510")
        set_box("03", "00128", b_kpi("es11520"), "es11520")
        set_box("03", "00129", b_kpi("es11530"), "es11530")
        set_box("03", "00130", b_kpi("es11540"), "es11540")
        set_box("03", "00131", b_kpi("es11550"), "es11550")
        set_box("03", "00132", b_kpi("es11560"), "es11560")
        set_box("03", "00134", b_kpi("es11600"), "es11600")
        set_box("03", "00135", b_kpi("es11700"), "es11700")
        set_box("03", "00137", b_kpi("es12100"), "es12100")
        set_box("03", "00139", b_kpi("es12210"), "es12210")
        set_box("03", "00140", b_kpi("es12220"), "es12220")
        set_box("03", "00142", b_kpi("es12231"), "es12231")
        set_box("03", "00143", b_kpi("es12230") - b_kpi("es12231"), "es12230")
        set_box("03", "00145", b_kpi("es12241"), "es12241")
        set_box("03", "00146", b_kpi("es12240") - b_kpi("es12241"), "es12240")
        set_box("03", "00147", b_kpi("es12250"), "es12250")
        set_box("03", "00148", b_kpi("es12260"), "es12260")
        set_box("04", "00151", b_kpi("es12311"), "es12311")
        set_box("04", "00152", b_kpi("es12310") - b_kpi("es12311"), "es12310")
        set_box("04", "00153", b_kpi("es12320"), "es12320")
        set_box("04", "00154", b_kpi("es12330"), "es12330")
        set_box("04", "00155", b_kpi("es12340"), "es12340")
        set_box("04", "00156", b_kpi("es12350"), "es12350")
        set_box("04", "00157", b_kpi("es12360"), "es12360")
        set_box("04", "00158", b_kpi("es12370"), "es12370")
        set_box("04", "00161", b_kpi("es12410"), "es12410")
        set_box("04", "00162", b_kpi("es12420"), "es12420")
        set_box("04", "00163", b_kpi("es12430"), "es12430")
        set_box("04", "00164", b_kpi("es12440"), "es12440")
        set_box("04", "00165", b_kpi("es12450"), "es12450")
        set_box("04", "00166", b_kpi("es12460"), "es12460")
        set_box("04", "00169", b_kpi("es12510"), "es12510")
        set_box("04", "00170", b_kpi("es12520"), "es12520")
        set_box("04", "00171", b_kpi("es12530"), "es12530")
        set_box("04", "00172", b_kpi("es12540"), "es12540")
        set_box("04", "00173", b_kpi("es12550"), "es12550")
        set_box("04", "00174", b_kpi("es12560"), "es12560")
        set_box("04", "00176", b_kpi("es12600"), "es12600")
        set_box("04", "00178", b_kpi("es12710"), "es12710")
        set_box("04", "00179", b_kpi("es12720"), "es12720")
    else:
        # Abbreviated ('2') or SME ('3') format
        set_box("03", "00110", b_kpi("es11100"), "es11100")
        set_box("03", "00111", b_kpi("es11200"), "es11200")
        set_box("03", "00115", b_kpi("es11300"), "es11300")
        set_box("03", "00125", b_kpi("es11400"), "es11400")
        set_box("03", "00133", b_kpi("es11500"), "es11500")
        set_box("03", "00134", b_kpi("es11600"), "es11600")
        set_box("03", "00135", b_kpi("es11700"), "es11700")
        if balance_type == "2":
            set_box("03", "00137", b_kpi("es12100"), "es12100")
        set_box("03", "00138", b_kpi("es12200"), "es12200")
        set_box("04", "00151", b_kpi("es12381"), "es12381")
        set_box("04", "00152", b_kpi("es12380") - b_kpi("es12381"), "es12380")
        set_box("04", "00158", b_kpi("es12370"), "es12370")
        set_box("04", "00159", b_kpi("es12390"), "es12390")
        set_box("04", "00167", b_kpi("es12400"), "es12400")
        set_box("04", "00175", b_kpi("es12500"), "es12500")
        set_box("04", "00176", b_kpi("es12600"), "es12600")
        set_box("04", "00177", b_kpi("es12700"), "es12700")


def _populate_balance_equity_liabilities(balance_type, b_kpi, ending_balances, set_box):
    set_box("05", "00188", b_kpi("es21110"), "es21110")
    set_box("05", "00189", b_kpi("es21120"), "es21120")
    set_box("05", "00190", b_kpi("es21200"), "es21200")
    set_box("05", "00194", b_kpi("es21400"), "es21400")
    set_box("05", "00198", b_kpi("es21600"), "es21600")
    set_box("05", "00199", b_kpi("es21700"), "es21700")
    set_box("05", "00200", b_kpi("es21800"), "es21800")
    set_box("05", "00209", b_kpi("es23000"), "es23000")
    set_box("05", "00223", b_kpi("es31300"), "es31300")
    set_box("05", "00224", b_kpi("es31400"), "es31400")
    set_box("05", "00225", b_kpi("es31500"), "es31500")
    set_box("05", "00226", b_kpi("es31600"), "es31600")
    set_box("05", "00227", b_kpi("es31700"), "es31700")
    set_box("06", "00238", b_kpi("es32400"), "es32400")
    set_box("06", "00250", b_kpi("es32600"), "es32600")
    set_box("06", "00251", b_kpi("es32700"), "es32700")

    if balance_type == "1":
        set_box("05", "00192", b_kpi("es21310"), "es21310")
        set_box("05", "01001", b_kpi("es21330"), "es21330")
        lev_res = _sum_prefixes(ending_balances, ("1147",), negate=True)
        set_box("05", "01002", lev_res, "1147%")
        set_box("05", "00193", b_kpi("es21320") - lev_res, "es21320")
        set_box("05", "00196", b_kpi("es21510"), "es21510")
        set_box("05", "00197", b_kpi("es21520"), "es21520")
        set_box("05", "00201", b_kpi("es21900"), "es21900")
        set_box("05", "00203", b_kpi("es22100"), "es22100")
        set_box("05", "00204", b_kpi("es22200"), "es22200")
        set_box("05", "00205", b_kpi("es22300"), "es22300")
        set_box("05", "00206", b_kpi("es22400"), "es22400")
        set_box("05", "00207", b_kpi("es22500"), "es22500")
        set_box("05", "00212", b_kpi("es31110"), "es31110")
        set_box("05", "00213", b_kpi("es31120"), "es31120")
        set_box("05", "00214", b_kpi("es31130"), "es31130")
        set_box("05", "00215", b_kpi("es31140"), "es31140")
        set_box("05", "00217", b_kpi("es31210"), "es31210")
        set_box("05", "00218", b_kpi("es31220"), "es31220")
        set_box("05", "00219", b_kpi("es31230"), "es31230")
        set_box("05", "00220", b_kpi("es31240"), "es31240")
        set_box("05", "00221", b_kpi("es31250"), "es31250")
        set_box("06", "00229", b_kpi("es32100"), "es32100")
        set_box("06", "00704", b_kpi("es32200"), "es32200")
        set_box("06", "00232", b_kpi("es32310"), "es32310")
        set_box("06", "00233", b_kpi("es32320"), "es32320")
        set_box("06", "00234", b_kpi("es32330"), "es32330")
        set_box("06", "00235", b_kpi("es32340"), "es32340")
        set_box("06", "00236", b_kpi("es32350"), "es32350")
        set_box("06", "00241", b_kpi("es32511"), "es32511")
        set_box("06", "00242", b_kpi("es32510") - b_kpi("es32511"), "es32510")
        set_box("06", "00243", b_kpi("es32520"), "es32520")
        set_box("06", "00244", b_kpi("es32530"), "es32530")
        set_box("06", "00245", b_kpi("es32540"), "es32540")
        set_box("06", "00246", b_kpi("es32550"), "es32550")
        set_box("06", "00247", b_kpi("es32560"), "es32560")
        set_box("06", "00248", b_kpi("es32570"), "es32570")
    else:
        set_box("05", "01001", b_kpi("es21350"), "es21350")
        lev_res = _sum_prefixes(ending_balances, ("1147",), negate=True)
        set_box("05", "01002", lev_res, "1147%")
        set_box("05", "00193", b_kpi("es21360") - lev_res, "es21360")
        set_box("05", "00195", b_kpi("es21500"), "es21500")
        if balance_type == "2":
            set_box("05", "00201", b_kpi("es21900"), "es21900")
            set_box("05", "00202", b_kpi("es22000"), "es22000")
            set_box("06", "00229", b_kpi("es32100"), "es32100")
        else:
            set_box("05", "00208", b_kpi("es22000"), "es22000")
        set_box("05", "00211", b_kpi("es31100"), "es31100")
        set_box("05", "00218", b_kpi("es31220"), "es31220")
        set_box("05", "00219", b_kpi("es31230"), "es31230")
        set_box("05", "00222", b_kpi("es31290"), "es31290")
        set_box("06", "00230", b_kpi("es32200"), "es32200")
        set_box("06", "00233", b_kpi("es32320"), "es32320")
        set_box("06", "00234", b_kpi("es32330"), "es32330")
        set_box("06", "00237", b_kpi("es32390"), "es32390")
        set_box("06", "00241", b_kpi("es32581"), "es32581")
        set_box("06", "00242", b_kpi("es32580") - b_kpi("es32581"), "es32580")
        set_box("06", "00249", b_kpi("es32590"), "es32590")


def _populate_pyg(pyg_type, p_kpi, period_balances, set_box):
    if pyg_type == "1":
        set_box("07", "00256", p_kpi("es40110"), "es40110")
        set_box("07", "00257", p_kpi("es40120"), "es40120")
    else:
        set_box("07", "00255", p_kpi("es40100"), "es40100")

    set_box("07", "00258", p_kpi("es40200"), "es40200")
    set_box("07", "00259", p_kpi("es40300"), "es40300")

    # 4. Supplies (leaf XSD breakdown preserving exact es40400 total)
    aprov_total = p_kpi("es40400")
    c_760 = _sum_prefixes(period_balances, ("600", "6060", "6080", "6090"), negate=True)
    c_761 = _sum_prefixes(period_balances, ("610",), negate=True)
    c_762 = _sum_prefixes(
        period_balances,
        ("601", "602", "6061", "6062", "6081", "6082", "6091", "6092"),
        negate=True,
    )
    c_763 = _sum_prefixes(period_balances, ("611", "612"), negate=True)
    c_263 = _sum_prefixes(period_balances, ("607",), negate=True)
    c_264 = round(aprov_total - (c_760 + c_761 + c_762 + c_763 + c_263), 2)
    set_box("07", "00760", c_760, "600%")
    set_box("07", "00761", c_761, "610%")
    set_box("07", "00762", c_762, "601%,602%")
    set_box("07", "00763", c_763, "611%,612%")
    set_box("07", "00263", c_263, "607%")
    set_box("07", "00264", c_264, "es40440")

    # 5. Other operating income (preserving exact es40500)
    other_inc_total = p_kpi("es40500")
    c_269 = _sum_prefixes(period_balances, ("740", "747"), negate=True)
    c_267 = _sum_prefixes(period_balances, ("752",), negate=True)
    c_268 = round(other_inc_total - c_269 - c_267, 2)
    set_box("07", "00267", c_267, "752%")
    set_box("07", "00268", c_268, "es40510")
    set_box("07", "00269", c_269, "es40520")

    # 6. Staff costs (preserving exact es40600)
    staff_total = p_kpi("es40600")
    c_271 = _sum_prefixes(period_balances, ("640",), negate=True)
    c_273 = _sum_prefixes(period_balances, ("641",), negate=True)
    c_274 = _sum_prefixes(period_balances, ("642",), negate=True)
    c_275 = _sum_prefixes(period_balances, ("643",), negate=True)
    c_276 = _sum_prefixes(period_balances, ("645",), negate=True)
    c_278 = (
        _sum_prefixes(period_balances, ("644", "7950", "7957"), negate=True)
        if pyg_type in ("1", "2")
        else _sum_prefixes(period_balances, ("644",), negate=True)
    )
    c_277 = round(staff_total - (c_271 + c_273 + c_274 + c_275 + c_276 + c_278), 2)
    set_box("07", "00271", c_271, "640%")
    set_box("07", "00273", c_273, "641%")
    set_box("07", "00274", c_274, "642%")
    set_box("07", "00275", c_275, "643%")
    set_box("07", "00276", c_276, "645%")
    set_box("07", "00277", c_277, "649%")
    set_box("07", "00278", c_278, "es40630")

    # 7. Other operating expenses (preserving exact es40700)
    other_exp_total = p_kpi("es40700")
    c_62_all = _sum_prefixes(period_balances, ("62",), negate=True)
    c_253 = _sum_prefixes(period_balances, ("623",), negate=True)
    c_254 = round(c_62_all - c_253, 2)
    c_281 = _sum_prefixes(period_balances, ("631", "634", "636", "639"), negate=True)
    c_282 = _sum_prefixes(
        period_balances, ("650", "694", "695", "794", "7954"), negate=True
    )
    c_283 = round(other_exp_total - (c_253 + c_254 + c_281 + c_282), 2)
    set_box("07", "00253", c_253, "623%")
    set_box("07", "00254", c_254, "es40710")
    set_box("07", "00281", c_281, "es40720")
    set_box("07", "00282", c_282, "es40730")
    set_box("07", "00283", c_283, "es40740")

    set_box("07", "00284", p_kpi("es40800"), "es40800")
    set_box("07", "00285", p_kpi("es40900"), "es40900")
    set_box("07", "00286", p_kpi("es41000"), "es41000")

    # 11. Impairment and gains/losses on disposals of non-current assets (es41100)
    det_enaj_total = p_kpi("es41100")
    c_289 = _sum_prefixes(period_balances, ("690", "691", "692"), negate=True)
    c_290 = _sum_prefixes(period_balances, ("790", "791", "792"), negate=True)
    c_292 = _sum_prefixes(period_balances, ("770", "771", "772"), negate=True)
    c_293 = round(det_enaj_total - (c_289 + c_290 + c_292), 2)
    set_box("07", "00289", c_289, "690%-692%")
    set_box("07", "00290", c_290, "790%-792%")
    set_box("07", "00292", c_292, "770%-772%")
    set_box("07", "00293", c_293, "670%-672%")

    if pyg_type in ("1", "2"):
        set_box("07", "00294", p_kpi("es41200"), "es41200")
    set_box("07", "00295", p_kpi("es41300"), "es41300")

    # Page 08 - Financial result and income tax
    fin_inc_total = p_kpi("es41400")
    c_299 = _sum_prefixes(period_balances, ("7600", "7601"), negate=True)
    c_300 = _sum_prefixes(period_balances, ("760",), negate=True) - c_299
    c_304 = p_kpi("es41430")
    c_302 = _sum_prefixes(
        period_balances,
        ("7610", "7611", "76200", "76201", "76210", "76211"),
        negate=True,
    )
    c_303 = round(fin_inc_total - (c_299 + c_300 + c_304 + c_302), 2)
    set_box("08", "00299", c_299, "es41411")
    set_box("08", "00300", c_300, "es41412")
    set_box("08", "00302", c_302, "es41421")
    set_box("08", "00303", c_303, "es41422")
    set_box("08", "00304", c_304, "es41430")

    fin_exp_total = p_kpi("es41500")
    c_306 = _sum_prefixes(
        period_balances,
        (
            "6610",
            "6611",
            "6615",
            "6616",
            "6620",
            "6621",
            "6640",
            "6641",
            "6650",
            "6651",
            "6654",
            "6655",
        ),
        negate=True,
    )
    c_308 = _sum_prefixes(period_balances, ("660",), negate=True)
    c_307 = round(fin_exp_total - c_306 - c_308, 2)
    set_box("08", "00306", c_306, "es41510")
    set_box("08", "00307", c_307, "es41520")
    set_box("08", "00308", c_308, "es41530")

    if pyg_type == "1":
        set_box("08", "00310", p_kpi("es41610"), "es41610")
        set_box("08", "00311", p_kpi("es41620"), "es41620")
    else:
        set_box("08", "00309", p_kpi("es41600"), "es41600")

    set_box("08", "00312", p_kpi("es41700"), "es41700")

    fin_det_total = p_kpi("es41800")
    c_314_all = _sum_prefixes(
        period_balances,
        ("696", "697", "698", "699", "796", "797", "798", "799"),
        negate=True,
    )
    if pyg_type == "1":
        c_315 = _sum_prefixes(
            period_balances,
            ("6960", "6961", "6970", "6971", "6980", "6981", "6990", "6991"),
            negate=True,
        )
        c_316 = (
            _sum_prefixes(period_balances, ("696", "697", "698", "699"), negate=True)
            - c_315
        )
        c_317 = _sum_prefixes(
            period_balances,
            ("7960", "7961", "7970", "7971", "7980", "7981", "7990", "7991"),
            negate=True,
        )
        c_318 = round(c_314_all - c_315 - c_316 - c_317, 2)
        set_box("08", "00315", c_315, "6960%-6991%")
        set_box("08", "00316", c_316, "696%-699%")
        set_box("08", "00317", c_317, "7960%-7991%")
        set_box("08", "00318", c_318, "796%-799%")
        c_320 = _sum_prefixes(
            period_balances, ("7660", "7661", "7730", "7731"), negate=True
        )
        c_321 = (
            _sum_prefixes(period_balances, ("766", "773", "775"), negate=True) - c_320
        )
        c_322 = _sum_prefixes(
            period_balances, ("6660", "6661", "6730", "6731"), negate=True
        )
        c_323 = round(fin_det_total - c_314_all - c_320 - c_321 - c_322, 2)
        set_box("08", "00320", c_320, "7660%-7731%")
        set_box("08", "00321", c_321, "766%,773%,775%")
        set_box("08", "00322", c_322, "6660%-6731%")
        set_box("08", "00323", c_323, "666%,667%,673%,675%")
    else:
        set_box("08", "00314", c_314_all, "es41810")
        set_box("08", "00319", round(fin_det_total - c_314_all, 2), "es41820")
        set_box("08", "00330", p_kpi("es42110"), "es42110")
        set_box("08", "00331", p_kpi("es42120"), "es42120")
        set_box("08", "00332", p_kpi("es42130"), "es42130")

    set_box("08", "00326", p_kpi("es41900"), "es41900")
    if pyg_type == "1":
        set_box("08", "00328", p_kpi("es42000"), "es42000")


def _populate_ecpn_variations_by_type(ecpn_type, deltas, set_box):
    end_curr_res = deltas["end_curr_res"]
    delta_grants_direct = deltas["delta_grants_direct"]
    if ecpn_type == "1":
        set_box("11", "00457", end_curr_res)
        set_box("11", "00463", end_curr_res)
        if delta_grants_direct:
            set_box("11", "00504", delta_grants_direct)
            set_box("11", "00505", delta_grants_direct)
            set_box("11", "00476", delta_grants_direct)
            set_box("11", "00477", delta_grants_direct)
        box_map = [
            ("10", "00732", deltas["delta_reserves"]),
            ("10", "00734", deltas["delta_prior_res"]),
            ("11", "00736", deltas["delta_prev_curr_res"]),
            ("11", "00738", deltas["delta_other_instr"]),
            ("11", "00739", deltas["delta_val_adj"]),
            ("11", "00740", deltas["end_adj_pn"]),
            ("11", "00741", deltas["delta_grants_other"]),
        ]
    else:
        # Abbreviated Statement of Changes in Equity (ecpn_type == '2')
        # uses parent rows I (00443..) and III (00618..)
        set_box("11", "00443", end_curr_res)
        if delta_grants_direct:
            set_box("11", "00448", delta_grants_direct)
        box_map = [
            ("10", "00621", deltas["delta_reserves"]),
            ("10", "00623", deltas["delta_prior_res"]),
            ("11", "00625", deltas["delta_prev_curr_res"]),
            ("11", "00627", deltas["delta_other_instr"]),
            ("11", "00628", deltas["delta_val_adj"]),
            ("11", "00629", deltas["end_adj_pn"]),
            ("11", "00630", deltas["delta_grants_other"]),
        ]
    set_box("11", "00449", round(end_curr_res + delta_grants_direct, 2))
    for page, box_code, val in box_map:
        if val:
            set_box(page, box_code, val)


def _populate_ecpn(ecpn_type, e_kpi, opening_balances, values, set_box):
    set_box("09", "00500", values[("08", "00500")], "es49500")
    set_box("09", "00337", e_kpi("es50011"), "es50011")
    set_box("09", "00338", e_kpi("es50012"), "es50012")
    set_box("09", "00339", e_kpi("es50020"), "es50020")
    set_box("09", "00340", e_kpi("es50030"), "es50030")
    set_box("09", "00341", e_kpi("es50040"), "es50040")
    set_box("09", "00342", e_kpi("es50050"), "es50050")
    set_box("09", "00343", e_kpi("es50060"), "es50060")
    set_box("09", "00344", e_kpi("es50070"), "es50070")
    set_box("09", "00347", e_kpi("es50081"), "es50081")
    set_box("09", "00348", e_kpi("es50082"), "es50082")
    set_box("09", "00349", e_kpi("es50090"), "es50090")
    set_box("09", "00350", e_kpi("es50100"), "es50100")
    set_box("09", "00351", e_kpi("es50110"), "es50110")
    set_box("09", "00352", e_kpi("es50120"), "es50120")
    set_box("09", "00353", e_kpi("es50130"), "es50130")
    recompute_subtotals(values)

    # Populate ECPN II & III opening/adjusted/variations/ending equity columns
    op_cap = _sum_prefixes(opening_balances, ("100", "101", "102"), negate=True)
    op_cap_uncalled = _sum_prefixes(opening_balances, ("1030", "1040"), negate=True)
    op_share_prem = _sum_prefixes(opening_balances, ("110",), negate=True)
    op_reserves = _sum_prefixes(
        opening_balances, ("112", "113", "114", "115", "119"), negate=True
    )
    op_treasury = _sum_prefixes(opening_balances, ("108", "109"), negate=True)
    op_prior_res = _sum_prefixes(opening_balances, ("120", "121"), negate=True)
    op_partner_contrib = _sum_prefixes(opening_balances, ("118",), negate=True)
    op_curr_res = _sum_prefixes(opening_balances, ("129",), negate=True)
    op_div_interim = _sum_prefixes(opening_balances, ("557",), negate=True)
    op_other_instr = _sum_prefixes(opening_balances, ("111",), negate=True)
    op_val_adj = _sum_prefixes(
        opening_balances, ("133", "134", "135", "136", "137"), negate=True
    )
    op_grants = _sum_prefixes(opening_balances, ("130", "131", "132"), negate=True)
    op_total = round(
        op_cap
        + op_cap_uncalled
        + op_share_prem
        + op_reserves
        + op_treasury
        + op_prior_res
        + op_partner_contrib
        + op_curr_res
        + op_div_interim
        + op_other_instr
        + op_val_adj
        + op_grants,
        2,
    )

    # Ending equity columns from Balance Page 05
    end_cap = values[("05", "00188")]
    end_cap_uncalled = values[("05", "00189")]
    end_share_prem = values[("05", "00190")]
    end_reserves = values[("05", "00191")]
    end_treasury = values[("05", "00194")]
    end_prior_res = values[("05", "00195")]
    end_partner_contrib = values[("05", "00198")]
    end_curr_res = values[("05", "00199")]
    end_div_interim = values[("05", "00200")]
    end_other_instr = values[("05", "00201")]
    end_val_adj = values[("05", "00202")]
    end_adj_pn = values[("05", "00208")]
    end_grants = values[("05", "00209")]
    end_total = values[("05", "00185")]

    # Period variations
    delta_cap = round(end_cap - op_cap, 2)
    delta_cap_uncalled = round(end_cap_uncalled - op_cap_uncalled, 2)
    delta_share_prem = round(end_share_prem - op_share_prem, 2)
    delta_reserves = round(end_reserves - op_reserves, 2)
    delta_treasury = round(end_treasury - op_treasury, 2)
    delta_prior_res = round(end_prior_res - op_prior_res, 2)
    delta_partner_contrib = round(end_partner_contrib - op_partner_contrib, 2)
    delta_prev_curr_res = round(-op_curr_res, 2)
    delta_div_interim = round(end_div_interim - op_div_interim, 2)
    delta_other_instr = round(end_other_instr - op_other_instr, 2)
    delta_grants_direct = round(e_kpi("es50040") + e_kpi("es50100"), 2)
    delta_val_adj = round(
        end_val_adj
        - op_val_adj
        - (values[("09", "00345")] + values[("09", "00354")] - delta_grants_direct),
        2,
    )
    delta_grants_other = round(end_grants - op_grants - delta_grants_direct, 2)

    for box_code, val in [
        ("00380", op_cap),
        ("00381", op_cap_uncalled),
        ("00382", op_share_prem),
        ("00383", op_reserves),
        ("00384", op_treasury),
        ("00385", op_prior_res),
        ("00386", op_partner_contrib),
        ("00422", op_cap),
        ("00423", op_cap_uncalled),
        ("00424", op_share_prem),
        ("00425", op_reserves),
        ("00426", op_treasury),
        ("00427", op_prior_res),
        ("00428", op_partner_contrib),
        ("00632", end_cap),
        ("00633", end_cap_uncalled),
        ("00634", end_share_prem),
        ("00635", end_reserves),
        ("00636", end_treasury),
        ("00637", end_prior_res),
        ("00638", end_partner_contrib),
    ]:
        if ("10", box_code) in values:
            set_box("10", box_code, val)

    # Capital increases / decreases & shareholder operations (Page 10)
    if delta_cap >= 0:
        set_box("10", "00520", delta_cap)
        set_box("10", "00521", delta_cap_uncalled)
        set_box("10", "00522", max(0.0, delta_share_prem))
        if delta_share_prem < 0:
            set_box("10", "00536", delta_share_prem)
    else:
        set_box("10", "00534", delta_cap)
        set_box("10", "00535", delta_cap_uncalled)
        set_box("10", "00536", delta_share_prem)
    set_box("10", "00506", delta_cap)
    set_box("10", "00507", delta_cap_uncalled)
    set_box("10", "00508", delta_share_prem)
    if delta_treasury:
        set_box("10", "00580", delta_treasury)
        set_box("10", "00510", delta_treasury)
    if delta_partner_contrib:
        set_box("10", "00610", delta_partner_contrib)
        set_box("10", "00512", delta_partner_contrib)

    # Current year PyG result & recognized income/expense in ECPN II (Page 11)
    _populate_ecpn_variations_by_type(
        ecpn_type,
        {
            "end_curr_res": end_curr_res,
            "delta_grants_direct": delta_grants_direct,
            "delta_reserves": delta_reserves,
            "delta_prior_res": delta_prior_res,
            "delta_prev_curr_res": delta_prev_curr_res,
            "delta_other_instr": delta_other_instr,
            "delta_val_adj": delta_val_adj,
            "end_adj_pn": end_adj_pn,
            "delta_grants_other": delta_grants_other,
        },
        set_box,
    )

    if delta_div_interim:
        set_box("11", "00570", delta_div_interim)
        set_box("11", "00575", delta_div_interim)
        set_box("11", "00514", delta_div_interim)

    cap_inc_row_total = round(
        (max(delta_cap, 0.0))
        + (delta_cap_uncalled if delta_cap >= 0 else 0.0)
        + (max(0.0, delta_share_prem) if delta_cap >= 0 else 0.0),
        2,
    )
    if cap_inc_row_total:
        set_box("11", "00533", cap_inc_row_total)
    socios_total = round(
        delta_cap
        + delta_cap_uncalled
        + delta_share_prem
        + delta_treasury
        + delta_partner_contrib
        + delta_div_interim,
        2,
    )
    if socios_total:
        set_box("11", "00519", socios_total)
    other_var_total = round(
        delta_reserves
        + delta_prior_res
        + delta_prev_curr_res
        + delta_other_instr
        + delta_val_adj
        + end_adj_pn
        + delta_grants_other,
        2,
    )
    if other_var_total:
        set_box("11", "00742" if ecpn_type == "1" else "00631", other_var_total)
        set_box("11", "00631", other_var_total)

    for box_code, val in [
        ("00387", op_curr_res),
        ("00388", op_div_interim),
        ("00389", op_other_instr),
        ("00390", op_val_adj),
        ("00392", op_grants),
        ("00393", op_total),
        ("00429", op_curr_res),
        ("00430", op_div_interim),
        ("00431", op_other_instr),
        ("00432", op_val_adj),
        ("00434", op_grants),
        ("00435", op_total),
        ("00639", end_curr_res),
        ("00640", end_div_interim),
        ("00641", end_other_instr),
        ("00642", end_val_adj),
        ("00643", end_adj_pn),
        ("00644", end_grants),
        ("00645", end_total),
    ]:
        if ("11", box_code) in values:
            set_box("11", box_code, val)


def compute_accounting_box_values(
    balance_type,
    pyg_type,
    ecpn_type,
    bal_kpis,
    pyg_kpis,
    ecpn_kpis,
    period_balances,
    opening_balances,
    ending_balances,
):
    """Compute {(page, box_code): (amount, kpi_label)} across Pages 03..11."""
    values = {(spec["page"], spec["box_code"]): 0.0 for spec in ACCOUNTING_BOX_SPECS}
    kpi_refs = {}

    def set_box(page, box, val, kpi=""):
        values[(page, box)] = round(float(val or 0.0), 2)
        if kpi:
            kpi_refs[(page, box)] = kpi

    def b_kpi(code):
        return _num(bal_kpis.get(code))

    def p_kpi(code):
        return _num(pyg_kpis.get(code))

    def e_kpi(code):
        return _num(ecpn_kpis.get(code))

    _populate_balance_assets(balance_type, b_kpi, set_box)
    _populate_balance_equity_liabilities(balance_type, b_kpi, ending_balances, set_box)
    _populate_pyg(pyg_type, p_kpi, period_balances, set_box)
    recompute_subtotals(values)
    if ecpn_type != "0":
        _populate_ecpn(ecpn_type, e_kpi, opening_balances, values, set_box)

    return values, kpi_refs


def recompute_subtotals(values):
    """Bottom-up recomputation of all Balance, PyG and ECPN I subtotals.

    For dual-mode XSD parent boxes (like 00111, 00115, 00138, 00177, 00255, etc.),
    if all children are 0.0 (Abreviado/PYMES mode), keep the direct value on the parent;
    if any child is non-zero (Normal mode), replace parent with sum(children).
    For pure non-XSD subtotal boxes (00101, 00102, 00180, 00185, 00252, 00296, 00500),
    always compute sum(children).
    """
    xsd_set = {(s["page"], s["box_code"]) for s in ACCOUNTING_BOX_SPECS if s["is_xsd"]}
    for parent_key in SUBTOTAL_EVAL_ORDER:
        children = SUBTOTAL_CHILDREN[parent_key]
        children_sum = round(sum(values.get(ch, 0.0) for ch in children), 2)
        has_nonzero_child = any(abs(values.get(ch, 0.0)) >= 0.005 for ch in children)
        if parent_key not in xsd_set or has_nonzero_child:
            values[parent_key] = children_sum
    return values
