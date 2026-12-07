"""Deterministic synthetic data for the Attack Path Analysis example.

Run: python3 scripts/generate_data.py
Writes data/*.csv and the data section of sql/setup.sql (between the GENERATED DATA markers).
Everything is invented: host and identity names, services, and findings. The same seed
always yields the same graph. See data/README.md for the planted stories.
"""

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, SETUP = ROOT / "data", ROOT / "sql" / "setup.sql"
rng = random.Random(20261209)

VULNS = [  # title, cvss, exploitable, typical effort hours
    ("Authentication bypass in VPN appliance", 9.8, True, 4), ("Remote code execution in web framework", 9.8, True, 6),
    ("Deserialization flaw in message library", 9.1, True, 8), ("SMB remote code execution", 8.8, True, 3),
    ("Privilege escalation in OS kernel", 7.8, True, 2), ("SQL injection in reporting query", 8.6, True, 12),
    ("Outdated TLS configuration", 5.3, False, 1), ("Cross-site scripting in portal", 6.1, False, 6),
    ("Missing security headers", 4.3, False, 1), ("Weak cipher suites", 5.9, False, 1),
]
SERVICES = ["Online Banking", "Mobile Banking API", "Card Authorization", "Real-Time Payments", "Core Ledger",
            "Treasury", "Wealth Portal", "Lending", "Data Platform", "Reporting", "HR Systems", "Identity"]

assets, vulns, rules, creds, grants, idents = [], [], [], [], [], []
_n = {"A": 0, "V": 0, "R": 0, "C": 0, "G": 0, "I": 0}


def nid(p):
    _n[p] += 1
    return f"{p}{_n[p]:04d}"


def asset(host, atype, zone, crit, service, internet=False, public=False, jewel=False):
    a = {"asset_id": nid("A"), "hostname": host, "asset_type": atype, "zone": zone, "internet_facing": internet,
         "public_access": public, "criticality": crit, "crown_jewel": jewel, "business_service": service}
    assets.append(a)
    return a


def vuln(a, title=None, kev=None):
    t, cvss, exploitable, effort = next(v for v in VULNS if v[0] == title) if title else rng.choice(VULNS)
    if not title and t == "Authentication bypass in VPN appliance":
        # Only the VPN gateway has the VPN flaw; elsewhere use an equally severe web flaw (same random draws).
        t, cvss, exploitable, effort = VULNS[1]
    kev = (exploitable and rng.random() < 0.3) if kev is None else kev
    v = {"vuln_id": nid("V"), "asset_id": a["asset_id"], "title": t, "cvss_score": cvss, "exploitable": exploitable,
         "known_exploited": kev and exploitable, "effort_hours": effort}
    vulns.append(v)
    return v


def rule(dst, src=None, src_zone=None, port=443, desc="", effort=2):
    r = {"rule_id": nid("R"), "src_zone": src_zone or "", "src_asset_id": src["asset_id"] if src else "",
         "dst_asset_id": dst["asset_id"], "port": port,
         "description": desc or f"{(src or {}).get('hostname', src_zone)} to {dst['hostname']} on {port}",
         "effort_hours": effort}
    rules.append(r)
    return r


def ident(name, itype, privileged=False):
    i = {"identity_id": nid("I"), "identity_name": name, "identity_type": itype, "privileged": privileged}
    idents.append(i)
    return i


def cred(a, i, ctype="Cached logon", effort=1):
    c = {"credential_id": nid("C"), "asset_id": a["asset_id"], "identity_id": i["identity_id"], "credential_type": ctype,
         "effort_hours": effort}
    creds.append(c)
    return c


def grant(i, a, effort=1):
    g = {"grant_id": nid("G"), "identity_id": i["identity_id"], "asset_id": a["asset_id"], "access": "Admin",
         "effort_hours": effort}
    grants.append(g)
    return g


