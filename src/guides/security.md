# Security: TLS, login protection, throttling

## Encryption

| Option | How |
|---|---|
| **LDAPS** (TLS from the first byte, port 3636) | set `ldap.tls_cert`, `ldap.tls_key`, `ldap.ldaps_listen` |
| **StartTLS** (upgrade a plain connection, port 3389) | available whenever `tls_cert` and `tls_key` are set; `ldapsearch -ZZ ...` |
| **Require TLS for passwords** | `security.require_tls_for_bind = true`: password binds on plain connections get `confidentialityRequired` (13) |

TLS uses rustls (no OpenSSL). Certificates are PEM files; on Kubernetes use a
`kubernetes.io/tls` secret, for example from cert-manager.

## Ways to log in

| Method | Notes |
|---|---|
| Simple bind (DN + password) | the standard; use TLS |
| **SASL PLAIN** (RFC 4616) | over TLS only; the login may be a DN (`dn:uid=...`), `u:name`, or a plain name |
| HTTP Basic | `admin`, a `uid`, or a full DN |
| HTTP Bearer | the API token; acts as the admin |

Passwords are stored as Argon2id hashes, verified at most one per CPU at a time so that a
flood of logins cannot exhaust memory.

**Disabled accounts** (`pwdAccountLockedTime` set, or `active: false` over SCIM) cannot log
in; they fail exactly like a wrong password, so attackers cannot tell them apart.

## Login lockout

Repeated failed logins lock the account, and separately the client address:

```toml
[security]
account_lockout_failures = 5     # failures within the window that lock an account (0 = off)
account_lockout_seconds = 300
ip_lockout_failures = 20         # failures from one address, across accounts (0 = off)
ip_lockout_seconds = 900
failure_window_seconds = 300
```

While locked, logins are refused with `busy` (51) over LDAP and `429` with `Retry-After`
over HTTP, even with the right password. A successful login clears the account's count.

> **⚠️ Warning**
>
> Account lockout lets anyone who knows a user name lock that user out for a few minutes.
> Keep `account_lockout_seconds` short; the per-address lock stops password spraying without
> that side effect.

## Throttling

```toml
[limits]
requests_per_second_per_ip = 50   # LDAP operations and HTTP requests together (0 = off)
burst = 100                       # short bursts above the rate (default: twice the rate)
max_connections = 4096            # open LDAP connections in total (0 = unlimited)
max_connections_per_ip = 64       # per client address (0 = unlimited)
```

Over the rate, LDAP operations get `busy` (51) and HTTP requests get `429 Too Many Requests`
with `Retry-After`. Over a connection cap, the connection receives a *Notice of Disconnection*
and is closed.

Everything refused is counted in `talaan_throttled_total{protocol,reason}` and shown in the
dashboard's *Protection* row; `TalaanLoginLockouts` alerts on a wave of lockouts.

> **ℹ️ Note**
>
> Behind a load balancer or proxy, every client may appear to come from the proxy's address.
> Raise or disable the per-address limits there, or let the proxy rate-limit instead.
> Counters are kept per server; with replicas, each server counts its own traffic.
