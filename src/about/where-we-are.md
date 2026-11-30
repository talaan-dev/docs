# Where we are now

**Current release: 0.5.0** (30 November 2026; chart 0.6.0): writes on any cluster member, Raft on its own TLS port (so a cluster can serve HTTPS), seeding a cluster on Kubernetes. Before that, 0.4.x brought safer cluster replacements, `memberOf` access checks and a complete schema for clients such as Authentik. 0.4.0 brought a web UI, an MCP server, migration from OpenLDAP, 389-DS, FreeIPA and Active Directory, HTTPS, PROXY protocol, and seeding a cluster from an existing server. It fixes most of the issues v0.2 listed;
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
| Up to 0.4: in a cluster, writes on a follower got a referral (LDAP) or `503` (HTTP/SCIM); clients that do not follow referrals, and LAN clients (the referral named an in-cluster address), could not write through a follower | **Fixed in 0.5.0**: followers forward writes to the leader over the Raft port (`[cluster] forward_writes`, on by default; talaan-raft 0.5.0, by Carl) | Until 0.5: send writes to the leader |
| A cluster had to start from empty data; `talaan restore` and `talaan compact` do not work on a cluster member | **Partly fixed in 0.4.0**: `talaan serve --seed-from <old talaan.redb>` on the first member starts a cluster from an existing server, history included ([how](../guides/replication.md#a-cluster-with-automatic-failover-raft)). **Planned for 0.7.0**: compaction of all members at the same point through the leader (a "compact before T" entry in the Raft log) | Restore (optionally to a point in time) into a single server, then [start a new cluster from it](../guides/replication.md#start-a-cluster-from-an-existing-server) (`--seed-from`; on Kubernetes `cluster.seedFrom`, 0.5.0). Tested on 0.4.4. A compacted store can't seed a cluster: to shrink a cluster's history, wait for 0.7.0 |
| On Kubernetes, a cluster member's id was its pod ordinal, so a founder that lost its volume could not come back under a new id | **Fixed in 0.4.0**: `[cluster] ordinal_ids` (chart `cluster.ordinalIds`) gives the replacement pod a new id; ids are checked so two pods never share one | [A member lost its data](../guides/replication.md#a-member-lost-its-data) |
| **0.4.0 and 0.4.1:** a cluster founder that lost its volume is refused only on its first start; the crash-loop restart rejoins with empty data under its old id | **Fixed in 0.4.2** (found by a cluster test) | Run `talaan cluster remove 1` on a healthy member right away, and replace the pod as in [A member lost its data](../guides/replication.md#a-member-lost-its-data); do not let it restart under its old id |
| **Up to 0.4.2:** a cluster founder that lost its volume and starts while it cannot reach **any** other member can form a cluster of its own | **Fixed in 0.4.3**: a founder with new Raft state forms only when a majority of the members (counting itself) answer that there is no cluster; with too few answers it waits, then exits and asks again on restart | Until 0.4.3: keep the members' network healthy during a replacement; replace a founder as in [A member lost its data](../guides/replication.md#a-member-lost-its-data) |
| **0.4.0–0.4.3:** clients that check requested names against the server's schema (Python's ldap3, so Authentik) refuse `distinguishedName` and other standard names `cn=Subschema` didn't list; Authentik can't sync users or groups | **Fixed in 0.4.4** (talaan-core 0.4.2, by Carl): the subschema covers RFC 4519, 4524 (COSINE), 2307 (NIS) and the names the tested clients ask for. Found by the Authentik integration test | Upgrade to 0.4.4; before that, turn off schema checking in the client (Authentik has no switch for it) |
| String matching in filters ignores case for every attribute: RFC 2307's case-exact ones (`authorizedService`, `bootFile`, `nisMapEntry`, `memberNisNetgroup`) match ignoring case, and `numericStringMatch` does not ignore spaces. `cn=Subschema` advertises what Talaan does (`caseIgnoreIA5Match` for those four) | **Planned for 0.7.0**: per-attribute matching rules from the schema | Store values in one case; leave spaces out of numeric strings |
| A **majority** of a cluster's members lose their data at the same time | **By design, not fixable by the cluster:** the state lived on those members, so no rule can bring it back, and a founder may then form an empty cluster (the remaining members refuse it) | Restore the cluster from a backup ([Backup and restore](../guides/backup-restore.md)): a single server first, then seed a new cluster from it (`talaan serve --seed-from`) |
| Raising `replicaCount` does not add the new pods to the cluster | **Planned for 0.7.0**: the leader adds listed members that are not in the cluster yet, opt-in (adding is safe; removing stays manual) | `talaan cluster add` after scaling up; `cluster remove` before scaling down ([how](../guides/replication.md#on-kubernetes-1)) |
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
| No web UI, no MCP server | **Fixed in 0.4.0**: a [web UI](../guides/web-ui.md) at `/ui` and an [MCP server](../guides/mcp.md) at `/mcp`, both modules off by default, with the same logins, lockout and access rules as LDAP | LDAP tools, SCIM, the HTTP API |
| Up to 0.4: in the web UI, an entry's history numbered its own changes (1, 2, 3), but time travel uses the directory's change number, so the two didn't match | **Fixed in 0.5.0** (talaan-web 0.4.1, by Carl): each history line shows the directory change number | *See it then* on a history line always opens the right moment |
| Moving from another directory meant scripting LDIF by hand, and users lost their passwords | **Fixed in 0.4.0**: [talaan-migrate](../guides/migration.md) maps OpenLDAP, 389-DS, FreeIPA and AD, reports first, and keeps passwords (old hashes log in and are upgraded to Argon2id). AD never hands out hashes, so AD users need a new password | Set new passwords after an AD migration (web UI, SCIM or Password Modify) |
| Behind a TCP load balancer every client looked like the balancer, so per-address lockout hit everyone | **Fixed in 0.4.0**: PROXY protocol v1/v2 from `[proxy] trusted` balancers; on Kubernetes with MetalLB, the chart's `lanService` uses `externalTrafficPolicy: Local` instead | Raise or turn off per-address limits |
| Up to 0.4: a cluster cannot serve HTTPS: members talk Raft on the HTTP port | **Fixed in 0.5.0**: Raft over TLS on its own port (`[cluster] raft_listen`, chart `cluster.raftPort`); a running cluster moves with `talaan cluster move` ([how](../guides/replication.md#moving-a-running-04-cluster)) | Until 0.5: terminate HTTPS at an ingress, or run a single server with HTTPS |
| **0.5.0:** a cluster still using the 0.4 layout (Raft on the HTTP port) sends Raft, which carries password hashes and the cluster secret, in plain text | **Deprecated in 0.5.0, refused from 0.6.0** unless `cluster.legacy_raft_on_http_port = true`. The 0.5.1 binary warns; chart 0.6.1 refuses to render it without `cluster.legacyRaftOnHttpPort`. A cluster run outside the chart (systemd, containers) has no other guard: move to `raft_listen` over TLS now ([how](../guides/replication.md#moving-a-running-04-cluster)) | Keep the HTTP port inside the cluster's network (`networkPolicy`) until you move |
| No LDAP subschema entry; tools that read the schema found nothing | **Fixed in 0.4.0**: `cn=Subschema` (attribute types, object classes, syntaxes, matching rules) and computed attributes such as `hasSubordinates` | — |
| **Up to 0.4.0:** `memberOf` listed groups the reader may not be allowed to see, and filters on it could reveal them | **Fixed in 0.4.1** (talaan-core 0.4.1, by Carl): `memberOf` lists only groups the reader may read, and filters on it see only those | With `keep_default_rules = false`, give service accounts that read `memberOf` (Keycloak, SSSD) read access to `ou=groups` |
| **Up to 0.5.0:** the root DSE's `vendorVersion` gave talaan-core's version (0.4.3 on Talaan 0.5.0), not the server's | **Fixed in 0.5.1** (talaan-core 0.4.4, by Carl): the server sets it to its own version (`Directory::with_vendor_version`), checked by a test | Upgrade; before that, read the version from the image tag or `talaan --version` |
| **Up to 0.5.0:** in the web UI, changing your **own** password did not ask for the current one, so anyone holding a logged-in session (a stolen cookie, an unlocked browser) could change it and lock you out | **Fixed in 0.5.1** (by Carl): your own password change needs the current password, a wrong one counts as a failed login (lockout and throttling), and your other web sessions end. An administrator resetting someone else's password is unchanged, and now recorded with who did it | Upgrade; before that, keep web sessions short and log out on shared computers |
| No password-quality policy (length, history) and no `ppolicy` controls; the Argon2id cost is fixed at the OWASP minimum (`m=19456,t=2,p=1`, 25 ms per check on our [bench host](../performance/benchmarks.md)) | **Planned for 0.6.0**: rules checked when a password is set, through LDAP, SCIM and Password Modify; a configurable Argon2id cost in `[security]` (the OWASP minimum is the floor, stronger only), existing hashes re-hashed at the next login, and a metric for it | Enforce it in the tool that sets passwords (Keycloak has its own) |
| Several writable masters at once | **Not planned**: two writers can accept conflicting changes, and one ordered log is what makes history exact. Raft gives automatic failover with one writer at a time | Writes go to the primary (replicas send a referral) |
| Forests, trusts, Group Policy | **Do not fit** an LDAP server. [Why](../guides/multi-domain.md#why-not-kerberos-trusts-and-group-policy) | Active Directory or Samba AD for Windows |

## Roadmap

| Version | Planned |
|---|---|
| **0.5.0** | Raft on its own TLS port (HTTPS in a cluster), writes on any member (forwarding), the web UI's change numbers |
| **0.5.1** | `vendorVersion` in the root DSE gives the server's version; the web UI asks for your current password when you change your own; chart 0.6.1 refuses a cluster whose Raft would run in plain HTTP |
| **0.6.0** | an optional modern web UI (talaan-web-tailwind, chart `web.ui`) beside the classic one; password-quality policy; a configurable Argon2id cost (stronger only, re-hashed at login); mutual TLS between members; the 0.4 Raft layout refused |
| **0.7.0** | compaction for clusters (the leader proposes "compact before T" in the log, every member applies it at the same point); new pods join the cluster when `replicaCount` grows (opt-in); per-attribute matching rules from the schema |
| **Later** | a Kubernetes operator |

Follow progress on [GitHub](https://github.com/talaan-dev).
