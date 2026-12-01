# Modules

Talaan is built from small crates. The core is always there; everything else is a
**module** you can leave out at build time or switch off at run time.

| Module | Repository | Adds | Default |
|---|---|---|---|
| *(always)* | [talaan-core](https://github.com/talaan-dev/talaan-core), [talaan-store-redb](https://github.com/talaan-dev/talaan-store-redb), [talaan-ldap](https://github.com/talaan-dev/talaan-ldap) | the directory, its log, LDAP | on |
| `ldaps` | talaan-ldap (`tls`) | LDAPS with rustls | on |
| `api` | [talaan-api](https://github.com/talaan-dev/talaan-api) | `/api/v1`: search (and time travel), history, events, backup | on |
| `scim` | [talaan-scim](https://github.com/talaan-dev/talaan-scim) | `/scim/v2`: Users, Groups | on |
| `metrics` | [talaan-metrics](https://github.com/talaan-dev/talaan-metrics) | `/metrics` for Prometheus | on |
| `webhooks` | [talaan-webhook](https://github.com/talaan-dev/talaan-webhook) | signed CloudEvents webhooks | on |
| `otlp` | [talaan-otel](https://github.com/talaan-dev/talaan-otel) | OpenTelemetry traces | off |
| `replica` | [talaan-replica](https://github.com/talaan-dev/talaan-replica) | run as a [read replica](replication.md) (`replication.role`, not `[modules]`) | built in |
| `gateway` | [talaan-gateway](https://github.com/talaan-dev/talaan-gateway) | `/gateway/auth`: [forward auth for API gateways](api-gateways.md) (0.3.0) | built in, **off** |
| `web` | [talaan-web](https://github.com/talaan-dev/talaan-web) | `/ui`: the [web UI](web-ui.md) (0.4.0) | built in, **off** |
| `mcp` | [talaan-mcp](https://github.com/talaan-dev/talaan-mcp) | `/mcp`: the [MCP server](mcp.md) for AI assistants (0.4.0) | built in, **off** |
| `raft` | [talaan-raft](https://github.com/talaan-dev/talaan-raft) | a [Raft cluster](replication.md#a-cluster-with-automatic-failover-raft) (`[cluster]`, not `[modules]`) | built in |
| `legacy-hashes` | talaan-core | migrated password hashes ([migration](migration.md#passwords)) | built in |

Any HTTP module also brings `/livez` and `/readyz`.

## At run time

<!-- e2e: id=modules-enable needs=none after=config-init -->
```sh
talaan config enable monitoring metrics
talaan config enable monitoring otlp
talaan config disable scim
talaan config show
```

Edits keep the comments in your `talaan.toml`. Restart Talaan to apply.

## At build time

<!-- e2e: id=modules-build needs=skip:build-box -->
```sh
cargo build --release --no-default-features --features ldaps,metrics
docker build --build-arg FEATURES="ldaps,metrics" .
```

| Build | Binary size (0.5.0, linux x86_64) |
|---|---|
| everything (`talaan-linux-x86_64`) | 14.1 MiB |
| LDAP + LDAPS (`talaan-minimal-linux-x86_64`) | 7.7 MiB |
| LDAP only (no TLS) | not built for releases (3.6 MB on v0.2) |

If a module is switched on in the config but was not built in, Talaan warns at startup and
`config show` says *not compiled into this build*.

## Planned

`cluster` (automatic failover with Raft), `web` (a UI) and `mcp` (an MCP server). The CLI answers
*planned but not available yet* when you ask for them.
