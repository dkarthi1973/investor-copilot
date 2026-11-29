"""User manual: architecture and day-to-day use of the utility."""
from __future__ import annotations

import streamlit as st

MISSING_STEPS = r"""
**Step 1: find what is missing.** The dashboard lists failures under *"holdings could not be fetched"* after a fetch.
From the project folder you can also run:

```bat
python -m investor.cli fundamentals
```

Look for rows with an `error`, and note the ICICI code (`symbol`, for example `ASIPAI`).

| Message or symptom | Meaning | Go to |
|---|---|---|
| `not found on screener` | No saved code, and ISIN and name search found nothing | Step 2 |
| `no ratios on company page` | The code is wrong, or Screener shows no price for it | Step 2 |
| `ConnectionError`, `Timeout`, `HTTPError` | Network, proxy or Screener limit | Wait, then run Step 4 again |
| Wrong company's figures | A bad match | Step 2: a saved code overrides the match |
| Blank PE or PEG only | Screener gives no value (for example losses) | Nothing to fix |

**Step 2: get the Screener code.** Search the company on screener.in and open its page. The code is the part of the
address after `/company/`:

| Page address | Code |
|---|---|
| `https://www.screener.in/company/ASIANPAINT/consolidated/` | `ASIANPAINT` |
| `https://www.screener.in/company/541865/` | `541865` (BSE number) |

Check that it is the same company. Similar names can be different companies.

**Step 3: edit `config\symbol_map.yaml`.** Add one line under `equity:`, indented two spaces. The left side is the
ICICI code from your file. Do not add a second line for a code that is already there; change the existing one.

```yaml
equity:
  ASIPAI: {screener: "ASIANPAINT"}      # Asian Paints Ltd
```

Optional, for many stocks with the same abbreviation, add the word under `name_aliases:` instead:

```yaml
name_aliases:
  PAX: PASSENGER                        # broker word: full word
```

**Step 4: fetch and verify** (replace `ASIPAI` with your code):

```bat
python -m investor.cli stock ASIPAI --refresh
```

Check that `slug` is the code you entered, `error` is `null`, and the Screener `price` is close to the price in your file.

**Step 5: refresh the results.** Restart the dashboard (it reads the YAML files only at start): close its command window,
then run:

```bat
python -m streamlit run app\streamlit_app.py
```

Open the **Stocks (ICICI)** tab. For reports, run `python -m investor.cli report`. You do **not** need to change or
re-upload the Excel file, and the saved line works for future uploads.

**New or odd sector.** If a stock shows a sector of its own, add its industry name to a group under `sector_groups:`
in the same file, then restart. (A `sector:` written on an `equity:` line is applied only when a file is loaded, so load
the file again after adding one.)

**A stock or fund is missing from the list altogether.** This is a workbook problem, not a matching problem:
the row needs an ISIN; the sheet needs its usual header row (`Stock Symbol` and `ISIN Code` for ICICI, `ISIN` and
`Quantity Available` for Zerodha); fund ISINs start with `INF`; and a repeated ISIN is counted only once (first row).

**Mutual funds**

| Problem | Fix |
|---|---|
| NAV or returns blank | `python -m investor.cli mf --refresh` |
| `ISIN not in AMFI NAVAll` | Check the ISIN in the workbook |
| Expense ratio blank (new fund) | Add the ISIN to `config\mf_manual.yaml` (see below), then run `python -m investor.cli report` |
| Fund in the wrong bucket or `Other` | Add a keyword under `mf_buckets` in `config\rules.yaml`, then restart |

```yaml
funds:
  INF000000000:          # fund name (use the real ISIN)
    expense_ratio: null  # replace with the percent, 0 to 5
    as_of: null          # month, for example "2026-11"
```
"""

