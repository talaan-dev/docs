# Monitoring: dashboards and alerts

Talaan exposes Prometheus metrics at `GET /metrics` (OpenMetrics format, `metrics` module).
We ship a Grafana dashboard and alert rules that use them; every query in both has been
checked with `promtool` against a real Prometheus.

| File | What |
|---|---|
| [talaan-overview.json](https://github.com/talaan-dev/talaan/blob/main/deploy/monitoring/grafana/talaan-overview.json) | Grafana dashboard, 24 panels |
| [talaan-alerts.yaml](https://github.com/talaan-dev/talaan/blob/main/deploy/monitoring/prometheus/talaan-alerts.yaml) | 5 Prometheus alert rules |

## The dashboard

| Row | Panels | Answers |
|---|---|---|
| **Overview** | throughput, error ratio, search p99, open connections, entries, log position | Is it healthy right now? |
| **Throughput** | operations/s by type; writes/s by kind | How busy is it? Who is writing? |
| **Latency** | p50/p95/p99 by operation; average by operation; search latency heatmap | Is it fast? Is it getting slower? |
| **Errors and security** | non-success results by code; failed binds | What is failing? Is someone guessing passwords? |
| **Directory and integrations** | entries; connections; webhook deliveries | Is it growing? Are webhooks getting through? |
| **Resources** | memory and CPU (Kubernetes, from cAdvisor) | Does it need more room? |

### Install it

**Kubernetes (kube-prometheus-stack)**

```sh
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan --reuse-values \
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
```


## The alerts

| Alert | Fires when | Severity |
|---|---|---|
| `TalaanDown` | Prometheus cannot scrape Talaan for 2 min | critical |
| `TalaanHighErrorRatio` | more than 5% of operations fail for 10 min | warning |
| `TalaanSlowSearches` | search p99 above 250 ms for 10 min | warning |
| `TalaanBindFailureSpike` | more than 1 failed bind per second for 5 min | warning |
| `TalaanWebhookDeliveryFailures` | webhooks fail or are dropped for 10 min | warning |

The thresholds are starting points; tune them to your traffic.

## The metrics

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `talaan_ldap_operations_total` | counter | `op`, `result` | LDAP operations by type and result code |
| `talaan_ldap_operation_duration_seconds` | histogram | `op` | time per operation (0.5 ms to 4 s buckets) |
| `talaan_ldap_connections` | gauge | | open LDAP connections |
| `talaan_directory_entries` | gauge | | entries in the directory |
| `talaan_log_head_sequence` | gauge | | sequence number of the newest change |
| `talaan_directory_events_total` | counter | `op` (added, modified, deleted) | committed changes, from every protocol |
| `talaan_webhook_deliveries_total` | counter | `outcome` (delivered, failed, dropped) | webhook results |
| `talaan_forwarded_writes_total` | counter | `outcome` (ok, stale, refused, unavailable) | writes a cluster follower sent to the leader (0.5). `stale`: done, but this member had not caught up within 2 s, so a read here right after may not show it yet |

Useful queries:

```promql
# operations per second
sum by (op) (rate(talaan_ldap_operations_total[5m]))
# p99 search latency
histogram_quantile(0.99, sum by (le) (rate(talaan_ldap_operation_duration_seconds_bucket{op="search"}[5m])))
# failed logins per second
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
