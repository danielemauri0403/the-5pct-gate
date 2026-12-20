"""Build the loan tape: parse every instance, extract borrower names, classify instruments, compute marks."""
import json, re, pathlib, csv
from collections import defaultdict
from parse import parse

ROOT = pathlib.Path(__file__).parent
man = json.loads((ROOT / "manifest.json").read_text())

SUFFIX = {"inc", "llc", "lp", "l", "p", "ltd", "limited", "corp", "corporation", "co", "company", "plc", "gmbh",
          "sa", "sarl", "sas", "bv", "b", "v", "ab", "as", "ag", "nv", "the", "llp", "pte", "pty", "spa", "srl", "oy", "aps", "se"}
EQUITY = re.compile(r"\b(common|preferred|warrant|warrants|equity|units|unit|membership|shares|stock|class [a-z] |partnership interest|lp interest|interests)\b", re.I)
DEBT = re.compile(r"(lien|senior|secured|loan|revolv|one stop|unitranche|debt|note|bond|term|subordinat|mezz|delayed draw|ddtl|facility)", re.I)

GICS = """Aerospace & Defense|Air Freight & Logistics|Automobile Components|Auto Components|Automobiles|Banks|Beverages|Biotechnology|Broadline Retail|Building Products|Capital Markets|Chemicals|Commercial Services & Supplies|Communications Equipment|Construction & Engineering|Construction Materials|Consumer Finance|Consumer Staples Distribution & Retail|Containers & Packaging|Distributors|Diversified Consumer Services|Diversified Financial Services|Financial Services|Diversified REITs|Diversified Telecommunication Services|Electric Utilities|Electrical Equipment|Electronic Equipment, Instruments & Components|Energy Equipment & Services|Entertainment|Food Products|Food & Staples Retailing|Gas Utilities|Ground Transportation|Health Care Equipment & Supplies|Health Care Providers & Services|Health Care REITs|Health Care Technology|Healthcare Equipment & Supplies|Healthcare Providers & Services|Healthcare Technology|Hotels, Restaurants & Leisure|Household Durables|Household Products|Independent Power and Renewable Electricity Producers|Industrial Conglomerates|Insurance|Insurance Services|Interactive Media & Services|Internet & Direct Marketing Retail|IT Services|Leisure Products|Life Sciences Tools & Services|Machinery|Marine Transportation|Media|Metals & Mining|Multi-Utilities|Oil, Gas & Consumable Fuels|Paper & Forest Products|Passenger Airlines|Personal Care Products|Personal Products|Pharmaceuticals|Professional Services|Real Estate Management & Development|Road & Rail|Semiconductors & Semiconductor Equipment|Software|Specialty Retail|Technology Hardware, Storage & Peripherals|Textiles, Apparel & Luxury Goods|Tobacco|Trading Companies & Distributors|Transportation Infrastructure|Water Utilities|Wireless Telecommunication Services|Business Services|Human Resource Support Services|Education|Office Products|Retail and Consumer Products|Internet Services|Hotel, Gaming and Leisure|Financial Services|Healthcare|Health Care|Real Estate|Transportation|Utilities|Energy|Consumer Services|Commercial Services|Education Services|Diversified Support Services|Industrial Machinery|Consumer Products|Consumer Goods|Food and Beverage|Business Products|Healthcare Services""".split("|")
INDUSTRIES = sorted({g for g in GICS} | {g.replace("&", "and") for g in GICS}, key=len, reverse=True)
def norm(s):
    s = s.lower().replace("&", " and ")
    s = re.sub(r"\((?:[^()]|\([^()]*\))*\)", " ", s)      # parentheticals incl. nested
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = s.split()
    while toks and (toks[-1] in SUFFIX or toks[-1].isdigit()):
        toks.pop()
    while toks and toks[0] == "the":
        toks.pop(0)
    return " ".join(toks)

def clean_display(s):
    s = re.sub(r"(\(\d+\))+", "", s)
    s = re.sub(r"\s+\d+$", "", s.strip())
    return " ".join(s.split()).strip(" ,")

