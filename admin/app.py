"""The 5% Gate: pannello di controllo (Streamlit).

Secrets richiesti (Streamlit Cloud > App settings > Secrets):
    ADMIN_PASSWORD = "..."                 password per entrare nel pannello
    GH_TOKEN       = "github_pat_..."      token GitHub fine-grained: Contents + Actions in lettura e scrittura su questo repo
    GH_REPO        = "utente/the-5pct-gate"
    SITE_URL       = "https://utente.github.io/the-5pct-gate/"   (facoltativo)

Ogni salvataggio fa un commit dei file in data/ sul repository. GitHub Actions ricostruisce il sito in 1-2 minuti.
"""
import base64, datetime as dt, json, os

import requests
import streamlit as st

st.set_page_config(page_title="The 5% Gate · pannello", page_icon="🔒", layout="wide")

API = os.environ.get("GH_API", "https://api.github.com")
BRANCH = "main"
WORKFLOW = "update.yml"
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sept", "Oct", "Nov", "Dec"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]


# ---------------- login ----------------
def secret(k, default=None):
    try:
        return st.secrets[k]
    except Exception:  # noqa: BLE001
        return default


_missing = [k for k in ("ADMIN_PASSWORD", "GH_TOKEN", "GH_REPO") if not secret(k)]
if _missing:
    st.error("Manca" + ("no" if len(_missing) > 1 else "") + " nei secrets: " + ", ".join(_missing)
             + ". Aggiungili da Manage app > Settings > Secrets (formato: NOME = \"valore\"), poi salva e attendi un minuto.")
    st.stop()

if not st.session_state.get("ok"):
    st.title("The 5% Gate · pannello")
    pw = st.text_input("Password", type="password")
    if st.button("Entra") or pw:
        if pw == secret("ADMIN_PASSWORD"):
            st.session_state.ok = True
            st.rerun()
        elif pw:
            st.error("Password errata")
    st.stop()

REPO = secret("GH_REPO")
OWNER, NAME = REPO.split("/")
SITE_URL = secret("SITE_URL") or f"https://{OWNER.lower()}.github.io/{NAME}/"
H = {"Authorization": f"Bearer {secret('GH_TOKEN')}", "Accept": "application/vnd.github+json",
     "X-GitHub-Api-Version": "2022-11-28"}


# ---------------- GitHub ----------------
def gh_get(path):
    r = requests.get(f"{API}/repos/{REPO}/contents/{path}", params={"ref": BRANCH}, headers=H, timeout=30)
    r.raise_for_status()
    j = r.json()
    if j.get("content"):
        raw = base64.b64decode(j["content"])
    else:  # files over 1 MB
        raw = requests.get(j["download_url"], headers=H, timeout=60).content
    return json.loads(raw.decode("utf-8")), j["sha"]


