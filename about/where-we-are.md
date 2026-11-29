# Where we are now

**Current release: v0.1** (November 2026). Talaan works end to end and is tested with real
LDAP and HTTP clients, but it is a first release.

## What works today

| Area | Status |
|---|---|
| LDAP: bind, search, add, modify, delete, compare, WhoAmI | ✅ |
| LDAPS (TLS) | ✅ |
| Time-travel search (LDAP control and HTTP) | ✅ |
| Per-entry history and change feed | ✅ |
| SCIM 2.0 Users and Groups (create, read, list, replace, delete) | ✅ |
| Backup (offline and online) and point-in-time restore | ✅ |
| Prometheus metrics, Grafana dashboard, alerts | ✅ |
| OpenTelemetry traces, CloudEvents webhooks | ✅ |
| Container image (amd64, arm64) with SBOM, provenance, signature | ✅ |
| Helm chart, systemd unit | ✅ |

## Known limits in v0.1

* **Searches scan every entry.** Fine up to a few thousand entries; slow past ~10,000.
  See [Speed tests](../performance/benchmarks.md).
* **One server, no replication.** Run one instance with a volume and backups.
* **No entry renames** (LDAP modrdn), no StartTLS, no SASL.
* **Simple access rules:** the admin can do everything, users can read and change their own
  password, anonymous clients can only log in.
* **No bind rate limiting.** Watch the *failed binds* panel and alert.

## Roadmap

| Version | Planned |
|---|---|
| **v0.2** | search indexes, log snapshots for faster time travel, entry renames, StartTLS, schema and access-control rules, SCIM PATCH, bind rate limiting, `talaan login` |
| **v0.3** | Raft replication (`talaan cluster ...`), read-only replicas, subtree federation, a Kubernetes operator |
| **Later** | web UI and an MCP server, as separate programs that use the API |

Follow progress on [GitHub](https://github.com/talaan-dev).