GENERIC = re.compile(r"^(funded|unfunded|investments?\b|non-affiliated|affiliated|controlled|non-controlled|credit fund|first lien|second lien|first-lien|senior|equity|debt|one stop|unitranche|.*\bissuer$)", re.I)
def pipe_issuer(fid, ident):
    segs = [x.strip() for x in ident.split("|") if x.strip()]
    for sgm in segs:
        if not GENERIC.match(sgm):
            return clean_display(sgm)
    return clean_display(segs[0])

# ---------- pass 1: parse, pipe names ----------
rows = []
for fid, m in man.items():
    for r in parse(ROOT / "raw" / m["file"], m["period"]):
        r["fund"] = fid
        rows.append(r)

dictionary = {}
IND_NORM = {norm(i) for i in INDUSTRIES}
subtot = set()
for r in rows:
    if " | " in r["ident"]:
        nm = pipe_issuer(r["fund"], r["ident"])
        if norm(nm) in IND_NORM or re.match(r"(?i)^total\b", nm):
            subtot.add(id(r)); continue
        k = norm(nm)
        if len(k) >= 3:
            r["issuer"], r["key"] = nm, k
            if len(k) >= 5: dictionary.setdefault(k, nm)

_ind_norm = None
keys = sorted(dictionary, key=len, reverse=True)
keys = [k for k in keys if len(k) >= 8 or len(k.split()) >= 2]
_bad = {norm(i) for i in INDUSTRIES} | {"affiliated issuer", "non affiliated issuer"}
keys = [k for k in keys if k not in _bad]
first_tok = defaultdict(list)
for k in keys:
    first_tok[k.split()[0]].append(k)

def strip_industry(s):
    s2 = s.lstrip(" ,")
    for ind in INDUSTRIES:
        if s2.lower().startswith(ind.lower() + " ") or s2.lower().startswith(ind.lower() + ","):
            return s2[len(ind):].lstrip(" ,")
    return s2

# fallback extractors for long-form identifiers
STOP = r"(?:,? Sr Secured|,? Senior Secured| Senior | ABL | Revolver| Investment Type| Investment | Instrument | First Lien| Second Lien| First-lien| Second-lien| 1st Lien| 2nd Lien| Senior Secured| Unsecured| Subordinated| Common| Preferred| Warrant| Industry | Term Loan| Revolv| Delayed Draw| Class [A-Z]| Membership| Convertible| LP Interest| Initial Acquisition)"
CORP_END = re.compile(r"\b(inc|llc|lp|l\.p|ltd|limited|corp|corporation|co|company|plc|gmbh|s\.?a\.?r\.?l|b\.v|ab|holdings|group)\.?$", re.I)
def fallback(fid, ident):
    s = ident
    if fid == "OCSL" and " | " not in s:
        segs = s.split(", "); acc = []
        for sg in segs:
            acc.append(sg)
            if CORP_END.search(sg.strip()): break
        return clean_display(", ".join(acc))
    s = re.sub(r"^Investments?[—\-–\s]*non-controlled/(?:non-)?affiliated\s*", "", s)
    s = re.sub(r"^(?:Investment )?(?:Debt|Equity) (?:Investments|Securities)\s*(?:[-–]\s*[\d.]+%)?\s*", "", s)
    s = re.sub(r"^(?:Non-)?Controlled Affiliates,\s*", "", s)
    m = re.search(r"%\s+([^%]+?) Industry ", s)          # Goldman style
    if m: return clean_display(m.group(1))
    m = re.search(STOP, s)
    head = s[:m.start()] if m else s
    return clean_display(strip_industry(head))

