import pandas as pd
import streamlit as st

import common
import data_sources as ds
import paths as P

ctx = common.header("Fix planner", "Pick the changes that break the most paths for the least effort")
p, e, c, lab, f = ctx["paths"], ctx["edges"], ctx["choke"], ctx["labels"], ctx["f"]
common.mode_badge(ctx["live"], "Choke points from the CHOKE_POINTS view in Snowflake")

if "chosen_fixes" not in st.session_state:
    # ?fix=C0002&fix=R0136 pre-selects fixes, so a plan can be shared as a link.
    st.session_state.chosen_fixes = sorted(set(st.query_params.get_all("fix")) & set(c["fix_id"]))
chosen = set(st.session_state.chosen_fixes)
left_after = P.apply_fixes(p, e, chosen)
jewels = f["assets"][f["assets"]["crown_jewel"]]
reach_before, reach_after = p["jewel"].nunique(), left_after["jewel"].nunique()
effort = int(c[c["fix_id"].isin(chosen)]["effort_hours"].sum())

with st.container(horizontal=True):
    st.metric("Paths remaining", len(left_after), f"{len(left_after) - len(p)} from {len(p)}" if chosen else None,
              delta_color="inverse", border=True)
    st.metric("Crown jewels reachable", f"{reach_after} of {len(jewels)}",
              f"{reach_after - reach_before}" if chosen else None, delta_color="inverse", border=True)
    st.metric("Fixes selected", len(chosen), border=True)
    st.metric("Estimated effort", f"{effort} h", border=True)

with st.container(border=True):
    st.subheader("Choke points")
    st.caption("Each row is one change. Paths cut counts every path that uses a move the change removes. "
               "Jewels cut counts crown jewels left with no path if you make only this change.")
    view = c.head(15).copy()
    view["Select"] = view["fix_id"].isin(chosen)
    view["Jewels cut"] = view["jewels_cut_list"].map(lambda js: ", ".join(lab.get(x, x) for x in js) or "None")
    edited = st.data_editor(
        view[["Select", "fix_type", "fix", "paths_cut", "share_of_paths", "Jewels cut", "effort_hours", "fix_id"]],
        hide_index=True, key="fix_editor", disabled=["fix_type", "fix", "paths_cut", "share_of_paths", "Jewels cut",
                                                       "effort_hours", "fix_id"],
        alt="Fixes ranked by how many attack paths each one cuts; tick fixes to see the effect",
        column_config={"Select": st.column_config.CheckboxColumn("Fix", width="small"), "fix_type": "Type",
                       "fix": st.column_config.TextColumn("Change", width="large"),
                       "paths_cut": st.column_config.NumberColumn("Paths cut"),
                       "share_of_paths": st.column_config.ProgressColumn("Share of paths", min_value=0, max_value=1,
                                                                         format="percent"),
                       "effort_hours": st.column_config.NumberColumn("Effort (h)"), "fix_id": "ID"})
    picked = sorted(edited.loc[edited["Select"], "fix_id"])
    if picked != sorted(st.session_state.chosen_fixes):
        st.session_state.chosen_fixes = picked
        st.rerun()

left, right = st.columns([3, 2])
with left:
    with st.container(border=True):
        st.subheader("Crown jewels after these fixes")
        before = p.groupby("jewel").size()
        after = left_after.groupby("jewel").size()
        rows = [{"Crown jewel": j.hostname, "Paths before": int(before.get(j.asset_id, 0)),
                 "Paths after": int(after.get(j.asset_id, 0))} for j in jewels.itertuples()]
        t = pd.DataFrame(rows)
        t["Status"] = t.apply(lambda r: "No path" if r["Paths after"] == 0 and r["Paths before"] == 0 else
                              "Now unreachable" if r["Paths after"] == 0 else "Still reachable", axis=1)
        st.dataframe(t.sort_values(["Paths after", "Paths before"], ascending=False), hide_index=True,
                     alt="Paths to each crown jewel before and after the selected fixes")
with right:
    with st.container(border=True):
        st.subheader("Record the plan")
        with st.form("decide", border=False):
            note = st.text_area("Note", placeholder="Owner, change window, and why these fixes", height=110)
            if st.form_submit_button("Record decision", icon=":material/task_alt:", disabled=not chosen):
                if ctx["live"]:
                    try:
                        ds.save_decision(sorted(chosen), len(p), len(left_after), note)
                        st.success(f"Recorded {len(chosen)} fixes in REMEDIATION_DECISIONS "
                                   f"({len(p)} → {len(left_after)} paths).", icon=":material/check_circle:")
                    except Exception as exc:
                        st.error(f"Could not record the decision: {exc}", icon=":material/error:")
                else:
                    st.session_state.setdefault("decisions", []).append({"fixes": sorted(chosen), "note": note})
                    st.success(f"Recorded {len(chosen)} fixes in this session ({len(p)} → {len(left_after)} paths). "
                               "Sample mode keeps decisions in memory.", icon=":material/check_circle:")
        if not chosen:
            st.caption("Tick at least one fix above to record a plan.")
