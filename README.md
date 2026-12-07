# Attack Path Analysis

Helps security teams see the routes an attacker could take from the internet to crown-jewel systems, and pick the few changes that break the most of them.

**Landing page:** https://sfc-gh-siprasad.github.io/sfguide-attack-path-analysis/ · **Try it in your browser:** https://sfc-gh-siprasad.github.io/sfguide-attack-path-analysis/try/

![Exposure overview with crown jewels and their attack paths](docs/images/overview.png)

> **Illustrative example.** All data is synthetic. The logic is illustrative and is not production, security, or compliance advice. This is not an official Snowflake product and is not supported by Snowflake Support. Provided as is under Apache 2.0.

## What's inside

| Screen | What it shows | Snowflake capability (Live mode) |
| --- | --- | --- |
| Exposure overview | Crown jewels reachable, easiest path, paths within 4 moves, entry points | `ATTACK_PATHS` view (recursive CTE) |
| Path explorer | Any path drawn hop by hop, the evidence for each move, and a plain-English explanation | `ATTACK_PATHS`, `USABLE_EDGES`; Cortex `AI_COMPLETE` (`PATH_EXPLANATIONS`) |
| Fix planner | Choke points ranked by paths cut; tick fixes to see crown jewels become unreachable; record a plan | `CHOKE_POINTS` view; `REMEDIATION_DECISIONS` table |

- **Mode switch:** the header has a **Sample / Live** switch that persists across pages.
- **Sample mode:** runs on bundled synthetic data with no account. Explanations are templated, take 4–8 seconds with staged steps, and are labelled **Sample AI response**.
- **Live mode:**
  - It defaults on when a Snowflake connection is configured, and reads edges, paths and choke points from the SQL views.
  - Explanations run behind the same steps and show their measured latency.
  - If a Live read or an AI call fails, the app shows the error instead of falling back to Sample data.
