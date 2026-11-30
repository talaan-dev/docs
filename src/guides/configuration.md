# Configuration

Talaan reads a TOML file, then lets `TALAAN_*` environment variables override it.
The file is found at `--config`, `TALAAN_CONFIG`, or `./talaan.toml`.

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

[http]
listen = "0.0.0.0:8080"
# tls_cert = "/etc/talaan/http.crt"          # 0.4.0: HTTPS on this port (web UI, API, SCIM)
# tls_key = "/etc/talaan/http.key"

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
# session_secret_file = "/etc/talaan/web-session.key"   # the same on every server
# secure_cookie = true                       # default: on when this server serves HTTPS

# [mcp]
# allow_writes = false

# [proxy]                                    # 0.4.0: PROXY protocol from TCP load balancers
# trusted = ["10.0.0.0/8"]                   # every connection from these MUST send the header
# listeners = ["ldap"]                       # add "http" only on a port no probe or member uses

# [gateway]
# cache_ttl = "30s"
# trusted_proxies = ["10.42.0.0/16"]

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

[replication]
role = "primary"                             # primary | replica | auto
# primary_url = "http://primary:8080"
# token_file = "/etc/talaan/primary-api-token"
# long_poll_seconds = 25                     # 0.3.0: streaming; 0 = poll every poll_interval_ms

[access]
keep_default_rules = true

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
| `TALAAN_DATA_DIR` | `data_dir` |
| `TALAAN_ADMIN_DN` | `admin_dn` |
| `TALAAN_ADMIN_PASSWORD` / `_FILE` | admin password, at least 12 characters |
| `TALAAN_API_TOKEN` / `_FILE` | Bearer token for the API and SCIM, at least 32 characters |
| `TALAAN_LDAP_LISTEN`, `TALAAN_LDAPS_LISTEN` | LDAP and LDAPS addresses |
| `TALAAN_TLS_CERT`, `TALAAN_TLS_KEY` | PEM certificate chain and key for LDAPS |
| `TALAAN_CLIENT_CA` | `ldap.client_ca`: CA that signs client certificates (SASL EXTERNAL) |
| `TALAAN_HTTP_LISTEN` | HTTP address |
| `TALAAN_WEBHOOK_URL`, `TALAAN_WEBHOOK_SECRET` | one webhook target |
| `TALAAN_LOG` | log filter: `info`, `debug`, `talaan=debug,warn` |
| `TALAAN_LOG_FORMAT` | `json` or `text` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` and other `OTEL_*` | OpenTelemetry export; setting the endpoint turns on `otlp` |
| `TALAAN_ADDITIONAL_SUFFIXES` | `additional_suffixes`, separated by `;` |
| `TALAAN_REQUIRE_TLS_FOR_BIND` | `security.require_tls_for_bind` (`true`/`false`) |
| `TALAAN_RATE_LIMIT` | `limits.requests_per_second_per_ip` |
| `TALAAN_MAX_CONNECTIONS_PER_IP` | `limits.max_connections_per_ip` |
| `TALAAN_REPLICATION_ROLE`, `_PRIMARY_URL`, `_PRIMARY_LDAP_URL`, `_TOKEN`, `_TOKEN_FILE` | `[replication]` |
| `MIMALLOC_PURGE_DELAY=0` | return freed memory immediately: lower memory, some search speed lost |

See [Security](security.md), [Access control](access-control.md),
[Replication](replication.md), [API gateways](api-gateways.md) and
[LDAP support](../reference/ldap-support.md#schema-030) for what the sections do.

## Secrets

Prefer files over variables: `admin_password_file` / `TALAAN_ADMIN_PASSWORD_FILE` and
`api_token_file` / `TALAAN_API_TOKEN_FILE`. Kubernetes secrets, Docker secrets and systemd
`LoadCredential` all hand secrets over as files. Talaan refuses to start with an admin
password under 12 characters or an API token under 32.

## Webhooks

Each change is POSTed as a [CloudEvents 1.0](https://cloudevents.io) JSON event:

```json
{
  "specversion": "1.0", "type": "talaan.entry.modified", "source": "talaan://talaan-0",
  "id": "5f0c...", "time": "2026-11-29T10:15:02.114Z", "subject": "uid=juan,ou=people,dc=example,dc=org",
  "talaanseq": 42,
  "data": { "seq": 42, "actor": "cn=admin,dc=example,dc=org", "dn": "...", "entry": { "...": "..." } }
}
```

With a `secret`, each request carries `X-Talaan-Signature: sha256=<hex>`, the HMAC-SHA256 of
the body. Check it before trusting the event. Each delivery gets up to 4 attempts, with backoff;
to never miss a change, also read the [change feed](time-travel.md).
