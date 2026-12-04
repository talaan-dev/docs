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
- A reset can require a new password at the next sign-in (0.6.0).

## Logins and abuse

- **Lockout** per account and per client address after repeated failures
  ([login lockout](../guides/security.md#login-lockout)). A **disabled** account fails exactly like a
  wrong password. A locked account is refused even with the right password until the lock expires:
  as "busy" when this server counted the lock, and from 0.6.2 like a wrong password when the lock
  came from another member or a restart.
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

## The web UIs

Same-origin only, with a signed `HttpOnly`, `SameSite=Strict` session cookie that lasts 8 hours and
ends when the password changes; a CSRF token on every change; a strict Content Security Policy; and
every request runs with the logged-in user's access rules
([how the modern UI is kept safe](../guides/choosing-a-web-ui.md#how-the-modern-ui-is-kept-safe),
[the classic UI](../guides/web-ui.md#security)).

## An audit trail by design

Every change is an event in an append-only log, with who made it and when. Nothing is overwritten,
so the history of any entry, and the directory as it was at any moment, can be read back
([time travel and history](../guides/time-travel.md)).

## What you run

- Release binaries are listed in `SHA256SUMS`. The container image is distroless, runs as non-root
  (UID 65532), and carries a signature, an SBOM and build provenance ([container](../install/container.md)).
- The Helm chart runs the pod with a read-only root filesystem, and pins the modern UI's image by
  digest ([Kubernetes](../install/kubernetes.md)).
