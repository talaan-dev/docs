# Changelog

All notable changes to Talaan. Versions follow [Semantic Versioning](https://semver.org);
before 1.0, a minor version may change behaviour.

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
