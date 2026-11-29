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

[http]
listen = "0.0.0.0:8080"

[modules]
api = true
scim = true
metrics = true
webhooks = true
otlp = false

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
| `TALAAN_HTTP_LISTEN` | HTTP address |
| `TALAAN_WEBHOOK_URL`, `TALAAN_WEBHOOK_SECRET` | one webhook target |
| `TALAAN_LOG` | log filter: `info`, `debug`, `talaan=debug,warn` |
| `TALAAN_LOG_FORMAT` | `json` or `text` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` and other `OTEL_*` | OpenTelemetry export; setting the endpoint turns on `otlp` |
| `MIMALLOC_PURGE_DELAY=0` | return freed memory immediately: lower memory, some search speed lost |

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
