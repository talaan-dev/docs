# Replication: more than one server

Since v0.2 Talaan runs as **one primary and any number of read replicas**.

```
                 writes                       reads (LDAP, HTTP, SCIM)
   clients ────────────────▶ primary ◀──────── clients
                               │ change log
                 ┌─────────────┼──────────────┐
                 ▼             ▼              ▼
             replica 1     replica 2      replica N   ◀── reads
```

* The **primary** is the only server that accepts changes.
* Each **replica** copies the primary's change log, event by event, and serves reads:
  searches, logins (binds), compare, history and time travel.
* A **write sent to a replica** gets an LDAP *referral* (result code 10) naming the primary,
  or `503` over HTTP. Most LDAP clients follow referrals automatically.

## Why it works so simply

The change log *is* Talaan's database. A replica that applies the primary's log in the same
order ends up with exactly the same data, including the history, so time travel on a replica
gives the same answers as on the primary.

Before applying anything, a replica checks that its newest event equals the primary's event
at the same position. If the logs ever differ (for example, a replica pointed at the wrong
primary), it **stops** and logs why, instead of serving wrong data.

## Set it up

### On Kubernetes

Set `replicaCount`. Pod 0 becomes the primary and the other pods become replicas; the chart
wires them together. The secret needs an `api-token`, which replicas use to read the
primary's log.

```sh
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --reuse-values --set replicaCount=3
```

The chart creates three Services:

| Service | Points at | Use for |
|---|---|---|
| `talaan` | all pods | reads and logins (load balanced) |
| `talaan-primary` | pod 0 | writes (admin tools, Keycloak in writable mode, SCIM) |
| `talaan-headless` | each pod by name | replication traffic |

### Anywhere else

On the replica, in `talaan.toml`:

```toml
[replication]
role = "replica"
primary_url = "http://primary.example.org:8080"        # the primary's HTTP address
primary_ldap_url = "ldap://primary.example.org:3389"   # sent to clients as the referral
token_file = "/etc/talaan/primary-api-token"            # the primary's api_token
poll_interval_ms = 1000
```

Start the replica with an **empty data directory**. It copies the whole log, then follows new
changes, polling once a second when idle and continuously while catching up.

`role = "auto"` makes a server a replica unless its host name ends in `-0`; that is how the
Helm chart works.

## Watch it

| Metric | Meaning |
|---|---|
| `talaan_replication_lag_events` | changes the replica is behind; should be 0 |
| `talaan_replication_last_success_timestamp_seconds` | last time it reached the primary |
| `talaan_replication_applied_sequence` | the log position it has applied |
| `talaan_replication_errors_total` | failed polls |

The Grafana dashboard has a *Replication* row, and the alerts `TalaanReplicaLagging` and
`TalaanReplicaStale` fire when a replica falls behind or loses the primary.

## When the primary fails

v0.2 has **no automatic failover**. To promote a replica by hand:

1. Make sure the old primary is stopped, so there are never two primaries.
2. On the replica with the highest `talaan_replication_applied_sequence`, set
   `replication.role = "primary"` and restart it. It keeps its data and history.
3. Point the other replicas (`primary_url`) and your write clients at the new primary.

Changes the old primary accepted but no replica had copied yet are lost. With the default
1-second poll that is at most about a second of writes. Restore them from a recent
[backup](backup-restore.md) of the old primary, if its disk survived, by comparing logs.

## Limits, and what comes next

| Limit in v0.2 | Plan |
|---|---|
| Failover is manual | v0.3: Raft consensus among voting servers, automatic leader election, no lost writes |
| Replicas poll (up to `poll_interval_ms` behind) | v0.3: streaming replication |
| Lockout and rate-limit counters are per server | v0.3: shared through the replicated log |
| Webhooks fire only on the primary | by design: each change is announced once |
