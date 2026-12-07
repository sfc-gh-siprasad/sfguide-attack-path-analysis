"""Shared state, the Sample / Live switch, diagrams, and AI pacing."""

import concurrent.futures
import os
import random
import time

import streamlit as st

import data_sources as ds
import paths as P

SAMPLE, LIVE = "Sample", "Live"
ASSETS = os.path.join(os.path.dirname(__file__), "assets")
# Sample-mode AI answers wait 4-8 seconds like real calls. Tests and screenshot capture set
# AP_SAMPLE_DELAY=0 to skip the wait; readers never need to.
DELAY = float(os.environ.get("AP_SAMPLE_DELAY", "1"))
TYPE_LABEL = {"EXPOSED": "Exploit exposed host", "PUBLIC": "Read public bucket", "LATERAL": "Move through rule",
              "CREDENTIAL": "Steal credential", "ADMIN": "Use admin rights"}


@st.cache_data(ttl="1h", show_spinner="Building the attack graph")
def _sample():
    return ds.sample_graph()


@st.cache_data(ttl="10m", show_spinner="Reading ATTACK_PATHS and CHOKE_POINTS from Snowflake")
def _live():
    return ds.live_graph()


def header(title: str, caption: str = "") -> dict:
    """Wordmark, page title and the Sample / Live switch. Returns the graph context."""
    st.logo(os.path.join(ASSETS, "wordmark.svg"), icon_image=os.path.join(ASSETS, "icon.svg"), size="large")
    # Widget state is scoped to a page, so the choice lives in a plain session key.
    if "data_mode" not in st.session_state:
        st.session_state.data_mode = LIVE if ds.live_configured() else SAMPLE
    st.session_state.mode_switch = st.session_state.data_mode

    def _changed():
        st.session_state.data_mode = st.session_state.mode_switch or st.session_state.data_mode

    left, right = st.columns([5, 2], vertical_alignment="bottom")
    with left:
        st.title(title)
        if caption:
            st.caption(caption)
    with right:
        st.segmented_control("Data", [SAMPLE, LIVE], key="mode_switch", on_change=_changed, label_visibility="collapsed",
                             help="Sample runs on bundled synthetic data with no account. Live runs against Snowflake.")
    live = st.session_state.data_mode == LIVE
    if live and not ds.live_configured():
        with st.container(border=True):
            st.markdown("**Live mode needs a Snowflake connection.** Run `sql/setup.sql`, then restart with:")
            st.code("SNOWFLAKE_CONNECTION_NAME=<your_connection> streamlit run app/streamlit_app.py", language="bash")
            st.caption("See the README's Live mode section. Switch to Sample to explore the bundled data.")
        st.stop()
    if live:
        try:
            g = _live()
        except Exception as exc:
            # Don't silently swap in Sample data: say what failed and stop.
            st.error(f"Could not read from Snowflake: {exc}", icon=":material/error:", title="Live mode is unavailable")
            st.caption("Check that sql/setup.sql ran and the connection can use ATTACK_PATH_ROLE, or switch to Sample.")
            st.stop()
    else:
        g = _sample()
    return {"live": live, **g}


def mode_badge(live: bool, live_text: str):
    if live:
        st.badge(live_text, icon=":material/bolt:", color="blue")
    else:
        st.badge("Sample data", icon=":material/science:", color="gray")


def node_kind(node: str, g: dict) -> str:
    if node == P.INTERNET:
        return "internet"
    a = g["f"]["assets"]
    row = a[a["asset_id"] == node]
    if len(row):
        return "jewel" if bool(row.iloc[0]["crown_jewel"]) else "asset"
    return "identity"


def path_mermaid(path, g: dict) -> str:
    """A left-to-right Mermaid flowchart of one path. Labels are quoted; Mermaid follows the app theme."""
    edges = g["edges"].set_index("edge_id")
    lines = ['%%{init: {"flowchart": {"wrappingWidth": 320}}}%%', "flowchart LR"]
    shape = {"internet": ('(("', '"))'), "jewel": ('[["', '"]]'), "asset": ('["', '"]'), "identity": ('(["', '"])')}
    for i, n in enumerate(path["nodes"]):
        a, b = shape[node_kind(n, g)]
        lines.append(f"  n{i}{a}{g['labels'].get(n, n)}{b}")
    for i, eid in enumerate(path["edges"]):
        e = edges.loc[eid]
        lines.append(f'  n{i} -- "{TYPE_LABEL[e["edge_type"]]} · {int(e["cost"])}" --> n{i + 1}')
    lines.append(f"  classDef jewel stroke:#C8102E,stroke-width:3px")
    lines.append(f"  class n{len(path['nodes']) - 1} jewel")
    return "\n".join(lines)


def staged(steps: list, call=None, live_label: str = "Explanation", done_label=None) -> dict:
    """Run an AI step behind the same staged progress in both modes.

    Sample mode (call is None): show the steps over 4-8 seconds with jitter.
    Live mode: run call() in a worker thread, advance the same steps until it returns, then report
    the measured latency. done_label(value, seconds) can name the outcome. Returns {"value", "error", "seconds"}.
    """
    start = time.monotonic()
    future = concurrent.futures.ThreadPoolExecutor(max_workers=1).submit(call) if call is not None else None
    per_step = random.uniform(4, 8) * DELAY / len(steps) if call is None else 1.5
    with st.status(":shimmer[Working]", type="compact", expanded=True) as outer:
        for i, step in enumerate(steps):
            last = i == len(steps) - 1
            with st.status(step, type="step") as s:
                if future is None:
                    time.sleep(per_step)
                elif last:
                    while not future.done():
                        time.sleep(0.2)
                else:
                    deadline = time.monotonic() + per_step
                    while time.monotonic() < deadline and not future.done():
                        time.sleep(0.2)
                failed = future is not None and future.done() and future.exception() is not None
                s.update(state="error" if failed and last else "complete")
        seconds = time.monotonic() - start
        value, error = None, None
        if future is not None:
            error = future.exception()
            value = None if error else future.result()
        if error:
            outer.update(label=f"{live_label} failed after {seconds:.1f} s", state="error", expanded=False)
        elif future is not None:
            label = done_label(value, seconds) if done_label else f"{live_label} ready in {seconds:.1f} s"
            outer.update(label=label, state="complete", expanded=False)
        else:
            outer.update(label=f"Sample response in {seconds:.1f} s (simulated)", state="complete", expanded=False)
    return {"value": value, "error": str(error) if error else None, "seconds": seconds}


def sample_explanation(path, g: dict) -> str:
    """Templated explanation for Sample mode, built from the path's evidence."""
    e = g["edges"].set_index("edge_id")
    jewel = g["labels"][path["jewel"]]
    steps = [e.loc[x, "evidence"] for x in path["edges"]]
    c = g["choke"]
    pf = {f for x in path["edges"] for f in e.loc[x, "fix_ids"]}
    best = c[c["fix_id"].isin(pf)].sort_values(["effort_hours", "paths_cut"], ascending=[True, False]).iloc[0]
    first = steps[0][0].lower() + steps[0][1:]
    return (f"An attacker on the internet could reach **{jewel}** in {path['hops']} moves with a total difficulty of "
            f"{path['cost']}. It starts because {first}, then: " + "; ".join(s[0].lower() + s[1:] for s in steps[1:])
            + f". This matters because {jewel} is a crown jewel. The cheapest single break is to "
            f"**{best['fix'][0].lower() + best['fix'][1:]}** (about {int(best['effort_hours'])} h), which also cuts "
            f"{int(best['paths_cut'])} of {len(g['paths'])} paths.")
