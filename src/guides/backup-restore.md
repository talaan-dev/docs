# Backup and restore

A Talaan backup **is the change log**: one JSON line per change, oldest first. Because the
log holds every change, a single backup can restore the directory to *any* moment it covers.

> **⚠️ Warning**
>
> Backups contain password **hashes** (Argon2id), so restored users can still log in. Talaan
> writes backup files with mode `0600`; keep them as carefully as the server itself, **in a
> directory only the admin can read**. The file mode alone isn't enough: Windows doesn't apply
> it, and `-o -` (to standard output) gets whatever your shell's redirection creates, under its
> `umask`.

## Back up

**Online (server running)**

<!-- e2e: id=backup-online needs=single -->
```sh
talaan backup -o talaan-$(date +%F).jsonl --url http://talaan:8080 -u admin -p "$ADMIN_PW"
# or with the API token:
TALAAN_API_TOKEN="$TOKEN" talaan backup -o backup.jsonl --url http://talaan:8080
```
Uses `GET /api/v1/backup` (admin only), page by page.

From 0.3.0 you can save the server and credentials once, in `~/.config/talaan/credentials.toml`
(mode `0600`), and leave out `--url`, `-u` and `-p`:

<!-- e2e: id=backup-login needs=single -->
```sh
talaan login http://talaan:8080 -u admin -p "$ADMIN_PW"   # checks the login, then saves it
talaan login http://talaan:8080 --token "$TOKEN"         # or save the API token
talaan backup -o backup.jsonl                            # uses the saved login
talaan logout
```

With a saved login, `talaan backup --offline` still reads the local data directory.


**Offline (server stopped)**

<!-- e2e: id=backup-offline needs=skip:real-host -->
```sh
systemctl stop talaan
talaan -c /etc/talaan/talaan.toml backup -o backup.jsonl
systemctl start talaan
```
Reads the data directory directly. It refuses while a server holds the data file.

**If a backup fails** (0.6.0): `talaan backup -o FILE` writes `FILE.part` and moves it to
`FILE` only once it's complete, and it never replaces an existing `FILE`. A failure exits with code
`2` and a message on stderr. Before 0.6.0, a backup that failed early left an empty `FILE`, and
the next try refused it with "File exists". A backup job should check the exit code, not only that
the file exists:

- an error before the backup is complete removes `FILE.part`, so just retry;
- if `FILE` appeared while the backup ran, the complete backup is kept as `FILE.part`, and the
  message says so: rename it yourself;
- a `FILE.part` left by a killed run is reported, not overwritten: delete it, then retry.


**Kubernetes CronJob**

```yaml
apiVersion: batch/v1
kind: CronJob
metadata: { name: talaan-backup, namespace: talaan }
spec:
  schedule: "15 2 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: backup
              image: ghcr.io/talaan-dev/talaan:{{talaan_version}}
              args: ["backup", "-o", "/backup/", "--url", "http://talaan:8080"]
              env:
                - name: TALAAN_API_TOKEN
                  valueFrom: { secretKeyRef: { name: talaan, key: api-token } }
              volumeMounts: [{ name: backup, mountPath: /backup }]
          volumes:
            - name: backup
              persistentVolumeClaim: { claimName: talaan-backup }
```
When `-o` is a directory, each run writes a new `talaan-<UTC time>.jsonl` there. Copy the
files off-cluster (S3, restic, Velero) and prune old ones.


## Restore

Restore always goes into an **empty** data directory, so a mistake can never overwrite live
data:

<!-- e2e: id=restore-new-dir needs=single after=backup-login -->
```sh
TALAAN_DATA_DIR=/var/lib/talaan-restored talaan restore --backup-file backup.jsonl
```

From 0.6.1, a restore drops values written under a protected attribute's numeric OID (such as
`2.5.4.35` for `userPassword`, possible on 0.5.3 and earlier) and logs how many attributes it dropped; the rest of each
entry is kept ([why](../install/upgrading-to-0.6.0.md)).

### Point-in-time restore

Stop at a sequence number or a time:

<!-- e2e: id=restore-until needs=skip:variants-of-the-restore-above -->
```sh
talaan restore --backup-file backup.jsonl --until 2026-11-29T09:59:00Z
talaan restore --backup-file backup.jsonl --until 4182
```

To find the moment, look at an entry's [history](time-travel.md), or
search the past with the as-of control until the data looks right.

The server you start on the restored directory serves that moment **plus** any base entries it
adds at start-up (such as `ou=groups`, if the point you restore to comes before it). Those show up as new changes by
`cn=talaan`, dated when the server started.

### Swap it in

<!-- e2e: id=restore-swap needs=skip:real-host -->
```sh
systemctl stop talaan
mv /var/lib/talaan /var/lib/talaan.broken
mv /var/lib/talaan-restored /var/lib/talaan
systemctl start talaan
```

## Compaction: dropping old history

> **New in 0.3.0.** This removes history for good. Take a backup first.

The log keeps every change, so it only grows (about 4.8 MB per 1,000 users, plus their
changes). If you do not need time travel before some date, drop that history:

<!-- e2e: id=compact needs=skip:real-host -->
```sh
systemctl stop talaan
talaan backup -o before-compact.jsonl --offline
talaan compact --before 2026-01-01T00:00:00Z --yes   # or a sequence number: --before 4182
systemctl start talaan
```

What stays and what goes:

| | After compaction |
|---|---|
| The directory as it is now | unchanged; every search and login works as before |
| History and time travel from the cut-off on | unchanged |
| Time travel to a point before the cut-off | refused: `unwillingToPerform` (53) over LDAP, `400` over HTTP |
| An entry's history | the kept events only: from the cut-off on, plus the entry's last event before it; the rest is gone |
| Each entry's newest change, and the delete or move that ended a removed entry | kept, so the directory can still be rebuilt from the log |

> **Known issue up to 0.6.2, fixed in 0.6.3.** Compaction kept too little history. After it, time
> travel to a point between the cut-off and an entry's next change can leave that entry out, or
> show it as it was earlier, and a replica of a compacted primary can answer time travel before the
> primary's cut-off, wrongly. The directory as it is now is unaffected. Only a backup taken before
> the compaction (such as `before-compact.jsonl` above) still has the missing history: `talaan
> restore` it into a separate data directory or server and read it there, never over the live
> server.

**With replicas.** Compact the primary while it is stopped. Replicas keep their own full
history, and they keep following: a replica that was behind still learns about every delete and
move, so it ends up with the same directory. A new replica, or a restore of a compacted backup,
gets the compacted log and refuses time travel before the cut-off, just like the primary. To
shrink a replica too, stop it and compact it the same way.

**On a cluster (0.8.0).** Run `talaan compact` on a cluster member instead of stopping a single server. It needs
`cluster.auth = "secret"`: the cluster secret is the only credential it accepts, and the certificate listener
(`cluster.auth = "both"` or `"certs"`) refuses it. The leader cuts the history in windows, the same cut on every
member, and the command prints its progress until the cut is done. A member that is not the leader answers 409 with
the leader's address. The command follows that address once, and only when it is a configured or committed member's `raft_url` that does not drop `https`; otherwise it stops. A cluster in certificate mode switches to `"secret"` to compact:
stop every member, change the setting on all of them, start them, compact, then switch back the same way.

```sh
talaan backup -o backup.jsonl                        # first, as above
talaan compact --before 2026-11-29T10:00:00Z --yes   # on a cluster member
```

`talaan restore` still refuses to run on a member: restore into a single server, then start a new cluster from it
([replication](replication.md#not-available-in-a-cluster-yet)).