- **Hosted example:** its **Live** link opens [Live mode](#live-mode).

## Prerequisites

- **Sample mode:** Python 3 with `pip`.
- **Live mode:**
  - A Snowflake account with Cortex `AI_COMPLETE` and access to the `llama3.3-70b` model, in your region or through cross-region inference. Check with `SHOW CORTEX BASE MODELS`. To use another model, edit Part E of `sql/setup.sql` and `MODEL` in `app/data_sources.py`.
  - `ACCOUNTADMIN` for Part A of `sql/setup.sql`. It is hard-coded in `sql/setup.sql` and `sql/cleanup.sql`. To use another role that can create and grant a role, a warehouse and a database, change the `USE ROLE` line in Part A of both files. Everything after Part A runs as the least-privilege role `ATTACK_PATH_ROLE`.
  - A Snowflake connection configured for the Snowflake connector or CLI.

## Quick start (Sample mode, no Snowflake account)

About 5 minutes.

```bash
git clone https://github.com/sfc-gh-siprasad/sfguide-attack-path-analysis.git
cd sfguide-attack-path-analysis
python3 -m venv .venv && source .venv/bin/activate
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Live mode

1. Run `sql/setup.sql` top to bottom in a worksheet or with `snow sql -f sql/setup.sql`. No find-and-replace is needed.
   It is safe to re-run: it reloads the data and runs `AI_COMPLETE` again for the 10 stored explanations (a small model cost each time), and it keeps the plans already recorded in `REMEDIATION_DECISIONS`.
2. `pip install "snowflake-connector-python[pandas]"`
3. Start the app:

   ```bash
   SNOWFLAKE_CONNECTION_NAME=<your_connection> streamlit run app/streamlit_app.py
   ```

   It opens in Live mode.
4. Optional, not yet tested: to run inside Snowflake, create a Streamlit in Snowflake app from `app/` with the `ATTACK_PATH_WH` warehouse and the `ATTACK_PATH_ROLE` role. The app's queries use `?` bind variables, which is what Snowpark's `Session.sql` supports, and they were checked through a Snowpark session from a laptop. The deployed Streamlit in Snowflake runtime itself has not been tested.

To see the results in SQL:

```sql
SELECT * FROM ATTACK_PATH.DATA.ATTACK_PATHS ORDER BY path_rank;
SELECT * FROM ATTACK_PATH.DATA.CHOKE_POINTS ORDER BY fix_rank LIMIT 10;
```

## Objects created

| Object | Name |
| --- | --- |
| Role | `ATTACK_PATH_ROLE` |
| Warehouse | `ATTACK_PATH_WH` (XSMALL, 60 second auto-suspend) |
| Database / schema | `ATTACK_PATH.DATA` |
| Tables | `ASSETS`, `VULNERABILITIES`, `NETWORK_RULES`, `IDENTITIES`, `CREDENTIALS`, `ACCESS_GRANTS`, `REMEDIATION_DECISIONS`, `PATH_EXPLANATIONS` |
| Views | `USABLE_EDGES`, `ATTACK_PATHS` (recursive), `GRAPH_NODES`, `FIX_CATALOG`, `CHOKE_POINTS` |

**Cleanup:** run `sql/cleanup.sql`. It drops the database (and everything in it) as its owner role, then the warehouse and the role.

## Expected cost and time

- **Time:** setup takes about 5 minutes, about 750 rows.
- **Compute:** one XSMALL warehouse that suspends after 60 seconds.
- **Views:** they run when queried, and the recursive path view finishes in seconds at this size.
- **Model use:** `AI_COMPLETE` runs once for the 10 easiest paths in setup, plus once for each other path you ask the app to explain.
- **Credits:** expect a small amount for an evaluation.

## Known limitations

- **Testing:** tested in December 2026 on one AWS US East 2 account, using cross-region inference for the model, with Snowflake CLI 3.31, Streamlit 1.67 and Python 3.15.
  - The SQL views and `app/paths.py` gave identical results for all 262 moves (endpoints, cost, fixes and evidence text), all 35 paths (order, cost and length), and all 31 choke points (ranking and counts).
  - The Live queries were tested through both the Snowflake connector (the app's local path) and a Snowpark session (the path Streamlit in Snowflake uses), from a laptop. A deployed Streamlit in Snowflake app has not been tested.
- **Path enumeration:**
  - Paths are capped at 6 moves and stop at the first crown jewel, so routes that pass through one crown jewel to reach another are not counted.
  - Enumerating every path is fine for a graph this size. For a large estate, cap by cost as well, or materialise `ATTACK_PATHS` on a schedule.
- **Fixes:**
  - A fix only removes moves, so the what-if in the Fix planner is exact for the paths found.
  - It does not model compensating controls, such as a WAF in front of a vulnerable host.
- **Weights:** the difficulty weights are illustrative. Tune them to your own threat model.

## Customize with Cortex Code

- "Explain how `USABLE_EDGES` decides which attacker moves are possible, and map `ASSETS`, `VULNERABILITIES`, `NETWORK_RULES` and `CREDENTIALS` to my CMDB, scanner, firewall and identity data without changing any objects."
- "Replace the synthetic data with my development tables. Propose least-privilege access and a validation plan first."
- "Add a move type for compensating controls, so a host behind a WAF costs more to exploit, and show how the top 10 choke points change."

For the full walkthrough, see [BUILD-GUIDE.md](BUILD-GUIDE.md).

## How it works

- `USABLE_EDGES` turns base tables into attacker moves, each with a difficulty, evidence text, and the fixes that would remove it.
- `ATTACK_PATHS` is a recursive CTE from the internet to crown jewels. It never revisits a node and is capped at 6 moves.
- `CHOKE_POINTS` counts, for each fix, the paths it cuts and the crown jewels it makes unreachable.
- Cortex `AI_COMPLETE` explains the easiest paths in plain English for a risk committee.
- Architecture, KPI formulas and data mapping: [BUILD-GUIDE.md](BUILD-GUIDE.md). Data and planted stories: [data/README.md](data/README.md).

## License and disclaimer

Apache 2.0 (see `LICENSE`). An illustrative example, not an official Snowflake product, and not supported by Snowflake Support.

Owner: Siddharth Prasad · Last reviewed: December 2026