def gh_put(path, data, sha, message):
    body = {"message": message, "branch": BRANCH, "sha": sha,
            "content": base64.b64encode((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")).decode()}
    r = requests.put(f"{API}/repos/{REPO}/contents/{path}", headers=H, json=body, timeout=30)
    if r.status_code == 409:
        st.error("Il file è stato modificato nel frattempo (probabilmente da un aggiornamento automatico). Ricarica la pagina e riprova.")
        return False
    r.raise_for_status()
    return True


def dispatch(mode):
    r = requests.post(f"{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches", headers=H,
                      json={"ref": BRANCH, "inputs": {"mode": mode}}, timeout=30)
    return r.status_code == 204, r.text


def runs():
    r = requests.get(f"{API}/repos/{REPO}/actions/runs", params={"per_page": 8}, headers=H, timeout=30)
    return r.json().get("workflow_runs", []) if r.ok else []


def load(path):
    if path not in st.session_state.files:
        st.session_state.files[path] = gh_get(path)
    return st.session_state.files[path]


def save(path, data, msg):
    _, sha = load(path)
    if gh_put(path, data, sha, msg):
        st.session_state.files.pop(path, None)
        st.success("Salvato. Il sito si aggiorna da solo in 1-2 minuti.")
        return True
    st.session_state.files.pop(path, None)
    return False


st.session_state.setdefault("files", {})


# ---------------- helpers ----------------
def today():
    return dt.date.today()


def label_en(d):
    return f"{d.day} {['January','February','March','April','May','June','July','August','September','October','November','December'][d.month - 1]} {d.year}"


def q_of(d):
    return f"Q{(d.month - 1) // 3 + 1} {d.year}"


def q_end(q):
    n, y = int(q[1]), int(q[3:])
    m = n * 3
    return dt.date(y + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1)


def next_q(q):
    n, y = int(q[1]), int(q[3:])
    return f"Q{1 if n == 4 else n + 1} {y + 1 if n == 4 else y}"


def month_end(d):
    return (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)


def touch_analysis(site):
    """Manual edits move the 'analysis to' date forward."""
    t = today()
    if site["meta"]["as_of"] < t.isoformat():
        site["meta"]["as_of"], site["meta"]["as_of_label"] = t.isoformat(), label_en(t)


def set_fitch_in_index(site):
    pts = site["series"]["fitch"]["points"]
    for row in site["index"]["history"]:
        if row.get("provisional"):
            qe = q_end(row["q"]).isoformat()
            c = [p for p in pts if p[0] <= qe]
            if c:
                row["C"] = c[-1][1]
                row.setdefault("flags", {})["C"] = f"Fitch, {MON[int(c[-1][0][5:7]) - 1]} {c[-1][0][:4]} reading"


# ---------------- page ----------------
st.title("The 5% Gate · pannello di controllo")
site, _ = load("data/site.json")
c1, c2, c3 = st.columns(3)
c1.metric("Analisi aggiornata al", site["meta"]["as_of_label"])
c2.metric("Dati di mercato al", site["meta"].get("market_as_of", "n/d"))
c3.metric("Versione", site["meta"]["version"])
st.markdown(f"Sito pubblico: [{SITE_URL}]({SITE_URL}) · Repository: [github.com/{REPO}](https://github.com/{REPO})")

tab = st.tabs(["Aggiorna", "Default", "Rimborsi fondi", "Nuovo evento", "Indice", "Validazione loan tape", "Avanzato"])

# ---- 1. Aggiorna
with tab[0]:
    st.subheader("Aggiornamenti automatici")
    st.write("I dati di mercato si aggiornano da soli ogni giorno feriale. Qui puoi forzare un aggiornamento.")
    a, b, c = st.columns(3)
    if a.button("Aggiorna dati di mercato", type="primary", width="stretch",
                help="Treasury 10 anni, Fed funds, SOFR, spread high yield. Circa 1 minuto."):
        ok, t = dispatch("market")
        if ok:
            st.success("Avviato. Il sito si aggiorna in 1-2 minuti.")
        else:
            st.error(t)
    if b.button("Aggiorna loan tape (SEC)", width="stretch",
                help="Scarica gli ultimi 10-Q/10-K dalla SEC e ricalcola tutto. 10-20 minuti. Ha senso dopo le trimestrali."):
        ok, t = dispatch("loantape")
        if ok:
            st.success("Avviato. Richiede 10-20 minuti.")
        else:
            st.error(t)
    if c.button("Ricostruisci il sito", width="stretch", help="Solo ricostruzione della pagina dai dati attuali."):
        ok, t = dispatch("build")
        if ok:
            st.success("Avviato.")
        else:
            st.error(t)
    st.subheader("Ultime esecuzioni")
    rr = runs()
    if rr:
        st.dataframe([{"Avvio": r["created_at"].replace("T", " ")[:16], "Evento": r["event"], "Stato": r["status"],
                       "Esito": r.get("conclusion") or "", "Link": r["html_url"]} for r in rr],
                     width="stretch", hide_index=True,
                     column_config={"Link": st.column_config.LinkColumn("Dettagli")})
    if st.button("Aggiorna questa pagina"):
        st.session_state.files = {}
        st.rerun()

# ---- 2. Default
with tab[1]:
    st.subheader("Fitch: tasso di default del private credit (TTM)")
    with st.form("fitch"):
        last = site["series"]["fitch"]["points"][-1]
        st.caption(f"Ultimo valore inserito: {last[1]}% a fine {last[0][:7]}")
        m = st.date_input("Mese di riferimento (qualsiasi giorno del mese)", value=month_end(today().replace(day=1) - dt.timedelta(days=1)))
        v = st.number_input("Tasso %", min_value=0.0, max_value=30.0, step=0.1, value=float(last[1]))
        note = st.text_input("Nota breve per l'indicatore (inglese)", placeholder="e.g. Trailing 12m to November; small borrowers 10.5%")
        url = st.text_input("Link alla fonte", placeholder="https://...")
        if st.form_submit_button("Salva Fitch", type="primary"):
            site, _ = load("data/site.json")
            d = month_end(m).isoformat()
            pts = [p for p in site["series"]["fitch"]["points"] if p[0] != d] + [[d, round(v, 1)]]
            site["series"]["fitch"]["points"] = sorted(pts)
            if url:
                site["series"]["fitch"]["src"].append({"name": "Fitch", "url": url})
            k = next((k for k in site["kpis"] if k["label"].startswith("Fitch")), None)
            if k:
                k["value"] = f"{v:.1f}%"
                k["sub"] = note or f"Trailing 12m to {['January','February','March','April','May','June','July','August','September','October','November','December'][m.month - 1]}"
                if url:
                    k["src"] = url
            w = next((w for w in site["watchlist"] if w["signal"].startswith("Fitch")), None)
            if w:
                w["latest"] = f"{v:.1f}% ({MON[m.month - 1]} {m.year})" + (f"; {note}" if note else "")
                w["status"] = "alert" if v >= 6 else "watch"
            set_fitch_in_index(site)
            touch_analysis(site)
            save("data/site.json", site, f"Fitch default rate {d[:7]}: {v:.1f}%")

    st.subheader("Proskauer: indice dei default (trimestrale)")
    with st.form("prosk"):
        last = site["series"]["proskauer"]["points"][-1]
        st.caption(f"Ultimo valore inserito: {last[1]}% a {last[0]}")
        q = st.selectbox("Trimestre", [q_of(today() - dt.timedelta(days=90 * i)) for i in range(0, 4)], index=1)
        v = st.number_input("Tasso %", min_value=0.0, max_value=20.0, step=0.01, value=float(last[1]))
        url = st.text_input("Link alla fonte ", placeholder="https://www.proskauer.com/...")
        if st.form_submit_button("Salva Proskauer", type="primary"):
            site, _ = load("data/site.json")
            d = q_end(q).isoformat()
            site["series"]["proskauer"]["points"] = sorted([p for p in site["series"]["proskauer"]["points"] if p[0] != d] + [[d, round(v, 2)]])
            if url:
                site["series"]["proskauer"]["src"] = [{"name": "Proskauer", "url": url}]
            touch_analysis(site)
            save("data/site.json", site, f"Proskauer {q}: {v:.2f}%")

# ---- 3. Rimborsi
with tab[2]:
    funds, _ = load("data/funds.json")
    st.subheader("Richieste di rimborso di un fondo")
    ids = [f["id"] for f in funds["funds"]]
    with st.form("fund"):
        fid = st.selectbox("Fondo", ids + ["+ nuovo fondo"])
        cA, cB, cC = st.columns(3)
        new_id = cA.text_input("Sigla (solo nuovo fondo)")
        new_name = cB.text_input("Nome (solo nuovo fondo)")
        new_mgr = cC.text_input("Gestore (solo nuovo fondo)")
        qs = funds["quarters"] + [next_q(funds["quarters"][-1])]
        q = st.selectbox("Trimestre", qs, index=len(qs) - 2 if q_of(today()) in funds["quarters"] else len(qs) - 1)
        req = st.number_input("Richieste, % delle quote/NAV", min_value=0.0, max_value=100.0, step=0.1)
        status = st.selectbox("Esito", ["capped", "paid", "raised", "halted"],
                              format_func=lambda s: {"capped": "Limitato al cap (prorata)", "paid": "Pagato tutto",
                                                     "raised": "Cap alzato, pagato tutto", "halted": "Rimborsi sospesi"}[s])
        note = st.text_input("Nota (inglese)", placeholder="e.g. $4.1bn requested; 51% of tendered shares bought")
        src_name = st.text_input("Nome fonte", placeholder="Bloomberg")
        src_url = st.text_input("Link fonte", placeholder="https://...")
        if st.form_submit_button("Salva", type="primary"):
            funds, _ = load("data/funds.json")
            if fid == "+ nuovo fondo":
                if not new_id or not new_name:
                    st.error("Per un nuovo fondo servono sigla e nome.")
                    st.stop()
                f = {"id": new_id, "name": new_name, "manager": new_mgr or "", "size": "n/d", "panel": False, "q": {}, "src": []}
                funds["funds"].append(f)
            else:
                f = next(x for x in funds["funds"] if x["id"] == fid)
            f["q"][q] = {"req": round(req, 2) if status != "halted" else None, "status": status, "note": note}
            if src_url:
                f["src"].append({"name": src_name or "Source", "url": src_url})
            if q not in funds["quarters"]:
                funds["quarters"].append(q)
                if len(funds["quarters"]) > 5:
                    funds["quarters"].pop(0)
            if save("data/funds.json", funds, f"{f['id']} {q}: {req:.1f}% ({status})"):
                panel = [x for x in funds["funds"] if x.get("panel")]
                if all(q in x["q"] and x["q"][q].get("req") is not None for x in panel):
                    site, _ = load("data/site.json")
                    row = next((r for r in site["index"]["history"] if r["q"] == q), None)
                    if row:
                        row["A"], row["B"] = "panel", "panel"
                        for k in ("A", "B"):
                            row.get("flags", {}).pop(k, None)
                        touch_analysis(site)
                        save("data/site.json", site, f"Index {q}: all panel funds reported")
                        st.info(f"Tutti i fondi del panel hanno riportato {q}: l'indice ora usa i loro dati.")
    st.caption("Panel dell'indice: " + ", ".join(x["id"] for x in funds["funds"] if x.get("panel")))

# ---- 4. Evento
with tab[3]:
    ev, _ = load("data/events.json")
    st.subheader("Aggiungi un evento alla timeline (in inglese, come il sito)")
    with st.form("ev"):
        d = st.date_input("Data", value=today())
        cat = st.selectbox("Categoria", list(ev["categories"]), format_func=lambda k: ev["categories"][k])
        w = st.select_slider("Importanza", [1, 2, 3], value=2, help="3 = svolta (punto pieno nella timeline)")
        title = st.text_input("Titolo")
        body = st.text_area("Testo (2-3 frasi)")
        s1n, s1u = st.columns(2)
        n1, u1 = s1n.text_input("Fonte 1, nome"), s1u.text_input("Fonte 1, link")
        n2, u2 = s1n.text_input("Fonte 2, nome (facoltativa)"), s1u.text_input("Fonte 2, link (facoltativo)")
        if st.form_submit_button("Aggiungi", type="primary"):
            if not (title and body and u1.startswith("http")):
                st.error("Servono titolo, testo e almeno una fonte con link.")
            else:
                ev, _ = load("data/events.json")
                src = [{"name": n1 or "Source", "url": u1}] + ([{"name": n2 or "Source", "url": u2}] if u2.startswith("http") else [])
                ev["events"].append({"date": d.isoformat(), "cat": cat, "weight": w, "title": title, "body": body, "src": src})
                if save("data/events.json", ev, f"Event {d}: {title}"):
                    site, _ = load("data/site.json")
                    if site["meta"]["as_of"] < d.isoformat():
                        site["meta"]["as_of"], site["meta"]["as_of_label"] = d.isoformat(), label_en(d)
                        save("data/site.json", site, "Analysis date")
    st.caption(f"{len(ev['events'])} eventi in timeline. Ultimi: " + "; ".join(e["title"] for e in sorted(ev["events"], key=lambda e: e["date"])[-3:]))

# ---- 5. Indice
with tab[4]:
    st.subheader("Private Credit Stress Index: righe per trimestre")
    st.write('A = richieste medie del panel (%), B = % fondi del panel che limitano, C = tasso Fitch, D = Treasury 10 anni. '
             '"panel" significa calcolato dai rimborsi inseriti. Provvisorio = asterisco sul sito.')
    site, _ = load("data/site.json")
    rows = [{"q": r["q"], "A": str(r["A"]), "B": str(r["B"]), "C": r["C"], "D": r["D"], "provisional": bool(r.get("provisional"))}
            for r in site["index"]["history"]]
    ed = st.data_editor(rows, width="stretch", hide_index=True, disabled=["q"])
    if st.button("Salva indice", type="primary"):
        site, _ = load("data/site.json")
        for r, e in zip(site["index"]["history"], ed):
            for k in ("A", "B"):
                r[k] = "panel" if str(e[k]).strip() == "panel" else float(e[k])
            r["C"], r["D"] = float(e["C"]), float(e["D"])
            r["provisional"] = bool(e["provisional"])
            if not r["provisional"]:
                r.pop("provisional", None)
        touch_analysis(site)
        save("data/site.json", site, "Stress index rows edited")

# ---- 6. Validazione
with tab[5]:
    st.subheader("Dati pubblicati dai fondi per verificare il loan tape")
    st.write("Dopo le trimestrali inserisci i tassi di non-accrual pubblicati dai fondi (comunicati sugli utili) "
             "e la data di riferimento. metric: na_cost = al costo, na_fv = al fair value.")
    val, _ = load("data/loantape_validation.json")
    per = st.text_input("Data di riferimento (AAAA-MM-GG)", value=val["period"])
    ed = st.data_editor(val["rows"], num_rows="dynamic", width="stretch", hide_index=True)
    if st.button("Salva validazione", type="primary"):
        val["period"], val["rows"] = per, [r for r in ed if r.get("fund")]
        save("data/loantape_validation.json", val, f"Loan tape validation figures {per}")

# ---- 7. Avanzato
with tab[6]:
    st.subheader("Modifica diretta dei file JSON")
    st.warning("Solo per correzioni puntuali: un errore qui può rompere la costruzione del sito (che però non viene pubblicato se fallisce).")
    path = st.selectbox("File", ["data/site.json", "data/funds.json", "data/events.json", "data/loantape_validation.json"])
    data, _ = load(path)
    txt = st.text_area("Contenuto", json.dumps(data, indent=2, ensure_ascii=False), height=500)
    if st.button("Salva file"):
        try:
            save(path, json.loads(txt), f"Manual edit of {path}")
        except json.JSONDecodeError as e:
            st.error(f"JSON non valido: {e}")
