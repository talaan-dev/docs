# What makes Talaan different

## The short version

Other directories store **the present**. Talaan stores **every change**, and lets you use
that history from ordinary LDAP and HTTP clients.

## Side by side

| | Talaan | OpenLDAP / 389 DS | lldap | Kanidm |
|---|---|---|---|---|
| Search the directory **as of a past time**, from any LDAP client | yes | no | no | no |
| Per-entry change history (who, when, what) | built in | add-on (accesslog, retro changelog) | no | not exposed |
| Point-in-time restore from the change log | yes | no | no | no |
| LDAP writes with arbitrary attributes | yes | yes | partial (users, groups) | no (LDAP is read-only) |
| SCIM and LDAP served from one store | yes | no | no | yes (LDAP read-only) |
| Memory-safe implementation | Rust | C | Rust | Rust |
| Pick features at build time | yes (Cargo features) | modules | no | no |
| Read replicas | yes (log shipping) | yes (syncrepl, multi-master) | no | yes |

*Based on the projects' public documentation as of November 2026. If we got something
wrong, please [open an issue](https://github.com/talaan-dev/docs/issues).*

## The four ideas behind it

### 1. The log is the database

Every change is appended to a log, and the current entries are a projection of that log,
both written in one transaction. Nothing is overwritten. From that one design choice come
time travel, history and point-in-time restore, without extra components.

### 2. Time travel through a standard LDAP control

LDAP lets a client attach a *control* to a request. Talaan defines one, the **as-of control**
(`2.25.203361157072571637504597907948600948491`). Attach it to any search with a log position
or a time, and the server answers from the directory as it was then. Existing tools like
`ldapsearch` can send it today, without any plugin.

### 3. Many small pieces

Talaan is nine small crates in nine repositories: a pure core and one adapter per protocol
or integration. You build only what you need. The LDAP-only server is a few megabytes and has
no HTTP stack at all.

### 4. Standards everywhere

LDAPv3, SCIM 2.0, OpenMetrics, OpenTelemetry, CloudEvents, RFC 9457 problem details, OCI
images with SBOM and provenance, Sigstore signatures, Helm. Nothing proprietary to learn.
