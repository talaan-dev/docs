# Upgrading to 0.8.0

<!-- e2e-page: needs=skip:upgrade-steps-for-a-real-installation -->

Everything on this page ships in Talaan 0.8.0. It covers only what 0.8.0 changes. If you are on an older
release, read the [changelog](../reference/changelog.md) for each version you skip first.

## Check these first, before you upgrade

### The index is rebuilt on the first start

Talaan 0.8.0 changes the index layout of the store (LAYOUT 4, talaan-store-redb 0.4.4). The first start after the
upgrade rebuilds the index in one write transaction, before the server opens its listener. Stored entries and events
are not changed.

Measured once on a development machine, on a store of 50 000 entries (a 142 MB file), the rebuild took about 34 s and peaked at
204 MB of resident memory. That fits under the chart's default memory limit of 256Mi. These figures come from one
store size, so allow more time for a larger store.

While the rebuild runs, the HTTP listener is not open and `/readyz` does not answer. A readiness probe fails for that
time, which is expected. Wait until the server answers again before you upgrade the next member.

On a cluster member, `/readyz` also waits for Raft. It answers 503, with the reason, until the member knows a
leader. The leader is ready once it has applied an entry of its own term. A follower is ready once it is within 16
entries of the commit index the leader last sent it, so a member that is still catching up after a restart or a
snapshot stays out of rotation. A server without a `[cluster]` section only checks its store, as before.

### Keep `snapshots.redb` with `raft.redb`

Snapshot bodies are stored in `snapshots.redb`, next to `raft.redb`, in the data directory (talaan-raft 0.7.2).
A file-level copy of the data directory, for a backup or a restore, must include both files together. The first start
after the upgrade builds a snapshot when the server opens, and while a new snapshot is being written the disk holds
about two snapshot bodies at once.

Take a backup before you upgrade: `talaan backup --output <file>` on a stopped server, or `--url` against a running
one (see [backup and restore](../guides/backup-restore.md)).

To roll back a member to 0.7.x, stop it, remove the settings that 0.7.x does not know, and start the earlier release on
the same data directory. 0.7.x refuses unknown settings, so remove `[ldap] paging_key_file`, `cluster.auth`,
`cluster.cluster_id` and `cluster.member_intermediates` first. A cluster in certificate mode first switches every
member back to `cluster.auth = "secret"` (stop all members, change the setting, start them: the switch is not
rolling). In one test of a three-member cluster in `"secret"` mode, a 0.7.2 member started on a data directory that
0.8.0 had opened and rejoined the others; no other rollback path was tested. talaan-raft's own note that a downgrade
is safe only before a compaction cut does not apply here: no release has run cluster compaction. A standalone
server that you compacted keeps its compacted history after a rollback. `talaan restore` does not run on a cluster member: to rebuild a cluster from a backup, restore it
into a single server, then start a new cluster from it with `--seed-from` (see
[replication](../guides/replication.md)).

### A rollback needs more memory on its first start

An earlier release rebuilds the index with its own layout (LAYOUT 3). Measured once on a development machine, on the same 50 000-entry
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
not readable by other users and not writable by its group (`mode & 0o027 == 0`: for example 0400, 0600, or 0440, which a Kubernetes `fsGroup` mount gives), at most 4 KiB, and at least 32 bytes once trimmed. A session key file readable by
other users or writable by its group now stops the start. The Helm chart's secret mounts already pass.

The session key and the paging key must differ: startup refuses identical keys in
`[web] session_secret_file` and `[ldap] paging_key_file`. Check both files before you upgrade.

## Paged LDAP searches

### Clients that were paging restart the search

0.8.0 changes the paged-results cookie (talaan-ldap 0.6.0): a walk reads one snapshot, and the cookie is signed. A
cookie from an earlier version is refused with unwillingToPerform (53). A client that was paging when the server
was upgraded must start its search again. Across a rolling upgrade, a paged search that moves between old and new
members is refused the same way, so it restarts too.

A search with a negative page size, or with more than one paged-results control, now gets protocolError (2). Earlier
releases read a negative size as a large positive one.

### Critical controls are checked on every operation

0.8.0 (talaan-ldap 0.7.0) refuses a critical request control that the operation does not act on with
unavailableCriticalExtension (12) on every operation, as RFC 4511 requires; earlier releases checked only
search and ignored the rest. ManageDsaIT and the password policy control are accepted everywhere. A client that
marks another control critical on a write (for example server-side sort) now gets 12: send it non-critical. A
negative search size or time limit is a protocolError (2).

### Set `paging_key_file` on every member

