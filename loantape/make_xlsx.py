"""Write the loan tape workbook (openpyxl) with live formulas on the Funds sheet."""
import json, pathlib
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = pathlib.Path(__file__).parent
man = json.loads((ROOT / "manifest.json").read_text())
tape = json.load(open(ROOT / "loan_tape.json"))
A = json.load(open(ROOT / "analysis.json"))
S = A["summary"]
import datetime as _dt
PERIOD = S["period"]; PLABEL = _dt.date.fromisoformat(PERIOD).strftime("%-d %B %Y")
_q = (int(PERIOD[5:7]) - 1) // 3 + 1; QTAG = f"{PERIOD[:4]}Q{_q}"

F = "Arial"
H = Font(name=F, bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor="1F4FB8")
B = Font(name=F); BB = Font(name=F, bold=True); T = Font(name=F, bold=True, size=14); N = Font(name=F, size=9, color="555555")
BLUE = Font(name=F, color="0000FF")
wb = Workbook()

def header(ws, row, cols, widths=None):
    for i, c in enumerate(cols, 1):
        x = ws.cell(row=row, column=i, value=c); x.font = H; x.fill = HF; x.alignment = Alignment(wrap_text=True, vertical="center")
    if widths:
        for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)

# ---------------- README ----------------
ws = wb.active; ws.title = "README"
lines = [
    ("The 5% Gate: BDC Loan Tape", T),
    (f"Schedules of investments at {PLABEL} for {S['funds']} business development companies, parsed from their 10-Q (or 10-K, for fiscal year-ends) XBRL filings on SEC EDGAR. Funds that had not yet filed for this date are left out.", B),
    ("Built by Daniele Mauri with Claude. Research use only; not investment advice.", B),
    ("", B),
    ("Sheets", BB),
    ("Funds: one row per fund. Every figure is a live formula over the 'Loan Tape' sheet, so it recalculates if you edit or filter the tape.", B),
    ("Loan Tape: one row per investment line (" + f"{len(tape):,}" + " rows). 'Mark' = fair value / principal x 100, only where 'In analysis' = 1.", B),
    ("Same Borrower, Different Marks: borrowers held by 2+ managers, largest gap in manager-level marks first.", B),
    ("Non-accrual Disagreements: borrowers one manager lists as non-accrual while another manager holds the same senior debt as accruing.", B),
    ("Stressed Borrowers: borrowers marked at or below 80 by any lender, or on non-accrual anywhere, with total exposure across the funds.", B),
    ("Validation: our computed non-accrual rates against the figures the funds themselves published.", B),
    ("Sources: the exact 10-Q filing used for each fund.", B),
    ("", B),
    ("Method and limits", BB),
    ("1. 'In analysis' = debt, principal >= $0.1m, principal and fair value both in USD, funded (cost / principal between 0.6 and 1.12), mark <= 115.", B),
    ("2. Fund-of-loans vehicles (joint ventures, senior loan funds) are excluded as borrowers. Borrower names are matched across funds after removing punctuation, parentheticals and legal suffixes. Long-form identifiers are matched against names from funds that report clean names. Matching errors are possible.", B),
    ("3. BCRED, BXSL, HLEND, FSK and KFIT do not disclose lien in their XBRL. Their positions are compared only where no holder reports a second-lien or junior tranche.", B),
    ("4. Non-accrual status comes from footnotes linked to each investment in the XBRL. Validated against published rates (see Validation).", B),
    ("5. Gaps between lenders can reflect different tranches of the same borrower (first-out / last-out, PIK tranche) rather than different valuations of the same loan.", B),
    ("6. Cross-lender comparisons are by manager: funds run by the same manager co-invest and mark identically.", B),
]
for i, (t, f) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t); c.font = f; c.alignment = Alignment(wrap_text=True)
ws.column_dimensions["A"].width = 150

# ---------------- Loan Tape ----------------
lt = wb.create_sheet("Loan Tape")
cols = ["Fund", "Manager", "Type", "Borrower", "Instrument", "Lien", "Revolver/DDTL", "Currency", "Principal ($)", "Cost ($)",
        "Fair value ($)", "In analysis", "Mark", "PIK", "Non-accrual", "Spread", "Maturity", "Name match", "Identifier in filing"]
