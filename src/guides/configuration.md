# Configuration

Talaan reads a TOML file, then lets `TALAAN_*` environment variables override it.
The file is found at `--config`, `TALAAN_CONFIG`, or `./talaan.toml`.

<!-- e2e: id=config-init needs=none fresh -->
```sh
talaan config init        # write an example talaan.toml
talaan config show        # print the effective settings, without secrets
```

## The file

```toml
suffix = "dc=example,dc=org"
data_dir = "/var/lib/talaan"
# admin_dn = "cn=admin,dc=example,dc=org"   # default: cn=admin,<suffix>
admin_password_file = "/etc/talaan/admin-password"
# api_token_file = "/etc/talaan/api-token"
log_format = "json"                         # json | text

[ldap]
listen = "0.0.0.0:3389"
# ldaps_listen = "0.0.0.0:3636"
# tls_cert = "/etc/talaan/tls.crt"
# tls_key = "/etc/talaan/tls.key"
# client_ca = "/etc/talaan/client-ca.crt"    # 0.3.0: accept client certificates (SASL EXTERNAL)
# paging_key_file = "/etc/talaan/paging.key" # 0.8.0 (new): signs paged-results cookies; required in cluster mode, the same file on every member

[http]
listen = "0.0.0.0:8080"
# tls_cert = "/etc/talaan/http.crt"          # 0.4.0: HTTPS on this port (web UI, API, SCIM)
# tls_key = "/etc/talaan/http.key"
# hsts_max_age = 31536000                    # 0.6.0: Strict-Transport-Security over HTTPS, seconds; 0 = off
# hsts_include_subdomains = false            # 0.6.0
# hsts_preload = false                       # 0.6.0: needs include_subdomains and a max-age of a year or more

[modules]
api = true
scim = true
metrics = true
webhooks = true
otlp = false
gateway = false                              # 0.3.0: /gateway/auth for API gateways
web = false                                  # 0.4.0: web UI at /ui
mcp = false                                  # 0.4.0: MCP server at /mcp

# [web]
# session_secret_file = "/etc/talaan/web-session.key"   # the same on every server; 32+ characters (0.5.1: under 16 refused); 0.8.0: (`mode & 0o027 == 0`, e.g. 0400/0600/0440), not the paging key
# secure_cookie = true                       # default: on when this server serves HTTPS
# ui = "classic"                             # 0.6.0: "classic" (the default) or "tailwind", the modern UI
# assets_dir = "/srv/talaan-ui"              # 0.6.0, with ui = "tailwind": its built files; mount read-only

# [mcp]
# allow_writes = false

# [proxy]                                    # 0.4.0: PROXY protocol from TCP load balancers
# trusted = ["10.0.0.0/8"]                   # every connection from these MUST send the header
# listeners = ["ldap"]                       # add "http" only on a port no probe or member uses
# header_timeout = "5s"                      # how long a balancer may take to send the header (security guide)

# [gateway]
# cache_ttl = "30s"
# trusted_proxies = ["10.42.0.0/16"]
# change_password_url = "https://id.example.org/ui/change-password"   # 0.6.0: a 303 there for must-change users (unset: 403)
# allow_pending_password_change = false      # 0.6.0: true lets must-change users through
# group_dns_header = "semicolon"             # 0.7.0: or "json" / "repeated" (the X-Talaan-Group-Dns form)

# [schema]
# enforce = true                             # 0.3.0: required attributes and value syntax
# nested_groups = false                      # 0.4.0: memberOf and access rules follow groups in groups

# More naming contexts (see "Several domains")
# additional_suffixes = ["dc=branch,dc=example,dc=org"]

# [index]
# attributes = ["uid", "cn", "mail", ...]      # default: Talaan's list of common attributes

[security]
require_tls_for_bind = false
account_lockout_failures = 5
account_lockout_seconds = 300
ip_lockout_failures = 20
ip_lockout_seconds = 900
failure_window_seconds = 300

[limits]
requests_per_second_per_ip = 0               # 0 = unlimited
burst = 0
max_connections = 4096
max_connections_per_ip = 0
max_search_entries = 0                       # 0.5.1: per search, for anyone but the admin and `exempt`; 0 = off (recommended: 5000)
max_paged_entries = 0                        # 0.5.1: a paged search in all, exempt ones included from 0.8.0 (recommended: 50000)
search_time_limit_ms = 0                     # 0.5.1: also bounds an as-of read's history replay from 0.8.0 (recommended: 10000)
exempt = []                                  # 0.5.1: DNs or groups, e.g. ["cn=sync-accounts,ou=groups,dc=example,dc=org"]; from 0.8.0 not for paged searches (earlier releases exempted them)
max_concurrent_hashes = 0                    # 0.5.1: password checks at once; 0 = the CPUs, at most 4
hash_wait_ms = 2000                          # 0.5.1: then "busy" (LDAP 51, HTTP 429)

[replication]
role = "primary"                             # primary | replica | auto
# primary_url = "http://primary:8080"
# primary_ldap_url = "ldap://primary:3389"   # the referral a replica gives for writes (replication guide)
# token_file = "/etc/talaan/primary-api-token"
# long_poll_seconds = 25                     # 0.3.0: streaming; 0 = poll every poll_interval_ms

# [cluster]                                  # 0.3.0: a Raft cluster with automatic failover
# id = 1                                     # never reused; default: the pod ordinal + 1
# secret_file = "/etc/talaan/cluster-secret" # the same on every member, 32+ characters; worth the admin password
# auth = "secret"                            # 0.8.0: "secret" (default), "both" or "certs" (certificate mode)
# snapshot_every = 10000
# join = false                               # true: a member added later (`talaan cluster add`)
# raft_listen = "0.0.0.0:7946"               # 0.5.0: Raft on its own port, over TLS
# raft_tls_cert = "/etc/talaan/raft.crt"     # 0.5.0: default http.tls_cert; must name this member's raft_url host
# raft_tls_key = "/etc/talaan/raft.key"
# raft_ca_file = "/etc/talaan/raft-ca.crt"   # 0.5.0: the CA members verify each other against
# raft_on_http_port = false                  # 0.5.0: only while moving a cluster to raft_listen
# insecure_raft = false                      # 0.5.0: raft_listen without TLS, local tests only
# max_message_mib = 64                       # 0.5.1: the largest Raft message (a snapshot); ~3x in memory
# legacy_raft_on_http_port = false           # 0.5.1: keep Raft on the plain HTTP port (0.4 layout); 0.6.0 requires it for that layout
# forward_writes = true                      # 0.5.0: a follower sends writes to the leader (false: referral/503)
# ordinal_ids_file = "/etc/talaan/cluster-ids/cluster-ids.toml"   # 0.4.2: replacements
# [cluster.ordinal_ids]                      # 0.4.0: pod ordinal -> new id for a replacement
# "0" = 7
# [cluster.members]                          # the founding members, the same list on every member
# 1 = { raft_url = "https://t-0.t-headless.ns.svc:7946", ldap_url = "ldap://t-0.t-headless.ns.svc:3389", api_url = "https://t-0.t-headless.ns.svc:8080" }

# [password]                                # 0.6.0: rules for new passwords, and the hash cost
# min_length = 8                             # characters, not bytes
# max_length = 1024                         # at least 8 and min_length
# require_classes = 0                        # of lowercase, uppercase, digits, other (0 to 4)
# forbid_uid = false                         # true: may not contain the user's uid, cn or mail name
# argon2_memory_kib = 19456                  # stronger only: at least these three, at most 1 GiB / 10 / 16
# argon2_iterations = 2
# argon2_parallelism = 1
# enforce_must_change = true                 # pwdReset: TRUE means "change your password first"; false: an ordinary attribute
# must_change_after_reset = false            # true: every password someone else sets asks for a change

[access]
keep_default_rules = true
admin_only_account_state = false             # 0.5.2: true = only the admin (or the API token) locks, unlocks or
                                             # disables accounts, whatever the rules say (0.6.0 default: true).
                                             # Set it the same on every cluster member.

# [[acl]]
# subtree = "ou=people,dc=example,dc=org"
# who = "group:cn=helpdesk,ou=groups,dc=example,dc=org"
# allow = ["read", "write"]
# attributes = ["telephoneNumber"]

# [[webhooks]]
# url = "https://hooks.example.org/talaan"
# secret = "change-me"
```

