# Monitoring: dashboards and alerts

Talaan exposes Prometheus metrics at `GET /metrics` (OpenMetrics format, `metrics` module).
We ship a Grafana dashboard and alert rules that use them; every query in both has been
checked with `promtool` against a real Prometheus.

| File | What |
|---|---|
| [talaan-overview.json](https://github.com/talaan-dev/talaan/blob/main/deploy/monitoring/grafana/talaan-overview.json) | Grafana dashboard, 25 panels |
| [talaan-alerts.yaml](https://github.com/talaan-dev/talaan/blob/main/deploy/monitoring/prometheus/talaan-alerts.yaml) | 11 Prometheus alert rules |
| [talaan-spray-alerts.yaml](https://github.com/talaan-dev/talaan/blob/main/deploy/monitoring/prometheus/talaan-spray-alerts.yaml) | 3 login alert rules (`TalaanSlowPasswordSpray`, `TalaanIpLocked`, `TalaanPasswordChecksSkipped`); needs 0.6.0. Load it beside `talaan-alerts.yaml` |
| [talaan-transport-alerts.yaml](https://github.com/talaan-dev/talaan/blob/main/deploy/monitoring/prometheus/talaan-transport-alerts.yaml) | 1 opt-in info rule (`TalaanPlainLdapBinds`); needs 0.6.0. Load it while you move LDAP clients to TLS |

## The dashboard

| Row | Panels | Answers |
|---|---|---|
| **Overview** | throughput, error ratio, search p99, open connections, entries, log position | Is it healthy right now? |
| **Throughput** | operations/s by type; writes/s by kind | How busy is it? Who is writing? |
| **Latency** | p50/p95/p99 by operation; average by operation; search latency heatmap | Is it fast? Is it getting slower? |
| **Errors and security** | non-success results by code; failed binds; LDAP logins by transport (0.6.0) | What is failing? Is someone guessing passwords? Which clients still send passwords in clear text? |
| **Directory and integrations** | entries; connections; webhook deliveries | Is it growing? Are webhooks getting through? |
| **Protection** | throttled requests by reason; lockouts and rate-limited requests in the last hour | Are the limits and lockouts holding someone back? |
| **Replication (read replicas)** | replica lag; seconds since the last successful poll; log position, primary vs replicas | Are the replicas keeping up? |
| **Resources** | memory and CPU (Kubernetes, from cAdvisor) | Does it need more room? |

### Install it

**Kubernetes (kube-prometheus-stack)**

<!-- e2e: id=monitoring-helm needs=skip:needs-prometheus-operator -->
```sh
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} --reuse-values \
  --set serviceMonitor.enabled=true --set serviceMonitor.labels.release=kps \
  --set prometheusRule.enabled=true --set prometheusRule.labels.release=kps \
  --set grafanaDashboard.enabled=true
```
The Grafana sidecar loads the dashboard from a ConfigMap labelled `grafana_dashboard: "1"`.


**Any Grafana**

1. In Grafana: **Dashboards → New → Import**.
2. Upload `talaan-overview.json`.
3. Pick your Prometheus data source.

Prometheus needs a scrape job for Talaan:

```yaml
scrape_configs:
  - job_name: talaan
    static_configs:
      - targets: ["talaan.example.org:8080"]
rule_files:
  - /etc/prometheus/talaan-alerts.yaml
  - /etc/prometheus/talaan-spray-alerts.yaml   # 0.6.0 and later
  # - /etc/prometheus/talaan-transport-alerts.yaml   # opt-in, 0.6.0 and later
```


## The alerts

| Alert | Fires when | Severity |
|---|---|---|
| `TalaanDown` | Prometheus cannot scrape Talaan for 2 min | critical |
| `TalaanHighErrorRatio` | more than 5% of operations fail for 10 min | warning |
| `TalaanSlowSearches` | search p99 above 250 ms for 10 min | warning |
| `TalaanBindFailureSpike` | more than 1 failed login per second for 5 min. From 0.6.0 (chart 0.7.0) over any protocol (`talaan_logins_total`); before, LDAP binds only | warning |
| `TalaanWebhookDeliveryFailures` | webhooks fail or are dropped for 10 min | warning |
| `TalaanLoginLockouts` | more than 10 account or address lockouts in 15 min, for 5 min | warning |
| `TalaanSlowPasswordSpray` | failed logins across the whole release (all members together) above 1 per 10 s for 30 min: a slow guess, spread over members, that stays under the per-account lockout. It counts wrong API tokens too, so check `talaan_logins_total` by `protocol` first; needs 0.6.0 (chart 0.7.0) | warning |
| `TalaanIpLocked` | a client address was locked out after repeated failed logins (in the last 15 min); needs 0.6.0 (chart 0.7.0) | warning |
| `TalaanPasswordChecksSkipped` | a login hit a stored hash too costly to check, so that user can't log in (it looks like a wrong password to them); the server log names the account. Raise `[password] argon2_memory_kib` or `[limits] max_concurrent_hashes`, or reset that password. In the chart and in `talaan-spray-alerts.yaml`; needs 0.6.0 (chart 0.7.0) | warning |
| `TalaanPlainLdapBinds` | an LDAP client logged in with a clear-text password in the last hour: the evidence to clear before you set `[security] require_tls_for_bind`. Behind a balancer that terminates TLS, binds count as plain: check the network path before acting on it. Opt-in (file `talaan-transport-alerts.yaml`; chart: `alerts.plainLdapBinds.enabled`); needs 0.6.0 (chart 0.7.0) | info |
| `TalaanReplicaLagging` | a replica is more than 100 changes behind the primary for 10 min | warning |
| `TalaanReplicaStale` | a replica has had no successful poll of the primary for 2 min, for 5 min | critical |
| `TalaanPasswordCheckBusy` | password checks are turned away because every slot is in use (clients get LDAP `busy` (51) or HTTP 429), for 5 min; needs 0.5.1 | warning |
| `TalaanPasswordCheckTimeouts` | password checks time out while waiting for a slot, for 10 min; needs 0.5.1 | warning |
| `TalaanForwardedWritesFailing` | a cluster member cannot reach the leader for forwarded writes, for 5 min; needs 0.5.0 | warning |

The thresholds are starting points; tune them to your traffic. An alert that needs a newer
Talaan never fires on an older one: its metric is missing there.

**Known issue up to 0.6.1, fixed in 0.6.2:** after a start, a counter with labels appears only with
its first event, already at 1. `rate()` and `increase()` need two samples, so an alert built on them
misses that first event after a restart (failed logins, lockouts, skipped password checks, webhook
and forwarded-write failures), and dashboard panels on those series stay empty until then. 0.6.2
starts every known label set at 0; each LDAP error code still appears on its first occurrence.

## The metrics

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `talaan_ldap_paged_history_pages_total` | counter | | paged LDAP search pages read from history instead of the live index (0.8.0) |
| `talaan_ldap_operations_total` | counter | `op`, `result` | LDAP operations by type and result code. Requests refused because they carry a critical control the operation does not act on are counted under `op="refused"` (from 0.8.0, talaan-ldap 0.7.0) |
| `talaan_ldap_operation_duration_seconds` | histogram | `op` | time per operation (0.5 ms to 4 s buckets) |
| `talaan_ldap_connections` | gauge | | open LDAP connections |
| `talaan_directory_entries` | gauge | | entries in the directory |
| `talaan_log_head_sequence` | gauge | | sequence number of the newest change |
| `talaan_directory_events_total` | counter | `op` (added, modified, deleted) | committed changes, from every protocol |
| `talaan_webhook_deliveries_total` | counter | `outcome` (delivered, failed, dropped) | webhook results |
| `talaan_forwarded_writes_total` | counter | `outcome` (ok, stale, refused, unavailable) | writes a cluster follower sent to the leader (0.5). `stale`: done, but this member had not caught up within 2 s, so a read here right after may not show it yet |
| `talaan_logins_total` | counter | `protocol` (ldap, http, password_change, http_token), `result` (success, invalid_credentials, locked, busy, error), `transport` (plain, starttls, ldaps, tls) | every login with a password, counted once, whatever the path; `http_token` counts wrong API tokens only. `transport` shows how it reached Talaan's listener (`plain` means plain between the client, or a TLS-terminating balancer, and Talaan: read it together with your network path): `sum(increase(talaan_logins_total{protocol="ldap",transport="plain",result="success"}[1h]))` finds clients still binding in clear text before you set `[security] require_tls_for_bind` (0.6.0) |
| `talaan_throttled_total` | counter | `protocol`, `reason` (rate, account_locked, ip_locked, connections; hash_busy from 0.5.1) | requests refused to protect the server ([rate limits and lockout](security.md)) |
| `talaan_password_checks_in_flight` | gauge | | password checks (Argon2id, 19 MiB each by default) running now (0.5.1) |
| `talaan_password_checks_max` | gauge | | password checks that may run at once, `[limits] max_concurrent_hashes` (0.5.1) |
| `talaan_password_checks_skipped_total` | counter | `reason` (over_budget) | logins whose stored hash is too costly to check (more memory than the password checks are budgeted for, or over the caps: 1 GiB, t=10, p=16). They fail like a wrong password, and the server log names the account. Any increase means a user can't log in (0.6.0) |
| `talaan_password_upgrades_total` | counter | `outcome` (upgraded, busy, changed_meanwhile, failed) | a stored hash re-made at the user's next login: one from another directory, one made with a weaker Argon2 cost than `[password]` sets, or one that needs more memory than the server budgets. `busy`: the password-check queue was full, tried again next time (0.6.0) |
| `talaan_password_check_waits_total` | counter | | password checks that waited for a free slot (0.5.1) |
| `talaan_password_check_timeouts_total` | counter | | password checks that waited longer than `[limits] hash_wait_ms` for a slot (0.5.1) |
| `talaan_password_check_rejected_total` | counter | | password checks refused as busy at once, because the queue was full (0.5.1) |
| `talaan_replication_applied_sequence` | gauge | | last primary log position this replica applied |
| `talaan_replication_lag_events` | gauge | | changes this replica is behind the primary |
| `talaan_replication_last_success_timestamp_seconds` | gauge | | Unix time of this replica's last successful poll of the primary |
| `talaan_replication_errors_total` | counter | | failed polls of the primary |
| `talaan_raft_apply_seconds` | histogram | `kind` (events, compact) | time in the Raft apply critical section, lock wait included (0.8.0) |
| `talaan_raft_lock_wait_seconds` | histogram | `op` (apply, compact, build_final, install) | time waiting for the Raft state machine lock (0.8.0) |
| `talaan_raft_lock_hold_seconds` | histogram | `section` (compact, build_final, install_step) | time the Raft state machine lock was held (0.8.0) |
| `talaan_raft_snapshot_build_seconds` | histogram | | time to build one Raft snapshot, lock waits included (0.8.0) |
| `talaan_raft_snapshot_body_bytes` | histogram | | size of each Raft snapshot body built (0.8.0) |

The Raft histograms are present, at 0, whenever the metrics module is on. Only a cluster member records observations,
because they come from talaan-raft's observer. The seconds histograms use buckets from 1 ms to 60 s; the body-size
histogram uses buckets from 4 KiB to 1 GiB, each four times the one before.

Useful queries:

```promql
# operations per second
sum by (op) (rate(talaan_ldap_operations_total[5m]))
# p99 search latency
histogram_quantile(0.99, sum by (le) (rate(talaan_ldap_operation_duration_seconds_bucket{op="search"}[5m])))
# failed logins per second, by protocol (0.6.0)
sum by (protocol) (rate(talaan_logins_total{result="invalid_credentials"}[5m]))
# failed LDAP binds per second (before 0.6.0)
sum(rate(talaan_ldap_operations_total{op="bind",result="InvalidCredentials"}[5m]))
# share of forwarded writes a follower could not show right away (cluster)
sum(rate(talaan_forwarded_writes_total{outcome="stale"}[5m])) / sum(rate(talaan_forwarded_writes_total{outcome=~"ok|stale"}[5m]))
```

## Traces and logs

* **Traces:** enable the `otlp` module and set `OTEL_EXPORTER_OTLP_ENDPOINT`; spans go to any
  OpenTelemetry collector (Tempo, Jaeger, Honeycomb, ...).
* **Logs:** JSON lines on stdout by default (`TALAAN_LOG_FORMAT=text` for humans), ready for
  Loki, Elasticsearch or `journalctl`.
* **Health:** `GET /livez` (process up) and `GET /readyz` (storage readable).