header(lt, 1, cols, [8, 16, 11, 38, 11, 10, 9, 8, 15, 15, 15, 9, 8, 6, 9, 8, 12, 9, 90])
r = 2
for o in tape:
    inan = 1 if (o["instrument"] == "debt" and o["mark"] is not None and o["par"] and o["par"] >= 1e5 and o["mark"] <= 115) else 0
    vals = [o["fund"], o["manager"], o["type"], o["issuer"], o["instrument"], o["lien"], "Y" if o["revolver_ddtl"] else "",
            o["currency"] or "", o["par"], o["cost"], o["fv"], inan, None, "Y" if o["pik"] else "", "Y" if o["nonaccrual"] else "",
            o["spread"], o["maturity"], o["match"], o["ident"][:500]]
    for j, v in enumerate(vals, 1):
        c = lt.cell(row=r, column=j, value=v); c.font = B
    lt.cell(row=r, column=13, value=f'=IF(L{r}=1,K{r}/I{r}*100,"")').number_format = "0.0"
    for j in (9, 10, 11): lt.cell(row=r, column=j).number_format = "#,##0;(#,##0);-"
    lt.cell(row=r, column=16).number_format = "0.00%"
    r += 1
LAST = r - 1
lt.auto_filter.ref = f"A1:S{LAST}"

# ---------------- Funds (formulas) ----------------
fs = wb.create_sheet("Funds", 1)
fcols = ["Fund", "Name", "Manager", "Type", "Debt fair value ($bn)", "Positions in analysis", "Avg mark (par-weighted)",
         "% of par marked < 90", "% of par marked < 80", "% of par with PIK", "% of par PIK and marked >= 97",
         "Non-accrual % of debt cost", "Non-accrual % of debt fair value", "Mark vs other managers (pts)", "Shared borrowers compared", "Report date"]
header(fs, 1, fcols, [8, 32, 15, 11, 12, 11, 11, 11, 11, 11, 13, 12, 12, 13, 11, 11])
rng = lambda col: f"'Loan Tape'!${col}$2:${col}${LAST}"
FU, IN, INA, PAR, COST, FV, MK, PIK, NA = rng("A"), rng("E"), rng("L"), rng("I"), rng("J"), rng("K"), rng("M"), rng("N"), rng("O")
order = sorted(A["funds"].values(), key=lambda f: (f["type"], f["id"]))
for i, f in enumerate(order, 2):
    fs.cell(row=i, column=1, value=f["id"]).font = BB
    for j, v in enumerate([f["name"], f["manager"], f["type"]], 2): fs.cell(row=i, column=j, value=v).font = B
    a = f"$A{i}"
    fml = {
        5: f'=SUMIFS({FV},{FU},{a},{IN},"debt")/1E9',
        6: f"=COUNTIFS({FU},{a},{INA},1)",
        7: f'=IFERROR(SUMPRODUCT(({FU}={a})*({INA}=1),{PAR},{FV})/0+SUMPRODUCT(({FU}={a})*({INA}=1)*{FV})/SUMIFS({PAR},{FU},{a},{INA},1)*100,"")',
        8: f'=IFERROR(SUMPRODUCT(({FU}={a})*({INA}=1)*({FV}/{PAR}<0.9)*{PAR})/SUMIFS({PAR},{FU},{a},{INA},1),"")',
        9: f'=IFERROR(SUMPRODUCT(({FU}={a})*({INA}=1)*({FV}/{PAR}<0.8)*{PAR})/SUMIFS({PAR},{FU},{a},{INA},1),"")',
        10: f'=IFERROR(SUMIFS({PAR},{FU},{a},{INA},1,{PIK},"Y")/SUMIFS({PAR},{FU},{a},{INA},1),"")',
        11: f'=IFERROR(SUMPRODUCT(({FU}={a})*({INA}=1)*({PIK}="Y")*({FV}/{PAR}>=0.97)*{PAR})/SUMIFS({PAR},{FU},{a},{INA},1),"")',
        12: f'=IFERROR(SUMIFS({COST},{FU},{a},{IN},"debt",{NA},"Y",{COST},">0")/SUMIFS({COST},{FU},{a},{IN},"debt",{COST},">0"),"")',
        13: f'=IFERROR(SUMIFS({FV},{FU},{a},{IN},"debt",{NA},"Y",{FV},">0")/SUMIFS({FV},{FU},{a},{IN},"debt",{FV},">0"),"")',
    }
    # simpler, robust avg mark
    fml[7] = f'=IFERROR(SUMIFS({FV},{FU},{a},{INA},1)/SUMIFS({PAR},{FU},{a},{INA},1)*100,"")'
    fml[8] = f'=IFERROR(SUMIFS({PAR},{FU},{a},{INA},1,{MK},"<90")/SUMIFS({PAR},{FU},{a},{INA},1),"")'
    fml[9] = f'=IFERROR(SUMIFS({PAR},{FU},{a},{INA},1,{MK},"<80")/SUMIFS({PAR},{FU},{a},{INA},1),"")'
    fml[11] = f'=IFERROR(SUMIFS({PAR},{FU},{a},{INA},1,{PIK},"Y",{MK},">=97")/SUMIFS({PAR},{FU},{a},{INA},1),"")'
    for j, v in fml.items():
        c = fs.cell(row=i, column=j, value=v); c.font = Font(name=F, color="008000")
    fs.cell(row=i, column=5).number_format = "0.00"
    fs.cell(row=i, column=7).number_format = "0.0"
    for j in range(8, 14): fs.cell(row=i, column=j).number_format = "0.0%"
    c = fs.cell(row=i, column=14, value=f["vs_peers"]); c.font = BLUE; c.number_format = "+0.00;-0.00;0.00"
    fs.cell(row=i, column=15, value=f["shared_n"]).font = BLUE
    fs.cell(row=i, column=16, value=f["period"]).font = B