## Environment variables

| Variable | Setting |
|---|---|
| `TALAAN_CONFIG` | config file path |
| `TALAAN_SUFFIX` | `suffix` |
| `TALAAN_DATA_DIR` | `data_dir`; overrides the file |
| `TALAAN_DEFAULT_DATA_DIR` | 0.6.0: `data_dir` when neither `TALAAN_DATA_DIR` nor the file sets one (the image and the systemd unit set `/var/lib/talaan`); otherwise `./data` |
| `TALAAN_ADMIN_DN` | `admin_dn` |
| `TALAAN_ADMIN_PASSWORD` / `_FILE` | admin password, at least 12 characters |
| `TALAAN_API_TOKEN` / `_FILE` | Bearer token for the API and SCIM, at least 32 characters |
| `TALAAN_LDAP_LISTEN`, `TALAAN_LDAPS_LISTEN` | LDAP and LDAPS addresses |
| `TALAAN_TLS_CERT`, `TALAAN_TLS_KEY` | PEM certificate chain and key for LDAPS |
| `TALAAN_CLIENT_CA` | `ldap.client_ca`: CA that signs client certificates (SASL EXTERNAL) |
| `TALAAN_HTTP_LISTEN` | HTTP address |
| `TALAAN_HTTP_HSTS_MAX_AGE` | 0.6.0: `http.hsts_max_age`, seconds (default one year; `0` turns HSTS off) |
| `TALAAN_WEBHOOK_URL`, `TALAAN_WEBHOOK_SECRET` | one webhook target |
| `TALAAN_WEB_UI`, `TALAAN_WEB_ASSETS_DIR` | `web.ui` (`classic` or `tailwind`; anything else is refused) and `web.assets_dir` (0.6.0) |
| `TALAAN_LOG` | log filter: `info`, `debug`, `talaan=debug,warn` |
| `TALAAN_LOG_FORMAT` | `json` or `text` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` and other `OTEL_*` | OpenTelemetry export; setting the endpoint turns on `otlp` |
| `TALAAN_ADDITIONAL_SUFFIXES` | `additional_suffixes`, separated by `;` |
| `TALAAN_REQUIRE_TLS_FOR_BIND` | `security.require_tls_for_bind` (`true`/`false`) |
| `TALAAN_RATE_LIMIT` | `limits.requests_per_second_per_ip` |
| `TALAAN_MAX_CONNECTIONS_PER_IP` | `limits.max_connections_per_ip` |
| `TALAAN_REPLICATION_ROLE`, `_PRIMARY_URL`, `_PRIMARY_LDAP_URL`, `_TOKEN`, `_TOKEN_FILE` | `[replication]` |
| `TALAAN_SEED_FROM` | like `talaan serve --seed-from` (0.5.0), but only the founder of a cluster with no Raft state yet acts on it; ignored (logged) everywhere else, so it is safe to leave set |
| `MIMALLOC_PURGE_DELAY=0` | return freed memory immediately: lower memory, some search speed lost |

See [Security](security.md), [Access control](access-control.md),
[Replication](replication.md), [API gateways](api-gateways.md) and
[LDAP support](../reference/ldap-support.md#schema-030) for what the sections do.

## Cluster: Raft on its own port (0.5.0)

With `raft_listen`, members talk Raft on their own port, over TLS, so the HTTP port can serve
HTTPS. Without it, Raft runs in plain HTTP on the HTTP port as in 0.4. That layout still works and
warns at start, but it is deprecated: it is refused from 0.6.0 unless
`legacy_raft_on_http_port = true`. Clusters outside the chart get no other protection: move to
`raft_listen` with TLS now ([how](replication.md#moving-a-running-04-cluster)).

| Setting | Meaning |
|---|---|
| `auth` (0.8.0) | `"secret"` (default): the cluster secret authorises Raft and membership. `"both"` or `"certs"`: certificate mode; the Raft listener is TLS only, membership changes are refused there, and joins are refused at start. See [0.8.0 upgrade notes](../install/upgrading-to-0.8.0.md#certificate-mode-and-member-pins) |
| `raft_listen` | address of the Raft port, e.g. `0.0.0.0:7946`. Members only: no PROXY protocol, no rate limits; the cluster secret is the Bearer token |
| `raft_tls_cert`, `raft_tls_key` | PEM certificate and key it serves. Default: `[http] tls_cert`/`tls_key`. Separate so a running cluster can move to TLS before its HTTP port turns HTTPS |
| `raft_ca_file` | CA (PEM, may hold several) that members' certificates must chain to. Unset: the public web roots |
| `raft_on_http_port` | serve Raft on the HTTP port too, only while [moving a running cluster](replication.md) |
| `insecure_raft` | `raft_listen` without TLS, for local tests: Raft carries directory data, password hashes and the cluster secret, so it warns at start |
| `max_message_mib` | 0.5.1: the largest Raft message a member accepts, in MiB: 1 to 4096 (default 64). A snapshot is the whole event log in one message, held about three times in memory while installed; a larger one is refused and the leader logs an error naming this setting ([snapshots and memory](replication.md#snapshots-and-memory)) |
| `legacy_raft_on_http_port` | 0.5.1: acknowledges a cluster still on the 0.4 layout (no `raft_listen`, plain HTTP) and silences its start-up warning. 0.6.0 refuses that layout without it. Not combinable with `raft_listen` (use `raft_on_http_port` while moving) |
| `forward_writes` | default `true`: a write that reaches a follower is sent to the leader over the Raft port and answered from there; the follower waits up to 2 s until it has the write, so a read back from it shows it (if not, the write still succeeded and `talaan_forwarded_writes_total{outcome="stale"}` counts it). `false`: a referral (LDAP) or `503` (HTTP), as in 0.4 |

Rules checked at start:

- Every founding member's `raft_url` matches its port: `https://` on `raft_listen` (`http://`
  only with `insecure_raft`), never `http://` on an HTTPS HTTP port, and not the HTTP port once a
  move is done.
