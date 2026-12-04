# On Kubernetes (Helm)

<!-- e2e-page: needs=k8s -->

The chart is published as an OCI artifact: `oci://ghcr.io/talaan-dev/charts/talaan`
([source](https://github.com/talaan-dev/helm-charts)).

## 1. Create the secret

<!-- e2e: id=k8s-secret -->
```sh
kubectl create namespace talaan
kubectl -n talaan create secret generic talaan \
  --from-literal=admin-password='a-long-admin-passphrase' \
  --from-literal=api-token="$(openssl rand -hex 32)"
```

## 2. Install

<!-- e2e: id=k8s-install after=k8s-secret -->
```sh
helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
  --set suffix='dc=example\,dc=org'
kubectl -n talaan rollout status statefulset/talaan
```

This creates a StatefulSet with one replica and a 1 Gi volume, a Service (LDAP 389, HTTP
8080), and probes on `/livez` and `/readyz`. The pod runs as non-root with a read-only root
filesystem and no capabilities.

> **⚠️ Warning**
>
> Helm's `--set` splits values at commas: write `--set suffix='dc=example\,dc=org'`, or put
> `suffix` in a values file. The chart refuses to install a suffix that was split.

## 3. Connect

<!-- e2e: id=k8s-port-forward needs=skip:foreground-port-forward -->
```sh
kubectl -n talaan port-forward svc/talaan 3389:389 8080:8080
ldapwhoami -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W
```

## Monitoring with kube-prometheus-stack

One install gives you scraping, the [Grafana dashboard](../guides/monitoring.md) and alerts.
Set `release` to the name of your kube-prometheus-stack release:

<!-- e2e: id=k8s-monitoring needs=skip:needs-prometheus-operator -->
```sh
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} --reuse-values \
  --set serviceMonitor.enabled=true  --set serviceMonitor.labels.release=kps \
  --set prometheusRule.enabled=true  --set prometheusRule.labels.release=kps \
  --set grafanaDashboard.enabled=true
```

`--reuse-values` keeps the values of the chart the release runs now, so use it on a release already at
{{chart_version}}; to move to a newer chart, follow its upgrade notes or pass your values with `-f values.yaml`.

## Upgrading to chart 0.8.0: strict values

From chart 0.8.0, `helm install` and `helm upgrade` refuse a value the chart doesn't know, and name
it: a misspelt setting such as `password.minLenght` used to be ignored, so a security setting you
thought was on stayed off. Types and ranges are checked too; for example, `logFormat` must be
exactly `json` or `text`. Check your values file against the new chart before upgrading, and remove
or fix what it reports:

<!-- e2e: id=k8s-strict-values needs=skip:needs-values-file -->
```sh
helm template talaan oci://ghcr.io/talaan-dev/charts/talaan --version {{chart_version}} \
  -f my-values.yaml > /dev/null
```

Then upgrade with `-f my-values.yaml`, not `--reuse-values`, which carries over keys from the older
chart, and those fail too.

## Common values

| Value | Default | Meaning |
|---|---|---|
| `suffix` | `dc=example,dc=org` | base DN |
| `existingSecret` | `talaan` | secret with `admin-password` and optional `api-token` |
| `modules.api`, `.scim`, `.metrics`, `.webhooks`, `.otlp` | on, on, on, on, off | switch modules |
| `otlpEndpoint` | `http://otel-collector.observability:4318` | used when `modules.otlp` is on |
| `ldaps.enabled`, `ldaps.tlsSecret` | off | LDAPS with a `kubernetes.io/tls` secret (e.g. from cert-manager) |
| `persistence.size`, `.storageClass` | `1Gi` | data volume |
| `serviceMonitor.enabled`, `.labels` | off | Prometheus Operator scraping |
| `prometheusRule.enabled`, `.labels` | off | alert rules |
| `grafanaDashboard.enabled`, `.labels` | off, `grafana_dashboard: "1"` | dashboard for the Grafana sidecar |
| `webhooks` | `[]` | `- url: ...` with optional `secretKey` |
| `replicaCount` | `1` | more than 1: pod 0 is the primary, the rest are [read replicas](../guides/replication.md) (needs `api-token` in the secret) |
| `additionalSuffixes` | `[]` | more [naming contexts](../guides/multi-domain.md) |
| `security.*` | lockout on, TLS optional | [login protection](../guides/security.md) |
| `limits.*` | no rate limit | per-IP rate limit and connection caps |
| `acl.keepDefaultRules`, `acl.rules` | `true`, `[]` | [access rules](../guides/access-control.md) |

See all values with `helm show values oci://ghcr.io/talaan-dev/charts/talaan`.

> **ℹ️ Note**
>
> With `replicaCount` above 1 (and no `cluster.enabled`), pod 0 is the primary and the others are
> read replicas: send writes to the `talaan-primary` Service; reads and logins can use `talaan`.
> Failover is manual there, so protect the primary with [backups](../guides/backup-restore.md). For
> automatic failover, run a Raft cluster instead (`cluster.enabled`, an odd number of members: 3, 5
> or 7 is typical): see
> [replication](../guides/replication.md).
