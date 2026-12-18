# Changelog

All notable changes to Talaan. Versions follow [Semantic Versioning](https://semver.org);
before 1.0, a minor version may change behaviour.

## Helm chart 0.10.0 — 2026-12-19

Talaan 0.8.0 by default. Upgrading rolls the pods once (a new image); read [upgrading to 0.8.0](../install/upgrading-to-0.8.0.md)
first. The chart creates the LDAP paged-results key Secret `<fullname>-paging`, or uses `ldap.paging.existingSecret`.

## v0.8.0 — 2026-12-19

Read [Upgrading to 0.8.0](../install/upgrading-to-0.8.0.md) before you upgrade: certificate mode, the paged-results
cookie, the LDAP control checks and the member key format can each stop a member or change what clients get.

### Upgrade notes
- Order for certificate mode: upgrade every member with `cluster.auth = "secret"`; once all run 0.8.0, set each member's
  pin with `talaan cluster rebind <id> --spki <pin>`; then switch to `"both"` or `"certs"`. The switch is not rolling:
  members in `"secret"` and in certificate mode do not replicate with each other, so stop every member, change
  `cluster.auth` on all of them, then start them again. Writes are unavailable while they are stopped. Membership
  changes, rebind included, are refused on the certificate listener, so a cluster already in `both` or `certs` goes back
  to `"secret"` to rebind. The unpinned-admission warning stops growing once every member is pinned.
- A downgrade drops the pins (an earlier release does not keep the field when it rewrites a record): rebind after
  upgrading again.
- talaan-store-redb 0.4.4 (LAYOUT 4) rebuilds the index on the first start. For 50k entries that is about 34 s and 204 MB
  peak RSS. A rollback to an earlier layout rebuilds again, peaking at about 305 MB, so the first start after a rollback
  needs a 384Mi memory limit.
- A `[cluster.members]` key must be the plain decimal member id. A key with a sign or leading zeros (`08`, `+8`), or two
  keys for the same id (`8` and `+8`), is now refused at start; earlier releases accepted them. Before upgrading, change
  each such key to its plain id (`8`) in the config of every member: a member that still has one does not start.

### Added
- `[ldap] paging_key_file`: a random key (at least 32 bytes) that signs LDAP paged-results cookies. Required in cluster
  mode, the same file on every member. On a single server, unset means a random key per process, so paged searches end
  at restart. On Unix the file must not be readable by other users or writable by its group (0400, 0600, or 0440 as a
  Kubernetes `fsGroup` mount gives), and is at most 4 KiB; startup reads it once and refuses a key under 32 bytes. The
  key is not derived from the cluster secret: cookies are readable by every LDAP reader, so a key derived from a shared
  secret would be checkable offline. The key is never printed.
- `/metrics` exports `talaan_ldap_paged_history_pages_total`: paged LDAP search pages read from history instead of the
  live index (a page after a write, or from a member that lags).
- Certificate mode for Raft (`cluster.auth = "both"` or `"certs"`, talaan-raft 0.7.0): the Raft listener accepts TLS
  only and requires a member certificate chained to a pinned intermediate (`cluster.member_intermediates`,
  `cluster.cluster_id`). Raft is refused on plain HTTP in this mode, and `/raft/status` reports `mode`,
  `accepted_member_spki` and `cert_issuer_spki`.
- Every member polls the others' release every 10 s, for the version gate (minimum release 0.8.0).
- In `certs` and `both` the binary serves talaan-raft's certificate-aware routers (`router_with_auth`, with the member
  certificate as the admission) and presents the member certificate on outbound Raft traffic and forwarded writes.
- A `cluster.raft_ca_file` that is the committed test root is refused at start.
- `talaan cluster add --spki <pin>` sets the joiner's certificate pin on its member record (`sha256/<base64>`).
- `talaan cluster rebind <id> --spki <pin>` sets the pin a member's record is bound to (talaan-raft `rebind_member`), to
  renew a member's key. Both work only with `cluster.auth = "secret"`: in `both` and `certs` the certificate listener
  refuses membership changes (403).
- The release poll logs a warning when a certificate admission is made without a bound key (a record with no pin). The
  count is `Access::unbound_admissions()`; it is in the log only, not in `/metrics`.
