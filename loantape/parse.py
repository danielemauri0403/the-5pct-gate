"""Parse BDC XBRL instances into a loan-level table (one row per investment at the report date)."""
import json, re, pathlib, sys
from lxml import etree

ROOT = pathlib.Path(__file__).parent
X = "{http://www.xbrl.org/2003/instance}"
D = "{http://xbrl.org/2006/xbrldi}"
L = "{http://www.xbrl.org/2003/linkbase}"
XL = "{http://www.w3.org/1999/xlink}"

FIELDS = {
    "InvestmentOwnedAtFairValue": "fv",
    "InvestmentOwnedAtCost": "cost",
    "InvestmentOwnedBalancePrincipalAmount": "par",
    "InvestmentBasisSpreadVariableRate": "spread",
    "InvestmentInterestRate": "rate",
    "InvestmentInterestRatePaidInKind": "pik",
    "InvestmentMaturityDate": "maturity",
    "InvestmentOwnedBalanceShares": "shares",
    "InvestmentOwnedPercentOfNetAssets": "pct_na",
    "InvestmentIndustryDescription": "industry",
    "InvestmentTypeDescription": "inst_type",
    "InvestmentIssuerName": "issuer_tag",
    "InvestmentIssuerAffiliationDescription": "affil",
}
ID_AXES = ("us-gaap:InvestmentIdentifierAxis", "us-gaap:ScheduleOfInvestmentsAxis")
NONACC = re.compile(r"non[\s-]?accrual status|non[\s-]?accru(?:al|ing)\s+(?:debt\s+)?investment|on non[\s-]?accrual", re.I)

def parse(path, period):
    root = etree.parse(str(path)).getroot()
    ctx = {}
    for c in root.findall(X + "context"):
        per = c.find(X + "period")
        inst = per.find(X + "instant")
        end = per.find(X + "endDate")
        when = (inst if inst is not None else end)
        dims = {}
        for m in c.iter(D + "explicitMember", D + "typedMember"):
            v = m.text if (m.text and m.text.strip()) else "".join(m.itertext())
            dims[m.get("dimension")] = (v or "").strip()
        ctx[c.get("id")] = (when.text.strip() if when is not None else None, dims)

    # footnotes: fact id -> footnote texts
    fn_text, arcs = {}, []
    for fl in root.iter(L + "footnoteLink"):
        locs = {}
        for el in fl:
            tag = etree.QName(el).localname
            if tag == "loc":
                locs[el.get(XL + "label")] = el.get(XL + "href", "").split("#")[-1]
            elif tag == "footnote":
                fn_text[el.get(XL + "label")] = " ".join("".join(el.itertext()).split())
            elif tag == "footnoteArc":
                arcs.append((el.get(XL + "from"), el.get(XL + "to")))
        fact_fn = {}
        for fr, to in arcs:
            fid = locs.get(fr, fr)
            fact_fn.setdefault(fid, []).append(to)
    else:
        fact_fn = locals().get("fact_fn", {})

    rows = {}
    for el in root:
        cref = el.get("contextRef")
        if not cref: continue
        name = etree.QName(el).localname
        f = FIELDS.get(name)
        if not f: continue
        when, dims = ctx[cref]
        if when != period: continue
        ident = next((dims[a] for a in ID_AXES if a in dims), None)
        if not ident: continue
        key = (ident, tuple(sorted((k, v) for k, v in dims.items() if k not in ID_AXES)))
        r = rows.setdefault(key, {"ident": ident, "dims": dict(dims), "notes": set()})
        txt = (el.text or "").strip()
        if f in ("maturity", "industry", "inst_type", "issuer_tag", "affil"):
            r[f] = txt
        else:
            try:
                v = float(txt)
                dec = el.get("decimals")
                r[f] = v
                if f in ("par", "fv", "cost"): r[f + "_unit"] = el.get("unitRef")
            except ValueError:
                pass
        for lab in fact_fn.get(el.get("id") or "", []):
            t = fn_text.get(lab, "")
            if NONACC.search(t) and "Gross reductions" not in t and (period[:4] in t or not re.search(r"20\d\d", t)):
                r["notes"].add("nonaccrual")
    out = []
    for r in rows.values():
        r["nonaccrual"] = "nonaccrual" in r.pop("notes")
        out.append(r)
    return out

if __name__ == "__main__":
    man = json.loads((ROOT / "manifest.json").read_text())
    for fid in (sys.argv[1:] or man):
        m = man[fid]
        rows = parse(ROOT / "raw" / m["file"], m["period"])
        n_na = sum(r["nonaccrual"] for r in rows)
        print(fid, len(rows), "rows; nonaccrual flagged", n_na)
        for r in rows[:4]: print("   ", r["ident"][:110], {k: r.get(k) for k in ("par", "cost", "fv", "pik", "spread")}, [k for k in r["dims"] if k not in ID_AXES])
