#!/usr/bin/env python3
"""Update the market inputs in data/site.json.

Series (all public, no account needed):
  10-year Treasury        FRED DGS10   (fallback: US Treasury daily par yield CSV)
  Fed funds upper bound   FRED DFEDTARU
  SOFR                    FRED SOFR
  US high-yield spread    FRED BAMLH0A0HYM2 (OAS) and BAMLH0A0HYM2EY (yield)
If the environment variable FRED_API_KEY is set (free key from fred.stlouisfed.org), the official FRED API is used.

What it changes: KPIs (10-year, high-yield spread), chart series (10-year, Fed funds), the 10-year and high-yield rows of
the watchlist, SOFR for the calculator, the rate input (D) and default input (C) of provisional stress-index rows, a new
provisional row when a new quarter starts, and meta.market_as_of. It never fails the job: a series that cannot be
downloaded keeps its previous value.

Usage: python updaters/market.py            (MARKET_TEST_DIR=folder of CSVs to run offline)
"""
import csv, datetime as dt, io, json, os, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE, FUNDS = ROOT / "data" / "site.json", ROOT / "data" / "funds.json"
UA = "Mozilla/5.0 (compatible; the-5pct-gate market updater)"
MANUAL_CUTOFF = "2026-11-24"          # 10-year points up to this date were entered by hand and are kept as they are
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sept", "Oct", "Nov", "Dec"]
TODAY = dt.date.today()


def log(*a):
    print(*a, flush=True)