def dedupe_brand(nm):
    t = nm.split()
    for n in range(1, len(t) // 2 + 1):
        if [x.lower().strip(",") for x in t[:n]] == [x.lower().strip(",") for x in t[n:2 * n]]:
            return " ".join(t[n:])
    return nm

def match_dict(text):
    t = " " + norm(text) + " "
    toks = set(t.split())
    best = None
    for tok in toks:
        for k in first_tok.get(tok, ()):
            if len(k) > (len(best) if best else 0) and (" " + k + " ") in t:
                best = k
    return best

rows = [r for r in rows if id(r) not in subtot]
for r in rows:
    if "key" in r: continue
    head = fallback(r["fund"], r["ident"])
    k = match_dict(head) or (match_dict(r["ident"]) if len(norm(head)) < 3 else None)
    if k:
        r["key"], r["issuer"], r["how"] = k, dictionary[k], "dict"
    else:
        nm = dedupe_brand(fallback(r["fund"], r["ident"]))
        r["issuer"], r["key"], r["how"] = nm, norm(nm), "fallback"

# ---------- classify + marks ----------
TSLX_PAR = re.compile(r"\((?:\$)([\d,]+) par")
out = []
for r in rows:
    txt = r["ident"] + " " + r.get("inst_type", "")
    par = r.get("par")
    if par is None and r["fund"] == "TSLX":
        m = TSLX_PAR.search(r["ident"])
        if m: par = float(m.group(1).replace(",", "")) * 1000
    structured = bool(re.search(r"collater[a-z]*ed loan obligation|\bCLO\b|ABF - |structured|\bABS\b|Loan Trust|Receivable Trust|Asset[- ]Backed", txt, re.I))
    # fund-of-loans vehicles (JVs, senior loan funds) are not borrowers; look-through holdings inside them are kept
    structured = structured or bool(re.search(r"\bJV\b(?! Bidco)|Joint Venture|Senior Loan Fund|Senior Credit Fund|Credit Opportunities Partners|Loan Strategy", r["issuer"], re.I))
    is_equity = bool(EQUITY.search(txt)) and not re.search(r"lien|loan|note|debt", txt, re.I)
    is_debt = (not is_equity) and (bool(DEBT.search(txt)) or (par or 0) > 0 or r.get("spread") is not None) and not r.get("shares")
    fv, cost = r.get("fv"), r.get("cost")
    lien = "second" if re.search(r"second[\s-]?lien|2nd lien", txt, re.I) else \
           "first" if re.search(r"first[\s-]?lien|1st lien|one stop|unitranche|senior secured", txt, re.I) else \
           "unsecured/sub" if re.search(r"unsecured|subordinat|mezz", txt, re.I) else "other"
    revolver = bool(re.search(r"revolv|delayed draw|ddtl", txt, re.I))
    pik = (r.get("pik") or 0) > 0 or bool(re.search(r"\bPIK\b", r["ident"]))
    unit_ok = str(r.get("par_unit") or "usd").lower().replace("u_", "") == "usd" and str(r.get("fv_unit") or "usd").lower().replace("u_", "") == "usd"
    if r["fund"] == "TSLX" and par is None: unit_ok = False
    funded = (cost or 0) > 0 and par and 0.6 <= (cost or 0) / par <= 1.12
    mark = (fv / par * 100) if (is_debt and not structured and unit_ok and funded and par and par > 0 and fv is not None and fv >= 0) else None
    out.append({
        "fund": r["fund"], "manager": man[r["fund"]]["manager"], "type": man[r["fund"]]["type"],
        "period": man[r["fund"]]["period"], "issuer": r["issuer"], "key": r["key"], "match": r.get("how", "pipe"),
        "instrument": "structured" if structured else "debt" if is_debt else ("equity" if is_equity else "other"), "lien": lien if is_debt else "",
        "revolver_ddtl": revolver, "par": par, "cost": cost, "fv": fv, "currency": str(r.get("par_unit") or "").lower().replace("u_", ""),
        "mark": round(mark, 2) if mark is not None else None,
        "spread": r.get("spread"), "pik": pik, "pik_rate": r.get("pik"),
        "nonaccrual": r["nonaccrual"], "maturity": r.get("maturity", ""), "ident": r["ident"],
    })

with open(ROOT / "loan_tape.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader(); w.writerows(out)
json.dump(out, open(ROOT / "loan_tape.json", "w"))

# ---------- diagnostics ----------
by = defaultdict(lambda: defaultdict(int))
for o in out:
    b = by[o["fund"]]; b["rows"] += 1
    if o["mark"] is not None: b["marked"] += 1
    b[o["match"]] += 1
    if o["nonaccrual"]: b["na"] += 1
for f, b in by.items(): print(f, dict(b))
print("total rows", len(out), "marked debt rows", sum(1 for o in out if o["mark"] is not None))