API_CALLS = r"""
**1. Start the API** from the project folder (`scripts\windows\start.cmd` also starts it):

```bat
python -m uvicorn api.main:app --port 8000
```

**2. Have a token.** `WEBHOOK_TOKEN` in `.env` must be your own value; `scripts\windows\setup.cmd` generates one and
saves it for new command windows. Keep it private. After changing it, restart the API and open a new command window.

**3. Call it** from a command window where `WEBHOOK_TOKEN` is set:

```bat
curl http://localhost:8000/health
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" http://localhost:8000/api/summary
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" http://localhost:8000/api/history
curl -H "Authorization: Bearer %WEBHOOK_TOKEN%" -F "file=@C:\path\to\holdings.xlsx" http://localhost:8000/api/ingest
curl -X POST -H "Authorization: Bearer %WEBHOOK_TOKEN%" "http://localhost:8000/api/analyze?offline=false&llm=false"
```

`ingest` saves a new snapshot. `analyze` writes reports and can send a notification when there are HIGH flags.
Leave `llm=false` unless you want holdings sent to the Anthropic API (the default is `true`).

| Response | Meaning | Fix |
|---|---|---|
| 401 `bad token` | Header missing or token differs | Send `Authorization: Bearer <token>`; open a new window; restart the API |
| 503 `set your own WEBHOOK_TOKEN` | Token is blank or a placeholder | Set it in `.env` (or run `setup.cmd`), restart the API |
| 400 on `ingest` | Not an `.xlsx`, `.xls` or `.csv` file | Send a supported file |
| 422 | A required field is missing, such as `file` | Check the request |
| 500 on `ingest` | The workbook sheets were not recognised, or the file is damaged | Check the headers and ISIN columns |
| Connection refused | API not running | Start it (step 1) |

`/health` is the only data route that works without a token. An upload never replaces a file in `data\input`: a
different file with the same name is saved with the date and time added (`saved_as` in the reply).
"""

st.set_page_config(page_title="User manual", page_icon="📘", layout="wide")
st.title("📘 User manual")
st.caption("Investor Copilot consolidates ICICI Direct stocks and Zerodha Coin mutual funds from one workbook, "
           "applies a rule-book and writes an investor report. It never places orders.")

arch, start, monthly, config, missing, api_tab, trouble = st.tabs(
    ["Architecture", "How to use", "Monthly review", "Settings & data", "Fix missing stock", "API", "Troubleshooting"])

with arch:
    st.subheader("One agent, many skills, one engine")
    st.graphviz_chart("""
    digraph G {
      rankdir=TB; nodesep=0.35; ranksep=0.5;
      node [shape=box, style="rounded,filled", fillcolor="#eef2ff", color="#3b5bdb", fontname="Helvetica", fontsize=11];
      edge [color="#5b6577", arrowsize=0.7];

      user  [label="You", fillcolor="#fff4e6", color="#f08c00"];
      cc    [label="Claude Code\\nagent: portfolio-analyst"];
      sk    [label="Skills\\ningest · fundamentals · mf-review\\nhealth · investor-report"];
      cli   [label="CLI\\npython -m investor.cli"];
      ui    [label="Streamlit dashboard\\n(this screen)"];
      api   [label="FastAPI\\nREST + webhooks"];
      graph_ [label="LangGraph pipeline\\ningest > enrich > analyse > narrate > report"];
      engine [label="Engine (investor/)\\nall numbers are computed here", fillcolor="#e6fcf5", color="#0ca678"];
      cfg   [label="config/\\nrules.yaml · symbol_map.yaml\\nmf_manual.yaml", fillcolor="#f8f9fa", color="#868e96"];
      inp   [label="data/input\\nyour holdings file", fillcolor="#f8f9fa", color="#868e96"];
      db    [label="SQLite\\nsnapshots · cache · flags", fillcolor="#f8f9fa", color="#868e96"];
      out   [label="data/output\\nHTML · Markdown · Excel", fillcolor="#f8f9fa", color="#868e96"];
      web   [label="Screener.in · AMFI · mfapi.in", fillcolor="#fff5f5", color="#b42318"];
      llm   [label="Claude API\\n(optional narrative and Ask tab)", fillcolor="#fff5f5", color="#b42318"];

      user -> cc; user -> ui;
      cc -> sk -> cli -> engine;
      ui -> graph_; api -> graph_; cli -> graph_ [label="run-all", fontsize=9];
      graph_ -> engine;
      inp -> engine; cfg -> engine; engine -> db; engine -> out;
      web -> engine; engine -> llm;
    }
    """, width="stretch")

    st.markdown("""
| Layer | Where | What it does |
|---|---|---|
| Agent | `.claude/agents/portfolio-analyst.md` | The single persona: routes your question and sets boundaries |
| Skills | `.claude/skills/` | One capability each, loaded only when needed |
| CLI | `investor/cli.py` | The script layer every skill calls; prints compact JSON |
| Engine | `investor/` | Ingest, data fetch, scoring, rules and reports |
| Pipeline | `investor/graph.py` | Headless run used by this dashboard, the API and scheduled jobs |
| Dashboard | `app/` | Review, monthly run and this manual |
| API | `api/main.py` | REST endpoints and webhooks (port 8000); all but `/health` need your `WEBHOOK_TOKEN` |
| Hooks | `.claude/hooks/` | Guard rails and audit log for Claude Code sessions |

**Design rules**
- Python computes every number. Claude only explains and prioritises.
- `data/input` holds your source files. Do not edit them from the utility's tools.
- Thresholds live in `config/rules.yaml`, not in prompts.
- There are no trading APIs. Nothing here places, changes or simulates orders.
""")

