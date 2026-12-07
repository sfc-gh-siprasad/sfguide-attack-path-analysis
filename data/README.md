# Synthetic data

`scripts/generate_data.py` creates every file here and the data section of `sql/setup.sql` with a fixed seed (`20261209`), so the graph is the same on every run and matches the screenshots.

```bash
python3 scripts/generate_data.py
python3 scripts/build_try_data.py   # refresh the hosted example afterwards
```

All host, identity and service names are invented.

| File | Rows | What it holds |
| --- | --- | --- |
| `assets.csv` | 219 | Hosts, buckets and systems with zone (DMZ, Cloud, Corporate, Server, Restricted), internet exposure, public access, criticality and a crown-jewel flag (12 crown jewels) |
| `vulnerabilities.csv` | 148 | Open vulnerabilities per asset, with CVSS, whether a working exploit exists, and whether it is known exploited |
| `network_rules.csv` | 137 | Allowed connections from one host, or from a whole zone, to a destination host and port |
| `identities.csv` | 82 | Users, administrators and service accounts, with a privileged flag |
| `credentials.csv` | 35 | Credentials stored on hosts (cached logons, config files, stored keys) |
| `access_grants.csv` | 129 | Which identity can administer which host |

From these tables the pack derives 262 usable attacker moves and 35 paths to 9 of the 12 crown jewels, each within 6 moves.

## Planted stories

| # | Story | Where it shows |
| --- | --- | --- |
| 1 | **VPN to Domain Admin.** `vpn-gw-01` has a known-exploited authentication bypass and a cached help-desk logon. Help desk administers the legacy jump host, where a stale Domain Admin credential is cached. | `dc-01`, `dc-02`, `dc-03` and `backup-vault-01` are reachable in 5 moves, difficulty 5 |
| 2 | **Public bucket to payments.** `bkt-deploy-artifacts` is publicly readable and holds the stored key for `svc-payments-deploy`, which administers the payments database and the SWIFT gateway. | The easiest paths in the estate: 3 moves, difficulty 3, to `payments-db-01` and `swift-gw-01` |
| 3 | **Temporary subnet rules.** Two "temporary migration" rules let the whole DMZ reach `core-ledger-db-01` and `treasury-db-01` on 1433, and both have an exploitable SQL injection. | 9 paths each, as few as 2 moves; closing each rule makes that database unreachable |
| 4 | **One stale credential.** The cached logon for `adm-ellery-old` on `jmp-legacy-01` sits on 12 of the 35 paths. | The top choke point: removing it cuts 12 paths and makes 4 crown jewels unreachable, for about 1 hour of work |
| 5 | **Well-defended systems.** `hsm-admin-01`, `wealth-db-01` and `loan-db-01` have no path within 6 moves. | "No path found" on the overview |