- `/metrics` exports the Raft timings: `talaan_raft_apply_seconds{kind}`, `talaan_raft_lock_wait_seconds{op}`,
  `talaan_raft_lock_hold_seconds{section}`, `talaan_raft_snapshot_build_seconds` and
  `talaan_raft_snapshot_body_bytes` (talaan-metrics 0.4.6, fed by talaan-raft's observer in a cluster).

### Changed
- LDAP (talaan-ldap 0.7.0): a critical request control that the operation does not act on is refused with
  unavailableCriticalExtension (12); ManageDsaIT and the password policy control are accepted on every operation, and
  non-critical controls are still ignored. A search limit that is empty or outside 32-bit range closes the connection
  after a Notice of Disconnection. Refused requests are counted under `op="refused"` in the LDAP operation metrics.
- LDAP paged results pin the search to one directory snapshot (talaan-ldap). Cookies from earlier versions are refused
  with unwillingToPerform (53), so a client that was paging when the server was upgraded starts the search again. Across
  a rolling upgrade, a paged search that moves between old and new members also restarts.
- Cluster deployments need `paging_key_file` (startup fails without it). The Helm chart mounts it from chart version
  0.10.0; a cluster deployed with an older chart must add the file before upgrading.
- `[web] session_secret_file` gets the same checks as `ldap.paging_key_file`: not readable by other users and not
  writable by its group (0400, 0600 or 0440), at most 4 KiB, at least 32 bytes once trimmed. A session key file readable
  by other users or writable by its group now stops the start.
- The search time limit (`[limits] search_time_limit_ms`) also bounds the history replay of an as-of search
  (talaan-core 0.4.24, talaan-store-redb 0.4.5): past it, the search ends with timeLimitExceeded.
- `[web] session_secret_file` and `[ldap] paging_key_file` must hold different keys; startup refuses identical keys. Both
  files are read through one open handle, so the mode and size checks apply to the bytes that are read.
- Depends on talaan-raft 0.7.3 (crates.io, no git revision). Snapshot writes no longer stall applies: applies wait only
  for the short final step that records a snapshot. Snapshot bodies are stored in a new `snapshots.redb` next to
  `raft.redb` in the data directory; a file-level copy (backup or restore) must include both files together. The first
  start after the upgrade builds a snapshot at open, and while a new snapshot is staged the disk holds about two snapshot
  bodies at once. After a compaction cut or a Revoke, routine snapshots continue while a member is down. To roll back a
  cluster member, restore the backup taken before the upgrade.
- Founding members start unbound: a `[cluster.members]` or `--seed-from` record has no certificate pin, so its
  admissions are by id alone (any certificate from the member intermediates that names the id) and count as unbound
  until it is rebound.
- The package version is 0.8.0 (the version gate needs it to pass for this build).
- The CLI's cluster commands send no cluster secret in `certs` mode and refuse a leader redirect from https to plain
  HTTP.
- `/readyz` on a clustered member returns 503 until it knows a leader and has applied up to the commit index it last
  learned from the leader (within 16 entries); the leader is ready once it has applied an entry of its own term. A
  non-clustered server answers as before.

### Limits
- A cluster member that comes back with an empty data directory under its old id stays a Learner: the leader resends from where the member used to be and does not send it a snapshot. Restart the leader (it then sends a snapshot), or remove the old id and add the member under a new id. A fix is planned.
- Cluster compaction is not in 0.8.0. `talaan compact` on a cluster member and `POST /raft/compact` are refused with a
  message, and no member runs a compactor. Each removed event is a write, and on slow storage that write can take about
  100 ms, which stalls a cluster; cluster compaction returns after a store change. Standalone offline compaction
  (`talaan compact` on a stopped standalone server) is in this release.
- Mutual member authentication is not complete, including that the outbound client does not yet check that the peer's
  URI SAN matches the member it dials. Joins in certificate mode are refused at start.
- In `certs` mode the cluster secret is not sent on Raft traffic and the Raft routes do not check it; the member
  certificate is the admission. The secret is still required in configuration.
- Membership changes (add, remove, set addresses) are refused in certificate mode: operator certificates that would
  authorise them are not in this build. Use `cluster.auth = "secret"` for membership changes.
- `cluster.auth = "both"` sends the cluster secret and the member certificate on outbound Raft traffic. Inbound admission
  currently needs a member certificate at the TLS handshake, so the secret-only path is not reachable through the binary
  until the listener allows it.
- The `https://` rule applies once membership changes are enabled (a joining or re-addressed member's `raft_url`).

### Fixed
- LDAP (talaan-ldap 0.7.0): a negative search sizeLimit or timeLimit is a protocolError (2); it was read as a positive
  limit or as no limit. A bind that fails leaves the connection anonymous.
- LDAP (talaan-ldap 0.6.1): a negative paged-results pageSize is a protocolError (2); it was read as an unsigned value
  and could serve a page. A search with more than one paged-results control is a protocolError. A request frame that
  cannot be decoded exactly gets a Notice of Disconnection (protocolError) and the connection is closed.

## Libraries: talaan-raft 0.7.3 — 2026-12-19

### talaan-raft 0.7.3 (2026-12-19)
- Added: `Observer` trait and `Cluster::with_observer`, reporting apply time, lock waits and holds, snapshot build time
  and size, and failed snapshot builds. A cluster without an observer is unchanged.
- Fixed: after a compaction cut or a Revoke, routine snapshots no longer stop while a member is down.

## Libraries: talaan-metrics 0.4.6 — 2026-12-14

- Raft timing histograms: `talaan_raft_apply_seconds{kind}`, `talaan_raft_lock_wait_seconds{op}`,
  `talaan_raft_lock_hold_seconds{section}`, `talaan_raft_snapshot_build_seconds` and
  `talaan_raft_snapshot_body_bytes`. Seconds use 1 ms to 60 s buckets; body sizes use 4 KiB to 1 GiB in powers of 4.
  Every label value is created at 0 on start. Talaan 0.8.0 feeds them on cluster members.

## Libraries: talaan-raft 0.7.2 — 2026-12-14

### talaan-raft 0.7.2 (2026-12-14)
- Changed: snapshot bodies are stored in `snapshots.redb`, next to `raft.redb`. A file-level copy must include both files.
- Changed: the first start after the upgrade builds a snapshot at open. A downgrade to 0.7.1 is only safe before any
  compaction cut.
- Fixed: writing a snapshot no longer holds up applies for its whole write, and an install no longer holds the apply lock
  for the whole import.
- Fixed: `Cluster::compact` takes one snapshot per cut, not one per window.

## Libraries: talaan-raft 0.7.0 and 0.7.1 — 2026-12-12

### talaan-raft 0.7.1 (2026-12-12)
- Changed: `Cluster::compact` reports leadership lost during its read barrier as `NotLeader`. The barrier is bounded at 10 s.

### talaan-raft 0.7.0 (2026-12-12)
- Security: serde_json 1.0.157 (RUSTSEC-2026-0649, RUSTSEC-2026-0650).
- Added: cluster compaction in windows (`Cluster::compact`), snapshot format 3, member revoke (`revoke_member`), key pins
  on member records (`Member::spki`, `rebind_member`), certificate-mode routers (`http::Auth`, `router_with_auth`) and
  the `mode`, `accepted_member_spki` and `cert_issuer_spki` status fields.
- Changed: `add_member` and `rebind_member` answer `NotLeader` (409) when leadership is lost during the read barrier,
  instead of `Refused` (422).
- Breaking: `http::router` and `forward::router` take the member's `Arc<Access>`; `Member` has a new `spki` field;
  `Cluster::start` requires a network that implements `RaftNetworkV2`.

## Libraries: talaan-ldap 0.6.1 and 0.7.0 — 2026-12-13

### talaan-ldap 0.7.0 (2026-12-13)
- A critical request control that the operation does not read is refused with unavailableCriticalExtension (12). This
  applies to operations that send a response; abandon and unbind have none. ManageDsaIT and the password policy control
  are accepted on every operation. Non-critical controls are still ignored.
- Refused requests are counted under `op="refused"` in the LDAP operation metrics.
- A search whose sizeLimit or timeLimit is empty, or outside the 32-bit range, closes the connection after a Notice of
  Disconnection (protocolError).
- Fixed: a negative search sizeLimit or timeLimit was read as a positive limit or as no limit. It is now a protocolError (2).
- Fixed: a bind that fails (refused, throttled, or TLS required) leaves the connection anonymous.

### talaan-ldap 0.6.1 (2026-12-12)
- Fixed: a paged-results control whose pageSize is a negative BER INTEGER is a protocolError (2), as documented for
  negative sizes. Such a size was read as an unsigned value and could serve a page.
- Fixed: requests with more than one paged-results control are refused (protocolError). A request frame that cannot be
  decoded exactly closes the connection, after a Notice of Disconnection (protocolError).

## Libraries: talaan-core 0.4.23, 0.4.24, talaan-store-redb 0.4.4, 0.4.5 and talaan-ldap 0.6.0 — 2026-12-12

Release images, the Helm chart and `--locked` builds arrive with talaan 0.8.0. Update talaan-core, talaan-store-redb and talaan-ldap together: talaan-ldap 0.6.0 needs talaan-core 0.4.24, the as-of time limit needs talaan-store-redb 0.4.5 or later, and talaan-core 0.4.23 must ship with talaan-store-redb 0.4.4 (index LAYOUT 4).

### talaan-core 0.4.23 (2026-12-12)

- Integer attributes (`userAccountControl`, `primaryGroupID`, `sAMAccountType`, `groupType`) use the INTEGER syntax and matching: `0512` matches `512`. Writes of non-integer values are refused, and `-0` is no longer an integer.
- Filters follow each attribute's matching rule (RFC 4517, RFC 4518): integers compare by value, DNs as normalised DNs, `createTimestamp` and `modifyTimestamp` as times, and text folds every letter. `(cn=john *)` no longer matches `johnny`.
- A filter the rules cannot evaluate (such as `(uidNumber=abc)`) is Undefined, so a NOT over it matches nothing. Substring filters on attributes with no text matching rule, including DN-valued ones, are Undefined.
- `compare` returns FALSE for an assertion its attribute's rule cannot read.
- `uniqueMember` uses the NameAndOptionalUID syntax (`1.3.6.1.4.1.1466.115.121.1.34`) in `cn=Subschema`, in place of DN.

### talaan-store-redb 0.4.4 (2026-12-12)

- LAYOUT 4: index keys are the canonical form of each value under its attribute's matching rule. The first start rebuilds the index in one write transaction, before the listener opens. Stored entries and events are not changed.
- `compact(before)` is incremental: it scans only the events since the previous compaction and deletes only the removed rows. A `before` at or below the scanned point changes nothing and returns 0. A `before` above head + 1 is clamped to head + 1.
- `RedbStore::compacted_scanned()` returns the sequence the last compaction scanned to.
- The index signature includes a fingerprint of the matching rules, so a talaan-core rule change rebuilds the index.

### talaan-core 0.4.24, talaan-store-redb 0.4.5 and talaan-ldap 0.6.0 (2026-12-12)

Update talaan-core, talaan-store-redb and talaan-ldap together, as above.


#### Added
- `Paging::fallbacks()` in talaan-ldap counts the paged-results pages read from history instead of the live index (a
  write landed during the page, or the walk's snapshot is behind the head). Each such page logs one debug line.

#### Changed
- **Paged results** (talaan-ldap 0.6.0): one snapshot per search. Page 1 pins the directory position into the cookie,
  so writes between pages no longer skip or repeat entries. Cookies are signed and bound to the request and the
  principal. A cookie from an older version is refused with unwillingToPerform (53). Cookies expire 15 minutes after
  page 1. A page size above 500 is served as 500, and the as-of control must be the same on every page. A page that
  waits for a snapshot gives up after 2 s with busy (51). `Options` has a new `paging` field: code that builds
  `Options` with a struct literal must set it. The cookie key comes from `Paging::with_key`.
- **Search limits** (talaan-core 0.4.24): the search time limit and the paged entry cap apply to every paged search,
  exempt principals included. Unpaged searches by exempt principals are unchanged. The time limit also covers the
  replay of a past state (as-of). `EntryStore` gains `candidates_at_until` and `entries_at_until`, which return `None`
  when the read was cut short. A store that keeps the default implementations is bounded only at the start of each read.
- **As-of reads** (talaan-store-redb 0.4.5): a replay stops once its deadline has passed, not only after it finishes.
  `candidates_at_until` and `entries_at_until` take the deadline.

## Helm chart 0.9.2 — 2026-12-11

Talaan 0.7.2 by default (a security patch release; see v0.7.2 below). Upgrading rolls the pods once (a new image).
No value changes.

## v0.7.2 — 2026-12-11

### Security
- **serde_json 1.0.157** ([RUSTSEC-2026-0649](https://rustsec.org/advisories/RUSTSEC-2026-0649),
  [RUSTSEC-2026-0650](https://rustsec.org/advisories/RUSTSEC-2026-0650)). A crafted JSON request body could exhaust
  the stack while it was parsed, because the nesting limit did not apply to it, and stop the server. This affects
  Talaan 0.7.1 and earlier built with the default features (every release binary and Docker image except
  talaan-minimal). With the MCP endpoint (`[mcp]`) enabled, no credentials were needed to send such a body.
  RUSTSEC-2026-0649 is patched too; no use of it in Talaan was found. Upgrade to 0.7.2 (chart
  0.9.2). There are no other changes.

## Libraries: talaan-core 0.4.22, talaan-ldap 0.4.3 and talaan-ldap 0.5.1 — 2026-12-07

These reach every Talaan release from 0.4.1 on when it is built without its lockfile (`cargo install talaan` without
`--locked`): Talaan 0.4.1 to 0.6.x take talaan-core 0.4.22 and talaan-ldap 0.4.3, and Talaan 0.7.x takes talaan-core
0.4.22 and talaan-ldap 0.5.1. Docker images, the Helm chart and `--locked` builds are unchanged until the next Talaan
release.

Update talaan-core and talaan-ldap together. With talaan-core 0.4.22 and an older talaan-ldap (0.4.2 or 0.5.0), a NOT
over an extensible match, such as the "enabled users" filter below, matches nothing. A fresh `cargo install` without
`--locked` takes the newest of both, so it is fine; an existing lockfile updated with `cargo update -p talaan-core` alone
is not.

The same filter rules apply to the HTTP API's search (`?filter=`), which uses talaan-core's filter parser.

### Added
- **Active Directory bitwise rules in filters** (talaan-core 0.4.22 with talaan-ldap 0.4.3 or 0.5.1): `1.2.840.113556.1.4.803`
  (every bit of the value is set) and `1.2.840.113556.1.4.804` (any bit is set), on integer attributes. The "enabled
  users" filter `(!(userAccountControl:1.2.840.113556.1.4.803:=2))` selects entries whose userAccountControl does not
  have bit 2 set, including entries with no userAccountControl. Values are 32-bit flag words, as AD stores them: -2 and
  4294967294 are the same bits. A stored value that is not a 32-bit integer is undefined for the rule, so neither the
  test nor its NOT selects an entry with only such values: a corrupt userAccountControl never counts as enabled. A mask
  outside the 32-bit range makes the filter undefined ([LDAP support](ldap-support.md)).

### Fixed
- **A NOT over a filter Talaan cannot evaluate matches nothing**, as RFC 4511 requires. Before, it matched every entry.
  A filter Talaan cannot evaluate is an extensible match with a rule other than the two above, or a malformed one, and
  an AND or OR that contains one and is not settled by its other parts. AND and OR now use RFC 4511's three-valued
  rules: an AND with a false part is false, and an OR with a true part is true. Searches still return only entries the
  caller may read.
- **An extensible match with no rule**, such as `(cn:=x)`, is an equality match with the attribute's own rule. Before,
  it matched nothing.
- **A capped search returns the first entries in DN order**: the shortest DNs first, then by DN, as an unlimited search
  lists them. Before, the entries were whichever the store yielded first, so paged results over a capped search could
  change from one page to the next.
- **Entries under a referral no longer use up the size limit.** They are left out before the limit is applied, so a
  capped search returns the full number of local entries when there are more of them.

## Helm chart 0.9.1 — 2026-12-05

Talaan 0.7.1 by default (a patch release; see v0.7.1 below). Upgrading rolls the pods once (a new image). No value
changes.

## v0.7.1 — 2026-12-05

### Security
- **API gateways (talaan-gateway 0.7.1):** a user or DN that a header can't carry (a control character or DEL) is
  refused (403) instead of being answered 200 without that header. `X-Talaan-User`, `X-Talaan-Dn`,
  `X-Talaan-Groups` and `X-Talaan-Group-Dns` are always sent, so a proxy replaces a copy the client sent. A group
  name or group DN a header can't carry is left out on its own (the default semicolon form used to drop the whole
  `X-Talaan-Group-Dns` header), and the JSON form escapes DEL ([API gateways](../guides/api-gateways.md)).

### Fixed
- **Cluster start-up check:** a Raft certificate without `serverAuth` now stops the start even when it is also
  expired or not valid yet; the time error used to hide it, so it was only logged.

## v0.7.0 — 2026-12-05

### Upgrade notes
- **Cluster members: check the Raft certificate before upgrading.** 0.7.0 checks it when the server starts. A CA
  certificate, or one without `serverAuth` when `[cluster] raft_ca_file` is set, stops the whole server from starting
  (LDAP and HTTP too). Check each member first ([upgrading to 0.7.0](../install/upgrading-to-0.7.0.md)).
- **Webhook receivers: move to `x-talaan-signature-256`.** `x-talaan-signature` is deprecated. It is still sent,
  unchanged, in 0.7.0.
- **Auditing through history without being the admin:** changes only to attributes the access rules hide from you no
  longer appear in an entry's history ([upgrade notes](../install/upgrading-to-0.7.0.md#history-hides-changes-to-attributes-you-cant-read)).

### Added
- **Password Policy bind control** (talaan-ldap 0.5.0). A client that sends the draft password-policy control with its
  bind (SSSD, OpenLDAP's libldap) is told `changeAfterReset` when the user must change their password at the next
  login. SSSD 2.8.2 then makes the user change it (tested end to end in talaan-e2e). Only `changeAfterReset` is sent:
  no expiry, lockout or quality warnings. A wrong password gets no control, and neither does a bind whose must-change
  lookup fails ([LDAP support](../reference/ldap-support.md#controls)).
- **Webhook deliveries carry a timestamp** (talaan-webhook 0.5.0). Every delivery has `x-talaan-timestamp`. With a
  secret, it also has `x-talaan-signature-256: t=<unix seconds>,v1=<hex>`, an HMAC-SHA256 over `<t>.` and the raw
  body. A receiver can refuse old deliveries and dedupe on the CloudEvents `id` ([webhooks](../guides/configuration.md#webhooks)).
- **`[gateway] group_dns_header`** picks the form of `X-Talaan-Group-Dns`: `"semicolon"` (the default, one header with
  the DNs joined by `;`), `"json"` (one header holding a JSON array) or `"repeated"` (one header per group). An unknown
  value stops start-up. The Helm chart has `gateway.groupDnsHeader` (chart 0.9.0 or later)
  ([API gateways](../guides/api-gateways.md#the-group-dn-header-070)).

### Deprecated
- The `x-talaan-signature` webhook header (HMAC-SHA256 over the body only). Use `x-talaan-signature-256`. It is
  planned for removal in a later release.

### Fixed
- **The must-change-password refusal fails closed** (talaan-core 0.4.21). If a user's own entry can't be read from the
  store, operations that should wait for the password change are refused with the store's error. Before, they went
  ahead. This needs a failing store read for that entry; no way to cause one from outside is known.
- `talaan compact --before` with a sequence number past the last event no longer sets the cut-off above events written
  later. The cut-off is capped at the head + 1, and the command says when it did.

### Changed
- **History hides changes only to attributes you can't read** (talaan-core 0.4.20). For anyone but the admin, an
  entry's history leaves out a change that touched only attributes the access rules hide from them. Additions,
  renames and deletions are always listed. The known limits are in the
  [upgrade notes](../install/upgrading-to-0.7.0.md#history-hides-changes-to-attributes-you-cant-read).
- **Bare policy group names are cached** (talaan-gateway 0.7.0): `?group=<name>` is resolved once per cache TTL, not
  on every request (at most 1,024 names; any group change clears them). A name that matches several groups is logged
  as a warning (with the count) instead of an error, and still matches nobody.
- **A Raft append may wait up to 400 ms for a follower** (talaan-raft 0.6.0; it waited 100 ms). Heartbeats stay at
  100 ms, so a dead member is noticed as fast as before.
- **The Raft certificate is checked at start, also on a member that joins later.** A certificate that doesn't verify
  against the member's own `raft_ca_file` (issued by another CA, a missing intermediate, expired, or not yet valid)
  is logged as an error, and the server starts. The refused cases are in the upgrade notes.
- Cluster compaction is planned for 0.8.0, not 0.7.0 (`talaan compact` on a cluster says so). (Later moved: it is not
  in 0.8.0 either; it returns after a store change.)
- Built with talaan-core 0.4.21, talaan-ldap 0.5.0, talaan-webhook 0.5.0, talaan-raft 0.6.0 and talaan-gateway 0.7.0.

## v0.6.4 — 2026-12-05

### Fixed
- **A cluster member that stopped while installing a snapshot could restart half-installed**, with some of the
  snapshot's events in and the old log position recorded. The install now imports the snapshot in one transaction
  and records it with a marker, so at restart a member finishes an install whose events are all in, forgets one with
  none of them in (the leader sends it again), and otherwise refuses to start and says to run
  `talaan cluster remove <id>` on a healthy member and start it again with an empty data directory and a new id
  ([a member lost its data](../guides/replication.md#a-member-lost-its-data)). A snapshot whose events don't continue
  the member's log exactly to its head is refused before anything is written (talaan-raft 0.5.2,
  talaan-store-redb 0.4.3). Tested by injecting a stop inside the process after the import, a store that refuses the
  batch, and each restart state built by hand; a real process kill during an install hasn't been tested yet. Don't
  downgrade a member that stopped in the middle of an install before it has started once on 0.6.4.
- `cluster.snapshot_every = 0` is refused at start instead of snapshotting the whole log at every commit.
  **Before upgrading**, set it to at least 1 or remove it, or the member won't start.

## Helm chart 0.9.0 — 2026-12-05

Talaan 0.7.0 by default. New value: **`gateway.groupDnsHeader`** (`semicolon`, `json` or `repeated`); with the
gateway on, `json` or `repeated` needs image 0.7.0 or later, and the chart refuses them for an older image.
Upgrading rolls the pods once (a new image).

## Helm chart 0.8.2 — 2026-12-05

Talaan 0.6.4 by default; no value changes. Upgrading rolls the pods once (a new image).

## v0.6.3 — 2026-12-04

### Fixed
- **`talaan compact` keeps the history time travel needs after the cut-off.** Up to 0.6.2, time travel between the
  cut-off and an entry's next change could leave that entry out or show it as it was earlier, and a replica of a
  compacted primary could answer before the primary's cut-off. The directory as it is now was never affected.
  History an earlier compaction lost is only in a backup taken before it ([known
  issue](../guides/backup-restore.md#compaction-dropping-old-history)).
- **A replica restarted behind a compacted primary no longer stops with "diverged"**, and a replica refuses time
  travel below its primary's cut-off (talaan-api 0.4.2 sends the primary's new `x-talaan-compacted-before` header,
  and answers 503 if it can't read it; talaan-replica 0.4.1 refuses below it).
- **The API gateway's decision cache honours a lock kept only in memory.** On a member that can't reach the writer,
  or for the configured admin, a cached "yes" kept passing until its TTL (default 30 s) ran out after the account or address was
  locked; it now answers 429 while the lock lasts (talaan-gateway 0.6.1).

### Changed
- A warning at start when the Raft certificate is a CA certificate (the other members refuse it, and every member
  would hold the CA's private key); 0.7.0 refuses to start with one.

## Helm chart 0.8.1 — 2026-12-04

Talaan 0.6.3 by default; no value changes. Upgrading rolls the pods once (a new image). The Raft TLS Secret
(`cluster.raftTlsSecret`) is mounted with only `tls.crt`, `tls.key` and the `cluster.raftCaKey` item. It must be
the members' certificate Secret, never a CA issuer's: there `tls.key` is the CA's private key, and it would reach
every pod. If the Secret lacks one of the three keys, the pod stops at mount (ContainerCreating, with an event
naming the key).

## Helm chart 0.8.0 — 2026-12-04

Talaan 0.6.2 by default, as in 0.7.2. **Unknown keys now fail the render, listing the key**, and types and ranges
are checked (`values.schema.json`). Before upgrading, remove stale keys from your values file; with
`--reuse-values`, keys carried over from older charts fail too
([how](../install/kubernetes.md#upgrading-to-chart-080-strict-values)).

## Helm chart 0.7.2 — 2026-12-04

Talaan 0.6.2 by default; no value changes. Upgrading rolls the pods once (a new image). The `values.yaml`
examples now use documentation addresses (`192.0.2.0/24`).

## v0.6.2 — 2026-12-04

### Changed
- **A failed login no longer answers faster when the stored hash is cheap, missing or can't be checked.** It runs at
  least one Argon2id check at the configured cost: for an account with a legacy hash (`{SSHA}`, `{CRYPT}`, PBKDF2,
  bcrypt), with a hash too costly to check, with no password, or with no account at all, as for one with an ordinary
  hash. A legacy hash still verifies, and is still replaced at the next successful login.
- **A lock replicated from another member answers like a wrong password** (LDAP 49 `invalidCredentials`, HTTP 401),
  also after a restart: the login is still refused, the right password too, until the lock expires, and it counts
  towards this server's account and address lockouts like any failed login. A lock this server counted itself still
  answers "busy" (LDAP 51, HTTP 429), as before. Both are counted as `locked`.
- An account with several `userPassword` values gets a log warning (at most every 10 minutes): each login checks
  every value, so its logins take longer than other accounts'.

### Fixed
- **Alerts see the first event after a restart.** Up to 0.6.1, a counter with labels (logins, lockouts, skipped
  password checks, webhook deliveries, forwarded writes, LDAP operations) appeared only with its first event,
  already at 1, so `rate()` and `increase()` missed that event, and dashboard panels on it stayed empty until then.
  Every known label set now starts at 0; each LDAP error code still appears on its first occurrence
  ([monitoring](../guides/monitoring.md#the-alerts)).
- **Time travel and the modern web UI's time scrubber start at the compaction point after
  `talaan compact`**, where the history is whole, instead of at the oldest kept event.

## Helm chart 0.7.1 — 2026-12-04

Talaan 0.6.1 by default. Upgrading rolls the pods once (a new image).

## v0.6.1 — 2026-12-04

### Security
- **`talaan restore` and replicas drop values written under a protected attribute's numeric OID** (LOW): a backup or
  a primary from 0.5.3 or earlier may carry `userPassword` written as `2.5.4.35`. Restore drops such values, keeps
  the rest of the entry, and logs how many attributes it dropped. Treat any such value as disclosed
  ([upgrade notes](../install/upgrading-to-0.6.0.md)).

## Helm chart 0.7.0 — 2026-12-04

Talaan 0.6.0 by default. **Don't upgrade with `--reuse-values`**: the search limits and
`acl.adminOnlyAccountState` now follow the image's defaults, and `--reuse-values` keeps chart 0.6.x's
explicit `0` and `false` (the install notes warn, and give the `--set …=null` that fixes it).

- **`web.ui: tailwind`:** the modern web UI, from a digest-pinned image (`web.uiImage.tag` and `.digest`).
- **`password.*`:** password rules, a stronger-only Argon2 cost, and must change at next login. The render
  refuses a cost that can't fit the memory limit.
- **`gateway.changePasswordUrl` and `gateway.allowPendingPasswordChange`**, for users who must change their
  password; the render refuses a URL Talaan would refuse.
- **Alerts:** `TalaanSlowPasswordSpray`, `TalaanIpLocked`, `TalaanPasswordChecksSkipped`, and the opt-in
  `TalaanPlainLdapBinds`; `TalaanBindFailureSpike` counts every login protocol. The dashboard gains "LDAP logins
  by transport".

## v0.6.0 — 2026-12-04

Read [Upgrading to 0.6.0](../install/upgrading-to-0.6.0.md) before you upgrade: several changes can stop a
server from starting or change what clients get.

### Security
- **Protected attributes can't be written by their numeric OID** (MEDIUM). Up to 0.5.3, `userPassword` written
  as `2.5.4.35` was stored in clear text and readable. Before upgrading, find and delete such values and change
  those passwords ([how](../install/upgrading-to-0.6.0.md)).
- **Password checks stay within the memory budget** (MEDIUM). Up to 0.5.3, a stored Argon2 hash could make each
  login allocate whatever it asked for.
- Found before release, so no released version was affected: forward auth let a user who must change their
  password through (HIGH); after a reset, the person could keep the password they were given (MEDIUM); and three
  LOW fixes (a forwarded reset re-checked on the leader, `forbid_uid` on the final names, symlinks refused in the
  web UI's files).

### Added
- **The modern web UI**, optional: `[web] ui = "tailwind"` ([Choosing a web UI](../guides/choosing-a-web-ui.md)).
- **[Password rules](../guides/security.md#password-rules)** and a stronger-only, configurable Argon2id cost
  (`[password]`); **must change at next login** (`enforce_must_change`, on by default).
- **HSTS** when Talaan serves HTTPS itself (`[http] hsts_*`).
- **Logins counted** by protocol and transport (`talaan_logins_total`); new alerts and a dashboard panel
  ([monitoring](../guides/monitoring.md)). A login whose stored hash is too costly to check is logged and counted.

### Changed
- **Refused at start-up:** a web session key under 32 bytes, and Raft in plain HTTP (the 0.4 layout).
- **On by default:** search limits (5,000 / 50,000 / 10 s) and `[access] admin_only_account_state`.
- **New passwords need 8 characters** on every path, provisioning and admin resets included.
- **Imported Argon2 hashes above the password-check budget no longer log in**; check a backup before upgrading.
- **Entries imported with `pwdReset: TRUE` must change their password**; clear stale marks before upgrading.

### Fixed
- A `data_dir` in your config file is no longer overridden by the image's default.
- `talaan backup -o FILE` never leaves a short file under the real name, and exits 2 on failure.
- A cluster follower no longer re-hashes a legacy password at every login only to discard it (a performance fix).

## Helm chart 0.6.3 — 2026-12-01

Talaan 0.5.3 by default. Upgrading rolls the pods once (a new image).

- **The ServiceMonitor scrapes each pod once.** It used to match every Service with an `http` port (the main one,
  `-headless`, and `-lan`/`-primary` when rendered), so each pod was scraped two or three times. After the upgrade,
  summed rates and counters on dashboards drop to their true values (a half or a third of before), and alerts on
  summed rates, such as `TalaanBindFailureSpike`, fire at the real rate. That's the fix, not an outage.
- **Scaling a cluster no longer restarts its members.** Raising or lowering `replicaCount` used to restart every
  running member one at a time; now only the new pods start (and, scaling down, the removed ones stop). Any other
  config change still rolls the pods.

## v0.5.3 — 2026-12-01

A small fix; upgrade at your convenience (0.5.2's security fix is in it too).

### Fixed
- The CLI (`talaan login`, `talaan backup --url`) no longer crashes on a host without CA certificates, such as a
  minimal container before `ca-certificates` is installed: a plain `http://` URL works, and an `https://` one says
  to install `ca-certificates` or point `SSL_CERT_FILE` at a CA bundle (found by Carl).

## v0.5.2 — 2026-12-01

A security release. Upgrade from any earlier version; nothing in your configuration changes.

### Upgrade notes
- **Change passwords.** Up to 0.5.1, any logged-in user could read every stored password hash through search
  filters (below), so hashes may have been copied. Change passwords: first the accounts with hashes imported from
  other directories (`{SSHA}`, `{MD5}`, `{CRYPT}`: they crack in minutes), then administrator accounts that are
  directory entries and service and bind accounts, then everyone else. The configured admin isn't affected: its
  password is never stored in the directory. Keep backups and exports, which hold hashes, away from non-admins.
- **A filter on `userPassword` matches nothing**, for anyone, the admin included. Scripts that searched
  `(userPassword=*)` (for example to find accounts with a password) now get no entries.
- **New: `[access] admin_only_account_state`** (off by default in 0.5.x, so nothing changes on upgrade). On, only the
  configured admin (or the API token) locks, unlocks or disables accounts (`talaanLockedUntil`,
  `pwdAccountLockedTime`, SCIM `active`), whatever the access rules say; turn it on unless you delegate unlocks to a
  helpdesk. 0.6.0 turns it on by default, and a delegated unlock right is planned for 0.7.0 (later moved: no release yet). If a rule lets
  non-admins write those attributes, 0.5.2 logs a warning at start-up naming the key.
- **If non-admins had write-everything rules,** a stored `userPassword;x` (an attribute option) may hold a plain-text
  value. It's hidden from now on; to remove it, take a backup (`talaan backup -o backup.jsonl`), run
  `grep -i 'userpassword;' backup.jsonl`, delete those values as the admin, and change those passwords.

### Security
- **Search filters could read password hashes** ([GHSA-g898-9h32-wpw2](https://github.com/talaan-dev/talaan/security/advisories/GHSA-g898-9h32-wpw2),
  High; found by Patrick). A substring filter on `userPassword`, one character at a time, read out every user's
  stored hash, over LDAP, the HTTP API, the web UI and MCP, also as of a past time. Filters now see only what the
  reader can read back. Every release up to 0.5.1 is affected.
- Attribute options on `userPassword`, the lockout and server-kept attributes are refused; values stored before are
  hidden, and the admin may delete them (found by Patrick, confirmed by Franco; the cleanup by Carl).
- With `[access] admin_only_account_state = true`, access rules never grant the lockout and disable attributes; only
  the configured admin (or the API token) changes them, on modify, add and rename (found by Carl).
- A user's history of their own entry hides the attributes the access rules hide from them, as search does (found by
  Patrick).

### Changed
- `GET /api/v1/events` (the change feed) also answers directory managers: users the access rules let read and write
  everything. Password hashes stay out of it.
- Built with talaan-core 0.4.8.

## Helm chart 0.6.2 — 2026-12-01

Talaan 0.5.2 by default, a security release: search filters could read password hashes
([GHSA-g898-9h32-wpw2](https://github.com/talaan-dev/talaan/security/advisories/GHSA-g898-9h32-wpw2)). Upgrade, then
change passwords as the [v0.5.2 notes](#v052--2026-12-01) say. New value: **`acl.adminOnlyAccountState`** (image
0.5.2 or later; `false` by default): `true` makes locking, unlocking and disabling accounts the configured admin's
alone; recommended unless a helpdesk unlocks accounts. Talaan 0.6.0 turns it on.

## v0.5.1 — 2026-12-01

### Upgrade notes
- **Web session key under 16 characters:** 0.5.1 refuses to start with a `[web] session_secret_file` (chart:
  `web.sessionSecretKey`) under 16 characters, and warns under 32; 0.6.0 refuses under 32. Replace it before
  upgrading, e.g. with `openssl rand -base64 48`. The key is now trimmed: if the file ends with a newline (as `echo`
  writes it), existing web logins end once after the upgrade.
- **Changing your own password through LDAP Modify or SCIM is refused**: use Password Modify with the current
  password (`ldappasswd -A -S`; SSSD's `passwd` does) or the web UI. Password Modify on your own DN without the
  current password is refused too. Admin resets are unchanged.
- **New, off by default: search limits.** Any logged-in user can read the tree, so we recommend turning them on:
  `[limits] max_search_entries = 5000`, `max_paged_entries = 50000`, `search_time_limit_ms = 10000`, with sync
  accounts (Keycloak, Authentik, SSSD enumerating users) in `[limits] exempt` (chart: `limits.*`). Past a limit, LDAP
  answers with the first entries and `sizeLimitExceeded` / `timeLimitExceeded`; the HTTP API returns what was found
  with `X-Talaan-Search-Limit`; a SCIM list is refused with `400 tooMany` (provisioning tools page by
  `totalResults` and would sync a partial directory). Exempt accounts bypass the limits, not the access rules; keep an exempt group
  admin-managed. **0.6.0 turns them on by default.**
- **"Busy" password checks:** at most `min(CPUs, 4)` run at once; when the short queue is full, a login gets LDAP 51
  or HTTP 429 instead of waiting without end.
- **Raft in plain HTTP (the 0.4 layout)** still starts, with a warning that also names forwarded passwords.
  `cluster.legacy_raft_on_http_port = true` turns it into an info line (the traffic stays unencrypted) and is what
  0.6.0 will require for that layout. A cluster outside the chart: [move to `raft_listen` with
  TLS](../guides/replication.md#moving-a-running-04-cluster) now.

### Security
- An empty or short `[web] session_secret_file` let anyone forge a web login, an administrator's included: now
  refused under 16 characters (found by Patrick).
- Web UI: changing **your own** password needs the current one. A wrong one counts as a failed login (lockout and
  throttling), and your other web sessions end after the change. Before, anyone holding a logged-in session could
  change the password and lock the owner out. An administrator's reset of someone else's password is unchanged,
  and is now recorded with who made it (by Carl; found by Franco and Louie).
- **Your own password needs the current one, on every path** (talaan-core 0.4.4, talaan-web 0.4.2; found by Franco
  and Louie). See the upgrade notes for LDAP Modify and SCIM.
- **Bind timing** no longer shows whether an account exists (talaan-core 0.4.4; found by Patrick).
- **Bounded password checks:** at most `min(CPUs, 4)` run at once (19 MiB each); 64 more wait up to 2 s; the rest
  get "busy" (LDAP 51, HTTP 429) (talaan-core 0.4.4; found by Patrick).
- **Search limits, opt-in** for everyone but the admin and `[limits] exempt` (talaan-core 0.4.4, talaan-ldap 0.4.1,
  talaan-api 0.4.1, talaan-scim 0.4.1; found by Patrick): off by default in 0.5.1, see the upgrade notes.
- **API gateways** (talaan-gateway 0.5.1; found by Patrick): a bare group name in a policy matched any group with
  that name, so a user who may create groups somewhere could pass with a look-alike. Policies now compare DNs; a
  bare name must name exactly one group. Gateways should authorize on the new `X-Talaan-Group-Dns` header
  ([guide](../guides/api-gateways.md)).
- **Late cluster members catch up** (talaan-raft 0.5.1; found by Patrick): a snapshot was refused by a 2 MB body
  limit, so a member that joined late never caught up. Now up to `[cluster] max_message_mib` (64 MiB), and the
  cluster secret is checked before any body is read.
- `[cluster] secret` is worth the admin password; the docs now say so, with how to
  [rotate it](../guides/replication.md#rotating-the-cluster-secret).

### Fixed
- The root DSE's `vendorVersion` is the server's version; it was talaan-core's (talaan-core 0.4.4, by Carl).
- `talaan compact` on a cluster member now says cluster compaction is planned for 0.7.0 (since moved to 0.8.0; later moved again: not in 0.8.0).
- README: the `ldapsearch` time-travel example base64-encodes the control value (`ldapsearch -e` decodes it).

### Added
- `cluster.legacy_raft_on_http_port`: acknowledges a cluster on the 0.4 layout (see the upgrade notes).
- `[limits]` `max_search_entries`, `max_paged_entries`, `search_time_limit_ms`, `exempt`, `max_concurrent_hashes`,
  `hash_wait_ms`, and `[cluster] max_message_mib` ([configuration](../guides/configuration.md#limits-051)).

## Helm chart 0.6.1 — 2026-12-01

Talaan 0.5.1 by default. Upgrade notes:

- **A cluster needs `cluster.raftPort`**: without it the render fails (Raft, with password hashes, forwarded
  passwords and the cluster secret, would go in plain HTTP on 8080). Set `cluster.raftPort` and
  `cluster.raftTlsSecret`, or `cluster.insecureRaft=true` for local tests. A release still on that layout:
  `cluster.legacyRaftOnHttpPort=true` for the upgrade, then [move](../guides/replication.md#moving-a-running-04-cluster).
- **`modules.web` with `replicaCount` > 1 needs `web.sessionSecretKey`**, or the render fails (each pod would sign
  logins with its own key).
- **NetworkPolicy is on for clusters**: a cluster release that relied on the old default gets one after the
  upgrade. It closes the Raft port to anything outside the release; HTTP and LDAP stay open until
  `networkPolicy.httpFrom` / `ldapFrom` are set. Keep it off with `networkPolicy.enabled=false` (a release that
  already sets it keeps it off). Single servers are unchanged.
- **`security.requireTlsForBind` is on with `ldaps.enabled`**: on such a release, clients that bind in plain LDAP
  fail until they use StartTLS or LDAPS. Keep the old behaviour with `security.requireTlsForBind=false`.
  `https.tlsSecret` alone leaves it off.
- **Memory limit 256Mi** (was 128Mi): about 35 MiB at rest plus 19 MiB per concurrent password check. In a cluster,
  a member installing a snapshot holds about three times it: with 4 checks at once, 256Mi fits an event log of up to
  about 40 MiB; give members 512Mi once it nears 64 MiB (`cluster.maxMessageMib`, [snapshots and
  memory](../guides/replication.md#snapshots-and-memory)).
- **`limits.*`** (`maxSearchEntries`, `maxPagedEntries`, `searchTimeLimitMs`: 0 = off, like the server;
  `exempt`, `maxConcurrentHashes`, `hashWaitMs`) and **`cluster.maxMessageMib`**: passed to the server for image
  >= 0.5.1.
- **`serviceMonitor.scheme`** (https when `https.tlsSecret` is set) and **`serviceMonitor.tlsConfig`**: a server that
  serves HTTPS can be scraped.

## v0.5.0 — 2026-11-30

### Added
- **Writes on any cluster member** (`[cluster] forward_writes`, on by default): a follower sends a write to the
  leader over the Raft port and returns its answer, for LDAP, SCIM, the HTTP API and the web UI. A client reads
  its own write back on the same member (the follower waits up to 2 s; `talaan_forwarded_writes_total{outcome}`
  counts the rare `stale` case, which still succeeded). With no reachable leader the answer is "no leader
  reachable" and nothing was written. If an answer is lost mid-request, the error says "may or may not have been
  applied", and the write is never retried. LAN clients behind `lanService` can now write too (talaan-raft 0.5.0,
  talaan-core 0.4.3, talaan-metrics 0.4.1; by Carl and Franco).
- **Raft on its own TLS port** (`[cluster] raft_listen`, `raft_tls_cert`/`raft_tls_key`, `raft_ca_file`; chart
  `cluster.raftPort`, `cluster.raftTlsSecret`): a cluster can serve HTTPS, and Raft (which carries password hashes
  and the cluster secret) is encrypted. A member whose certificate does not name its own Raft address refuses to
  start and names the missing host. `talaan cluster move` moves a running 0.4 cluster there in four steps
  ([how](../guides/replication.md#moving-a-running-04-cluster)).
- **Start a cluster from an existing server on Kubernetes:** `TALAAN_SEED_FROM`, chart `cluster.seedFrom`. It is
  ignored once the cluster exists ([how](../guides/replication.md#start-a-cluster-from-an-existing-server)).
- Web UI: each history line shows the directory's change number (`#42`), the same one time travel uses
  (talaan-web 0.4.1, by Carl).

### Changed
- `talaan compact` and `talaan restore` on a cluster member say what to do instead: restore into a single server,
  then start a new cluster from it. A compacted store can't seed a cluster.

### Deprecated
- Raft on the HTTP port (the 0.4 layout) still works, with a warning, but sends Raft in plain text. Move to
  `raft_listen`. From 0.6.0 it is refused unless `legacy_raft_on_http_port = true` (0.5.1).

### Libraries
- talaan-core 0.4.3 (additive): the write-forwarding port (`Directory::with_forwarder`, `apply_forwarded`,
  `Observer::forwarded_write`). talaan-raft 0.5.0: the TLS client, `/raft/forward`, `PUT /raft/members/{id}`, and
  membership changes run one at a time. talaan-metrics 0.4.1: `talaan_forwarded_writes_total`. talaan-web 0.4.1:
  the history's change numbers.

## Helm chart 0.6.0 — 2026-11-30

Talaan 0.5.0 by default. New values: `cluster.raftPort`, `raftTlsSecret` (default `https.tlsSecret`),
`raftCaKey`, `insecureRaft`, `moveRaftPort`, `forwardWrites`, `seedFrom`. `https.tlsSecret` now works with
`cluster.enabled` once Raft has its own port. The certificate must name `*.<release>-headless.<namespace>.svc`.
The Raft port is not on the ClusterIP Service. A single server renders exactly as with 0.5.2.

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