0.8.0 reads the key that signs the cookies from `[ldap] paging_key_file`. The file must hold at least 32 bytes (for example `head -c 48 /dev/urandom > paging.key`), be
not readable by other users and not writable by its group (`mode & 0o027 == 0`: for example 0400, 0600, or 0440, which a Kubernetes `fsGroup` mount gives), and be at most 4 KiB. In cluster mode the setting is required: a member without it does
not start. Use the same file on every member, so a cookie made by one member is accepted by the others. Without the
setting, a single server uses a random key that is lost at a restart. The
[configuration](../guides/configuration.md#paged-results-key-080) page has the details.

With the Helm chart, chart 0.10.0 or later creates the Secret `<fullname>-paging` for appVersion 0.8.0, where the chart's full name is `<release>-talaan` by default (the release name alone when it already contains `talaan`). GitOps tools must set `ldap.paging.existingSecret` to a Secret they create, or each render makes a new key and rolls the pods. Chart 0.9.x renders no key.

## Cluster compaction

Cluster compaction is not in 0.8.0. `talaan compact` on a cluster member and `POST /raft/compact` are refused with a
message, and no member compacts, so a cluster's history can't be shrunk in this release. Compact a standalone server
offline instead (stop the server first). See [backup and restore](../guides/backup-restore.md#compaction-dropping-old-history).

## Certificate mode and member pins

Enter certificate mode (`cluster.auth = "both"` or `"certs"`) with a pin for each member. The config check does not require pins: a member without one is admitted by its id alone (any certificate from the member intermediates that names the id), and the log warns until it is rebound. Do these steps in this order.

### 1. Upgrade every member with `cluster.auth = "secret"`

Upgrade the members to 0.8.0 one at a time, and keep `cluster.auth = "secret"` (the default) on all of them.

Members check each other's release every 10 seconds. The minimum release for the version gate is 0.8.0, and a release
that cannot be read counts as older. While the gate does not pass, a routine snapshot that follows a history cut or a member revoke is deferred (plain snapshots are not affected), and `talaan cluster add` refuses a joining member
whose release is older than 0.8.0 or unknown. The gate passes once every member runs 0.8.0.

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

Rebind works only with `cluster.auth = "secret"`. In `"secret"` mode, `talaan cluster add <id> ... --spki <pin>` sets a joining member's pin. Membership changes are refused in certificate mode.

Before you switch modes, read the certificate status of each member. `GET /raft/status` on the member's Raft port reports
these fields from 0.8.0, in every mode:

- `mode`: the member's `cluster.auth`: `secret`, `both` or `certs`.
- `accepted_member_spki`: the pins in `cluster.member_intermediates` that this member accepts. They are pins of
  intermediate certificates.
- `cert_issuer_spki`: the pin of the intermediate that signed this member's own Raft certificate, read from its
  certificate file. It is `null` when the file cannot be read, or does not include the certificate that signed this member's own certificate.

The intermediate pins above are not the member pin that `talaan cluster rebind --spki` takes. Set
`cluster.member_intermediates` on every member before the switch: the setting is checked only in `both` and `certs`, so
a mistake shows up at the switch. Then each member's `cert_issuer_spki` must appear in every other member's
`accepted_member_spki`. If a member reports `null`, its status does not show the issuer, so check that member's
certificate chain another way (for example with `openssl verify`).

The status request's credential follows `cluster.auth`: in `secret` mode, the cluster secret as a bearer token; in `both`,
the cluster secret or a member certificate; in `certs`, a member certificate only. The TLS listener asks for a member
certificate at the handshake in `both` and `certs`, so through the binary a request in `both` needs one (see
[Limits in 0.8.0](#limits-in-080)).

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

### Limits in 0.8.0

- Mutual member authentication is not complete, including that the outbound client does not yet check that the peer's
  URI SAN matches the member it dials. Joins in certificate mode are refused at start.
- In `certs` mode the cluster secret is not sent on Raft traffic and the Raft routes do not check it; the member
  certificate is the admission. The secret is still required in configuration.
- Membership changes (add, remove, set addresses) are refused in certificate mode: operator certificates that would
  authorise them are not in this build. Use `cluster.auth = "secret"` for membership changes.
- `cluster.auth = "both"` sends the cluster secret and the member certificate on outbound Raft traffic. Inbound
  admission currently needs a member certificate at the TLS handshake, so the secret-only path is not reachable through
  the binary until the listener allows it.
- The CLI's cluster commands send no cluster secret in `certs` mode, and refuse a leader redirect from `https` to plain
  HTTP.

## Changes in behaviour

### Integer attributes compare by value

talaan-core 0.4.23 changes how some attributes match. Clients may notice these changes:

- Integer attributes compare by value. `0512` matches `512`, and `>=` and `<=` compare them as numbers.
- `userAccountControl`, `primaryGroupID`, `sAMAccountType` and `groupType` are integer attributes. A write of a
  non-integer value to them is refused.
- `-0` is no longer an integer. A write of `-0` to an integer attribute is refused, and a stored `-0` no longer
  matches `0`. Write `0` instead.
- A filter the matching rules cannot evaluate is Undefined, so a NOT over it matches nothing. That covers a value that is not valid for its attribute's rule, such as `(uidNumber=abc)`, and out-of-range dates such as `20261305120000Z`. Before, NOT of these matched every entry.
- Substring filters follow each attribute's matching rule: `(cn=john *)` no longer matches `johnny`, and `(cn=*smith )` matches `John Smith`. A substring filter on an attribute with no text matching rule, including every DN-valued attribute (such as `member`, `uniqueMember`, `memberOf`, `owner`, `manager`), is Undefined.
- DN values compare as normalised DNs: spacing, case, escapes and the order of the parts of a multi-valued RDN do not matter.
- `createTimestamp` and `modifyTimestamp` compare as times, whatever their zone and fraction.
- `uniqueMember` is advertised in `cn=Subschema` with the NameAndOptionalUID syntax (`1.3.6.1.4.1.1466.115.121.1.34`) in place of DN. Clients that read the schema will see the new syntax.
- talaan-core 0.4.23 ships with talaan-store-redb 0.4.4 (index LAYOUT 4): the first start rebuilds the index, as above.
