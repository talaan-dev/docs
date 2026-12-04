# Welcome to Talaan

*A lightweight LDAP directory that remembers everything.*

**Talaan** (Tagalog: *a register, a record book*) is an LDAPv3 directory server for
users, groups and logins, written in Rust. Like a good *talaan*, it never forgets: every
change is kept, so you can ask the directory what it looked like at any moment, see who
changed an entry and when, and restore it to any point in time.

<!-- e2e: id=readme-docker-run needs=skip:starts-the-image-itself -->
```sh
docker run -p 3389:3389 -p 8080:8080 -e TALAAN_ADMIN_PASSWORD='a-long-admin-passphrase' ghcr.io/talaan-dev/talaan
```

## At a glance

| | |
|---|---|
| **Speaks** | LDAPv3 (read and write), LDAPS, StartTLS, SCIM 2.0, an HTTP API |
| **Remembers** | every change, with who made it and when |
| **Weighs** | one 15 MiB binary (7.8 MiB with LDAP and LDAPS only); about 30 MiB of memory at idle |
| **Scales** | ~17,000 searches/s on a busy 2-core host, the same at 10,000 users; read replicas, Raft clusters |
| **Works with** | Keycloak, Entra ID / Okta (SCIM), Grafana, Gitea, SSSD, ... |
| **Runs on** | a Linux host with systemd, any container runtime, Kubernetes |
| **Reports to** | Prometheus and Grafana, OpenTelemetry, webhooks (CloudEvents) |
| **License** | Apache-2.0 |

## Where to go next

* New here? Read [why we built Talaan](about/vision.md) and [how it compares with other LDAP servers](about/what-makes-us-different.md).
* Want to run it? Pick [a host](install/host.md), [a container](install/container.md) or [Kubernetes](install/kubernetes.md).
* Already running? Keep the [Kodigo cheat sheet](reference/kodigo.md) open.
* Words you don't know? Look them up in the [Talahuluganan](reference/talahuluganan.md).

> **⚠️ Warning**
>
> Talaan is at **{{talaan_version}}**: it works and is tested, but it is young. Read
> [where we are now](about/where-we-are.md) before you put your company's logins on it.
