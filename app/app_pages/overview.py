import pandas as pd
import streamlit as st

import common
import paths as P

ctx = common.header("Exposure overview", "Routes an attacker could take from the internet to crown-jewel systems")
common.mode_badge(ctx["live"], "Paths from the ATTACK_PATHS recursive view in Snowflake")
f, p, e, lab = ctx["f"], ctx["paths"], ctx["edges"], ctx["labels"]
s = P.summary(f, p)

with st.container(horizontal=True):
    st.metric("Crown jewels reachable", f"{s['jewels_reachable']} of {s['jewels']}", border=True)
    st.metric("Easiest path", f"{s['min_hops']} moves", f"difficulty {s['min_cost']}", delta_color="off",
              delta_arrow="off", border=True)
    st.metric("Paths within 4 moves", s["paths_4_hops"], f"of {s['paths']} paths", delta_color="off", delta_arrow="off",
              border=True)
    st.metric("Internet-facing hosts with known-exploited flaws", s["internet_kev_hosts"], border=True)

jewels = f["assets"][f["assets"]["crown_jewel"]]
best = P.best_per_jewel(p).set_index("jewel")
counts = p.groupby("jewel").size()
rows = []
for j in jewels.itertuples():
    b = best.loc[j.asset_id] if j.asset_id in best.index else None
    rows.append({"Crown jewel": j.hostname, "Service": j.business_service, "Paths": int(counts.get(j.asset_id, 0)),
                 "Easiest (moves)": int(b["hops"]) if b is not None else None,
                 "Difficulty": int(b["cost"]) if b is not None else None,
                 "Status": "Reachable" if b is not None else "No path found"})
table = pd.DataFrame(rows).sort_values(["Paths", "Difficulty"], ascending=[False, True])

left, right = st.columns([3, 2])
with left:
    with st.container(border=True):
        st.subheader("Crown jewels")
        st.dataframe(table, hide_index=True, alt="Each crown jewel with its number of attack paths and the easiest one",
                     column_config={"Paths": st.column_config.ProgressColumn("Paths", min_value=0,
                                                                              max_value=int(table["Paths"].max()), format="%d")})
        st.caption("Difficulty adds up each move: known-exploited flaw 1, other exploitable flaw 3, every other move 1. "
                   f"Paths are capped at {P.MAX_HOPS} moves.")
with right:
    with st.container(border=True):
        st.subheader("What the moves are")
        mix = (pd.Series([x for es in p["edges"] for x in es]).map(e.set_index("edge_id")["edge_type"])
               .map(common.TYPE_LABEL).value_counts().rename_axis("Move").rename("Times on a path").reset_index())
        st.bar_chart(mix, x="Move", y="Times on a path", horizontal=True, sort="-Times on a path", x_label="",
                     y_label="Times used on a path", color="#2350D8", alt="How often each kind of attacker move appears on paths")

with st.container(border=True):
    st.subheader("Where paths start")
    starts = p.assign(entry=p["nodes"].map(lambda n: lab[n[1]])).groupby("entry").agg(
        Paths=("path_id", "count"), Jewels=("jewel", "nunique")).sort_values("Paths", ascending=False).reset_index()
    st.dataframe(starts.rename(columns={"entry": "Entry point"}), hide_index=True,
                 alt="Internet-exposed entry points and how many paths start at each")
    st.caption("Open the Path explorer to see any route hop by hop, or the Fix planner to break them.")
