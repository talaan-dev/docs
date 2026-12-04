# Architecture

## The big picture

```
   LDAP clients            SCIM / HTTP clients          Prometheus   OTel collector   webhook receivers
        │                          │                         ▲              ▲                ▲
        ▼                          ▼                         │              │                │
 ┌─────────────┐   ┌────────────────────────────┐   ┌────────────────┐ ┌──────────┐ ┌──────────────┐
 │ talaan-ldap │   │ talaan-api   talaan-scim    │   │ talaan-metrics │ │talaan-otel│ │talaan-webhook│
 └──────┬──────┘   └─────────────┬──────────────┘   └───────▲────────┘ └──────────┘ └──────▲───────┘
        │   inbound adapters     │                          │  outbound adapters (ports)   │
        ▼                        ▼                          │                              │
 ┌──────────────────────────────────────────────────────────┴──────────────────────────────┴──┐
 │ talaan-core      Directory use cases: bind, search, add, modify, delete, history, as-of     │
 │                  domain: DN, entry, filter, event, password  (no I/O, no protocols)         │
 └───────────────────────────────────────────┬─────────────────────────────────────────────────┘
                                             ▼  EntryStore port
                                   ┌───────────────────┐
                                   │ talaan-store-redb │  event log + current entries, one ACID transaction
                                   └───────────────────┘
```

The diagram shows the core path. The other adapters plug in the same way: the web UI (talaan-web),
MCP (talaan-mcp) and forward auth for API gateways (talaan-gateway) over HTTP, the PROXY protocol
(talaan-proxy) behind load balancers, and talaan-raft and talaan-replica to run more than one server.

Talaan follows **domain-driven design** with a **hexagonal** (ports and adapters) layout:

* **talaan-core** holds the rules and nothing else: no network, no disk, no protocol types.
  It defines *ports*, small interfaces the outside world plugs into: `EntryStore` (storage),
  `EventSink` (receives every change), `Observer` (receives measurements).
* **Adapters** translate between a protocol and the core. They depend on the core and never
  on each other.
* **talaan** (the binary) is the *composition root*: it reads the config, builds the adapters
  that are compiled in and switched on, and connects them.

## The log is the database

```
 change ──▶ Directory checks rules ──▶ one write transaction ─┬─▶ events:  seq → {time, actor, dn, kind, entry after}
                                                              ├─▶ entries: dn  → entry (current state)
                                                              ├─▶ index:   attr+value → dn, tree: subtree ranges
                                                              └─▶ hindex:  every value ever held (time travel)
                                    ──▶ EventSinks: metrics, webhooks
```

* Every change appends an **event** and updates the **current entry** in the same redb
  transaction, so the two can never disagree, even after a crash.
* Normal reads use the **attribute index** and the **subtree index**, so a search touches only
  the entries that can match. **Time-travel** reads use the **historical index**: they find the
  entries that ever held a value, then check each one's state at that point.
* **History** is the events for one DN. **Backup** is the events in order. **Restore** imports
  them, keeping their sequence numbers, times and actors.
* One writer at a time; any number of readers (redb uses copy-on-write B-trees, so reads never
  wait for writes).
* **Replicas** apply the primary's events in order with `import`, so their log, indexes and
  history are identical; a check of the newest event stops a replica whose log diverged. Since
  0.6.1 a replica drops values written under a protected attribute's numeric OID, so its log
  differs from the primary's for those events.
* A **Raft cluster** (talaan-raft) agrees on each write through a majority, and every member
  applies the same events.

## One repository per crate

| Repository | Role | Depends on |
|---|---|---|
| talaan-core | domain and use cases | — |
| talaan-store-redb | storage | core |
| talaan-ldap | LDAPv3 wire protocol (ldap3_proto, tokio, rustls) | core |
| talaan-api | HTTP API (axum) | core |
| talaan-scim | SCIM 2.0 (axum) | core |
| talaan-metrics | Prometheus metrics (prometheus-client) | core |
| talaan-webhook | CloudEvents webhooks (reqwest) | core |
| talaan-otel | OTLP traces (opentelemetry) | — |
| talaan-replica | follows a primary's log (reqwest) | core |
| talaan-raft | Raft cluster with automatic failover (openraft) | core |
| talaan-gateway | forward auth for API gateways (axum) | core |
| talaan-mcp | MCP server for AI assistants (axum) | core |
| talaan-web | the classic web UI, and the modern UI's API (axum) | core |
| talaan-proxy | PROXY protocol v1/v2 | — |
| talaan | CLI and wiring (clap, mimalloc) | all of the above, from crates.io |
| talaan-web-tailwind | the optional modern web UI: static files the server serves | — |
| talaan-migrate | a separate tool: move a directory in or out (ldap3) | core |
| talaan-e2e | end-to-end and load tests | — |
| helm-charts | Kubernetes packaging | — |

## Security design

* **Passwords:** Argon2id, with only a few password checks at once (`[limits]
  max_concurrent_hashes`, by default the CPUs, at most 4) within a memory budget the server checks
  at start, so a login flood cannot exhaust memory. Hashes never leave the server except to the other members and replicas of the same
  directory, and in admin-only backups.
* **Memory safety:** Rust throughout; TLS by rustls (no OpenSSL).
* **Least privilege:** distroless non-root image; read-only root filesystem and no
  capabilities in the Helm chart; a sandboxed dynamic user under systemd.
* **Supply chain:** images ship with an SPDX SBOM and SLSA provenance and are signed with
  Sigstore; dependencies are pinned in `Cargo.lock`; Dependabot runs on every code repository, and OpenSSF
  Scorecard on the server's.
