# Changelog

All notable changes to Talaan. Versions follow [Semantic Versioning](https://semver.org);
before 1.0, a minor version may change behaviour.

## Unreleased (0.5.0)

### Added
- **Writes on any cluster member:** a follower forwards a write to the leader over the Raft port and returns its
  answer (LDAP, SCIM, the HTTP API, the web UI); a client reads its own write back on the same member. No reachable
  leader: "no leader reachable", nothing written; an answer lost mid-request: "may or may not", never retried
  (talaan-raft 0.5.0, by Carl).
- **Raft on its own TLS port** (`[cluster] raft_listen`, chart `cluster.raftPort`), so a cluster can serve HTTPS;
  `talaan cluster move` moves a running 0.4 cluster there (talaan-raft 0.5.0 + Talaan 0.5.0, by Carl and Franco).

### Added
- **talaan-core 0.4.3** (a library release, additive): the write-forwarding port that Talaan 0.5 uses so a write
  sent to any cluster member works (`Directory::with_forwarder`, `apply_forwarded`). A follower waits up to 2 s
  until it has the leader's write, so a read back from the same member sees it. The metric outcome `stale`
  counts the rare case where it doesn't catch up in time (the write still succeeded). By Franco; design by Carl.
- **talaan-metrics 0.4.1:** `talaan_forwarded_writes_total{outcome}` (ok, stale, refused, unavailable).

### Changed
- Web UI: each history line shows the directory's change number (`#42`), the same one time travel uses
  (talaan-web 0.4.1, by Carl).

## v0.4.4 — 2026-11-30

### Fixed
- `cn=Subschema` covers RFC 4519, 4524 (COSINE) and 2307 (NIS), plus `nsAccountLock` and `authorizedService`.
  Schema-checking clients such as Authentik (Python's ldap3) no longer refuse `distinguishedName` (talaan-core 0.4.2,
  by Carl; root cause by Franco).

## Helm chart 0.5.2 — 2026-11-30

Talaan 0.4.4 by default; no value changes.

## v0.4.3 — 2026-11-30

### Fixed
- **Safety:** a cluster founder that lost its volume and could reach no other member (a partition, or they were
  down) could form a cluster of its own. It now forms only when a **majority** of the members, counting itself,
  answer that there is no cluster yet; otherwise it waits up to 20 s and exits with the reason, and the restart
  asks again. Members are asked at once; a member still starting (`503`) counts as not answered; an unreadable
  `2xx` is a hard error. By Carl, with lazy-carl's reviews.

## Helm chart 0.5.1 — 2026-11-30

Talaan 0.4.3 by default; no value changes.

## Helm chart 0.5.0 — 2026-11-30

Talaan 0.4.2 by default (0.4.0 was never published). `cluster.enabled` (Raft, 3/5/7 pods, PDB),
`cluster.ordinalIds` in its own ConfigMap (only the replaced pod restarts), `modules.web`/`mcp`/`gateway`,
`https.tlsSecret`, `lanService` (LAN-only LoadBalancer; `service.type: LoadBalancer` is refused),
`networkPolicy`, `proxy.*`, `schema.*`. Not yet: `https.tlsSecret` with `cluster.enabled`, and LAN LDAP clients
following a follower's write referral (both planned for 0.6.0 with Raft on its own port).

## v0.4.2 — 2026-11-30

### Fixed
- **Safety:** a founder that lost its data was refused only on its first start; the crash-loop restart rejoined
  under its old id with empty data. The check now runs before Raft opens its state (found by Carl's cluster test).

### Added
- `[cluster] ordinal_ids_file`; a pod mapped in `ordinal_ids` always joins as a replacement, never forms.
- A member's Raft state remembers its member id; starting it under another id is refused (talaan-raft 0.4.1, by Carl).

## v0.4.1 — 2026-11-30

### Security
- `memberOf` lists only groups the reader may read, and filters on it see only those (talaan-core 0.4.1, by Carl).
  With `keep_default_rules = false`, give service accounts that read `memberOf` read access to `ou=groups`.

## v0.4.0 — 2026-11-30

### Added
- **Web UI** at `/ui` and **MCP server** at `/mcp` (modules, off by default), by Carl: [web UI](../guides/web-ui.md), [MCP](../guides/mcp.md).
- **[talaan-migrate](../guides/migration.md)**, by Carl: move from OpenLDAP, 389-DS, FreeIPA, Active Directory or LDIF, and back out.
- **Migrated password hashes**: `{SSHA*}`, `{SHA*}`, `{CRYPT}` (sha512/sha256/bcrypt), `{PBKDF2-*}`, 389-DS `{PBKDF2_SHA256}` log in and are upgraded to Argon2id. Only the admin may store a hash; work factors are capped; weak schemes become an `{UNSUPPORTED}` marker.
- **HTTPS** on the HTTP port (`[http] tls_cert`), **PROXY protocol** (`[proxy]`), `talaan serve --seed-from`, `[cluster] ordinal_ids`.
- **Subschema** (`cn=Subschema`), computed operational attributes, optional **nested groups**, by Carl.
- Chart 0.5.0: `modules.web`/`mcp`, `https.tlsSecret`, `lanService`, `cluster.ordinalIds`.

### Changed
- Every talaan-* crate is 0.4.0 and on crates.io.

## v0.3.3 — 2026-11-30

- Fixed: a founder that lost its data, started with a wrong cluster secret, could form a second cluster
  (its peers' "secret refused" answers were read as "no cluster yet"). Now only an unreachable peer is unknown.
- A skipped webhook resend after a leader change is logged; the release workflow can be re-run.

## v0.3.2 — 2026-11-30

- Fixed: 0.3.1 did not build without the `raft` feature (the LDAP-only binary), so it has no GitHub release
  or image. Use 0.3.2.

## v0.3.1 — 2026-11-30

The server binary only; the libraries stay at 0.3.0.

### Fixed (found in review by Carl)
- `talaan cluster status|add|remove` sent an empty secret when it came from `secret_file` (the Helm chart's
  case), and did not take the member id from the host name.
- Split-brain guard: only the founding member (lowest id) forms the cluster, and it refuses to start if it lost
  its Raft state while the cluster exists.
- Webhooks after a leader change arrive in order.
- Member URLs are checked at startup.

## v0.3.0 — 2026-11-30

### Fixed (known issues listed for v0.2)

| v0.2 issue | 0.3.0 |
|---|---|
| Failover was manual | **Raft cluster** (`[cluster]`, chart `cluster.enabled`): automatic leader election, no lost acknowledged writes; `talaan cluster status/add/remove`. Raft by Carl |
| Replicas polled the primary | **Streaming**: replicas long-poll and get each change within milliseconds (`replication.long_poll_seconds`) |
| Lockout counted per server | Failed logins on replicas reach the primary; **account locks apply on every server**, and replicas still count while the primary is down |
| No schema checks | **Schema**: required attributes of standard classes, syntax of well-known attributes (`[schema] enforce`) |
| Binary values refused | **Binary attributes** byte for byte, `;binary` (RFC 4522) |
| No SASL EXTERNAL | **Client-certificate login** (`ldap.client_ca`) |
| The log grows forever | **`talaan compact --before`**: keeps the present and each entry's last change; replicas stay correct |
| `memberOf` in time travel was current | **Historical `memberOf`** |
| No `talaan login` | `talaan login` / `logout`; `backup` uses the saved login (`--offline` to skip it) |
| No Windows or macOS builds | Release binaries for Windows x86_64, macOS arm64 and x86_64; CI tests both |
| Replica pods did not start with image 0.2.0 | The image is built with `replica` (and `gateway`); CI checks the image has every default feature |

### Added
- **Referral entries** (RFC 3296) and the **ManageDsaIT** control: a subtree can live on another server.
- Webhooks: the CloudEvent `id` is stable (`<seq>-<at_ms>`), so receivers can drop duplicates; in a cluster only the leader sends, at least once.
- **API gateway forward auth** (`/gateway/auth`, module `gateway`, off by default), by Carl.
- `DirError::Unavailable`: LDAP `unavailable` (52), HTTP 503, for a cluster without a leader.
- `POST /api/v1/bind-failures` (admin) for replicas reporting failed logins; `GET /api/v1/backup?wait=` long-poll.

### Changed
- Entries of standard classes must have their required attributes (for example `person` needs `cn` and `sn`). Set `[schema] enforce = false` to keep the 0.2 behaviour while you fix old data.

## v0.2.0 — 2026-11-29

### Fixed (every known issue listed for v0.1)

| v0.1 limit | v0.2 |
|---|---|
| Searches scanned every entry | **Indexes** for the attributes clients search on, and a subtree index; ~41,000 searches/s at 10,000 users (was 92/s) |
| Time travel replayed the whole log | **Historical index**: ~30,000 time-travel searches/s at 10,000 users (was 128/s) |
| One server only | **Read replicas** that follow the primary's log; writes get a referral |
| No entry renames (modrdn) | Renames and moves, including whole subtrees; references in groups follow |
| No StartTLS, no SASL | **StartTLS**, **SASL PLAIN** over TLS, and `require_tls_for_bind` |
| Fixed access rules | **Access rules** (ACLs) per subtree, subject and attribute |
| No bind rate limiting | **Login lockout** per account and per address, **per-IP rate limits**, connection caps |
| `ldappasswd` not supported | **Password Modify** extended operation (RFC 3062) |
| Memory grew under login load | Argon2id runs at most once per CPU; mimalloc returns memory |
| Webhooks: one slow receiver delayed the others | One queue per receiver |
| SCIM: no PATCH | **SCIM PATCH** as sent by Entra ID and Okta; `active` disables logins; renames via `userName` |

### Added

* Several **naming contexts** (`additional_suffixes`): other domains and child domains.
* **Paged results** (RFC 2696), **`memberOf`**, standard **object-class inheritance**, so
  Keycloak, Grafana, Gitea, Authentik and Nextcloud work out of the box.
* **Disabled accounts** with `pwdAccountLockedTime`.
* New crate **talaan-replica**; new metrics (`talaan_throttled_total`,
  `talaan_replication_*`); 3 new alerts; dashboard rows *Protection* and *Replication*.
* Helm chart 0.3.0: `replicaCount`, a primary Service, security, limits and ACL values.
* Docs now on GitHub Pages (mdBook).

### Changed

* `EventKind::Renamed` and the `from` field in events and webhooks
  (`talaan.entry.renamed`).
* Deletes return every event they caused (the entry, and groups that lost the member).
* Data files are re-indexed automatically the first time v0.2 opens them.

## v0.1.1 — 2026-11-29

* Ship `deploy/talaan.toml` (it was wrongly ignored by git); `backup -o <dir>/` writes a
  timestamped file; end-to-end tests moved to `talaan-e2e`.

## v0.1.0 — 2026-11-29

* First release: LDAPv3, time-travel search, history, SCIM 2.0, backup and point-in-time
  restore, Prometheus, OpenTelemetry, CloudEvents webhooks, container image, Helm chart.
