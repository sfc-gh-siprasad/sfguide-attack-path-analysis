"""Attack paths and choke points. The same logic is in sql/setup.sql (USABLE_EDGES, ATTACK_PATHS, CHOKE_POINTS).

An attacker move (edge) is usable only when its preconditions hold:
  EXPOSED  INTERNET -> internet-facing host with an open exploitable vulnerability (one edge per vulnerability)
  PUBLIC   INTERNET -> storage bucket with public access
  LATERAL  host -> host through a network rule, when the destination has an exploitable vulnerability
           (one edge per rule, source host and vulnerability; a zone rule covers every host in the zone)
  CREDENTIAL host -> identity whose credential is stored on the host
  ADMIN    identity -> host it can administer
Cost (difficulty): known-exploited vulnerability 1, other exploitable vulnerability 3, everything else 1.
A path starts at INTERNET, never revisits a node, has at most MAX_HOPS edges, and ends at the first crown jewel.
Every edge lists the fixes that remove it; a fix cuts every path that uses one of its edges.
"""

import pandas as pd

MAX_HOPS = 6
INTERNET = "INTERNET"


def _bool(s):
    return s.astype(str).str.upper().eq("TRUE")


def prepare(frames: dict) -> dict:
    f = {k: v.copy() for k, v in frames.items()}
    for c in ("internet_facing", "public_access", "crown_jewel"):
        f["assets"][c] = _bool(f["assets"][c])
    for c in ("exploitable", "known_exploited"):
        f["vulnerabilities"][c] = _bool(f["vulnerabilities"][c])
    f["identities"]["privileged"] = _bool(f["identities"]["privileged"])
    for c in ("src_zone", "src_asset_id"):
        f["network_rules"][c] = f["network_rules"][c].fillna("").astype(str)
    return f


def edges(f: dict) -> pd.DataFrame:
    a, v = f["assets"], f["vulnerabilities"]
    host = a.set_index("asset_id")["hostname"].to_dict()
    name = f["identities"].set_index("identity_id")["identity_name"].to_dict()
    jewel = set(a.loc[a["crown_jewel"], "asset_id"])
    ev = v[v["exploitable"]]
    rows = []

    def cost(k):
        return 1 if k else 3

    for r in ev.merge(a[a["internet_facing"]][["asset_id"]], on="asset_id").itertuples():
        rows.append(("EX-" + r.vuln_id, INTERNET, r.asset_id, "EXPOSED", cost(r.known_exploited), [r.vuln_id],
                     f"Internet-facing {host[r.asset_id]} has {r.title} (CVSS {r.cvss_score}"
                     f"{', known exploited' if r.known_exploited else ''})"))
    for r in a[a["public_access"]].itertuples():
        rows.append(("PB-" + r.asset_id, INTERNET, r.asset_id, "PUBLIC", 1, ["PUB-" + r.asset_id],
                     f"Storage bucket {r.hostname} allows public read"))
    rl = f["network_rules"]
    by_zone = a.groupby("zone")["asset_id"].apply(list).to_dict()
    for r in rl.itertuples():
        srcs = [r.src_asset_id] if r.src_asset_id else sorted(by_zone.get(r.src_zone, []))
        for s in srcs:
            if s == r.dst_asset_id:
                continue
            for x in ev[ev["asset_id"] == r.dst_asset_id].itertuples():
                rows.append((f"{r.rule_id}-{s}-{x.vuln_id}", s, r.dst_asset_id, "LATERAL", cost(x.known_exploited),
                             [r.rule_id, x.vuln_id],
                             f"Rule {r.rule_id} lets {host[s]} reach {host[r.dst_asset_id]} on {r.port}; "
                             f"{host[r.dst_asset_id]} has {x.title}"))
    for r in f["credentials"].itertuples():
        rows.append(("CR-" + r.credential_id, r.asset_id, r.identity_id, "CREDENTIAL", 1, [r.credential_id],
                     f"{r.credential_type} for {name[r.identity_id]} stored on {host[r.asset_id]}"))
    for r in f["access_grants"].itertuples():
        rows.append(("AD-" + r.grant_id, r.identity_id, r.asset_id, "ADMIN", 1, [r.grant_id],
                     f"{name[r.identity_id]} is an administrator of {host[r.asset_id]}"))
    e = pd.DataFrame(rows, columns=["edge_id", "src", "dst", "edge_type", "cost", "fix_ids", "evidence"])
    e["dst_is_jewel"] = e["dst"].isin(jewel)
    return e.sort_values("edge_id").reset_index(drop=True)