def http(url, tries=4):
    time.sleep(4)                       # FRED rate-limits bursts of requests from shared cloud IPs
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/csv,application/json,*/*"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            log(f"  retry {i + 1}/{tries} {url[:90]}: {e}")
            time.sleep(8 + 12 * i)
    return None


def parse_rows(text, date_fmt=None):
    """CSV -> sorted [(iso_date, float)] from the first two columns; skips missing values ('.' or blank)."""
    out = []
    rows = list(csv.reader(io.StringIO(text)))
    for r in rows[1:]:
        if len(r) < 2 or r[1].strip() in ("", "."):
            continue
        try:
            d = dt.datetime.strptime(r[0].strip(), date_fmt).date().isoformat() if date_fmt else r[0].strip()[:10]
            out.append((d, float(r[1])))
        except ValueError:
            continue
    return sorted(out)


def fred(series, start):
    test = os.environ.get("MARKET_TEST_DIR")
    if test:
        f = pathlib.Path(test) / f"{series}.csv"
        return parse_rows(f.read_text()) if f.exists() else []
    key = os.environ.get("FRED_API_KEY")
    if key:
        q = urllib.parse.urlencode({"series_id": series, "api_key": key, "file_type": "json", "observation_start": start})
        txt = http("https://api.stlouisfed.org/fred/series/observations?" + q)
        if txt:
            try:
                obs = json.loads(txt)["observations"]
                return sorted((o["date"], float(o["value"])) for o in obs if o["value"] not in (".", ""))
            except (KeyError, ValueError) as e:
                log("  FRED API parse error", series, e)
    txt = http(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}")
    if not txt or "<html" in txt[:200].lower():
        return []
    return parse_rows(txt)


def treasury_10y(start):
    """Fallback for the 10-year: US Treasury daily par yield curve CSV, month by month."""
    if os.environ.get("MARKET_TEST_DIR"):
        return []
    out, d = [], dt.date.fromisoformat(start).replace(day=1)
    while d <= TODAY:
        ym = d.strftime("%Y%m")
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/all/"
               f"{ym}?type=daily_treasury_yield_curve&field_tdr_date_value_month={ym}&page&_format=csv")
        txt = http(url)
        if txt:
            rows = list(csv.reader(io.StringIO(txt)))
            if rows and "10 Yr" in rows[0]:
                j = rows[0].index("10 Yr")
                for r in rows[1:]:
                    try:
                        out.append((dt.datetime.strptime(r[0], "%m/%d/%Y").date().isoformat(), float(r[j])))
                    except (ValueError, IndexError):
                        pass
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return sorted(set(out))


# ---------------- helpers ----------------
def label(d):
    d = dt.date.fromisoformat(d)
    return f"{d.day} {MON[d.month - 1]}"


def q_of(d):
    d = dt.date.fromisoformat(d) if isinstance(d, str) else d
    return f"Q{(d.month - 1) // 3 + 1} {d.year}"


def q_end(q):
    n, y = int(q[1]), int(q[3:])
    m = n * 3
    nxt = dt.date(y + (m == 12), (m % 12) + 1, 1)
    return (nxt - dt.timedelta(days=1)).isoformat()


def prev_q(q):
    n, y = int(q[1]), int(q[3:])
    return f"Q{4 if n == 1 else n - 1} {y - 1 if n == 1 else y}"


def last_on_or_before(series, d):
    c = [p for p in series if p[0] <= d]
    return c[-1] if c else None


def month_ends(series, after):
    by = {}
    for d, v in series:
        if d > after:
            by[d[:7]] = (d, v)
    return [list(by[k]) for k in sorted(by)]


def find(lst, key, val):
    return next((x for x in lst if x.get(key) == val), None)


def panel_avg(funds, q):
    vals = [f["q"][q] for f in funds["funds"] if f.get("panel") and q in f["q"] and f["q"][q].get("req") is not None]
    if not vals:
        return None, None
    return (round(sum(v["req"] for v in vals) / len(vals), 2),
            round(sum(1 for v in vals if v["status"] in ("capped", "halted")) / len(vals) * 100, 1))


# ---------------- main ----------------
def main():
    site = json.loads(SITE.read_text(encoding="utf-8"))
    funds = json.loads(FUNDS.read_text(encoding="utf-8"))
    before = json.dumps(site, sort_keys=True)
    start = (TODAY - dt.timedelta(days=200)).isoformat()
    newest = []

    # ---- 10-year Treasury
    ust = fred("DGS10", start) or treasury_10y(start)
    if ust:
        d, v = ust[-1]
        newest.append(d)
        pts = [p for p in site["series"]["ust10"]["points"] if p[0] <= MANUAL_CUTOFF]
        auto = month_ends(ust, MANUAL_CUTOFF)
        if auto and auto[-1][0] != d:
            auto.append([d, v])
        site["series"]["ust10"]["points"] = pts + [[a, round(b, 2)] for a, b in auto]
        this_q = q_of(d)
        qe = last_on_or_before(ust, q_end(prev_q(this_q)))
        me = last_on_or_before(ust, (dt.date.fromisoformat(d).replace(day=1) - dt.timedelta(days=1)).isoformat())
        bits = []
        if me:
            bits.append(f"end-{MON[int(me[0][5:7]) - 1]} {me[1]:.2f}%")
        if qe and (not me or qe[0] != me[0]):
            bits.append(f"end-{MON[int(qe[0][5:7]) - 1]} {qe[1]:.2f}%")
        k = find(site["kpis"], "label", "10-year Treasury")
        if k:
            k.update(value=f"{v:.2f}%", date=d, sub=f"{label(d)}; " + ", ".join(bits),
                     tone="bad" if v >= 5.25 else "warn" if v >= 4.5 else "ok",
                     src="https://fred.stlouisfed.org/series/DGS10")
        w = find(site["watchlist"], "signal", "10-year Treasury yield")
        if w:
            w["latest"] = f"{v:.2f}% ({label(d)})" + (f"; {bits[0]}" if bits else "")
            w["status"] = "alert" if v > 5.25 else "watch"
        log(f"10-year: {v:.2f}% on {d}")
    else:
        log("10-year: no data, kept previous values")

    # ---- Fed funds upper bound
    fed = fred("DFEDTARU", "2026-01-01")
    if fed:
        steps = site["series"]["fed"]["steps"]
        while len(steps) > 1 and steps[-1][1] == steps[-2][1]:      # drop the trailing 'today' marker
            steps.pop()
        cur = steps[-1][1]
        for d, v in fed:
            if d > steps[-1][0] and abs(v - cur) > 1e-9:
                steps.append([d, v])
                cur = v
                log(f"Fed funds change: {v:.2f}% from {d}")
                w = find(site["watchlist"], "signal", "Fed policy path")
                if w:
                    w["latest"] = f"Target range {v - 0.25:.2f}-{v:.2f}% from {label(d)} {d[:4]}"
        steps.append([fed[-1][0], cur])
        newest.append(fed[-1][0])
        log(f"Fed funds upper bound: {cur:.2f}%")

    # ---- SOFR (calculator default)
    sofr = fred("SOFR", start)
    if sofr:
        site.setdefault("market", {}).update(sofr=round(sofr[-1][1], 2), sofr_date=sofr[-1][0])
        newest.append(sofr[-1][0])
        log(f"SOFR: {sofr[-1][1]:.2f}% on {sofr[-1][0]}")

    # ---- High-yield spread and yield
    oas, hyy = fred("BAMLH0A0HYM2", start), fred("BAMLH0A0HYM2EY", start)
    if oas:
        d, v = oas[-1]
        newest.append(d)
        month_ago = last_on_or_before(oas, (dt.date.fromisoformat(d) - dt.timedelta(days=30)).isoformat())
        y = f"; yield {hyy[-1][1]:.2f}%" if hyy else ""
        k = find(site["kpis"], "label", "US high-yield spread")
        if k:
            k.update(value=f"{v:.2f}%", date=d, tone="bad" if v >= 4.5 else "warn" if v >= 3.0 else "ok",
                     sub=f"ICE BofA OAS, {label(d)}" + (f"; {month_ago[1]:.2f}% a month earlier" if month_ago else "") + y,
                     src="https://fred.stlouisfed.org/series/BAMLH0A0HYM2")
        w = find(site["watchlist"], "signal", "Public high-yield spread")
        if w:
            w["latest"] = f"{v:.2f}% OAS ({label(d)})" + y
            w["status"] = "alert" if v >= 4.5 else "watch"
        log(f"HY OAS: {v:.2f}% on {d}")

    # ---- stress index: provisional rows and new quarter
    hist = site["index"]["history"]
    fitch = site["series"]["fitch"]["points"]
    cur_q = q_of(TODAY)
    if hist[-1]["q"] != cur_q and prev_q(cur_q) == hist[-1]["q"]:
        last = hist[-1]
        a, b = last["A"], last["B"]
        if a == "panel" or b == "panel":
            pa, pb = panel_avg(funds, last["q"])
            a = pa if a == "panel" else a
            b = pb if b == "panel" else b
        if a is not None and b is not None:
            carry = f"carried from {last['q']} until {cur_q} tenders report"
            hist.append({"q": cur_q, "A": a, "B": b, "C": last["C"], "D": last["D"], "provisional": True,
                         "flags": {"A": carry, "B": carry}})
            log("New provisional index row:", cur_q)
    for row in hist:
        if not row.get("provisional"):
            continue
        qe = q_end(row["q"])
        p = last_on_or_before(ust, qe) if ust else None
        if p and (row["q"] == cur_q or p[0] >= qe[:8] + "01"):     # current quarter: latest; past quarter: last day
            row["D"] = round(p[1], 2)
            row.setdefault("flags", {})["D"] = label(p[0]) if row["q"] == cur_q else "quarter end (" + label(p[0]) + ")"
        f = last_on_or_before(fitch, qe)
        if f:
            row["C"] = f[1]
            row.setdefault("flags", {})["C"] = f"Fitch, {MON[int(f[0][5:7]) - 1]} {f[0][:4]} reading"

    if newest:
        site["meta"]["market_as_of"] = max(newest)
    if json.dumps(site, sort_keys=True) != before:
        SITE.write_text(json.dumps(site, indent=2, ensure_ascii=False), encoding="utf-8")
        log("site.json updated; market data to", site["meta"].get("market_as_of"))
    else:
        log("No change")


if __name__ == "__main__":
    sys.exit(main())
