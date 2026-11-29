# Changelog

All notable changes to Talaan. Versions follow [Semantic Versioning](https://semver.org);
before 1.0, a minor version may change behaviour.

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
