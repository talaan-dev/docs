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
poll_interval_ms = 1000                                # retry pause after an error
long_poll_seconds = 25                                 # 0.3.0: wait on the primary for changes
```

Start the replica with an **empty data directory**. It copies the whole log, then follows new
changes. From 0.3.0 it **streams**: each request waits on the primary (up to
`long_poll_seconds`) and returns the moment a change is written, so a replica is usually a few
milliseconds behind instead of up to `poll_interval_ms`. Set `long_poll_seconds = 0` to poll
like 0.2 did.

**Failed logins on a replica** are sent to the primary (`POST /api/v1/bind-failures`), and the
lock it writes reaches every server through the log, so an account locked on one server is
locked on all of them. A replica also counts failures itself, so lockout still works while the
primary is down.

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

0.2 and 0.3.0 have **no automatic failover** yet (Raft is being built; see below). To promote a replica by hand:

1. Make sure the old primary is stopped, so there are never two primaries.
2. On the replica with the highest `talaan_replication_applied_sequence`, set
   `replication.role = "primary"` and restart it. It keeps its data and history.
3. Point the other replicas (`primary_url`) and your write clients at the new primary.

Changes the old primary accepted but no replica had copied yet are lost. With streaming (0.3.0)
that is usually a few milliseconds of writes; with 0.2's 1-second poll, up to about a second. Restore them from a recent
[backup](backup-restore.md) of the old primary, if its disk survived, by comparing logs.

## Limits, and what comes next

| Limit | Status |
|---|---|
| Failover is manual | **In progress**: Raft consensus (talaan-raft). A prototype elects a leader, survives the leader's loss and brings a restarted member back to an identical log; the network transport and `talaan cluster` commands come next |
| Replicas poll (up to `poll_interval_ms` behind) | **Fixed in 0.3.0**: streaming (long-poll) |
| Lockout counters are per server | **Fixed in 0.3.0** for accounts: a lock applies on every server. Per-address locks and rate limits stay per server on purpose: each protects the server it runs on. Limit a whole cluster at your load balancer or [API gateway](api-gateways.md) |
| Webhooks fire only on the primary | by design: each change is announced once |
