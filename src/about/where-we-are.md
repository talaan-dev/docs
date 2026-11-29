# Where we are now

**Current release: v0.2** (November 2026). Every limit listed for v0.1 is fixed; see the
[changelog](../reference/changelog.md). Talaan is still young: read the known issues below
before you put a company's logins on it.

## What works today

| Area | Status |
|---|---|
| LDAP: bind, search, compare, add, modify, delete, **rename (modrdn)**, WhoAmI, **Password Modify** | ✅ |
| LDAPS, **StartTLS**, **SASL PLAIN**, require-TLS-for-passwords | ✅ |
| **Indexed search**, paged results, `memberOf`, object-class inheritance | ✅ |
| Time-travel search (LDAP control and HTTP), per-entry history, change feed | ✅ |
| **Access rules** per subtree, subject and attribute | ✅ |
| **Login lockout, per-IP rate limits, connection caps** | ✅ |
| **Read replicas** with referrals for writes | ✅ |
| **Several naming contexts** (other domains, child domains) | ✅ |
| SCIM 2.0 Users and Groups, including **PATCH** and `active` | ✅ |
| Backup (offline and online), point-in-time restore | ✅ |
| Prometheus metrics, Grafana dashboard, 8 alerts, OpenTelemetry, CloudEvents webhooks | ✅ |
| Container image (amd64, arm64) with SBOM, provenance, signature; Helm chart; systemd | ✅ |

## Known issues, and the plan for each

| Issue | Workaround today | Plan |
|---|---|---|
| **Failover is manual**: if the primary dies, you promote a replica by hand, and up to ~1 s of unreplicated writes can be lost | [Manual promotion](../guides/replication.md#when-the-primary-fails); frequent backups | v0.3: Raft consensus, automatic election, no lost acknowledged writes |
| Replicas poll the primary (up to `poll_interval_ms` behind) | Lower `poll_interval_ms` | v0.3: streaming replication |
| Lockout and rate-limit counters are per server | Put per-address limits on a shared proxy if needed | v0.3: share through the replicated log |
| No attribute **schema** checks beyond object-class inheritance | Validate in the provisioning tool | v0.3: schema rules (required/allowed attributes, syntaxes) |
| **Binary values** (`jpegPhoto`, `userCertificate`) are refused | Store images elsewhere; reference by URL | v0.3: binary attributes with `;binary` |
| SASL **EXTERNAL** (client certificates) and GSSAPI not supported | Simple bind or SASL PLAIN over TLS | EXTERNAL in v0.3; GSSAPI/Kerberos does not fit Talaan (see [Several domains](../guides/multi-domain.md)) |
| The log and history index grow forever (about 4.8 MB per 1,000 users plus changes) | Plenty for most directories; backups stay small | v0.3: `talaan compact --before <time>` to drop old history on purpose |
| `memberOf` and time travel: `memberOf` is computed from the current groups | Use the group's own history | Later: historical `memberOf` |
| No `talaan login` (credentials are flags or environment variables) | `TALAAN_URL`, `TALAAN_API_TOKEN` | v0.3 |
| No Windows or macOS binaries | Use the container image | Later |
| No web UI, no MCP server | LDAP tools, SCIM, the HTTP API | Separate programs that use the API |
| Not yet run against real SSSD, Gitea, Grafana, Authentik, Nextcloud | Their settings are on [Integrations](../guides/integrations.md) | Add each to the end-to-end tests |

## Roadmap

| Version | Planned |
|---|---|
| **v0.3** | Raft replication with automatic failover, streaming replicas, schema rules, binary attributes, SASL EXTERNAL, log compaction, `talaan login`, shared throttling counters, a Kubernetes operator |
| **Later** | web UI and MCP server as separate programs, Windows and macOS builds |

Follow progress on [GitHub](https://github.com/talaan-dev).