def build():
    # ---------- Crown jewels (Restricted zone) ----------
    J = {}
    for host, svc in [("payments-db-01", "Real-Time Payments"), ("core-ledger-db-01", "Core Ledger"),
                      ("card-vault-db-01", "Card Authorization"), ("swift-gw-01", "Real-Time Payments"),
                      ("treasury-db-01", "Treasury"), ("dc-01", "Identity"), ("dc-02", "Identity"), ("dc-03", "Identity"),
                      ("backup-vault-01", "Data Platform"), ("wealth-db-01", "Wealth Portal"),
                      ("loan-db-01", "Lending"), ("hsm-admin-01", "Card Authorization")]:
        J[host] = asset(host, "Domain Controller" if host.startswith("dc-") else "Database" if "db" in host else "Server",
                        "Restricted", 5, svc, jewel=True)
    restricted_other = [asset(f"rs-app-{k:02d}", "Server", "Restricted", 4, rng.choice(SERVICES)) for k in range(1, 15)]

    # ---------- DMZ, Cloud, Corporate, Server zones ----------
    vpn = asset("vpn-gw-01", "VPN Appliance", "DMZ", 4, "Identity", internet=True)
    dmz = [asset(f"web-{k:02d}", "Web Server", "DMZ", 3, rng.choice(SERVICES[:4]), internet=k <= 14) for k in range(1, 21)]
    dmz += [asset("api-gw-01", "API Gateway", "DMZ", 4, "Mobile Banking API", internet=True),
            asset("mail-relay-01", "Mail Relay", "DMZ", 3, "HR Systems", internet=True)]
    buckets = [asset(f"bkt-{n}", "Storage Bucket", "Cloud", 3, rng.choice(SERVICES), public=n in ("deploy-artifacts", "marketing-assets"))
               for n in ("deploy-artifacts", "marketing-assets", "logs-archive", "data-exports", "ml-features",
                         "backups-cold", "statements", "analytics-tmp")]
    jump = asset("jmp-legacy-01", "Jump Host", "Corporate", 4, "Identity")
    jump2 = asset("jmp-ops-02", "Jump Host", "Corporate", 4, "Identity")
    corp = [asset(f"ws-{k:03d}", "Workstation", "Corporate", 2, "HR Systems") for k in range(1, 61)]
    servers = [asset(f"app-{k:03d}", rng.choice(["App Server", "App Server", "Database"]), "Server",
                     rng.randint(3, 4), rng.choice(SERVICES)) for k in range(1, 101)]

    # ---------- Vulnerabilities ----------
    vuln(vpn, "Authentication bypass in VPN appliance", kev=True)                  # story 1 entry
    for a in dmz + servers + corp + restricted_other + [jump, jump2]:
        for _ in range(rng.choice([0, 0, 0, 1, 1, 2])):
            vuln(a)
    for j in ("core-ledger-db-01", "treasury-db-01"):                               # story 3 targets
        vuln(J[j], "SQL injection in reporting query", kev=False)
    vuln(J["loan-db-01"], "Privilege escalation in OS kernel", kev=False)
    for j in ("payments-db-01", "card-vault-db-01", "swift-gw-01", "hsm-admin-01"):
        vuln(J[j], "Outdated TLS configuration")                                     # not exploitable

    # ---------- Network rules (sparse, explicit) ----------
    for a in dmz:
        for d in rng.sample(servers, 2):
            rule(d, src=a, port=rng.choice([443, 8443, 1433]))
    for a in rng.sample(corp, 35):
        rule(rng.choice(servers), src=a, port=rng.choice([445, 3389, 22]))
    for a in rng.sample(servers, 45):
        rule(rng.choice(servers), src=a, port=rng.choice([1433, 5432, 443]))
    for a in rng.sample(servers, 10):
        rule(rng.choice(restricted_other), src=a, port=1433)
    rule(J["loan-db-01"], src=servers[7], port=5432)
    # Story 3: an over-permissive subnet rule from the whole DMZ straight to two restricted databases.
    rule(J["core-ledger-db-01"], src_zone="DMZ", port=1433, desc="DMZ subnet to core-ledger-db-01 on 1433 (temporary migration rule)", effort=2)
    rule(J["treasury-db-01"], src_zone="DMZ", port=1433, desc="DMZ subnet to treasury-db-01 on 1433 (temporary migration rule)", effort=2)

    # ---------- Identities ----------
    helpdesk = ident("helpdesk-ops", "Admin", privileged=True)
    stale_da = ident("adm-ellery-old", "Admin", privileged=True)                    # story 4
    svc_deploy = ident("svc-payments-deploy", "Service account", privileged=True)   # story 2
    hsm_admin = ident("hsm-officer", "Admin", privileged=True)                       # story 5
    admins = [ident(f"adm-{n}", "Admin", privileged=True) for n in
              ("brook", "calder", "dunmore", "fairbanks", "garrow", "hollis", "ingram", "juniper", "kestrel", "linwood")]
    svcs = [ident(f"svc-{n}", "Service account", privileged=rng.random() < 0.5) for n in
            ("reporting", "etl", "backup", "monitoring", "batch", "ledger-sync", "card-ops", "wealth-api")]
    users = [ident(f"user-{k:03d}", "User") for k in range(1, 61)]

    # ---------- Admin grants ----------
    grant(helpdesk, jump)
    for a in rng.sample(corp, 6):
        grant(helpdesk, a)
    for j in ("dc-01", "dc-02", "dc-03", "backup-vault-01"):
        grant(stale_da, J[j])
    grant(svc_deploy, J["payments-db-01"])
    grant(svc_deploy, J["swift-gw-01"])
    grant(hsm_admin, J["hsm-admin-01"])
    for adm in admins:
        for a in rng.sample(servers, 3):
            grant(adm, a)
        if rng.random() < 0.4:
            grant(adm, rng.choice(restricted_other))
    grant(admins[0], jump2)
    grant(admins[1], jump2)
    grant(admins[2], J["wealth-db-01"])
    grant(admins[3], J["card-vault-db-01"])
    for s in svcs:
        for a in rng.sample(servers, 2):
            grant(s, a)
    grant(svcs[5], J["core-ledger-db-01"])
    grant(svcs[2], J["backup-vault-01"])
    for u, ws in zip(users, corp):
        grant(u, ws)

    # ---------- Credentials stored on hosts ----------
    cred(vpn, helpdesk, "Cached logon")                                             # story 1
    cred(jump, stale_da, "Cached logon")                                            # story 4 (stale)
    cred(buckets[0], svc_deploy, "Stored key", effort=1)                            # story 2
    for a in rng.sample(servers, 16):
        cred(a, rng.choice(admins + svcs), rng.choice(["Cached logon", "Config file"]))
    for a in rng.sample(dmz, 4):
        cred(a, rng.choice(svcs), "Config file")
    for a in rng.sample(corp, 8):
        cred(a, rng.choice(admins[:4] + [helpdesk]), "Cached logon")
    cred(jump2, admins[3], "Cached logon")
    for a in rng.sample(servers, 3):
        cred(a, helpdesk, "Cached logon")


