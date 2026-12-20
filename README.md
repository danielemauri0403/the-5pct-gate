# The 5% Gate

A running monitor of stress in private credit: redemptions and gates, defaults, loan-level marks from SEC filings, and the
rates behind them. Research by Daniele Mauri. Not investment advice.

- **Public site:** GitHub Pages serves `docs/index.html`.
- **Control panel:** Streamlit app in `admin/app.py` (password protected).
- **Automation:** GitHub Actions workflow `.github/workflows/update.yml`.

## Come funziona (in breve)

| Cosa | Come si aggiorna |
|---|---|
| Treasury 10 anni, Fed funds, SOFR, spread high yield | Da solo, ogni giorno feriale (FRED / Tesoro USA), oppure tasto "Aggiorna dati di mercato" nel pannello |
| Loan tape dai bilanci SEC (10-Q/10-K) | Tasto "Aggiorna loan tape (SEC)" nel pannello, dopo le trimestrali (10-20 minuti) |
| Default Fitch e Proskauer, rimborsi dei fondi, eventi della timeline | Moduli del pannello Streamlit |
| Testi di analisi, scenari, watchlist qualitativa | A mano (o in chat con Claude), modificando `data/*.json` e `src/body.html` |

Ogni modifica ai file in `data/` o `src/` fa ripartire la costruzione del sito: dopo 1-2 minuti la pagina pubblica è aggiornata.

## Secrets

GitHub (Settings > Secrets and variables > Actions):
- `SEC_UA` (obbligatorio per il loan tape): `Nome Cognome email@esempio.com`. La SEC richiede un contatto dichiarato.
- `FRED_API_KEY` (facoltativo): chiave gratuita FRED, rende più affidabile il download dei dati di mercato.

Streamlit Cloud (App settings > Secrets):
```toml
ADMIN_PASSWORD = "una-password-lunga"
GH_TOKEN = "github_pat_..."          # fine-grained, solo questo repository: Contents e Actions in lettura e scrittura
GH_REPO = "utente/the-5pct-gate"
```

## Layout

```
build.py                    assembles the page and computes the stress index -> docs/index.html (+ dist/ copies)
data/site.json              meta, KPIs, index inputs, chart series, watchlist, scenarios, update log
data/funds.json             fund-by-fund quarterly redemption requests
data/events.json            the timeline (every entry sourced)
data/loantape.json          loan-tape results shown on the site (written by loantape/export_site.py)
data/loantape_validation.json  published non-accrual figures used to check the loan tape
src/body.html, styles.css, app.js   page structure and text, design tokens, charts (hand-built SVG)
updaters/market.py          market data updater (FRED / US Treasury)
loantape/                   SEC EDGAR pipeline: fetch -> parse -> tape -> analyze -> make_xlsx -> export_site
admin/app.py                Streamlit control panel
docs/                       the published site and the Excel workbook
```

## Stress index (PCSI)

PCSI = 35% A + 15% B + 30% C + 20% D, each scaled 0-100 between anchors:
A redemption requests, panel average % of NAV (2 -> 20); B % of panel funds prorating (0 -> 100);
C Fitch US private credit default rate (2 -> 8); D 10-year Treasury (3.5 -> 5.5).
Panel: ADS, BCRED, HLEND, OCIC, ASIF, CCLFX, NHPIF. Successor to the LLFI (April 2026 report, with Edoardo Birondi and
Francesco Manzi; Q1 2026 = 64.1).
A new quarter starts as a provisional row with A and B carried from the previous quarter; when all seven panel funds have
been entered for the quarter, the panel switches A and B to "panel" automatically.

## Run locally

```
pip install -r requirements.txt -r requirements-pipeline.txt
python updaters/market.py          # market data
python build.py                    # rebuild docs/index.html
SEC_UA="Name email" sh -c 'cd loantape && python fetch.py && python tape.py && python analyze.py && python make_xlsx.py && python export_site.py'
streamlit run admin/app.py         # needs .streamlit/secrets.toml with the three secrets above
```
