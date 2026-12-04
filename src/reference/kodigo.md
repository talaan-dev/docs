# Kodigo: the cheat sheet

*Kodigo (Filipino slang) — a cheat sheet you keep in your pocket for the exam.*

> *Kodigo* is what Filipino students call the little note hidden in your palm during an
> exam. Here it is allowed: every Talaan command on one page.

Examples use `dc=example,dc=org`, LDAP on `localhost:3389`, HTTP on `localhost:8080`, and
`$PW` for the admin password.

## Run

| Do this | Type this |
|---|---|
| Start the server | `talaan` or `talaan serve` |
| Start with a config file | `talaan -c /etc/talaan/talaan.toml` |
| Version | `talaan --version` |
| Help for any command | `talaan help backup` |

## Configure

| Do this | Type this |
|---|---|
| Write an example config | `talaan config init` |
| See the effective config | `talaan config show` |
| Turn on metrics | `talaan config enable monitoring metrics` |
| Turn on OpenTelemetry | `talaan config enable monitoring otlp` |
| Turn on webhooks | `talaan config enable monitoring webhooks` |
| Turn the API or SCIM on or off | `talaan config enable api` / `talaan config disable scim` |
| Turn on forward auth for API gateways (0.3.0) | `talaan config enable gateway` |
| More logs | `TALAAN_LOG=debug talaan` |

## Back up and restore

| Do this | Type this |
|---|---|
| Back up a running server | `talaan backup -o backup.jsonl --url http://localhost:8080 -u admin -p "$PW"` |
| Back up into a folder (timestamped file) | `talaan backup -o /backups/ --url ...` |
| Back up a stopped server | `talaan backup -o backup.jsonl` (with a saved login: add `--offline`) |
| Save a login for later commands (0.3.0) | `talaan login http://localhost:8080 -u admin -p "$PW"` · forget it: `talaan logout` |
| Drop history before a date (0.3.0, server stopped) | `talaan compact --before 2026-01-01T00:00:00Z --yes` |
| Restore everything | `TALAAN_DATA_DIR=/var/lib/talaan-new talaan restore --backup-file backup.jsonl` |
| Restore to a moment | `talaan restore --backup-file backup.jsonl --until 2026-11-29T09:59:00Z` |
| Restore to a log position | `talaan restore --backup-file backup.jsonl --until 4182` |

## LDAP

| Do this | Type this |
|---|---|
| Who am I? | `ldapwhoami -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW"` |
| What does the server support? | `ldapsearch -H ldap://localhost:3389 -x -b '' -s base` (no login needed) |
| Find a user | `ldapsearch -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW" -b dc=example,dc=org '(uid=juan)'` |
| Add from a file | `ldapadd -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW" -f users.ldif` |
| Change an attribute | `ldapmodify ... ` with `changetype: modify` / `replace: mail` |
| Rename / move | `ldapmodrdn -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW" -r uid=juan,ou=people,dc=example,dc=org uid=juan.dc` |
| Change your password | `ldappasswd -H ldap://localhost:3389 -D uid=juan,ou=people,dc=example,dc=org -W -A -S` |
| Reset someone's password (generated) | `ldappasswd -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW" uid=juan,ou=people,dc=example,dc=org` |
| Reset and ask for a new one at the next login (0.6.0) | as the admin, write `pwdReset: TRUE` together with the new `userPassword`, or tick the option in the web UI ([details](../install/upgrading-to-0.6.0.md)) |
| Use StartTLS | add `-ZZ` |
| Log in with a client certificate (0.3.0) | `LDAPTLS_CERT=me.crt LDAPTLS_KEY=me.key ldapwhoami -H ldaps://localhost:3636 -Y EXTERNAL` |
| Groups of a user | `ldapsearch ... '(uid=juan)' memberOf` |
| Page through results | add `-E pr=100/noprompt` |
| Delete | `ldapdelete -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW" uid=juan,ou=people,dc=example,dc=org` |
| Compare | `ldapcompare -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -w "$PW" uid=juan,ou=people,dc=example,dc=org sn:'Dela Cruz'` |
| **Search the past** | add `-e "2.25.203361157072571637504597907948600948491=$(printf %s 2026-11-29T10:00:00Z \| base64)"` |
| Show server-managed attributes | add `'+'` to the attribute list (`entryUUID`, `createTimestamp`, `modifiersName`, ...) |

## HTTP

| Do this | Type this |
|---|---|
| Alive? Ready? | `curl localhost:8080/livez`, `curl localhost:8080/readyz` |
| Metrics | `curl localhost:8080/metrics` |
| Search | `curl -u admin:"$PW" 'localhost:8080/api/v1/search?filter=(uid=juan)&attrs=cn,mail'` |
| **Search the past** | add `&asOf=2026-11-29T10:00:00Z` (or `&asOf=42`) |
| An entry's history | `curl -u admin:"$PW" 'localhost:8080/api/v1/history?dn=uid=juan,ou=people,dc=example,dc=org'` |
| Changes since 100 | `curl -u admin:"$PW" 'localhost:8080/api/v1/events?after=100'` |
| SCIM: list users | `curl -u admin:"$PW" localhost:8080/scim/v2/Users` |
| SCIM: deactivate a user | `curl -X PATCH -H "Authorization: Bearer $TALAAN_API_TOKEN" -H 'content-type: application/scim+json' -d '{"Operations":[{"op":"replace","path":"active","value":false}]}' localhost:8080/scim/v2/Users/<id>` |
| SCIM: find a user | `curl -u admin:"$PW" --get --data-urlencode 'filter=userName eq "juan"' localhost:8080/scim/v2/Users` |
| With the API token | `-H "Authorization: Bearer $TALAAN_API_TOKEN"` instead of `-u` |

## Replicas and limits

| Do this | Type this |
|---|---|
| Run a replica | `TALAAN_REPLICATION_ROLE=replica TALAAN_REPLICATION_PRIMARY_URL=http://primary:8080 TALAAN_REPLICATION_TOKEN=... talaan` |
| Is the replica up to date? | `curl -s localhost:8080/metrics \| grep replication_lag` |
| Rate-limit per address | `TALAAN_RATE_LIMIT=50 talaan` |
| Require TLS for passwords | `TALAAN_REQUIRE_TLS_FOR_BIND=true talaan` |
| Who is being throttled? | `curl -s localhost:8080/metrics \| grep throttled` |

## Kubernetes

| Do this | Type this |
|---|---|
| Install | `helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --set suffix='dc=example\,dc=org'` |
| All values | `helm show values oci://ghcr.io/talaan-dev/charts/talaan` |
| Reach it locally | `kubectl -n talaan port-forward svc/talaan 3389:389 8080:8080` |
| Logs | `kubectl -n talaan logs statefulset/talaan -f` |
| Three servers (1 primary, 2 replicas) | `--set replicaCount=3` |
| Add monitoring | `--set serviceMonitor.enabled=true --set prometheusRule.enabled=true --set grafanaDashboard.enabled=true` |

## Ports and paths

| What | Where |
|---|---|
| LDAP / LDAPS / HTTP | 3389 / 3636 / 8080 |
| Data | `/var/lib/talaan/talaan.redb` |
| Config | `/etc/talaan/talaan.toml` |
| Users / groups | `ou=people,<suffix>` / `ou=groups,<suffix>` |
| Admin | `cn=admin,<suffix>` (login name `admin` over HTTP) |