n = len(order) + 1
tr = n + 2
fs.cell(row=tr, column=1, value="All").font = BB
fs.cell(row=tr, column=5, value=f"=SUM(E2:E{n})").number_format = "0.0"
fs.cell(row=tr, column=6, value=f"=SUM(F2:F{n})")
fs.cell(row=tr, column=7, value=f"=SUMIFS({FV},{INA},1)/SUMIFS({PAR},{INA},1)*100").number_format = "0.0"
fs.cell(row=tr, column=10, value=f'=SUMIFS({PAR},{INA},1,{PIK},"Y")/SUMIFS({PAR},{INA},1)').number_format = "0.0%"
fs.cell(row=tr + 2, column=1, value="Green = formula over 'Loan Tape'. Blue = computed in Python by the cross-lender matching (analyze.py): a fund's par-weighted mark minus the median mark of other managers on the same senior-debt borrowers held by 3+ managers. Positive = marks above peers.").font = N
fs.cell(row=tr + 3, column=1, value=f"Source: 10-Q / 10-K filings for the period ended {PLABEL}, SEC EDGAR (see Sources sheet).").font = N

# ---------------- Dispersion ----------------
ds = wb.create_sheet("Same Borrower, Different Marks")
header(ds, 1, ["Borrower", "Managers", "Highest manager mark", "Lowest manager mark", "Gap (pts)", "Senior debt held ($m)", "Lien disclosed by all", "Any non-accrual", "Holders: fund mark (par $m)"],
       [42, 9, 11, 11, 9, 12, 10, 10, 120])
for i, d in enumerate(A["dispersion"], 2):
    hold = "; ".join(f"{h['fund']} {h['mark']} (${h['par_m']}m){' NA' if h['na'] else ''}{'' if h['lien_disclosed'] else ' †'}" for h in d["holders"])
    for j, v in enumerate([d["issuer"], d["n_mgr"], d["hi"], d["lo"], None, d["par_m"], "Y" if d["all_disclosed"] else "", "Y" if d["any_na"] else "", hold], 1):
        ds.cell(row=i, column=j, value=v).font = B
    ds.cell(row=i, column=5, value=f"=C{i}-D{i}").number_format = "0.0"