- The certificate must name this member's own `raft_url` host. Otherwise every peer would fail the
  handshake, so Talaan refuses to start and names the missing host. On Kubernetes that means the
  headless name of every pod: with cert-manager, `dnsNames: ["*.<release>-headless.<namespace>.svc"]`.
- `talaan cluster ...` talks to the member's own `raft_url` and trusts `raft_ca_file`.

Not checked at start: a `raft_url` host must resolve first to the address the member's
`raft_listen` is bound to. Otherwise each new connection waits out the client's IPv6/IPv4 fallback
(about 300 ms) before it reaches the listener, and vote requests time out, so elections can keep
failing. A common case is `localhost` resolving to `::1` first (as on Windows) while `raft_listen`
is `127.0.0.1:7946`. Bind `raft_listen` to the address the name resolves to first, or use a name
that resolves only to the listening address.

## Limits (0.5.1)

| Setting | Meaning |
|---|---|
| `max_search_entries` | entries one search returns to anyone but the admin and `exempt`; 0 = unlimited, the default in 0.5.x (0.6.0 turns it on). Recommended: 5000. Past it, LDAP answers with the first ones and `sizeLimitExceeded`; the HTTP API returns the entries found with the header `X-Talaan-Search-Limit: size`; a SCIM list is refused with `400` `tooMany` (RFC 7644), so a provisioning tool never syncs a partial directory |
| `max_paged_entries` | the same for a paged search (and SCIM lists). From 0.8.0 it applies to every paged search, including one by an `exempt` principal. A SCIM list over it gets `400` (`scimType: tooMany`); narrow the filter. Recommended: 50000 |
| `search_time_limit_ms` | how long one search may run. Recommended: 10000. Past it, LDAP answers with what was found and `timeLimitExceeded` (HTTP: `X-Talaan-Search-Limit: time`). From 0.8.0 it also bounds the history replay of an [as-of](time-travel.md) search, and it applies to every paged search, including one by an `exempt` principal |
| `exempt` | DNs, and groups whose members, the search limits don't apply to: sync accounts such as Keycloak, Authentik or SSSD enumerating users. Limits only: access rules still apply, so keep an exempt group admin-managed. Each must be a DN, or the server refuses to start. From 0.8.0, exempt principals are still limited on paged searches (`max_paged_entries`, `search_time_limit_ms`); unpaged searches are unchanged |
| `max_concurrent_hashes` | password checks (Argon2id, 19 MiB each) running at once; 0 = the CPUs, at most 4. Size memory as about 35 MiB plus 19 MiB times this |
| `hash_wait_ms` | how long a check waits for a free slot (default 2000); up to 64 wait, the rest and those that time out get "busy" (LDAP 51, HTTP 429) |

