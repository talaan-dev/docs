# Upgrading to 0.8.0

<!-- e2e-page: needs=skip:upgrade-steps-for-a-real-installation -->

Everything on this page ships in Talaan 0.8.0. It covers only what 0.8.0 changes. If you are on an older
release, read the [changelog](../reference/changelog.md) for each version you skip first.

## Check these first, before you upgrade

### The index is rebuilt on the first start

Talaan 0.8.0 changes the index layout of the store (LAYOUT 4, talaan-store-redb 0.4.4). The first start after the
upgrade rebuilds the index in one write transaction, before the server opens its listener. Stored entries and events
are not changed.

Measured once on WSL, on a store of 50 000 entries (a 142 MB file), the rebuild took about 34 s and peaked at
204 MB of resident memory. That fits under the chart's default memory limit of 256Mi. These figures come from one
store size, so allow more time for a larger store.

While the rebuild runs, the HTTP listener is not open and `/readyz` does not answer. A readiness probe fails for that
time, which is expected. Wait until the server answers again before you upgrade the next member.

On a cluster member, `/readyz` also waits for Raft. It answers 503, with the reason, until the member knows a
leader. The leader is ready once it has applied an entry of its own term. A follower is ready once it is within 16
entries of the commit index the leader last sent it, so a member that is still catching up after a restart or a
snapshot stays out of rotation. A server without a `[cluster]` section only checks its store, as before.

### A rollback needs more memory on its first start

An earlier release rebuilds the index with its own layout (LAYOUT 3). Measured once on WSL, on the same 50 000-entry
store, that rebuild peaked at about 305 MB, above the 256Mi default. Before you roll back, do one of these:

- **Raise the memory limit for the first start to 384Mi.** The chart's default is `resources.limits.memory: 256Mi`.
  With Helm, set `--set resources.limits.memory=384Mi` on the rollback upgrade, or set the same value in your values
  file. The rebuild happens once, so the limit can go back to its default after the pod is up.
- **Or restore a backup written by the earlier release** (a LAYOUT 3 file) and start from that. See
  [Backup and restore](../guides/backup-restore.md).

### Member keys must be plain decimal ids

A `[cluster.members]` key must be the plain decimal member id: `8`, not `08`, `+8` or any other spelling of it. From
0.8.0 a key with a sign or leading zeros, or two keys for the same id (`8` and `+8`), stops the member at start. Earlier
releases accepted them. Before you upgrade, change each such key to its plain id in the config of every member. A
member that still has one does not start.

### Check the web session key file

From 0.8.0, `[web] session_secret_file` gets the same checks as `[ldap] paging_key_file`: it must be
not readable by other users and not writable by its group (0400, 0600, or 0440 as a Kubernetes `fsGroup` mount gives), at most 4 KiB, and at least 32 bytes once trimmed. A session key file readable by
other users or writable by its group now stops the start. The Helm chart's secret mounts already pass.

The session key and the paging key must differ: startup refuses identical keys in
`[web] session_secret_file` and `[ldap] paging_key_file`. Check both files before you upgrade.

## Paged LDAP searches

### Clients that were paging restart the search

0.8.0 changes the paged-results cookie (talaan-ldap 0.6.0): a walk reads one snapshot, and the cookie is signed. A
cookie from an earlier version is refused with unwillingToPerform (53). A client that was paging when the server
was upgraded must start its search again. Across a rolling upgrade, a paged search that moves between old and new
members is refused the same way, so it restarts too.

### Set `paging_key_file` on every member

0.8.0 reads the key that signs the cookies from `[ldap] paging_key_file`. The file must hold at least 32 bytes, be
not readable by other users and not writable by its group (0400, 0600, or 0440 as a Kubernetes `fsGroup` mount gives), and be at most 4 KiB. In cluster mode the setting is required: a member without it does
not start. Use the same file on every member, so a cookie made by one member is accepted by the others. Without the
setting, a single server uses a random key that is lost at a restart. The
[configuration](../guides/configuration.md#paged-results-key-080) page has the details.

## Cluster compaction

0.8.0 lets `talaan compact` run on a cluster member, so the history of a cluster can be shrunk as well as a single
server's. Nothing changes until you run it. It is one-way, so take a backup first, and it needs `cluster.auth = "secret"`.
See [backup and restore](../guides/backup-restore.md#compaction-dropping-old-history).

## Certificate mode and member pins

Certificate mode (`cluster.auth = "both"` or `"certs"`) needs a pin for each member. Do these steps in this order.

### 1. Upgrade every member with `cluster.auth = "secret"`

Upgrade the members to 0.8.0 one at a time, and keep `cluster.auth = "secret"` (the default) on all of them.

### 2. Pin each member

Once every member runs 0.8.0, bind each member's record to the pin of its certificate:

```sh
talaan cluster rebind <id> --spki <pin>
```

The pin is the SHA-256 of the certificate's public key info (SPKI), written as `sha256/<base64>`. Compute it from the
member's Raft certificate (`raft_tls_cert`):

```sh
openssl x509 -in <raft cert> -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256 -binary \
  | openssl base64 -A \
  | sed 's/^/sha256\//'
```

Rebind works only with `cluster.auth = "secret"`.

### 3. Switch every member to `both` or `certs`

When every member is pinned, stop every member, set `cluster.auth` to `"both"` or `"certs"` on all of them, and start
them again. The switch is not rolling: members in `"secret"` mode and members in certificate mode do not replicate
with each other. Writes are unavailable while the members are stopped.

### Going back to secret mode, and downgrades

- Membership changes, rebind included, are refused on the certificate listener. A cluster already in `both` or
  `certs` must go back to `"secret"` to rebind a member. Make that change on all members with the same stop-all
  switch, rebind, then switch to certificate mode again.
- A downgrade drops the pins, because an earlier release does not keep the field when it rewrites a member record.
  After you upgrade again, rebind every member.
- The warning in the log about a certificate admission without a bound key stops growing once every member is
  pinned. This count is only in the log, not in `/metrics`.

## Changes in behaviour

### Integer attributes compare by value

talaan-core 0.4.23 changes how some attributes match. Clients may notice these changes:

- Integer attributes compare by value. `0512` matches `512`, and `>=` and `<=` compare them as numbers.
- `userAccountControl`, `primaryGroupID`, `sAMAccountType` and `groupType` are integer attributes. A write of a
  non-integer value to them is refused.
- `-0` is no longer an integer. A write of `-0` to an integer attribute is refused, and a stored `-0` no longer
  matches `0`. Write `0` instead.
