# Replication: more than one server

Talaan runs on more than one server in two ways:

- **A Raft cluster** (an odd number of equal members, typically 3, 5 or 7): if the server taking writes
  dies, the others elect a new one within about a second, and no acknowledged write is lost. **Choose
  this for high availability.** See
  [A cluster with automatic failover](#a-cluster-with-automatic-failover-raft).
- **One primary and any number of read replicas**: more servers for reads and logins, but if the
  primary dies, you promote a replica by hand. This is the setup described first, below.

The [comparison table](#a-cluster-with-automatic-failover-raft) shows the differences side by side.

## Primary and read replicas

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

<!-- e2e: id=replicas-scale needs=k8s after=k8s-install -->
```sh
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
  --reuse-values --set replicaCount=3
```

`--reuse-values` keeps the values of the chart the release runs now, so use it on a release
already at {{chart_version}}. Moving to a newer chart this way would skip its new defaults: follow
its upgrade notes, or pass your values with `-f values.yaml`.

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

<!-- e2e: id=cluster-k8s-install needs=k8s fresh -->
```sh
kubectl -n talaan create secret generic talaan \
  --from-literal=admin-password='a-long-admin-passphrase' \
  --from-literal=api-token="$(openssl rand -hex 32)" \
  --from-literal=cluster-secret="$(openssl rand -hex 32)"
helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
  --set cluster.enabled=true --set replicaCount=3 \
  --set cluster.raftPort=7946 --set cluster.raftTlsSecret=talaan-raft-tls
```

Members talk Raft on port 7946 over TLS. `talaan-raft-tls` is a `kubernetes.io/tls` Secret with a
`ca.crt`, whose certificate names `*.talaan-headless.talaan.svc` (cert-manager can issue it; see
[Raft on its own TLS port](#raft-on-its-own-tls-port)). From chart 0.6.1 a cluster without
`cluster.raftPort` doesn't render.

The pods find each other through the headless Service, form the cluster and elect a leader on
their own: only `talaan-0` (member 1) forms it, and brings in the others. Members prefer
different nodes, and a PodDisruptionBudget lets Kubernetes drain only one at a time. Check it:

<!-- e2e: id=cluster-k8s-status needs=k8s after=cluster-k8s-install expect=stdout~voters -->
```sh
kubectl -n talaan exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster status
```

**Scaling** changes the pods; adding or removing them as cluster members is a separate step:

- **Up**: from 3 to 5 (the chart refuses an even count: with 4, losing 2 stops the cluster, the
  same as with 3). Pods `talaan-3` and `talaan-4` become members 4 and 5:

  <!-- e2e: id=cluster-k8s-scale-up needs=k8s after=cluster-k8s-install -->
  ```sh
  helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
    --reuse-values --set replicaCount=5
  kubectl -n talaan rollout status statefulset/talaan --timeout=600s
  for n in 4 5; do
    p=talaan-$((n - 1)).talaan-headless.talaan.svc
    kubectl -n talaan exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster add $n \
      --raft-url https://$p:7946 --ldap-url ldap://$p:3389 --api-url http://$p:8080
  done
  ```

  Wait for the rollout before adding: it returns once the new pods are up. The running members
  keep running. (Up to chart 0.6.2, raising `replicaCount` also restarted `talaan-0` to
  `talaan-2` one at a time, each with a short leader election and write pause, and a
  `cluster add` sent during a restart failed with "error sending request … /raft/members";
  if you're still on 0.6.2, wait for the rollout and re-run a failed add.)

  Each `cluster add` returns once the new member has caught up and become a voter, so member 5
  is added after member 4 is in. With a large directory one add can take minutes. The command
  gives up after 600 seconds, leaving the member a non-voting learner; run the same
  `cluster add` again to continue. Run it from any member: a follower passes it on to the leader.

- **Down**: from 5 to 3. Remove the members first, so the cluster never counts voters that are
  gone, then lower `replicaCount` (it deletes the highest pods, `talaan-4` and `talaan-3`) and
  wait for the rollout. The remaining members keep running (up to chart 0.6.2 they restarted on
  the shorter member list).

  <!-- e2e: id=cluster-k8s-scale-down needs=k8s after=cluster-k8s-scale-up -->
  ```sh
  kubectl -n talaan exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster remove 5
  kubectl -n talaan exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster remove 4
  helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
    --reuse-values --set replicaCount=3
  kubectl -n talaan rollout status statefulset/talaan --timeout=600s
  ```

Keep an odd number of voters (3 or 5).

Writes through the `talaan` Service land on any member, usually a follower, which forwards them
to the leader and returns its answer (the default since 0.5.0; see
[what clients see](#what-clients-see)).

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

Write each `[cluster.members]` key as the plain decimal member id (`1`, not `01` or `+1`). From 0.8.0 a key with a sign
or leading zeros, or two keys for the same id, stops the start; earlier releases accepted them.

Start all members with **empty data directories**. Then check:

<!-- e2e: id=cluster-status needs=cluster expect=stdout~voters -->
```sh
talaan cluster status
# member 1 is Follower; leader 3; term 1; applied 4
# voters: [1, 2, 3]
```

Members talk to each other over their HTTP port (`/raft/*`), authenticated by the cluster
secret. Put that port on a private network or behind TLS.

### What clients see

- **Reads** work on every member.
- **Writes** work on every member (0.5.0): a member that is not the leader sends the write to
  the leader over the Raft port and returns the leader's answer, for LDAP, SCIM, the HTTP API and
  the web UI alike. A client that reads back from the same member right away sees its write.
  - If the leader can't be reached, the write fails with LDAP `unavailable` (52) / HTTP `503`
    "no leader reachable", and nothing was written.
  - If the leader received the write but its answer was lost (it died mid-request), the error says
    the write **may or may not** have been applied: check before you retry. Talaan never retries
    such a write itself, so a write never lands twice.
  - The `TalaanForwardedWritesFailing` alert fires when a member can't reach the leader for
    forwarded writes: check `talaan cluster status` and the Raft port between members.
  - `[cluster] forward_writes = false` (chart: `cluster.forwardWrites=false`) turns this off.
    Then, as up to 0.4, a follower answers writes with a **referral** to the leader (LDAP result
    10) or `503` (HTTP/SCIM).
- **Failed logins** on any member count towards a lockout on all of them.
- **Webhooks** are sent by the leader only. After a leader change the new leader sends the
  last 1,000 changes again, so a change is delivered **at least once** and sometimes twice.
  Drop duplicates by the CloudEvent `id`, which is the same every time for the same change.

### Change the members

<!-- e2e: id=cluster-add-hosts needs=skip:example-hosts -->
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
- **Any other member** that comes back empty under its old id stays a Learner: the leader keeps
  resending from where that member used to be and does not send it a snapshot (known issue, up to and
  including 0.8.0). Recover it one of two ways:
  - Restart the current leader. The new leader sends the member a snapshot, and it catches up
    (about 10 s in a local test). On Kubernetes, delete the leader's pod.
  - Or give it a new id: `talaan cluster remove <old id>` on a healthy member, start the member with
    an empty data directory, a new id and `join = true`, then `talaan cluster add` it. A removed id
    cannot be added again.

  Until it has caught up, the narrow risk is a vote cast while it had no memory of its earlier vote.

**If `talaan-0` (the founder) lost its volume on Kubernetes**, where the id comes from the
pod's ordinal:

1. Leave `talaan-0` refusing to start. While it crash-loops it is out of the Service, which is
   what you want.
2. On a healthy member, remove it: `kubectl exec talaan-1 -- talaan --config
   /etc/talaan/talaan.toml cluster remove 1`.
3. Give pod 0 a new id that no member has ever used, e.g. 7 (0.4.0):

   <!-- e2e: id=cluster-ordinal-ids needs=skip:needs-a-lost-member-scenario -->
   ```sh
   helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
     --reuse-values --set-json 'cluster.ordinalIds={"0":7}'
   ```

   If `talaan-0` is still crash-looping on the old revision, `kubectl -n talaan delete pod talaan-0`
   so it comes back on the new one. It then waits to be added instead of refusing.
4. On a healthy member, add it under the new id. It copies the directory, then votes:

   <!-- e2e: id=cluster-replace-member needs=skip:needs-a-lost-member-scenario -->
   ```sh
   kubectl -n talaan exec talaan-1 -- talaan --config /etc/talaan/talaan.toml cluster add 7 \
     --raft-url https://talaan-0.talaan-headless.talaan.svc:7946 \
     --ldap-url ldap://talaan-0.talaan-headless.talaan.svc:3389 \
     --api-url  http://talaan-0.talaan-headless.talaan.svc:8080
   ```

> **ℹ️ Note**
>
> With chart 0.5.0 and Talaan 0.4.2 or later, `cluster.ordinalIds` lives in its own ConfigMap, so
> the upgrade restarts **only the replaced pod**; no quiet moment is needed. Measured on a 3-member
> cluster: the longest write pause was 1 second (5 seconds without writes in total), and 203 seconds
> from `helm upgrade` until the new member voted (by Carl's cluster test).
>
> With older charts or images the mapping is part of the configuration, so the upgrade also
> restarts the other members one at a time. With member 1 removed there are only two voters, so
> while each restarts **writes pause** (8 seconds at most, 21 seconds in total in the same test);
> reads continue. Do it in a quiet moment.

> **⚠️ Warning**
>
> **Do not restore an old snapshot of a member's volume.** A member back from an old snapshot
> has forgotten the votes it cast since then (the same risk as a wiped one), and it can serve
> stale data through the Service. Volume snapshots are for disaster recovery of the **whole**
> cluster, not for one member.

Keep volumes on `Retain` (the chart's default) so this stays rare.

### Raft on its own TLS port

> **New in 0.5.0.**

Members talk Raft on a port of their own, over TLS, so the HTTP port can serve HTTPS and Raft
traffic (which carries the directory's changes, password hashes included, and the cluster
secret) is encrypted.

```toml
[cluster]
raft_listen = "0.0.0.0:7946"
# raft_tls_cert / raft_tls_key default to [http] tls_cert / tls_key
raft_ca_file = "/etc/talaan/tls/ca.crt"     # the CA the members' certificates are checked against

[cluster.members]
1 = { raft_url = "https://t1.example.org:7946", ldap_url = "ldap://t1.example.org:3389", api_url = "https://t1.example.org:8080" }
# ...
```

- Each member's certificate must name the host in its own `raft_url`; Talaan checks this at
  start-up and says which name is missing.
- A plain-HTTP Raft port is refused unless you set `insecure_raft = true` (it warns at start-up).
- `talaan cluster ...` talks to the member's own `raft_url`, verified against `raft_ca_file`.

With Helm (image 0.5.0 or later), a **new** cluster sets the port and a TLS Secret
(`kubernetes.io/tls` with `ca.crt`, naming `*.<release>-headless.<namespace>.svc`):

<!-- e2e: id=cluster-raft-port-install needs=skip:placeholder-values -->
```sh
helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
  --set cluster.enabled=true --set replicaCount=3 \
  --set cluster.raftPort=7946 --set cluster.raftTlsSecret=talaan-raft-tls ...
```

`cluster.raftTlsSecret` defaults to `https.tlsSecret`; `cluster.raftCaKey` names the Secret key holding the CA
certificate (default `ca.crt`); `cluster.insecureRaft=true` allows a plain Raft port. `cluster.raftTlsSecret` must
be the members' certificate Secret, never a CA issuer's: its `tls.key` would be the CA's private key, given to
every pod.

#### Moving a running 0.4 cluster

Each member remembers the others' Raft addresses inside the cluster, so a configuration change
alone doesn't move them. Move them straight to their final, TLS address. (From chart 0.6.1 a
cluster without `cluster.raftPort` doesn't render. Step 1 sets it, so moving needs nothing else;
to upgrade the chart now and move later, set `cluster.legacyRaftOnHttpPort=true` until you do.)

1. **Serve both ports.** Upgrade to chart 0.6 with `cluster.raftPort=7946`,
   `cluster.raftTlsSecret=<secret>` and `cluster.moveRaftPort=true`. Raft then answers on 8080
   (plain, as before) and on 7946 (TLS). Leave `https.tlsSecret` off during the move. The
   Secret's certificate must name `*.<release>-headless.<namespace>.svc`: a member whose
   certificate doesn't cover its own address refuses to start, in the middle of the upgrade.
2. **Move every member.** The upgrade's notes print one command per member, for example:

   <!-- e2e: id=cluster-move needs=skip:running-04-cluster -->
   ```sh
   kubectl -n <namespace> exec talaan-0 -- talaan --config /etc/talaan/talaan.toml cluster move 1 \
     --raft-url https://talaan-0.talaan-headless.<namespace>.svc:7946
   ```

   Check with `cluster status` that every member shows its `https://…:7946` address.
3. **Close the old port.** Upgrade again with `cluster.moveRaftPort=false`. The leader keeps its
   old connections until they fail, so this costs **one leader election**: writes pause for about
   a second.
4. **Optionally, HTTPS on the HTTP port:** now `https.tlsSecret` can be set too.

Only move a member to *its own* new address; never point a member's id at another server.

### Protect the Raft port

Even over TLS, keep the Raft port inside your network: the cluster secret is what lets a member
write, and forwarded writes are trusted because they carry it. **Whoever holds the cluster secret
can commit any change, like the admin.** From chart 0.6.1 a cluster gets a NetworkPolicy by
default that lets only the release's pods reach the Raft port (`networkPolicy.enabled=false` turns
it off; `true` also limits the HTTP port to `networkPolicy.httpFrom`).

### Rotating the cluster secret

Rotate it if it may have leaked, or after moving off plain-HTTP Raft. Members share one secret and
accept no other, so there is a short write pause while a majority switches over:

1. Put a new random value (`openssl rand -hex 32`) in the `cluster-secret` key of the Secret
   (outside Kubernetes: in every member's `secret_file`).
2. Restart the members: on Kubernetes `kubectl -n <namespace> rollout restart
   statefulset/<release>` (one pod at a time, so reads stay up); elsewhere restart each member
   in turn.
3. Expect writes to fail for about 15 to 20 seconds while a majority switches over (`503` "no
   leader reachable", or a forwarded write's "may or may not have been applied"): retry them.
   Reads keep working on the members that aren't restarting.
4. Check: `talaan cluster status` on any member shows every voter and a leader.

No data is at risk: members with different secrets refuse each other's Raft calls (`401`) before
acting on them (from 0.5.1 before even reading them), so nothing is written. A member rejoins as
soon as a majority of members share its secret; one member alone with the new secret waits.
Failed-login reports from members to the leader use the API token, not the cluster secret, but the
leader records a lockout as a Raft write, so while no majority shares a secret (the 15 to 20 s
window) a lockout can't be committed, like any write. Each member's per-address throttling still
applies. (Measured once on a 3-member
test cluster: a rolling restart took 36 s to 3 voters, with a longest write gap of 15 s and no
acknowledged write lost. The numbers are indicative.) A way off the shared secret with no write pause,
per-member certificates, is planned (being designed); a two-secret rotation is no longer planned.

### Storage for cluster members

Each change is written to the Raft log, with an fsync, on a majority of members before it's
acknowledged, so write speed is set by the slowest storage among that majority. **Use low-latency
local storage (SSD or NVMe) for cluster members**; on Kubernetes, a local or SSD-backed StorageClass.

Raft wants low-latency storage and enough CPU for each member. Under heavy load the leader may log
Raft append timeouts while it retries; the data stays consistent, and every member still applies every acknowledged
write. Parallel writers aren't faster than one today, because changes are applied one at a time. On
slow or overloaded network storage (replicated spinning disks, for example), throughput drops sharply. A CI test
measures cluster write throughput
([raft-throughput runs](https://github.com/talaan-dev/talaan-e2e/actions/workflows/raft-throughput.yml)).

### Snapshots and memory

A member that joins late, or falls far behind, gets the whole event log as one snapshot. It must
fit the largest Raft message a member accepts, `[cluster] max_message_mib` (chart:
`cluster.maxMessageMib`; 64 MiB, from 0.5.1), and the member holds about three times the snapshot
in memory while installing it: about 230 MiB at 64 MiB (with about 35 MiB at rest), plus 19 MiB
per password check running at the time. With the chart's default memory limit (256Mi) and four
password checks at once, that fits a log of up to about 40 MiB; give members 512Mi once it nears
64 MiB. (A snapshot's size is that of the event log; it is not the same as the data on disk, which
includes indexes, and we haven't measured it per user yet.)

A larger snapshot is refused: the leader logs an error naming the member, the size and
`cluster.max_message_mib`, and that member stays behind (`talaan cluster status` shows it). Raise
the limit and the memory on every member; re-adding the member doesn't help, as it needs the same
snapshot. Before 0.5.1 the limit was 2 MB, so a member that joined a cluster with real data could
never catch up. Streamed snapshots are planned, after cluster compaction, which has no release yet.

### Start a cluster from an existing server

A new cluster can start from a single server's data, every change and its history included.
Member 1 replays it, then the other members are added and copy it from member 1. The source must
be a full log: a compacted store can't seed a cluster.

On a host, copy the old server's `talaan.redb` aside (stopped, or restored from an offline
backup), then start member 1 of the new cluster with it and add the others:

<!-- e2e: id=cluster-seed needs=skip:example-hosts -->
```sh
talaan serve --seed-from /var/lib/talaan-old/talaan.redb
talaan cluster add 2 --raft-url https://t2.example.org:7946 --ldap-url ldap://t2.example.org:3389 --api-url https://t2.example.org:8080
talaan cluster add 3 --raft-url https://t3.example.org:7946 --ldap-url ldap://t3.example.org:3389 --api-url https://t3.example.org:8080
```

On Kubernetes (image 0.5.0 or later), the file has to be on member 1's volume before its first
start:

1. Stop the old server first (`kubectl scale statefulset/<old> --replicas=0`), so the copy is
   consistent.
2. Create the new volume yourself, with the name the StatefulSet will use: `data-<fullname>-0`
   (`data-talaan2-0` for a release named `talaan2`).
3. Copy the file onto it with a short-lived pod. Run it as **user and group 65532**, the user Talaan
   runs as. Talaan opens the file read-write, so a copy owned by root fails with "permission
   denied". With the old server's volume in the same namespace, mount it read-only:

   ```yaml
   apiVersion: v1
   kind: Pod
   metadata: { name: seed-copy }
   spec:
     restartPolicy: Never
     securityContext: { runAsUser: 65532, runAsGroup: 65532, fsGroup: 65532 }
     containers:
       - name: c
         image: alpine:3.20
         command: ["sh", "-c", "mkdir -p /new/seed && cp /old/talaan.redb /new/seed/talaan.redb && ls -l /new/seed"]
         volumeMounts: [{ name: old, mountPath: /old, readOnly: true }, { name: new, mountPath: /new }]
     volumes:
       - { name: old, persistentVolumeClaim: { claimName: data-talaan-0 } }
       - { name: new, persistentVolumeClaim: { claimName: data-talaan2-0 } }
   ```

   When the file is on your workstation instead, run the same pod with only the `new` volume and
   `command: ["sh", "-c", "mkdir -p /new/seed && sleep 3600"]`. Then copy the file in with
   `kubectl -n <namespace> cp ./talaan.redb seed-copy:/new/seed/talaan.redb`, which writes it as
   the pod's user. Delete the pod once `ls -l` shows the file owned by 65532.
4. Install the chart with `cluster.enabled=true`, `replicaCount=3` and
   `cluster.seedFrom=/var/lib/talaan/seed/talaan.redb`, then add members 2 and 3 as the install
   notes say.

`cluster.seedFrom` (`TALAAN_SEED_FROM`) only acts on member 1 while the cluster has no Raft state
yet, and is ignored afterwards, so it can stay set.

### Not available in a cluster (yet)

`talaan restore` refuses to run on a member: members must keep identical logs. `talaan compact` is also refused on a
member in this release, so a cluster's history can't be shrunk yet ([backup and restore](backup-restore.md#compaction-dropping-old-history)).

> **Known issue up to 0.6.2, fixed in 0.6.3.** A replica of a compacted primary could answer time travel the primary
> refuses, and a replica restarted behind a compacted primary stopped with "diverged". From 0.6.3 the primary sends
> where compaction cut its history and the replica refuses below it, as the primary does. History lost by an earlier
> compaction is covered in [backup and restore](backup-restore.md#compaction-dropping-old-history).

To **restore** a cluster to an earlier point today, restore into a single server and start a new
cluster from it (tested on Talaan 0.4.4):

1. Take an offline backup of member 1 (`talaan backup --offline`, with the cluster stopped).
2. On a host with the same Talaan version and a **single-server** config (no `[cluster]`
   section: restore refuses a member's config), run `talaan restore` from that backup, optionally
   `--until <time>` for a point in time.
3. Start a new cluster from the restored `talaan.redb`, as above. Point clients at the new
   cluster, then remove the old one.

To **shrink** a cluster's history, there is no route in this release: `talaan compact` is refused on a member (see
[backup and restore](backup-restore.md#compaction-dropping-old-history)). A compacted store still can't seed a
cluster, because seeding replays the log and needs it without gaps.


## Limits, and what comes next

| Limit | Status |
|---|---|
| Failover is manual | **Fixed in 0.3.0**: a [Raft cluster](#a-cluster-with-automatic-failover-raft) elects a new leader by itself. Primary + replicas stays available for setups that want it |
| Replicas poll (up to `poll_interval_ms` behind) | **Fixed in 0.3.0**: streaming (long-poll) |
| Lockout counters are per server | **Fixed in 0.3.0** for accounts: a lock applies on every server. Per-address locks and rate limits stay per server on purpose: each protects the server it runs on. Limit a whole cluster at your load balancer or [API gateway](api-gateways.md) |
| Webhooks fire only on the primary | by design: each change is announced once |
| Cluster compaction (`talaan compact` on a member) | **Not in 0.8.0**: refused on a member; planned after a store change (no release yet). See [backup and restore](backup-restore.md#compaction-dropping-old-history) |
