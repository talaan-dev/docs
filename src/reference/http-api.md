# HTTP API and SCIM

All endpoints share one listener (default `:8080`).

## Authentication

| Header | Who you are |
|---|---|
| `Authorization: Bearer <api token>` | the admin, recorded as actor `cn=api` |
| `Authorization: Basic <base64(login:password)>` | a directory login: `admin`, a user's `uid`, or a full DN |

Without valid credentials you get `401` with a `WWW-Authenticate` header. Throttled
requests and locked logins get `429` with `Retry-After`; writes sent to a read replica get
`503`.

## Health and metrics (no login)

| Method and path | Returns |
|---|---|
| `GET /livez` | `200 ok` while the process runs |
| `GET /readyz` | `200 ready` when storage is readable, else `503` |
| `GET /metrics` | OpenMetrics text (module `metrics`) |

## Talaan API (module `api`)

Errors use [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) `application/problem+json`.

| Method and path | Query | Returns |
|---|---|---|
| `GET /api/v1/search` | `base` (default suffix), `scope` = `base`\|`one`\|`sub`\|`children`, `filter` (LDAP syntax), `attrs` (comma list, `*`, `+`), `asOf` (seq or RFC 3339) | `[{ "dn": "...", "attributes": { "cn": ["..."] } }]` |
| `GET /api/v1/history` | `dn` | the entry's events, oldest first |
| `GET /api/v1/events` | `after` (seq, default 0), `limit` (max 1000) | events after `after`, secrets removed; the admin and (from 0.5.2) directory managers, who may read and write everything |
| `GET /api/v1/backup` | `after`, `limit` | raw events **with password hashes**; admin only. The `X-Talaan-Head` header carries the newest sequence number (replicas use it to report lag) |

An event:

```json
{ "seq": 42, "at_ms": 1764411302114, "actor": "cn=admin,dc=example,dc=org",
  "dn": "uid=juan,ou=people,dc=example,dc=org", "kind": "modified",
  "entry": { "dn": "...", "attrs": { "mail": { "name": "mail", "values": ["juan@example.org"] } } } }
```

## SCIM 2.0 (module `scim`)

Base path `/scim/v2`. Content type `application/scim+json`. Errors follow RFC 7644 §3.12. Among
them, from 0.6.0: `400` with `scimType: tooMany` when a list goes past the
[search limits](../guides/configuration.md#limits-051), and `400` when a new password breaks the
[password rules](../guides/security.md#password-rules).

| Method and path | Does |
|---|---|
| `GET /ServiceProviderConfig`, `GET /ResourceTypes` | discovery |
| `GET /Users`, `GET /Groups` | list; `filter`, `startIndex`, `count` |
| `POST /Users`, `POST /Groups` | create (`201` with `Location`) |
| `GET /Users/{id}`, `GET /Groups/{id}` | read (`id` is the entry's `entryUUID`) |
| `PUT /Users/{id}`, `PUT /Groups/{id}` | replace (a new `userName` / `displayName` renames the entry) |
| `PATCH /Users/{id}`, `PATCH /Groups/{id}` | partial update (RFC 7644 §3.5.2), as Entra ID and Okta send it |
| `DELETE /Users/{id}`, `DELETE /Groups/{id}` | delete (`204`) |

Supported filters: `<attr> eq "<value>"`, joined with `and`, on `id`, `userName`,
`displayName`, `emails`/`emails.value`, `name.givenName`, `name.familyName` (Users) and `id`,
`displayName` (Groups).

### Mapping

| SCIM | LDAP |
|---|---|
| User `userName` | `uid` (and the DN: `uid=<userName>,ou=people,<suffix>`) |
| `name.givenName` / `name.familyName` | `givenName` / `sn` |
| `displayName` | `cn` |
| `emails[].value` | `mail` |
| `password` (write only) | `userPassword` (hashed) |
| `active` | `false` sets `pwdAccountLockedTime` (login disabled). With `[access] admin_only_account_state` (0.5.2 opt-in, default from 0.6.0) only the admin (or the API token) changes it; another caller gets 403 |
| `externalId`, `title`, `phoneNumbers` | `scimExternalId`, `title`, `telephoneNumber` |
| Group `displayName` | `cn` (DN `cn=<name>,ou=groups,<suffix>`) |
| Group `members[].value` | `member` (the user's DN) |
| `id` | `entryUUID` |

Not supported: bulk, sorting, ETags. Unmapped PATCH paths return `400 invalidPath`.