## Paged results key (0.8.0)

| Setting | Meaning |
|---|---|
| `[ldap] paging_key_file` | new in 0.8.0. A file holding the key (at least 32 bytes) that signs the cookies of [paged LDAP searches](../reference/ldap-support.md#paged-results). Required in cluster mode, and the same file on every member. Unset on a single server: a random key per process, so paged searches end at a restart. On Unix the file must be not readable by other users and not writable by its group (`mode & 0o027 == 0`: for example 0400, 0600, or 0440, which a Kubernetes `fsGroup` mount gives), at most 4 KiB, and is read once at start. The key is not derived from the cluster secret, and is never logged |

## Password rules (0.6.0)

Explained, with examples, in [Security: password rules](security.md#password-rules).

| Setting | Meaning |
|---|---|
| `min_length` | the shortest new password, in characters (not bytes); default 8, at least 1 |
| `max_length` | the longest, in characters; default 1024, at least 8 and at least `min_length`. Longer would only cost hashing time |
| `require_classes` | how many of the 4 classes a new password needs: lowercase `a-z`, uppercase `A-Z`, digits `0-9`, other (anything else); 0 to 4, default 0 |
| `forbid_uid` | `true`: a new password may not contain any of the entry's `uid` or `cn` values or a `mail` local part (3 characters or more, any case); default `false` |
| `argon2_memory_kib` | memory per password hash and check, in KiB; default and floor 19456 (19 MiB), at most 1048576 (1 GiB). Talaan refuses to start when this times `max_concurrent_hashes` (when 0: the CPUs, at most 4), plus 64 MiB, is more than the memory limit of its container or systemd unit (`MemoryMax=`) |
| `argon2_iterations` | default and floor 2, at most 10 |
| `argon2_parallelism` | default and floor 1, at most 16 |
| `enforce_must_change` | default `true`: an entry with `pwdReset: TRUE` may sign in, but must change its password before anything else (LDAP error 53 until then). `false` keeps `pwdReset` an ordinary attribute, as up to 0.5.x |
| `must_change_after_reset` | default `false`. `true`: every password someone other than the user sets in plain text (resets, LDAP and SCIM provisioning) asks for a change at the next sign-in; hashes the admin imports (a migration) aren't marked. With `enforce_must_change = false`, the server refuses to start |

The rules apply to every new plain-text password, the admin's included; hashes the admin imports
are exempt. A cost below the floor or above the cap stops the server from starting. Raising it
re-makes each user's hash at their next login.

## Secrets

Prefer files over variables: `admin_password_file` / `TALAAN_ADMIN_PASSWORD_FILE` and
`api_token_file` / `TALAAN_API_TOKEN_FILE`. Kubernetes secrets, Docker secrets and systemd
`LoadCredential` all hand secrets over as files. Talaan refuses to start with an admin
password under 12 characters or an API token under 32.

- **`[web] session_secret_file`** signs web logins. It is read as bytes and trimmed. From 0.5.1,
  a key under 16 characters (empty included) refuses to start, and 16 to 31 characters log a
  warning; 0.6.0 refuses keys under 32. Use `openssl rand -base64 48`. Unset: a random key per
  start (single server only: logins end at restart). From 0.8.0 the file must be
  not readable by other users and not writable by its group (`mode & 0o027 == 0`: for example 0400, 0600, or 0440, which a Kubernetes `fsGroup` mount gives) and at most 4 KiB, or the start is refused. It must also hold a different key from
  `[ldap] paging_key_file`: startup refuses identical keys.
- **`[cluster] secret_file`** is worth the admin password: whoever holds it can commit any change
  through Raft. Keep it in a secret store, give it only to members, and
  [rotate it](replication.md#rotating-the-cluster-secret) if it may have leaked. Per-member
  certificates replacing it are planned (being designed).

## Webhooks

Each change is POSTed as a [CloudEvents 1.0](https://cloudevents.io) JSON event:

```json
{
  "specversion": "1.0", "type": "talaan.entry.modified", "source": "talaan://talaan-0",
  "id": "42-1795947302114", "time": "2026-11-29T10:15:02.114Z", "subject": "uid=juan,ou=people,dc=example,dc=org",
  "talaanseq": 42,
  "data": { "seq": 42, "actor": "cn=admin,dc=example,dc=org", "dn": "...", "entry": { "...": "..." } }
}
```

Every delivery carries an `X-Talaan-Timestamp` header (HTTP header names are not case-sensitive). With a
`secret`, each request also carries `X-Talaan-Signature-256: t=<unix seconds>,v1=<hex>` (from 0.7.0). The `v1`
value is the HMAC-SHA256, keyed with the secret, of `<t>.` followed by the raw request body. Check it before
trusting the event:

1. Require both headers; refuse a delivery without `X-Talaan-Signature-256`, and don't fall back to the old header.
2. `X-Talaan-Signature-256` has exactly one `t=` and one `v1=`; `t` must be digits and equal `X-Talaan-Timestamp`.
3. Refuse a `t` more than 300 seconds from your clock (the recommended tolerance; keep clocks in sync with NTP).
4. Compute the HMAC over `<t>.` and the raw body, as received (not re-serialized JSON), and compare its lowercase hex
   with `v1` in constant time.
5. Ignore an event `id` you have already processed: within the tolerance, a captured delivery still verifies. The
   `id` is stable for a change: a retry gets a new `t` and the same `id`.

Rust receivers can use `talaan_webhook::verify`; the
[talaan-webhook README](https://github.com/talaan-dev/talaan-webhook#verifying-deliveries) has a Python version.

Each delivery gets up to 4 attempts, with backoff; to never miss a change, also read the
[change feed](time-travel.md).

The older `X-Talaan-Signature: sha256=<hex>` header is deprecated. It is the HMAC-SHA256 of the body only, with no
timestamp, so a captured delivery can be sent again. It is still sent, unchanged, in 0.7.0, and a later release will
remove it. Move receivers to `X-Talaan-Signature-256` now ([upgrading to 0.7.0](../install/upgrading-to-0.7.0.md)).
