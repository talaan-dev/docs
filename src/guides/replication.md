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

## A cluster with automatic failover (Raft)

> **New in 0.3.0.** Built by [talaan-raft](https://github.com/talaan-dev/talaan-raft).

In a cluster, every server is an equal **member**. The members elect a **leader** among
themselves. The leader takes the writes, and a write counts only when a majority of the members
has stored it. If the leader dies, the others elect a new one within about a second. No write
that was acknowledged is lost, and nobody promotes anything by hand.

| | Primary + replicas | Raft cluster |
|---|---|---|
| Who writes | the primary you chose | the elected leader |
| When the writer dies | [promote a replica by hand](#when-the-primary-fails) | a new leader within about a second |
| Writes lost when the writer dies | the last few milliseconds | none that were acknowledged |
| Servers | 1 + any number | 3 or 5 (odd, so a majority survives a loss) |
| Survives losing | the replicas, not the primary (for writes) | any 1 of 3, or 2 of 5 |

### On Kubernetes

```sh
kubectl -n talaan create secret generic talaan \
  --from-literal=admin-password='...' \
  --from-literal=api-token="$(openssl rand -hex 32)" \
  --from-literal=cluster-secret="$(openssl rand -hex 32)"
helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan \
  --set cluster.enabled=true --set replicaCount=3
```

The pods find each other through the headless Service, form the cluster and elect a leader on
their own: only `talaan-0` (member 1) forms it, and brings in the others. Members prefer
different nodes, and a PodDisruptionBudget lets Kubernetes drain only one at a time. Check it:

```sh
kubectl -n talaan exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster status
```

**Scaling** changes the member list but not the cluster by itself:

- **Up**: raise `replicaCount` (all pods restart one by one with the new list), then add each
  new pod. Pod `talaan-3` is member 4:

  ```sh
  kubectl -n talaan exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster add 4 \
    --raft-url http://talaan-3.talaan-headless.talaan.svc:8080 \
    --ldap-url ldap://talaan-3.talaan-headless.talaan.svc:3389 \
    --api-url  http://talaan-3.talaan-headless.talaan.svc:8080
  ```

- **Down**: `cluster remove <id>` for each member that goes, **then** lower `replicaCount`.

Keep an odd number of voters (3 or 5).

Writes through the `talaan` Service land on any member, usually a follower. LDAP clients get
a referral to the leader (use clients that follow referrals); HTTP and SCIM writes get `503`
and must be sent to the leader. See the known issues.

### Anywhere else

Every member gets the same `[cluster.members]` list, and its own `id`:

```toml
api_token_file = "/etc/talaan/api-token"          # the same on every member

[cluster]
id = 1                                             # unique; never reuse an id
secret_file = "/etc/talaan/cluster-secret"         # the same on every member, 32+ characters

[cluster.members]
1 = { raft_url = "http://ldap1.example.org:8080", ldap_url = "ldap://ldap1.example.org:3389", api_url = "http://ldap1.example.org:8080" }
2 = { raft_url = "http://ldap2.example.org:8080", ldap_url = "ldap://ldap2.example.org:3389", api_url = "http://ldap2.example.org:8080" }
3 = { raft_url = "http://ldap3.example.org:8080", ldap_url = "ldap://ldap3.example.org:3389", api_url = "http://ldap3.example.org:8080" }
```

Start all members with **empty data directories**. Then check:

```sh
talaan cluster status
# member 1 is Follower; leader 3; term 1; applied 4
# voters: [1, 2, 3]
```

Members talk to each other over their HTTP port (`/raft/*`), authenticated by the cluster
secret. Put that port on a private network or behind TLS.

### What clients see

- **Reads** work on every member.
- **Writes** on a member that is not the leader get a **referral** to the leader over LDAP
  (result 10); over HTTP and SCIM they get `503`. Clients that follow referrals just work. Others should send writes to the
  leader; see the known issues below.
- **Failed logins** on any member count towards a lockout on all of them.
- **Webhooks** are sent by the leader only. After a leader change the new leader sends the
  last 1,000 changes again, so a change is delivered **at least once** and sometimes twice.
  Drop duplicates by the CloudEvent `id`, which is the same every time for the same change.

### Change the members

```sh
talaan cluster add 4 --raft-url http://ldap4:8080 --ldap-url ldap://ldap4:3389 --api-url http://ldap4:8080
talaan cluster add 5 ... --learner      # a read-only member that never votes
talaan cluster remove 2
```

Start the new member first, with `join = true` and no members list, so it waits to be added
instead of forming a cluster of its own:

```toml
[cluster]
id = 4
secret_file = "/etc/talaan/cluster-secret"
join = true
```

It copies the whole directory, then gets a vote. Run `cluster add` on any member: a follower
passes it to the leader.

> **⚠️ Warning**
>
> **Never bring back a removed id with empty data**: give it a new id. A member with an old
> id and no memory of its votes can help elect two leaders. See
> [A member lost its data](#a-member-lost-its-data).

### A member lost its data

If a member's volume is gone, it comes back empty under its old id. Talaan protects the
cluster where it can:

- **The founder** (member 1, `talaan-0` on Kubernetes) refuses to start when its Raft state is
  new but the others have a cluster: *"it lost its data. Give it a new id"*.
- **Any other member** is copied again by the leader and rejoins. That is safe once it has
  caught up; the narrow risk is a vote cast while it had no memory of its earlier vote.

**If `talaan-0` (the founder) lost its volume on Kubernetes**, where the id comes from the
pod's ordinal:

1. Leave `talaan-0` refusing to start. While it crash-loops it is out of the Service, which is
   what you want.
2. On a healthy member, remove it: `kubectl exec talaan-1 -- talaan --config
   /etc/talaan/talaan.toml cluster remove 1`.
3. Give pod 0 a new id that no member has ever used, e.g. 7 (0.4.0):

   ```sh
   helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --reuse-values \
     --set-json 'cluster.ordinalIds={"0":7}'
   ```

   If `talaan-0` is still crash-looping on the old revision, `kubectl -n talaan delete pod talaan-0`
   so it comes back on the new one. It then waits to be added instead of refusing.
4. On a healthy member, add it under the new id. It copies the directory, then votes:

   ```sh
   kubectl -n talaan exec talaan-1 -- talaan --config /etc/talaan/talaan.toml cluster add 7 \
     --raft-url http://talaan-0.talaan-headless.talaan.svc:8080 \
     --ldap-url ldap://talaan-0.talaan-headless.talaan.svc:3389 \
     --api-url  http://talaan-0.talaan-headless.talaan.svc:8080
   ```

> **ℹ️ Note**
>
> Changing `cluster.ordinalIds` changes the configuration, so the upgrade also restarts the other
> members one at a time. With member 1 removed there are only two voters, so while each restarts
> there is no majority: **writes pause** until that pod is ready again; reads continue. Measured
> on a 3-member cluster: the longest pause was 8 seconds (21 seconds without writes in total), and
> 201 seconds from `helm upgrade` until the new member voted. Do it in a quiet moment. (From 0.4.2,
> only the replaced pod restarts.)

> **⚠️ Warning**
>
> **Do not restore an old snapshot of a member's volume.** A member back from an old snapshot
> has forgotten the votes it cast since then (the same risk as a wiped one), and it can serve
> stale data through the Service. Volume snapshots are for disaster recovery of the **whole**
> cluster, not for one member.

Keep volumes on `Retain` (the chart's default) so this stays rare.

### Raft on its own port

> **New in 0.5.0.**

Up to 0.4, members talk Raft on the HTTP port (8080), next to the API and the web UI. That is
why a cluster cannot serve HTTPS itself: the members would then have to speak TLS to each
other. From 0.5, Raft can have a port of its own:

```toml
[cluster]
raft_listen = "0.0.0.0:7946"     # plain HTTP, members only (cluster secret as Bearer token)

[cluster.members]
1 = { raft_url = "http://t1:7946", ldap_url = "ldap://t1:3389", api_url = "https://t1:8080" }
# ...
```

The HTTP port then no longer answers `/raft/*`, so it may serve HTTPS (`[http] tls_cert`). The
Raft port never speaks TLS or the PROXY protocol and has no rate limits: keep it inside your
network (next section). `talaan cluster ...` talks to `raft_listen`.

With Helm (image 0.5.0 or later), a **new** cluster just sets the port:

```sh
helm install talaan talaan/talaan --set cluster.enabled=true --set replicaCount=3 \
  --set cluster.raftPort=7946 --set https.tlsSecret=talaan-https ...
```

`cluster.enabled` with `https.tlsSecret` is refused without `cluster.raftPort`.

#### Moving a running cluster to its own port

Each member remembers the others' Raft addresses inside the cluster itself, so changing the
configuration alone does not move them. Three steps, without downtime:

1. **Serve both ports.** `helm upgrade ... --reuse-values --set cluster.raftPort=7946 --set
   cluster.moveRaftPort=true` (outside Kubernetes: `raft_listen` plus `raft_on_http_port = true`
   on every member, restarting them one at a time).
2. **Move every member.** The upgrade's notes print one command per member, for example:

   ```sh
   kubectl exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster move 1 \
     --raft-url http://talaan-0.talaan-headless.<namespace>.svc:7946
   ```

   Check with `cluster status` that every member shows the new port.
3. **Close the old one.** `helm upgrade ... --reuse-values --set cluster.moveRaftPort=false`
   (or `raft_on_http_port = false`). The leader keeps its open connections to the old port until
   they fail, so this costs **one leader election**: writes pause for about a second, once.

Then you can turn on HTTPS (`https.tlsSecret`). Only move a member to *its own* new address:
never point a member's id at a different server.

### Protect the Raft port

Members talk over plain HTTP, with the cluster secret as a Bearer token: on the Raft port from
0.5 (`raft_listen`), else on port 8080. Inside a trusted network that is fine. Otherwise let only
the release's pods reach it: the chart's `networkPolicy.enabled=true` does that (the HTTP port
then only from the pods and `networkPolicy.httpFrom`).

### Not available in a cluster (yet)

`talaan compact` and `talaan restore` refuse to run on a member: members must keep identical
logs. To compact or restore, use a single server for now. Both are on the
[known issues list](../about/where-we-are.md).

## Limits, and what comes next

| Limit | Status |
|---|---|
| Failover is manual | **Fixed in 0.3.0**: a [Raft cluster](#a-cluster-with-automatic-failover-raft) elects a new leader by itself. Primary + replicas stays available for setups that want it |
| Replicas poll (up to `poll_interval_ms` behind) | **Fixed in 0.3.0**: streaming (long-poll) |
| Lockout counters are per server | **Fixed in 0.3.0** for accounts: a lock applies on every server. Per-address locks and rate limits stay per server on purpose: each protects the server it runs on. Limit a whole cluster at your load balancer or [API gateway](api-gateways.md) |
| Webhooks fire only on the primary | by design: each change is announced once |
