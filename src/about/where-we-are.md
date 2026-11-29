# Where we are now

**Current release: 0.3.3** (30 November 2026; 0.3.1 to 0.3.3 fix the cluster CLI, harden clusters against lost data and wrong secrets, and fix the LDAP-only build). It fixes most of the issues v0.2 listed;
see the [changelog](../reference/changelog.md). Talaan is still young: read the known issues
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
| **Keycloak** user federation, read and write | ✅ checked against a real Keycloak 26.0.8 |
| **SSSD, Gitea, Grafana, Authentik, Nextcloud** | ✅ checked against real installs ([how](../guides/integrations.md)) |

## Known issues, and the plan for each

| Issue | Status | What to do today |
|---|---|---|
| **Failover was manual**: if the primary died, you promoted a replica by hand | **Fixed in 0.3.0**: a [Raft cluster](../guides/replication.md#a-cluster-with-automatic-failover-raft) of 3 or 5 members elects a new leader in about a second and loses no acknowledged write. Checked with three real servers: formation, referral, lockout on every member, the leader killed, a restarted member catching up | [Manual promotion](../guides/replication.md#when-the-primary-fails) with primary + replicas |
| In a cluster, clients that do not follow referrals (for example Keycloak in writable mode) must reach the leader for writes, and there is no "leader" Service | **Planned**: followers forward writes to the leader, so any member accepts them | Enable referral following in the client, or use primary + replicas and point writes at `talaan-primary` |
| `talaan restore` and `talaan compact` do not work on a cluster member; a cluster starts from empty data | **Built, ships in 0.4.0**: `talaan serve --seed-from <old talaan.redb>` on the first member starts a cluster from existing data, history included, and the others copy it. **Planned**: compaction of all members at the same point through the leader | Restore or compact a single server |
| On Kubernetes, a cluster member's id is its pod ordinal, so a founder (`talaan-0`) that lost its volume cannot come back under a new id | **Must-have for 0.4.0**: a per-pod id (or an id offset), so a replacement gets a new id | Remove member 1 and run on the others; volumes are kept on delete (`Retain`). Do not restore an old snapshot of one member. [Details](../guides/replication.md#a-member-lost-its-data) |
| Raising `replicaCount` does not add the new pods to the cluster | **Planned**: the leader adds listed members that are not in the cluster yet, opt-in (adding is safe; removing stays manual) | `talaan cluster add` after scaling up; `cluster remove` before scaling down ([how](../guides/replication.md#on-kubernetes-1)) |
| A restarted member forced a new election even when the leader was healthy | **Fixed in 0.3.0** (pre-vote and one leader per term in talaan-raft); checked by restarting a follower: term and leader stay | None needed |
| Replicas polled the primary (up to `poll_interval_ms` behind) | **Fixed in 0.3.0**: streaming. A replica waits on the primary and gets each change within milliseconds | Lower `poll_interval_ms` |
| Lockout counters were per server | **Fixed in 0.3.0** for accounts: a lock on any server applies on all of them, and replicas still count while the primary is down. Per-address locks and rate limits stay per server **on purpose** (each protects its own server) | Limit a whole cluster at the load balancer or [API gateway](../guides/api-gateways.md) |
| No attribute **schema** checks | **Fixed in 0.3.0**: required attributes for the standard classes, and the syntax of well-known attributes. Unknown classes stay open for applications | Validate in the provisioning tool |
| **Binary values** (`jpegPhoto`, `userCertificate`) were refused | **Fixed in 0.3.0**: stored byte for byte, `;binary` for certificates (RFC 4522) | Store images elsewhere |
| No SASL **EXTERNAL** (client certificates) | **Fixed in 0.3.0** (`ldap.client_ca`) | Simple bind or SASL PLAIN over TLS |
| SASL **GSSAPI** (Kerberos) | **Will not be added**: it needs a Kerberos KDC, which is a second security system. [Why, and what to use instead](../guides/multi-domain.md#why-not-kerberos-trusts-and-group-policy) | An identity provider for SSO; AD or Samba AD for Windows |
| The log grows forever (about 4.8 MB per 1,000 users plus changes) | **Fixed in 0.3.0**: [`talaan compact --before <time>`](../guides/backup-restore.md#compaction-dropping-old-history), offline, safe with replicas | Plenty for most directories |
| `memberOf` in time travel showed the current groups | **Fixed in 0.3.0**: `memberOf` as it was at that moment | Use the group's own history |
| No `talaan login` | **Fixed in 0.3.0**: `talaan login` / `logout`; the saved login is used by `backup` | `TALAAN_URL`, `TALAAN_API_TOKEN` |
| No Windows or macOS binaries | **Fixed in 0.3.0**: release builds for Windows x86_64 and macOS (Apple silicon and Intel), tested in CI on both | The container image |
| A child domain could not live on another server | **Fixed in 0.3.0**: [referral entries](../guides/multi-domain.md#a-child-domain-on-another-server) (RFC 3296) with ManageDsaIT | Keep the child in the same server |
| API gateways could not use Talaan to log in | **Fixed in 0.3.0**: [forward auth](../guides/api-gateways.md) for Traefik, nginx, Caddy, Envoy, Emissary, Kong | Gateway LDAP plugins |
| Replica pods from the Helm chart did not start with image 0.2.0 (it was built without the `replica` feature) | **Fixed in 0.3.0**: the image includes it, and CI now fails if the image misses any default feature | Build the image with `--build-arg FEATURES=...,replica` |
| `--set suffix=dc=example,dc=org` was split by Helm at the comma | **Fixed in chart 0.3.1**: the chart refuses a split suffix and shows the escaped form | Escape commas: `dc=example\,dc=org` |
| No web UI, no MCP server | **Built, ships in 0.4.0**: [talaan-web](https://github.com/talaan-dev/talaan-web) (browse, search, history, time travel, edit, unlock at `/ui`) and an MCP server at `/mcp`, both modules off by default, using the same logins, lockout and access rules as LDAP. Try the UI now: `cargo run --example demo` in talaan-web | LDAP tools, SCIM, the HTTP API |
| No password-quality policy (length, history) and no `ppolicy` controls | **Planned** after 0.3.0: rules checked when a password is set, through LDAP, SCIM and Password Modify | Enforce it in the tool that sets passwords (Keycloak has its own) |
| Several writable masters at once | **Not planned**: two writers can accept conflicting changes, and one ordered log is what makes history exact. Raft gives automatic failover with one writer at a time | Writes go to the primary (replicas send a referral) |
| Forests, trusts, Group Policy | **Do not fit** an LDAP server. [Why](../guides/multi-domain.md#why-not-kerberos-trusts-and-group-policy) | Active Directory or Samba AD for Windows |

## Roadmap

| Version | Planned |
|---|---|
| **0.4.0** | the web UI and the MCP server (modules, off by default), PROXY protocol behind TCP load balancers, `--seed-from` to start a cluster from an existing server, a subschema entry, computed operational attributes and optional nested groups, per-pod cluster ids on Kubernetes, and the integration tests re-run on 0.3 |
| **Later** | write forwarding in a cluster, seeding and compaction for clusters, password policy, a Kubernetes operator |

Follow progress on [GitHub](https://github.com/talaan-dev).