with start:
    st.subheader("1. Start the utility (Windows)")
    st.markdown("First time only: run `scripts\\windows\\setup.cmd`, then `scripts\\windows\\doctor.cmd`.")
    st.code("scripts\\windows\\start.cmd            :: API + dashboard + Claude Code\n"
            "scripts\\windows\\start.cmd noclaude   :: API + dashboard only\n"
            "py -3 -m streamlit run app\\streamlit_app.py   :: dashboard only", language="bat")

    st.subheader("2. Load your holdings")
    st.markdown("On the main page, upload the consolidated `.xlsx` or `.csv` in the sidebar and click "
                "**Load as new snapshot**. Existing files in `data/input` are never replaced: a different file with the "
                "same name is saved with the date and time added.")

    st.subheader("3. Read the dashboard")
    st.markdown("""
| Tab | Shows |
|---|---|
| Overview | Fund buckets, asset split, top holdings |
| Flags & actions | Every rule that fired, with severity and a suggestion to evaluate |
| Stocks (ICICI) | Holdings, ratios, sector, score, **sector-wise invested and unrealised gain / loss**, then **Best and worst** and **Attractive PE and PEG by sector** |
| Mutual funds (Zerodha) | NAV, expense ratio, returns, drawdown, rolling returns |
| Ask | A question answered by Claude from computed facts (sends data to the Anthropic API) |

Loading a file also fetches missing data unless **Offline** is on. If some columns stay blank, click
**Fetch missing data**. Large files take several minutes.

The two stock screens rank only what you hold, using ratios. A low PE or PEG can reflect one-off profits or real
risk, so treat them as a list to check, not a buy or sell list. Both, and the sector-wise table, are also in the
reports (Excel sheets included).

**Sector-wise invested and gain / loss** (Stocks tab). The last row is the total of all direct stocks.
Click any cell in a sector row (▸) to show its stocks underneath, largest value first; click it again (▾) to hide
them. **Expand all** and **Collapse all** act on every sector. Sorting by a column mixes stock rows with sector rows.
The reports show sector totals only.

| Column | Meaning |
|---|---|
| Invested | Quantity × average cost |
| Current value | Quantity × price in your file |
| Gains | Total unrealised gain of the stocks that are in profit |
| Losses | Total unrealised loss of the stocks that are in loss |
| Net unrealised | Current value minus invested (gains plus losses) |
| Net % | Net unrealised as a percent of invested |
| % of stock value | The sector's share of direct-equity current value |
| In profit / In loss | Number of stocks; a stock exactly at cost is in neither |

These are **unrealised** figures on shares you still hold. Realised profit is not shown, because the holdings file
has no sale transactions. Mutual funds are not included.

**Run full analysis** (sidebar) refreshes the data and writes reports. **LLM narrative** is on by default there;
switch it off if you do not want holdings sent to the Anthropic API.
""")

    st.subheader("4. Or ask in Claude Code")
    st.markdown("""
| You want | Say or type |
|---|---|
| Load a new file | "Load the new file in data/input" |
| Check a stock | "Is PRICOL fundamentally ok?" |
| Fund overlap | "I have too many funds. Which ones overlap?" |
| Risks | "What is wrong with my portfolio?" |
| Full write-up | `/investor-report` |
""")

    st.subheader("5. Command line")
    st.code("python -m investor.cli ingest data/input/<file>.xlsx\n"
            "python -m investor.cli fundamentals [--isin INE...] [--refresh]\n"
            "python -m investor.cli mf [--refresh]\n"
            "python -m investor.cli health\n"
            "python -m investor.cli report [--llm]\n"
            "python -m investor.cli stock <ISIN|ICICI-code>\n"
            "python -m pytest -q", language="bash")

