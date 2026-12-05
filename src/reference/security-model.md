# Security model

What Talaan protects, whom it trusts, and how. Each point links to the page with the details.
To report a problem, see the [security policy](https://github.com/talaan-dev/.github/blob/main/SECURITY.md);
published fixes are in [Security advisories](security-advisories.md).

## Who can do what

| Who | Can |
|---|---|
| **The configured admin** (`admin_dn`) | everything. The **API token** acts as the admin (its changes are recorded as `cn=api`), and the **cluster secret** is worth the admin password too: whoever holds it can commit any change ([replication](../guides/replication.md#protect-the-raft-port)). Keep all three as carefully as the server |
| **Anyone with the host, the data directory or a backup** | everything: the log holds every entry and password hash ([backups](../guides/backup-restore.md)) |
| **Directory managers** (users the access rules let read and write every attribute) | read and change entries, and see the history and the admin views in the web UIs. From 0.6.0, **not** lock, unlock or disable accounts, or set `pwdReset` directly: that's the admin's alone (`[access] admin_only_account_state`, on by default) |
| **Other users** | what the [access rules](../guides/access-control.md) allow; by default, read the directory (never secrets) and change their own password with the current one |
| **Anyone else** | read the root DSE, the health checks (`/livez`, `/readyz`) and `/metrics`, and try to log in. Keep `/metrics` inside your network |

## Passwords

- Stored as **Argon2id** hashes, never returned by any read, and invisible to filters: a filter on
  `userPassword` matches nothing, for anyone ([access control](../guides/access-control.md)).
- New passwords must meet the [password rules](../guides/security.md#password-rules) on every path,
  the admin's resets included. Changing your own needs the current password.
- Password checks run a few at a time, within a memory budget, so a burst of logins or a
  hostile imported hash can't exhaust memory ([the hash cost](../guides/security.md#the-hash-cost-argon2id)).
- A reset can require a new password at the next sign-in (0.6.0). If the user's own entry can't be read from
  the store, the must-change refusal fails closed: operations that should wait for the change are refused (0.7.0).
- SSSD and other clients that send the Password Policy control are told `changeAfterReset` when the password
  must change, so SSSD 2.8.2 makes the user change it (0.7.0). A wrong password gets no control
  ([LDAP support](../reference/ldap-support.md#controls)).

## Logins and abuse

- **Lockout** per account and per client address after repeated failures
  ([login lockout](../guides/security.md#login-lockout)). A **disabled** account fails exactly like a
  wrong password. A locked account is refused even with the right password until the lock expires:
  as "busy" when this server counted the lock, and from 0.6.2 like a wrong password when the lock
  came from another member or a restart.
- A failed login runs at least one Argon2id check at the configured cost, so a missing or cheap stored hash
  doesn't answer faster than an ordinary one (0.6.2).
- An API gateway's decision cache honours a lock kept only in memory: it answers `429` while the lock lasts
  (0.6.3).
- **Rate limits, connection caps and search limits** bound what one client can make the server do
  ([throttling](../guides/security.md#throttling), [limits](../guides/configuration.md#limits-051)).
- Every login is counted by protocol, result and transport, with alerts for password spraying and
  for clients still sending passwords in clear text ([monitoring](../guides/monitoring.md)).

## On the network

- **TLS** with rustls: LDAPS, StartTLS and HTTPS. `[security] require_tls_for_bind` refuses
  password binds without it ([encryption](../guides/security.md#encryption)).
- **HSTS** when Talaan serves HTTPS itself (0.6.0).
- **Cluster members** talk Raft over TLS on their own port; plain-HTTP Raft is refused from 0.6.0.
  Keep that port inside your network ([replication](../guides/replication.md#protect-the-raft-port)).
- **Raft certificates are checked when the server starts** (0.7.0). A CA certificate, or one without
  `serverAuth` when `[cluster] raft_ca_file` is set, stops the server from starting. A certificate that doesn't
  verify against the member's `raft_ca_file` (expired, not yet valid, or issued by another CA) is logged as an
  error, and the server starts. From 0.7.1, a certificate without `serverAuth` stops the start even when it is
  also expired or not yet valid; the time error used to hide it. 0.6.3 only warned about a CA certificate
  ([upgrading to 0.7.0](../install/upgrading-to-0.7.0.md#raft-certificates-are-checked-at-start)).
- **Webhook deliveries are signed with a timestamp** (0.7.0). With a secret, `x-talaan-signature-256` is an
  HMAC-SHA256 over the timestamp and the raw body, so a receiver can refuse old deliveries. The older
  `x-talaan-signature` header is deprecated and still sent in 0.7.0
  ([webhooks](../guides/configuration.md#webhooks)).
- **API gateways** read the user's groups from `X-Talaan-Group-Dns`. From 0.7.0, `[gateway] group_dns_header`
  picks its form: `semicolon` (the default), `json` or `repeated` ([API gateways](../guides/api-gateways.md#the-group-dn-header-070)).
  From 0.7.1, the gateway refuses (403) a user or DN that a header can't carry (a control character or DEL), instead
  of answering 200 without that header. It always sends `X-Talaan-User`, `X-Talaan-Dn`, `X-Talaan-Groups` and
  `X-Talaan-Group-Dns`, so a proxy replaces a copy the client sent. A group name or DN that a header can't carry is
  left out on its own (the semicolon form used to drop the whole `X-Talaan-Group-Dns` header), and the JSON form
  escapes DEL.

## The web UIs

Same-origin only, with a signed `HttpOnly`, `SameSite=Strict` session cookie that lasts 8 hours and
ends when the password changes; a CSRF token on every change; a strict Content Security Policy; and
every request runs with the logged-in user's access rules
([how the modern UI is kept safe](../guides/choosing-a-web-ui.md#how-the-modern-ui-is-kept-safe),
[the classic UI](../guides/web-ui.md#security)).

## An audit trail by design

Every change is an event in an append-only log, with who made it and when. Nothing is overwritten,
so the history of any entry, and the directory as it was at any moment, can be read back
([time travel and history](../guides/time-travel.md)). For anyone but the admin, an entry's history leaves out a
change that touched only attributes the access rules hide from them (0.7.0). Additions, renames and deletions
are always listed ([upgrade notes](../install/upgrading-to-0.7.0.md#history-hides-changes-to-attributes-you-cant-read)).

## What you run

- Release binaries are listed in `SHA256SUMS`. The container image is distroless, runs as non-root
  (UID 65532), and carries a signature, an SBOM and build provenance ([container](../install/container.md)).
- The Helm chart runs the pod with a read-only root filesystem, and pins the modern UI's image by
  digest ([Kubernetes](../install/kubernetes.md)).