COLS = {
    "assets": [("asset_id", "s"), ("hostname", "s"), ("asset_type", "s"), ("zone", "s"), ("internet_facing", "b"),
               ("public_access", "b"), ("criticality", "n"), ("crown_jewel", "b"), ("business_service", "s")],
    "vulnerabilities": [("vuln_id", "s"), ("asset_id", "s"), ("title", "s"), ("cvss_score", "n"), ("exploitable", "b"),
                        ("known_exploited", "b"), ("effort_hours", "n")],
    "network_rules": [("rule_id", "s"), ("src_zone", "s"), ("src_asset_id", "s"), ("dst_asset_id", "s"), ("port", "n"),
                      ("description", "s"), ("effort_hours", "n")],
    "identities": [("identity_id", "s"), ("identity_name", "s"), ("identity_type", "s"), ("privileged", "b")],
    "credentials": [("credential_id", "s"), ("asset_id", "s"), ("identity_id", "s"), ("credential_type", "s"),
                    ("effort_hours", "n")],
    "access_grants": [("grant_id", "s"), ("identity_id", "s"), ("asset_id", "s"), ("access", "s"), ("effort_hours", "n")],
}


def sval(v, k):
    if v == "" or v is None:
        return "NULL"
    if k == "b":
        return "TRUE" if v else "FALSE"
    if k == "n":
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def main():
    build()
    tables = {"assets": assets, "vulnerabilities": vulns, "network_rules": rules, "identities": idents,
              "credentials": creds, "access_grants": grants}
    out = []
    for name, rows in tables.items():
        cols = [c for c, _ in COLS[name]]
        with open(DATA / f"{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({c: ("TRUE" if r[c] is True else "FALSE" if r[c] is False else r[c]) for c in cols})
        vals = ["(" + ", ".join(sval(r[c], k) for c, k in COLS[name]) + ")" for r in rows]
        out.append(f"INSERT INTO {name.upper()} ({', '.join(cols)}) VALUES\n" + ",\n".join(vals) + ";")
    s = SETUP.read_text()
    a, b = "-- BEGIN GENERATED DATA (scripts/generate_data.py)\n", "-- END GENERATED DATA\n"
    SETUP.write_text(s[:s.index(a) + len(a)] + "\n\n".join(out) + "\n" + s[s.index(b):])
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    main()
