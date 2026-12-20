"""Cross-lender analysis of the BDC loan tape.

Rules (conservative):
- Debt positions with par >= $0.1m, USD par and fair value, cost/par between 0.6 and 1.12, mark <= 115.
- 'Known first lien' = identifier says first lien / senior secured / unitranche / one stop.
- Filers that do not disclose lien in XBRL (BCRED, BXSL, HLEND, FSK, KFIT) are compared only on borrowers
  where no holder reports a second-lien or junior tranche.
- Cross-lender comparisons use managers, not funds (funds of the same manager co-invest and mark identically).
"""
import json, pathlib, statistics as st
from collections import defaultdict

ROOT = pathlib.Path(__file__).parent
man = json.loads((ROOT / "manifest.json").read_text())
tape = json.load(open(ROOT / "loan_tape.json"))
UNKNOWN_LIEN = {f for f in man if not any(o["fund"] == f and o["lien"] == "first" for o in tape)}
print("funds without lien detail:", sorted(UNKNOWN_LIEN))

debt = [o for o in tape if o["instrument"] == "debt" and o["mark"] is not None and o["par"] and o["par"] >= 1e5 and o["mark"] <= 115]
junior_keys = {o["key"] for o in debt if o["lien"] in ("second", "unsecured/sub")}

def wavg(pairs):
    w = sum(p for _, p in pairs)
    return sum(m * p for m, p in pairs) / w if w else None

fb = defaultdict(lambda: {"pairs": [], "par": 0.0, "na": False, "pik": False, "issuer": None})
for o in debt:
    if o["lien"] == "first" or (o["fund"] in UNKNOWN_LIEN and o["lien"] == "other" and o["key"] not in junior_keys):
        x = fb[(o["fund"], o["key"])]
        x["pairs"].append((o["mark"], o["par"])); x["par"] += o["par"]
        x["na"] |= o["nonaccrual"]; x["pik"] |= o["pik"]; x["issuer"] = x["issuer"] or o["issuer"]

by_key = defaultdict(list)
for (fund, key), x in fb.items():
    by_key[key].append({"fund": fund, "manager": man[fund]["manager"], "type": man[fund]["type"],
                        "mark": round(wavg(x["pairs"]), 1), "par_m": round(x["par"] / 1e6, 1), "na": x["na"],
                        "pik": x["pik"], "issuer": x["issuer"], "lien_disclosed": fund not in UNKNOWN_LIEN})

def mgr_marks(v, min_par=1.0):
    mgr = defaultdict(list)
    for h in v:
        if h["par_m"] >= min_par: mgr[h["manager"]].append((h["mark"], h["par_m"]))
    return {m: wavg(p) for m, p in mgr.items()}

shared = {k: v for k, v in by_key.items() if len(mgr_marks(v)) >= 2}
disp = []
for k, v in shared.items():
    mm = mgr_marks(v)
    hi, lo = max(mm.values()), min(mm.values())
    vv = [h for h in v if h["par_m"] >= 1]
    disp.append({"issuer": v[0]["issuer"], "n_mgr": len(mm), "hi": round(hi, 1), "lo": round(lo, 1), "gap": round(hi - lo, 1),
                 "par_m": round(sum(h["par_m"] for h in v), 1), "holders": sorted(vv, key=lambda h: -h["mark"]),
                 "any_na": any(h["na"] for h in vv), "all_disclosed": all(h["lien_disclosed"] for h in vv)})
disp.sort(key=lambda d: -d["gap"])
gaps = [d["gap"] for d in disp]
strict = [d for d in disp if d["all_disclosed"]]
print(f"borrowers {len(by_key)}; held by 2+ managers {len(shared)} (strict lien-disclosed {len(strict)})")
print("gap median", st.median(gaps), "strict median", st.median([d['gap'] for d in strict]),
      "| >=5:", sum(g >= 5 for g in gaps), ">=10:", sum(g >= 10 for g in gaps), ">=20:", sum(g >= 20 for g in gaps))