last = len(A["dispersion"]) + 3
ds.cell(row=last, column=1, value="NA = on non-accrual at that fund. † = fund does not disclose lien; compared only where no holder reports a junior tranche. Marks are par-weighted over the manager's senior positions >= $1m.").font = N

# ---------------- NA disagreements ----------------
ns = wb.create_sheet("Non-accrual Disagreements")
header(ns, 1, ["Borrower", "Holders: fund mark (par $m), NA = non-accrual"], [42, 130])
for i, d in enumerate(A["nonaccrual_disagree"], 2):
    ns.cell(row=i, column=1, value=d["issuer"]).font = B
    ns.cell(row=i, column=2, value="; ".join(f"{h['fund']} {h['mark']} (${h['par_m']}m){' NA' if h['na'] else ''}" for h in d["holders"])).font = B

# ---------------- Stressed ----------------
ss = wb.create_sheet("Stressed Borrowers")
header(ss, 1, ["Borrower", "Funds holding", "Managers", "Lowest mark", "Highest mark", "Senior debt held ($m)", "Non-accrual anywhere", "Holders: fund mark (par $m)"],
       [42, 9, 9, 10, 10, 12, 10, 120])
for i, s in enumerate(A["stressed"], 2):
    for j, v in enumerate([s["issuer"], s["n_funds"], s["n_mgr"], s["lo"], s["hi"], s["par_m"], "Y" if s["na"] else "",
                           "; ".join(f"{h['fund']} {h['mark']} (${h['par_m']}m){' NA' if h['na'] else ''}" for h in s["holders"])], 1):
        ss.cell(row=i, column=j, value=v).font = B
ss.cell(row=len(A["stressed"]) + 3, column=1, value=f"Top {len(A['stressed'])} of {S['stressed']} stressed borrowers by exposure. Senior debt only (first lien, or lien undisclosed where no junior tranche exists).").font = N

# ---------------- Validation ----------------
vs = wb.create_sheet("Validation")
header(vs, 1, ["Fund", "Published figure", "Published value", "Our computed value", "Source of published figure"], [8, 42, 14, 16, 90])
_V = json.load(open(ROOT.parent / "data" / "loantape_validation.json")) if (ROOT.parent / "data" / "loantape_validation.json").exists() else {"rows": []}
val = [(r["fund"], r["measure"] + (", " + PLABEL if _V.get("period") == PERIOD else " (published figure from " + str(_V.get("period")) + ")"), r["published"], A["funds"][r["fund"]][r["metric"]], r.get("source", ""))
       for r in _V.get("rows", []) if r["fund"] in A["funds"]]
for i, v in enumerate(val, 2):
    for j, x in enumerate(v, 1):
        c = vs.cell(row=i, column=j, value=(x / 100 if j == 4 else x)); c.font = B
    vs.cell(row=i, column=4).number_format = "0.00%"
vs.cell(row=len(val) + 3, column=1, value="Our figures cover debt investments only, excluding fund-of-loans JVs. Published rates use the whole portfolio (including equity) as the denominator, so cost-based rates computed on debt alone run higher.").font = N

# ---------------- Sources ----------------
so = wb.create_sheet("Sources")
header(so, 1, ["Fund", "Name", "Manager", "Type", "Form", "Period", "Filed", "Filing (SEC EDGAR)"], [8, 34, 16, 11, 7, 11, 11, 110])
for i, f in enumerate(sorted(man.values(), key=lambda f: f["id"]), 2):
    for j, v in enumerate([f["id"], f["name"], f["manager"], f["type"], f["form"], f["period"], f["filed"], f["url"]], 1):
        so.cell(row=i, column=j, value=v).font = B

for w in wb.worksheets:
    w.sheet_view.showGridLines = w.title not in ("README",)
wb.calculation.fullCalcOnLoad = True   # Excel computes the formulas when the file is opened
out = ROOT / f"BDC_Loan_Tape_{QTAG}.xlsx"
wb.save(out)
print("saved", out, LAST, "tape rows")
