import pandas as pd
import streamlit as st

import common
import data_sources as ds

ctx = common.header("Path explorer", "Follow any route hop by hop, with the evidence for each move")
p, e, lab = ctx["paths"], ctx["edges"].set_index("edge_id"), ctx["labels"]

jewels = sorted(p["jewel"].unique(), key=lambda j: lab[j])
with st.container(horizontal=True, vertical_alignment="bottom"):
    default_j = st.session_state.get("jewel", p.iloc[0]["jewel"])
    j = st.selectbox("Crown jewel", jewels, index=jewels.index(default_j) if default_j in jewels else 0,
                     format_func=lab.get, key="explorer_jewel")
    st.session_state.jewel = j
    jp = p[p["jewel"] == j].reset_index(drop=True)
    k = st.selectbox("Path", range(len(jp)), key=f"path_{j}",
                     format_func=lambda i: f"#{i + 1} · {jp.loc[i, 'hops']} moves · difficulty {jp.loc[i, 'cost']}"
                                           + ("  (easiest)" if i == 0 else ""))
path = jp.loc[k]

with st.container(horizontal=True):
    st.metric("Paths to this jewel", len(jp), border=True)
    st.metric("Moves", int(path["hops"]), border=True)
    st.metric("Difficulty", int(path["cost"]), border=True)
    st.metric("Entry point", lab[path["nodes"][1]], border=True)

with st.container(border=True):
    st.subheader("The route")
    common.mode_badge(ctx["live"], "From the ATTACK_PATHS recursive view")
    st.mermaid_chart(common.path_mermaid(path, ctx),
                     alt=f"Attack path from the internet to {lab[j]} through " + ", ".join(lab[n] for n in path["nodes"][1:-1]))

left, right = st.columns([3, 2])
with left:
    with st.container(border=True):
        st.subheader("Evidence, move by move")
        steps = pd.DataFrame([{"#": i + 1, "Move": common.TYPE_LABEL[e.loc[x, "edge_type"]],
                               "From": lab[e.loc[x, "src"]], "To": lab[e.loc[x, "dst"]], "Difficulty": int(e.loc[x, "cost"]),
                               "Evidence": e.loc[x, "evidence"], "Fixes": ", ".join(e.loc[x, "fix_ids"])}
                              for i, x in enumerate(path["edges"])])
        st.dataframe(steps, hide_index=True, alt="Each move on the path with its evidence and the fixes that remove it",
                     column_config={"Evidence": st.column_config.TextColumn(width="large")})
with right:
    with st.container(border=True):
        st.subheader("Explain for the risk committee")
        key = f"expl_{path['path_id']}_{ctx['live']}"
        if st.button("Explain this path", icon=":material/record_voice_over:", type="primary", key=f"explain_{k}_{j}"):
            labels = ["Collecting the evidence for each move", "Finding the cheapest fix on the path",
                      "Writing the explanation with Cortex AI_COMPLETE"]
            if ctx["live"]:
                text = "; ".join(f"{i + 1}. {e.loc[x, 'evidence']}" for i, x in enumerate(path["edges"]))
                # The steps shown match what runs: a stored explanation is only a table read; otherwise
                # the app calls AI_COMPLETE behind the full set of steps.
                look = common.staged(["Looking up a stored explanation in PATH_EXPLANATIONS"],
                                     call=lambda: ds.stored_explanation(path["path_id"]),
                                     done_label=lambda v, s: (f"Stored explanation found in {s:.1f} s" if v else
                                                              f"No stored explanation ({s:.1f} s): writing a new one"))
                if look["error"]:
                    st.session_state[key] = {"error": look["error"], "seconds": look["seconds"]}
                elif look["value"]:
                    st.session_state[key] = {"text": look["value"], "stored": True, "mocked": False,
                                             "seconds": look["seconds"]}
                else:
                    run = common.staged(labels, call=lambda: ds.explain_live(lab[j], text))
                    st.session_state[key] = ({"error": run["error"], "seconds": run["seconds"]} if run["error"]
                                             else {"text": run["value"], "stored": False, "mocked": False,
                                                   "seconds": run["seconds"]})
            else:
                run = common.staged(labels)
                st.session_state[key] = {"text": common.sample_explanation(path, ctx), "mocked": True,
                                         "seconds": run["seconds"]}
        out = st.session_state.get(key)
        if out and out.get("error"):
            st.error(out["error"], icon=":material/error:", title=f"The explanation failed after {out['seconds']:.1f} s")
        elif out:
            if out["mocked"]:
                st.badge("Sample AI response", icon=":material/info:", color="orange")
            else:
                if out.get("stored"):
                    st.badge(f"Written by Cortex AI_COMPLETE at setup · read from PATH_EXPLANATIONS in "
                             f"{out['seconds']:.1f} s", icon=":material/bolt:", color="blue")
                else:
                    st.badge(f"Generated by Cortex AI_COMPLETE in {out['seconds']:.1f} s", icon=":material/bolt:",
                             color="blue")
            st.markdown(out["text"])
        else:
            st.caption("Turns the evidence into a short briefing: how an attacker would move, why it matters, and the "
                       "cheapest change that breaks it.")
