# Build guide

What this pack is made of, how its numbers are defined, and how to make it your own with Cortex Code (CoCo). Commands, objects, cost and limitations are in the [README](README.md).

## Outcome and users

Vulnerability lists don't show routes. This pack joins exposure, vulnerabilities, network access, stored credentials and admin rights into one graph. It shows how an attacker could reach the systems that matter most, and which few changes would break the most routes.

| User | Uses | Decision |
| --- | --- | --- |
| Security architect | Path explorer | Which routes are real, and which control would stop them |
| Vulnerability or identity team lead | Fix planner | Which patches, credential removals and rule changes to do first |
| Technology risk committee | Overview, path explanations | Whether crown-jewel exposure is accepted, and which fixes to fund |

## Architecture

```mermaid
flowchart LR
  subgraph Sources["Source tables (synthetic)"]
    A[ASSETS] --- V[VULNERABILITIES] --- N[NETWORK_RULES]
    I[IDENTITIES] --- C[CREDENTIALS] --- G[ACCESS_GRANTS]
  end
  A & V & N & I & C & G --> E[USABLE_EDGES view<br/>attacker moves + fixes]
  E --> P[ATTACK_PATHS view<br/>recursive CTE]
  P --> K[CHOKE_POINTS view]
  A & V & N & C & G --> F[FIX_CATALOG view] --> K
  P --> X[PATH_EXPLANATIONS<br/>Cortex AI_COMPLETE]
  P & K & X --> APP[Streamlit app]
  APP --> D[REMEDIATION_DECISIONS]
```

| Capability | Object | Used for |
| --- | --- | --- |
| SQL views | `USABLE_EDGES`, `FIX_CATALOG` | Turning base tables into attacker moves, each with its preconditions, difficulty, evidence and fixes |
| Recursive CTE | `ATTACK_PATHS` | Every simple path from `INTERNET` to a crown jewel within 6 moves; cycles blocked with `ARRAY_CONTAINS` |
| `LATERAL FLATTEN`, arrays | `CHOKE_POINTS` | Expanding each path's moves and fixes to count paths cut per fix |
| Cortex `AI_COMPLETE` | `PATH_EXPLANATIONS`, app | Plain-English path briefings, stored for the easiest 10 |
| Streamlit | `app/` | The workflow, run locally against Sample data or Snowflake (Streamlit in Snowflake not yet tested) |

**Governance.**
- **Role:** everything runs as `ATTACK_PATH_ROLE`. It owns only the `ATTACK_PATH` database and can use only `ATTACK_PATH_WH` and `SNOWFLAKE.CORTEX_USER`.
- **Graph contents:** the graph holds where credentials are stored, never the secrets themselves.
- **AI input:** the model only sees the evidence text of a path.

**Method.**
- **A move is usable only when its preconditions hold.**
  - The internet reaches an internet-facing host only through an exploitable vulnerability, or reaches a bucket only through public access.
  - A network rule leads somewhere only if the destination has an exploitable vulnerability.
  - A stored credential gives the identity; an admin grant gives the host.
- **Every move lists the base rows that would remove it.** That is how a fix maps to paths.

## KPIs and the choke-point score

Values are for the synthetic data.

| KPI | Definition | Formula | Source | Screen | On the synthetic data |
| --- | --- | --- | --- | --- | --- |
| Crown jewels reachable | Crown jewels with at least one path | `COUNT(DISTINCT jewel)` | `ATTACK_PATHS` | Overview, planner | 9 of 12 (story 5 has the other 3) |
| Easiest path | Lowest-difficulty path, then fewest moves | `cost`, `hops` of `path_rank = 1` | `ATTACK_PATHS` | Overview | 3 moves, difficulty 3 (story 2) |
| Paths within 4 moves | Paths with `hops <= 4` | `COUNT_IF(hops <= 4)` | `ATTACK_PATHS` | Overview | 20 of 35 |
| Internet-facing hosts with known-exploited flaws | Distinct internet-facing assets with an open known-exploited vulnerability | `COUNT(DISTINCT asset_id)` | `ASSETS`, `VULNERABILITIES` | Overview | 3 |
| Difficulty (path cost) | Sum of move costs | known-exploited flaw 1, other exploitable flaw 3, any other move 1 | `USABLE_EDGES.cost` | Explorer | 3 to 10 |
| Paths cut | Paths that use at least one move the fix removes | `COUNT(DISTINCT path_id)` over paths whose moves' `fix_ids` contain the fix | `CHOKE_POINTS` | Planner | Top: 12 of 35 (story 4) |
| Jewels cut | Crown jewels whose every path the fix removes | per jewel, paths cut = all paths | `CHOKE_POINTS` | Planner | Top: 4 (`dc-01`–`03`, `backup-vault-01`) |