with monthly:
    st.subheader("Monthly routine")
    st.markdown("""
1. Download this month's holdings and put them in one workbook (stocks sheet and mutual-fund sheet).
2. Upload it on the main page and click **Load as new snapshot**.
3. Open the review page, choose the options and click **Run monthly review**.
4. Read the bottom line, the first flags and the data gaps. Download the report.
5. Pick at most three things to evaluate. Check exit load and tax before any switch.
""")
    st.page_link("pages/1_Monthly_review.py", label="Open the Monthly review page", icon="🗓️")

    st.subheader("What the report contains")
    st.markdown("""
| File | Contents |
|---|---|
| HTML (open in a browser) and Markdown | Snapshot, flags, stocks, sector-wise table, best and worst, attractive PE and PEG, mutual funds, rolling returns |
| Excel | The same data in sheets, including Sector Totals, Best and Worst, Attractive PE PEG |

Reports are saved in `data\\output` with the date and time in the name; earlier ones are kept.
""")

    st.subheader("Other ways to run it")
    st.markdown("""
| Way | How | Note |
|---|---|---|
| Claude Code | `/investor-report data/input/<file>.xlsx` | Only you can start it; uses the Claude API for the narrative |
| One command | `python -m investor.cli run-all latest --llm` | Takes the newest file in `data/input` and saves a new snapshot |
| Windows script | `scripts\\windows\\monthly_review.cmd` | Same as above with the narrative on; log in `data\\output\\monthly_last_run.log` |

To schedule it, use the `schtasks` line written at the top of `monthly_review.cmd` and change the folder path.
""")

with config:
    st.subheader("Files you can edit")
    st.markdown("""
| File | Controls | After editing |
|---|---|---|
| `config/rules.yaml` | Limits, scoring, stock screens, fund buckets, rolling-return minimum | Restart the dashboard |
| `config/symbol_map.yaml` | Screener codes, name aliases, broad sector groups | Restart the dashboard |
| `config/mf_manual.yaml` | Expense ratio and its month, per fund ISIN | Refresh the page; run the report again |
| `.env` | Screener login, API key, webhook token | Restart the dashboard. Keep it private |

**Expense ratios are typed by hand.** They are not fetched automatically, affect no flag or score, and must be
between 0 and 5 (percent). Compare like with like: a base expense ratio is not the same as a total expense ratio.
```yaml
funds:
  INFXXXXXXXXX:          # fund name
    expense_ratio: null  # replace with the percent
    as_of: null          # month, for example "2026-11"
```
""")
    st.subheader("Where the data comes from")
    st.markdown("""
| Data | Source | Reused for |
|---|---|---|
| Holdings | Your workbook | Until you load a new one |
| Stock fundamentals | Screener.in | Cached; the dashboard shows saved values up to 7 days old |
| NAV and returns | AMFI and mfapi.in | Cached; the dashboard shows saved values up to 7 days old |
| Expense ratio | `config/mf_manual.yaml` | Until you change it |

**Not available:** XIRR and the long-term / short-term tax split, because the holdings file has no purchase dates.

**Privacy:** the LLM narrative and the Ask tab send holding names, values and flags to the Anthropic API.
""")

with missing:
    st.subheader("Fix a missing stock or fund")
    st.caption("All commands run in a command window opened in the project folder. File paths are relative to it.")
    st.markdown(MISSING_STEPS)

with api_tab:
    st.subheader("Use the API (optional)")
    st.caption("Only needed for automation. The dashboard works without it.")
    st.markdown(API_CALLS)

with trouble:
    st.markdown("""
| Symptom | What to do |
|---|---|
| NAV or returns blank | Run `python -m investor.cli mf --refresh`, then refresh the page |
| Ratios blank on the Stocks tab | Run `python -m investor.cli fundamentals`; check the Screener login in `.env` |
| "None" in a table | The figure is not available or not filled. It does not mean zero |
| Return missing for a new fund | Its history is too short for that period |
| A rule change has no effect | Restart the dashboard |
| Stock has no ratios or sector | Click **Fetch missing data**. If still blank, follow the **Fix missing stock** tab |
| New industry appears as its own sector | Add it to a group under `sector_groups` in `config/symbol_map.yaml` |
| `pytest -q` cannot find `investor` | Run `python -m pytest -q` from the project folder |
| Port 8501 already in use | Close the older dashboard window, then start again |
| Dashboard page keeps loading or does not respond | Close its command window and start it again. If it still hangs, start it with `python -m streamlit run app\\streamlit_app.py --server.headless true`, then open http://localhost:8501 |
| API returns 401 or 503 | See the **API** tab: check `WEBHOOK_TOKEN` and restart the API |
""")

st.divider()
st.caption("Educational analysis, not investment advice. For tax questions ask a CA; for advice, a "
           "SEBI-registered adviser.")
