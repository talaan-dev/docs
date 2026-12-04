# Security advisories

Every security advisory published for Talaan, newest first. Each one is a GitHub Security Advisory (GHSA)
with the full details, the affected packages and the fix. To be told about new ones, see
[Get notified](#get-notified). To report a problem, see [Report a vulnerability](#report-a-vulnerability).

| Advisory | Severity | Affected | Fixed in | In short |
|---|---|---|---|---|
| [GHSA-82j6-jh7f-gxph](https://github.com/talaan-dev/talaan/security/advisories/GHSA-82j6-jh7f-gxph) | Low | talaan before 0.6.2 | talaan **0.6.2**; Helm chart 0.7.2 | A client could tell whether a login name exists: by how long a failed login took for an account with a legacy or uncheckable hash, and by how a cluster member, or a server after a restart, answered a login to an account locked elsewhere. No password is revealed. |
| [GHSA-q32v-m6p8-jm84](https://github.com/talaan-dev/talaan-core/security/advisories/GHSA-q32v-m6p8-jm84) | Low | talaan-core before 0.4.16 | talaan-core **0.4.16** (in talaan 0.6.2) | The same, in the library: details, and what remains by design. |
| [GHSA-g898-9h32-wpw2](https://github.com/talaan-dev/talaan/security/advisories/GHSA-g898-9h32-wpw2) | High | talaan 0.1.0 to 0.5.1; talaan-core before 0.4.7 | talaan **0.5.2**, talaan-core 0.4.7 | Search filters could test the password attribute, so any logged-in user could read every stored password hash. |
| [GHSA-63jv-rwjv-x7vc](https://github.com/talaan-dev/talaan/security/advisories/GHSA-63jv-rwjv-x7vc) | High | talaan 0.4.0 to 0.5.0 | talaan **0.5.1** | An empty or short `[web] session_secret_file` let anyone forge web UI sessions, an administrator's included. |
| [GHSA-5xvv-rv33-85gx](https://github.com/talaan-dev/talaan/security/advisories/GHSA-5xvv-rv33-85gx) | Medium | clusters without `raft_listen`, talaan 0.3.0 and later (0.5.x only warns); Helm chart 0.4.0 to 0.6.0 | Helm chart **0.6.1**; talaan **0.6.0** refuses the layout | Raft, forwarded passwords and the cluster secret travelled over plain HTTP. Move to `raft_listen` with TLS ([how](../guides/replication.md#moving-a-running-04-cluster)). |
| [GHSA-qqxp-h5mp-r5qv](https://github.com/talaan-dev/talaan/security/advisories/GHSA-qqxp-h5mp-r5qv) | Medium | talaan before 0.5.1; talaan-core before 0.4.4; talaan-web before 0.4.2 | talaan **0.5.1**, talaan-core 0.4.4, talaan-web 0.4.2 | Changing your own password didn't require the current one. |
| [GHSA-vrpw-gqj8-w9x3](https://github.com/talaan-dev/talaan-gateway/security/advisories/GHSA-vrpw-gqj8-w9x3) | Medium | talaan and talaan-gateway 0.3.0 to 0.5.0 | talaan-gateway **0.5.1**, talaan 0.5.1 | API gateway policies matched groups by name anywhere in the directory. |

### Fixed without an advisory

These fixes affected released versions but have no GitHub Security Advisory yet; advisories for them are being
prepared. Each is in the release notes and the [changelog](changelog.md); the last column says what to do.

| Fix | Severity | Affected | Fixed in | What to do |
|---|---|---|---|---|
| Protected attributes could be written by their numeric OID: `userPassword` written as `2.5.4.35` was stored in clear text, readable by anyone who could read the entry. Only the admin or a rule that writes every attribute could do it. | Medium | talaan 0.5.3 and earlier | talaan **0.6.0** ([notes](changelog.md#v060--2026-12-04)) | Find and delete such values, and change those users' passwords ([how](../install/upgrading-to-0.6.0.md#passwords-written-under-a-numeric-attribute-name-find-them-before-upgrading)). 0.6.0 hides them, but they stay in the log and in backups. |
| A stored Argon2 hash could make logins use unbounded memory: a login checked an imported hash at whatever cost it named. Only the admin can import hashes. | Medium | talaan 0.5.3 and earlier | talaan **0.6.0** ([notes](changelog.md#v060--2026-12-04)) | Users whose imported hash is above the memory budget can't log in after upgrading: raise `[limits] max_concurrent_hashes` or `[password] argon2_memory_kib`, or reset their passwords ([how](../install/upgrading-to-0.6.0.md#imported-argon2-hashes-above-the-memory-budget-stop-logging-in)). |
| `talaan restore`, or a replica copying its primary, could bring back a value written under `userPassword`'s numeric OID, from data written on 0.5.3 or earlier. | Low | talaan 0.6.0 | talaan **0.6.1** ([notes](changelog.md#v061--2026-12-04)) | A backup made earlier still holds such values: treat them as disclosed and change those users' passwords. |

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