Choke points are ranked by paths cut, then jewels cut, then fix ID. The Fix planner's what-if removes every path that contains any selected fix. On this data the top fix plus the two temporary DMZ rules (stories 3 and 4) cut 35 paths to 5, and crown jewels reachable fall from 9 to 3, for about 5 hours of work.

## Build it with CoCo

| Phase | Prompt to try | Done when |
| --- | --- | --- |
| 1. Understand | "Walk me through `USABLE_EDGES` and `ATTACK_PATHS`. Why is `payments-db-01` reachable in 3 moves?" | You can trace any path to its base rows |
| 2. Deploy as-is | "Run `sql/setup.sql`, start the app in Live mode, and check the top 5 rows of `CHOKE_POINTS` match the Fix planner." | The overview shows "Paths from the ATTACK_PATHS recursive view" and an explanation is badged "Generated by Cortex AI_COMPLETE" |
| 3. Map your data | "Using the worksheet below, create views over my CMDB, scanner findings, firewall rules and identity data with the columns these tables expect. Don't change my source tables." | `USABLE_EDGES` returns moves for your estate with evidence text you recognise |
| 4. Adapt the model | "Add a move type for VPN users and for WAF-protected hosts, update Python and SQL together, and rerun the parity check." | Python and SQL give the same paths and choke points (see Validate) |
| 5. Scale | "Add a cost cap to `ATTACK_PATHS` and materialise it with a task every night. Show me the run time." | The nightly run finishes within your window |
| 6. Production-shaped | "Write accepted plans from `REMEDIATION_DECISIONS` to our ticketing integration, and alert when a new path to a crown jewel appears." | A new path raises an alert; cleanup still removes everything |

## Map your data

| Pack column | Meaning | Your source | Notes |
| --- | --- | --- | --- |
| `ASSETS.zone`, `internet_facing`, `public_access`, `crown_jewel` | Where an asset sits and how exposed it is | CMDB, attack-surface inventory, cloud config | Crown jewels are a business decision; keep the list short |
| `VULNERABILITIES.exploitable`, `known_exploited`, `status` | Whether a flaw gives an attacker a foothold | Vulnerability scanner plus a known-exploited catalogue | Only open, exploitable findings create moves |
| `NETWORK_RULES.src_zone` / `src_asset_id`, `dst_asset_id`, `port` | Who can connect to what | Firewall and security-group exports, flow logs | Expand groups to hosts; subnet-wide rules use `src_zone` |
| `CREDENTIALS.asset_id`, `identity_id`, `credential_type` | Where a credential can be harvested | EDR credential exposure, secrets scanners | Never load the secret itself |
| `ACCESS_GRANTS.identity_id`, `asset_id` | Who administers what | Directory groups, PAM, cloud IAM | Admin-level only |

## Validate

1. **Parity.** Compare `SELECT path_id FROM ATTACK_PATHS ORDER BY path_rank` and `SELECT fix_id, paths_cut, jewels_cut FROM CHOKE_POINTS ORDER BY fix_rank` with `app/paths.py` on the same data. They must match exactly; this pack was checked that way.
2. **Reconcile.** Pick three paths and confirm each move with the owning team: the vulnerability is real and exploitable, the rule exists, the credential is really cached.
3. **Guardrails.**
   - Check that a crown jewel with no path really has controls, not just missing data.
   - Check that recording a plan writes one row to `REMEDIATION_DECISIONS`.
   - Check that explanations name only hosts that appear on the path.
