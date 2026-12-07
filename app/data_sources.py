"""One data interface, two sources: bundled CSVs (Sample) and Snowflake (Live).

Live locally:  SNOWFLAKE_CONNECTION_NAME=<connection> streamlit run app/streamlit_app.py
In Streamlit in Snowflake the active Snowpark session is used automatically.
Live mode reads the graph, paths and choke points from the SQL views in sql/setup.sql, runs
Cortex AI_COMPLETE for path explanations, and writes decisions to REMEDIATION_DECISIONS.
"""

import json
import os
from pathlib import Path

import pandas as pd

import paths as P

DATA = Path(__file__).resolve().parents[1] / "data"
DB, SCHEMA = "ATTACK_PATH", "DATA"
ROLE, WAREHOUSE = "ATTACK_PATH_ROLE", "ATTACK_PATH_WH"
MODEL = "llama3.3-70b"
TABLES = ("assets", "vulnerabilities", "network_rules", "identities", "credentials", "access_grants")

_CONN = None


class LiveUnavailable(Exception):
    pass


def live_configured() -> bool:
    if os.environ.get("SNOWFLAKE_CONNECTION_NAME"):
        return True
    try:
        from snowflake.snowpark.context import get_active_session
        get_active_session()
        return True
    except Exception:
        return False


def _session():
    global _CONN
    try:
        from snowflake.snowpark.context import get_active_session
        return "snowpark", get_active_session()
    except Exception:
        pass
    if _CONN is not None and not _CONN.is_closed():
        return "connector", _CONN
    try:
        import snowflake.connector
    except ImportError as exc:
        raise LiveUnavailable("Install snowflake-connector-python to use Live mode.") from exc
    name = os.environ.get("SNOWFLAKE_CONNECTION_NAME")
    if not name:
        raise LiveUnavailable("Set SNOWFLAKE_CONNECTION_NAME to a connection in your Snowflake config.")
    try:
        # qmark binding (?) everywhere: Snowpark's Session.sql only supports ?, so one query text works on both paths.
        _CONN = snowflake.connector.connect(connection_name=name, role=ROLE, warehouse=WAREHOUSE, database=DB,
                                            schema=SCHEMA, paramstyle="qmark",
                                            enable_server_session_keep_alive_auto_detection=False)
    except Exception as exc:
        raise LiveUnavailable(f"Could not connect with '{name}': {exc}") from exc
    return "connector", _CONN


def query(sql: str, params: list | None = None) -> pd.DataFrame:
    kind, h = _session()
    if kind == "snowpark":
        df = h.sql(sql, params=params).to_pandas()
    else:
        cur = h.cursor()
        try:
            cur.execute(sql, params)
            df = cur.fetch_pandas_all() if cur.description else pd.DataFrame()
        finally:
            cur.close()
    df.columns = [c.lower() for c in df.columns]
    return df


def _arr(v):
    return json.loads(v) if isinstance(v, str) else list(v or [])


def _labels(f: dict) -> dict:
    lab = {P.INTERNET: "Internet"}
    lab.update(f["assets"].set_index("asset_id")["hostname"].to_dict())
    lab.update(f["identities"].set_index("identity_id")["identity_name"].to_dict())
    return lab


def sample_graph() -> dict:
    f = P.prepare({n: pd.read_csv(DATA / f"{n}.csv", keep_default_na=False, na_values=[""]) for n in TABLES})
    e = P.edges(f)
    p = P.paths(e)
    fx = P.fixes(f)
    return {"f": f, "edges": e, "paths": p, "fixes": fx, "choke": P.choke_points(p, e, fx), "labels": _labels(f)}


def live_graph() -> dict:
    """Everything from Snowflake: the base tables, and edges, paths and choke points from the SQL views."""
    f = P.prepare({n: query(f"SELECT * FROM {DB}.{SCHEMA}.{n}") for n in TABLES})
    e = query(f"SELECT * FROM {DB}.{SCHEMA}.USABLE_EDGES ORDER BY edge_id")
    e["fix_ids"] = e["fix_ids"].map(_arr)
    e["cost"] = e["cost"].astype(int)
    p = query(f"SELECT * FROM {DB}.{SCHEMA}.ATTACK_PATHS ORDER BY path_rank")
    p = pd.DataFrame({"path_id": p["path_id"], "jewel": p["jewel"], "hops": p["hops"].astype(int),
                      "cost": p["cost"].astype(int), "nodes": p["path_nodes"].map(_arr), "edges": p["path_edges"].map(_arr)})
    c = query(f"SELECT * FROM {DB}.{SCHEMA}.CHOKE_POINTS ORDER BY fix_rank")
    c["jewels_cut_list"] = c["jewels_cut_list"].map(_arr)
    for col in ("paths_cut", "jewels_cut", "effort_hours"):
        c[col] = c[col].astype(int)
    fx = query(f"SELECT * FROM {DB}.{SCHEMA}.FIX_CATALOG")
    fx["effort_hours"] = fx["effort_hours"].astype(int)
    return {"f": f, "edges": e, "paths": p, "fixes": fx, "choke": c, "labels": _labels(f)}


def stored_explanation(path_id: str) -> str | None:
    df = query(f"SELECT explanation FROM {DB}.{SCHEMA}.PATH_EXPLANATIONS WHERE path_id = ?", [path_id])
    return df.iloc[0]["explanation"] if len(df) else None


def explain_live(jewel_name: str, steps: str) -> str:
    """Run Cortex AI_COMPLETE for one path (used when the path has no stored explanation)."""
    prompt = ("You are briefing a bank's technology risk committee. In at most 4 short sentences, explain this attack "
              f"path from the internet to {jewel_name} in plain English: how an attacker would move, why it matters, "
              "and the single change that would break it most cheaply. Use only these facts and do not invent any. "
              "Start directly with the explanation: no title or preamble. Steps: " + steps)
    df = query("SELECT TRIM(AI_COMPLETE(?, ?), '\" ') AS explanation", [MODEL, prompt])
    return df.iloc[0]["explanation"]


def save_decision(fix_ids: list, before: int, after: int, note: str) -> None:
    query(f"INSERT INTO {DB}.{SCHEMA}.REMEDIATION_DECISIONS (fix_ids, paths_before, paths_after, note) "
          "SELECT PARSE_JSON(?), ?, ?, ?", [json.dumps(fix_ids), before, after, note])