dist = [d for d in disp if d["lo"] < 90]
nondist = [d for d in disp if d["lo"] >= 90]
print("gap median when some manager marks <90:", st.median([d["gap"] for d in dist]), "n", len(dist),
      "| when all >=90:", st.median([d["gap"] for d in nondist]), "n", len(nondist))

nad = []
for k, v in shared.items():
    vv = [h for h in v if h["par_m"] >= 1]
    na_m = {h["manager"] for h in vv if h["na"]}
    ok_m = {h["manager"] for h in vv if not h["na"]}
    if na_m and (ok_m - na_m):
        nad.append({"issuer": v[0]["issuer"], "holders": sorted(vv, key=lambda h: -h["mark"])})
print("non-accrual disagreement:", len(nad))

funds = {}
for fid, m in man.items():
    rows = [o for o in debt if o["fund"] == fid]
    par = sum(o["par"] for o in rows)
    allrows = [o for o in tape if o["fund"] == fid and o["instrument"] == "debt"]
    na_cost = sum(max(o["cost"] or 0, 0) for o in allrows if o["nonaccrual"]); cost = sum(max(o["cost"] or 0, 0) for o in allrows)
    na_fv = sum(max(o["fv"] or 0, 0) for o in allrows if o["nonaccrual"]); fv_all = sum(max(o["fv"] or 0, 0) for o in allrows)
    pct = lambda cond: round(sum(o["par"] for o in rows if cond(o)) / par * 100, 1) if par else None
    funds[fid] = {"id": fid, "name": m["name"], "manager": m["manager"], "type": m["type"], "period": m["period"], "url": m["url"],
                  "positions": len(rows), "debt_fv_bn": round(fv_all / 1e9, 2),
                  "wavg_mark": round(sum(o["mark"] * o["par"] for o in rows) / par, 1) if par else None,
                  "below90": pct(lambda o: o["mark"] < 90), "below80": pct(lambda o: o["mark"] < 80),
                  "pik": pct(lambda o: o["pik"]), "pik_at_par": pct(lambda o: o["pik"] and o["mark"] >= 97),
                  "na_cost": round(na_cost / cost * 100, 2) if cost else None, "na_fv": round(na_fv / fv_all * 100, 2) if fv_all else None,
                  "lien_disclosed": fid not in UNKNOWN_LIEN}
dev = defaultdict(list)
for k, v in shared.items():
    vv = [h for h in v if h["par_m"] >= 1]
    if len({h["manager"] for h in vv}) < 3: continue
    for h in vv:
        others = [x["mark"] for x in vv if x["manager"] != h["manager"]]
        dev[h["fund"]].append((h["mark"] - st.median(others), h["par_m"]))
for fid in funds:
    d = dev.get(fid, [])
    funds[fid]["shared_n"] = len(d)
    funds[fid]["vs_peers"] = round(wavg(d), 2) if d else None
typ = defaultdict(list)
for f in funds.values():
    if f["vs_peers"] is not None: typ[f["type"]].append((f["vs_peers"], f["shared_n"]))
type_vs = {t: round(wavg(v), 2) for t, v in typ.items()}
print("vs peers by type:", type_vs)

h2h = []
for k, v in shared.items():
    L = [(h["mark"], h["par_m"]) for h in v if h["type"] == "listed" and h["par_m"] >= 1]
    N = [(h["mark"], h["par_m"]) for h in v if h["type"] == "non-traded" and h["par_m"] >= 1]
    if L and N: h2h.append((wavg(N) - wavg(L), v[0]["issuer"]))
h2h_med = round(st.median([x for x, _ in h2h]), 2)
h2h_mean = round(sum(x for x, _ in h2h) / len(h2h), 2)
print("non-traded minus listed, same borrower:", len(h2h), "median", h2h_med, "mean", h2h_mean,
      "| NT higher >=2:", sum(x >= 2 for x, _ in h2h), " lower >=2:", sum(x <= -2 for x, _ in h2h))