def paths(e: pd.DataFrame) -> pd.DataFrame:
    """Every simple path from INTERNET to a crown jewel within MAX_HOPS edges (same rules as the recursive CTE)."""
    out_edges = {}
    for r in e.itertuples():
        out_edges.setdefault(r.src, []).append(r)
    found = []

    def walk(node, nodes, eids, cost):
        for r in out_edges.get(node, []):
            if r.dst in nodes:
                continue
            n2, e2, c2 = nodes + [r.dst], eids + [r.edge_id], cost + r.cost
            if r.dst_is_jewel:
                found.append((">".join(e2), r.dst, len(e2), c2, n2, e2))
            elif len(e2) < MAX_HOPS:
                walk(r.dst, n2, e2, c2)

    walk(INTERNET, [INTERNET], [], 0)
    p = pd.DataFrame(found, columns=["path_id", "jewel", "hops", "cost", "nodes", "edges"])
    return p.sort_values(["cost", "hops", "path_id"]).reset_index(drop=True)


def path_fixes(p: pd.DataFrame, e: pd.DataFrame) -> dict:
    fx = dict(zip(e["edge_id"], e["fix_ids"]))
    return {pid: {f for eid in eids for f in fx[eid]} for pid, eids in zip(p["path_id"], p["edges"])}


def fixes(f: dict) -> pd.DataFrame:
    """The catalogue of single changes that remove edges, with a plain description and effort."""
    host = f["assets"].set_index("asset_id")["hostname"].to_dict()
    name = f["identities"].set_index("identity_id")["identity_name"].to_dict()
    rows = [(v.vuln_id, "Patch", f"Patch {v.title} on {host[v.asset_id]}", v.effort_hours)
            for v in f["vulnerabilities"].itertuples() if v.exploitable]
    rows += [(r.rule_id, "Close rule", f"Close or narrow rule {r.rule_id}: {r.description}", r.effort_hours)
             for r in f["network_rules"].itertuples()]
    rows += [(c.credential_id, "Remove credential",
              f"Remove {c.credential_type.lower()} for {name[c.identity_id]} from {host[c.asset_id]}", c.effort_hours)
             for c in f["credentials"].itertuples()]
    rows += [(g.grant_id, "Revoke admin", f"Revoke {name[g.identity_id]}'s admin on {host[g.asset_id]}", g.effort_hours)
             for g in f["access_grants"].itertuples()]
    rows += [("PUB-" + a.asset_id, "Make private", f"Block public access on {a.hostname}", 1)
             for a in f["assets"].itertuples() if a.public_access]
    return pd.DataFrame(rows, columns=["fix_id", "fix_type", "fix", "effort_hours"])


def choke_points(p: pd.DataFrame, e: pd.DataFrame, fx: pd.DataFrame) -> pd.DataFrame:
    """For each fix: paths it cuts, and crown jewels it makes unreachable on its own."""
    pf = path_fixes(p, e)
    total_by_jewel = p.groupby("jewel").size()
    rows = []
    for fid in sorted({x for s in pf.values() for x in s}):
        cut = p[[fid in pf[pid] for pid in p["path_id"]]]
        per_jewel = cut.groupby("jewel").size()
        unreachable = sorted(j for j, n in per_jewel.items() if n == total_by_jewel[j])
        rows.append((fid, len(cut), len(unreachable), unreachable))
    c = pd.DataFrame(rows, columns=["fix_id", "paths_cut", "jewels_cut", "jewels_cut_list"]).merge(fx, on="fix_id", how="left")
    c["share_of_paths"] = (c["paths_cut"] / len(p)).round(4)
    return c.sort_values(["paths_cut", "jewels_cut", "fix_id"], ascending=[False, False, True]).reset_index(drop=True)


def apply_fixes(p: pd.DataFrame, e: pd.DataFrame, chosen: set) -> pd.DataFrame:
    """Paths that survive a set of fixes. Fixes only remove edges, so no new path can appear."""
    pf = path_fixes(p, e)
    return p[[not (pf[pid] & chosen) for pid in p["path_id"]]]


def summary(f: dict, p: pd.DataFrame) -> dict:
    a, v = f["assets"], f["vulnerabilities"]
    jewels = a[a["crown_jewel"]]
    kev_hosts = v[v["known_exploited"]].merge(a[a["internet_facing"]], on="asset_id")["asset_id"].nunique()
    best = p.iloc[0] if len(p) else None
    return {"jewels": len(jewels), "jewels_reachable": int(p["jewel"].nunique()), "paths": len(p),
            "paths_4_hops": int((p["hops"] <= 4).sum()),
            # The easiest path is the lowest difficulty, then fewest moves; both numbers describe that one path.
            "min_cost": int(best["cost"]) if best is not None else None,
            "min_hops": int(best["hops"]) if best is not None else None, "internet_kev_hosts": int(kev_hosts)}


def best_per_jewel(p: pd.DataFrame) -> pd.DataFrame:
    return p.groupby("jewel", sort=False).head(1).reset_index(drop=True)
