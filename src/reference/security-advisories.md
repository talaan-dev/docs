# Security advisories

Every security advisory published for Talaan, newest first. Each one is a GitHub Security Advisory (GHSA)
with the full details, the affected packages and the fix. To be told about new ones, see
[Get notified](#get-notified). To report a problem, see [Report a vulnerability](#report-a-vulnerability).

| Advisory | Severity | Affected | Fixed in | In short |
|---|---|---|---|---|
| [GHSA-82j6-jh7f-gxph](https://github.com/talaan-dev/talaan/security/advisories/GHSA-82j6-jh7f-gxph) | Low | talaan before 0.6.2 | talaan **0.6.2**; Helm chart 0.7.2 | A client could tell whether a login name exists: by how long a failed login took for an account with a legacy or uncheckable hash, and by how a cluster member, or a server after a restart, answered a login to an account locked elsewhere. No password is revealed. |
| [GHSA-q32v-m6p8-jm84](https://github.com/talaan-dev/talaan-core/security/advisories/GHSA-q32v-m6p8-jm84) | Low | talaan-core before 0.4.16 | talaan-core **0.4.16** (in talaan 0.6.2) | The same, in the library: details, and what remains by design. |
| [GHSA-788r-hwqr-2m2r](https://github.com/talaan-dev/talaan/security/advisories/GHSA-788r-hwqr-2m2r) | Low | talaan before 0.6.1; talaan-core before 0.4.15 | talaan **0.6.1**, talaan-core 0.4.15 | `talaan restore`, or a replica copying its primary, could bring back a value written under `userPassword`'s numeric OID (written on 0.5.3 or earlier). A backup made earlier still holds it: change those users' passwords. |
| [GHSA-cmpc-2844-g6ff](https://github.com/talaan-dev/talaan/security/advisories/GHSA-cmpc-2844-g6ff) | Medium | talaan before 0.6.0; talaan-core before 0.4.13 | talaan **0.6.0**, talaan-core 0.4.13 | `userPassword` written by its numeric OID (`2.5.4.35`) was stored in clear text and readable; only the admin or a rule that writes every attribute could do it. Find and delete such values, and change those passwords ([how](../install/upgrading-to-0.6.0.md#passwords-written-under-a-numeric-attribute-name-find-them-before-upgrading)). To remove them from the log on a single server, compact after deleting and discard older backups; on a cluster, compaction comes in 0.8.0. |
| [GHSA-2m4x-gc35-8v38](https://github.com/talaan-dev/talaan/security/advisories/GHSA-2m4x-gc35-8v38) | Medium | talaan before 0.6.0; talaan-core before 0.4.13 | talaan **0.6.0**, talaan-core 0.4.13 | A stored (admin-imported) Argon2 hash could make logins use unbounded memory. After upgrading, a user whose imported hash is above the budget can't log in until you raise the settings or reset the password ([how](../install/upgrading-to-0.6.0.md#imported-argon2-hashes-above-the-memory-budget-stop-logging-in)). |
| [GHSA-g898-9h32-wpw2](https://github.com/talaan-dev/talaan/security/advisories/GHSA-g898-9h32-wpw2) | High | talaan 0.1.0 to 0.5.1; talaan-core before 0.4.7 | talaan **0.5.2**, talaan-core 0.4.7 | Search filters could test the password attribute, so any logged-in user could read every stored password hash. |
| [GHSA-63jv-rwjv-x7vc](https://github.com/talaan-dev/talaan/security/advisories/GHSA-63jv-rwjv-x7vc) | High | talaan 0.4.0 to 0.5.0 | talaan **0.5.1** | An empty or short `[web] session_secret_file` let anyone forge web UI sessions, an administrator's included. |
| [GHSA-5xvv-rv33-85gx](https://github.com/talaan-dev/talaan/security/advisories/GHSA-5xvv-rv33-85gx) | Medium | clusters without `raft_listen`, talaan 0.3.0 and later (0.5.x only warns); Helm chart 0.4.0 to 0.6.0 | Helm chart **0.6.1**; talaan **0.6.0** refuses the layout | Raft, forwarded passwords and the cluster secret travelled over plain HTTP. Move to `raft_listen` with TLS ([how](../guides/replication.md#moving-a-running-04-cluster)). |
| [GHSA-qqxp-h5mp-r5qv](https://github.com/talaan-dev/talaan/security/advisories/GHSA-qqxp-h5mp-r5qv) | Medium | talaan before 0.5.1; talaan-core before 0.4.4; talaan-web before 0.4.2 | talaan **0.5.1**, talaan-core 0.4.4, talaan-web 0.4.2 | Changing your own password didn't require the current one. |
| [GHSA-vrpw-gqj8-w9x3](https://github.com/talaan-dev/talaan-gateway/security/advisories/GHSA-vrpw-gqj8-w9x3) | Medium | talaan and talaan-gateway 0.3.0 to 0.5.0 | talaan-gateway **0.5.1**, talaan 0.5.1 | API gateway policies matched groups by name anywhere in the directory. |

### Fixed without an advisory

Fixes that affected released versions but aren't vulnerabilities, so they have no advisory. Each is in the
release notes and the [changelog](changelog.md).

| Fix | Kind | Affected | Fixed in | What to do |
|---|---|---|---|---|
| If a user's own entry couldn't be read from the store, the must-change-password refusal let some operations go ahead instead of stopping them. | hardening (Low) | talaan-core 0.4.11 to 0.4.20 (in talaan 0.6.0 to 0.6.4) | talaan **0.7.0**, talaan-core 0.4.21 | Upgrade. The fault needs a failing store read for that entry; no way to cause one from outside is known. A 0.6.x install built without `--locked` takes the newest talaan-core 0.4.x, so rebuilding it also picks up the fix. |
| `talaan compact --before` with a sequence number past the last event could set the cut-off above events written later. | correctness (Low) | talaan before 0.7.0 (`compact --before` exists since 0.3.0) | talaan **0.7.0** | Upgrade. The cap stops new over-high cut-offs. A cut-off already set too high stays (it is only ever raised): time travel to a position below it is refused with a "compacted" error, also for changes written after it. The directory as it is now is not affected. |
| A cluster member that stopped while installing a snapshot could restart half-installed: some of the snapshot's events in and the old log position recorded. | correctness | talaan up to 0.6.3 (clusters) | talaan **0.6.4** (talaan-raft 0.5.2, talaan-store-redb 0.4.3) | Nothing beyond upgrading. Before upgrading, set `cluster.snapshot_every` to at least 1 if it's 0. |
| `talaan compact` kept too little history: time travel between the cut-off and an entry's next change could leave that entry out or show it as it was earlier, and a replica of a compacted primary could answer before the primary's cut-off. The directory as it is now was never affected. | correctness | talaan 0.3.0 to 0.6.2 | talaan **0.6.3** | Nothing after upgrading. History lost by an earlier compaction is only in a backup taken before it ([known issue](../guides/backup-restore.md#compaction-dropping-old-history)). |
| The API gateway's decision cache ignored a lock kept only in memory: on a member that can't reach the writer, or for the configured admin, a cached decision kept passing until its TTL (default 30 s) ran out after the account or address was locked. A cached decision exists only after a login with the right password. | hardening | talaan up to 0.6.2 (gateway module) | talaan **0.6.3** (talaan-gateway 0.6.1) | Nothing beyond upgrading. |

**What to run:** the latest release, which carries every fix above. Release notes say what to do after
upgrading (for GHSA-g898-9h32-wpw2: change passwords, see the
[0.5.2 notes](changelog.md#v052--2026-12-01)).

## Get notified

- **GitHub:** on [talaan-dev/talaan](https://github.com/talaan-dev/talaan), choose **Watch → Custom →
  Security alerts** (and **Releases**). Do the same on any other `talaan-*` repository you use directly,
  for example talaan-gateway.
- **Feeds:** each repository's releases have an Atom feed, such as
  `https://github.com/talaan-dev/talaan/releases.atom`. Security releases say so in their first line.
- **Dependabot:** if your own project depends on a `talaan-*` crate, GitHub's Dependabot alerts pick these
  advisories up from the GitHub Advisory Database.

## Report a vulnerability

Please don't open a public issue. How to report privately, and what to expect from us, is in the
[security policy](https://github.com/talaan-dev/.github/blob/main/SECURITY.md).