stressed = []
for k, v in by_key.items():
    lo = min(h["mark"] for h in v)
    if lo <= 80 or any(h["na"] for h in v):
        stressed.append({"issuer": v[0]["issuer"], "lo": lo, "hi": max(h["mark"] for h in v), "n_funds": len(v),
                         "n_mgr": len({h["manager"] for h in v}), "par_m": round(sum(h["par_m"] for h in v), 1),
                         "na": any(h["na"] for h in v), "holders": sorted(v, key=lambda h: -h["par_m"])})
stressed.sort(key=lambda s: -s["par_m"])
exp = defaultdict(float)
for s in stressed:
    for h in s["holders"]: exp[h["fund"]] += h["par_m"]
for fid in funds:
    tot = sum(h["par_m"] for v in by_key.values() for h in v if h["fund"] == fid)
    funds[fid]["stressed_pct"] = round(exp[fid] / tot * 100, 1) if tot else None
print("stressed borrowers", len(stressed), "par $bn", round(sum(s["par_m"] for s in stressed) / 1000, 1))
for f in sorted(funds.values(), key=lambda f: -(f["stressed_pct"] or 0)):
    print(f"  {f['id']:6} mark {f['wavg_mark']} <90 {f['below90']} <80 {f['below80']} PIK {f['pik']} PIK@par {f['pik_at_par']} NAcost {f['na_cost']} stressed {f['stressed_pct']} vsPeers {f['vs_peers']} n={f['shared_n']}")

tot_par = sum(o["par"] for o in debt)
bins = [0, 50, 70, 80, 90, 95, 98, 100.001, 116]
labels = ["<50", "50-70", "70-80", "80-90", "90-95", "95-98", "98-100", ">100"]
hist = [{"bin": labels[i], "pct": round(sum(o["par"] for o in debt if bins[i] <= o["mark"] < bins[i + 1]) / tot_par * 100, 2)} for i in range(len(labels))]
summary = {"funds": len(funds), "rows": len(tape), "positions": len(debt), "debt_par_bn": round(tot_par / 1e9, 1),
           "borrowers": len(by_key), "shared": len(shared), "strict_shared": len(strict),
           "median_gap": st.median(gaps), "gap5": sum(g >= 5 for g in gaps), "gap10": sum(g >= 10 for g in gaps), "gap20": sum(g >= 20 for g in gaps),
           "gap_med_distressed": st.median([d["gap"] for d in dist]), "n_distressed_shared": len(dist),
           "gap_med_healthy": st.median([d["gap"] for d in nondist]), "n_healthy_shared": len(nondist),
           "na_disagree": len(nad), "stressed": len(stressed), "stressed_par_bn": round(sum(s["par_m"] for s in stressed) / 1000, 1),
           "h2h_n": len(h2h), "h2h_median": h2h_med, "h2h_mean": h2h_mean,
           "h2h_nt_higher2": sum(x >= 2 for x, _ in h2h), "h2h_nt_lower2": sum(x <= -2 for x, _ in h2h),
           "pik_share": round(sum(o["par"] for o in debt if o["pik"]) / tot_par * 100, 1),
           "pik_at_par_share": round(sum(o["par"] for o in debt if o["pik"] and o["mark"] >= 97) / tot_par * 100, 1),
           "below80_share": round(sum(o["par"] for o in debt if o["mark"] < 80) / tot_par * 100, 1),
           "below90_share": round(sum(o["par"] for o in debt if o["mark"] < 90) / tot_par * 100, 1),
           "unknown_lien_funds": sorted(UNKNOWN_LIEN), "period": max(m["period"] for m in man.values()), "hist": hist}
print(json.dumps({k: v for k, v in summary.items() if k != "hist"}))
json.dump({"summary": summary, "funds": funds, "dispersion": disp[:120], "nonaccrual_disagree": nad,
           "stressed": stressed[:120], "type_vs_peers": type_vs}, open(ROOT / "analysis.json", "w"), indent=1)
