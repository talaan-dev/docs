# Backup and restore

A Talaan backup **is the change log**: one JSON line per change, oldest first. Because the
log holds every change, a single backup can restore the directory to *any* moment it covers.

{% hint style="warning" %}
Backups contain password **hashes** (Argon2id), so restored users can still log in. Talaan
writes backup files with mode `0600`; keep them as carefully as the server itself.
{% endhint %}

## Back up

{% tabs %}
{% tab title="Online (server running)" %}
```sh
talaan backup -o talaan-$(date +%F).jsonl --url http://talaan:8080 -u admin -p "$ADMIN_PW"
# or with the API token:
TALAAN_API_TOKEN=... talaan backup -o backup.jsonl --url http://talaan:8080
```
Uses `GET /api/v1/backup` (admin only), page by page.
{% endtab %}

{% tab title="Offline (server stopped)" %}
```sh
systemctl stop talaan
talaan -c /etc/talaan/talaan.toml backup -o backup.jsonl
systemctl start talaan
```
Reads the data directory directly. It refuses while a server holds the data file.
{% endtab %}

{% tab title="Kubernetes CronJob" %}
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
              image: ghcr.io/talaan-dev/talaan:0.1.1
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
{% endtab %}
{% endtabs %}

## Restore

Restore always goes into an **empty** data directory, so a mistake can never overwrite live
data:

```sh
TALAAN_DATA_DIR=/var/lib/talaan-restored talaan restore --backup-file backup.jsonl
```

### Point-in-time restore

Stop at a sequence number or a time:

```sh
talaan restore --backup-file backup.jsonl --until 2026-11-29T09:59:00Z
talaan restore --backup-file backup.jsonl --until 4182
```

To find the moment, look at an entry's [history](time-travel.md), or
search the past with the as-of control until the data looks right.

### Swap it in

```sh
systemctl stop talaan
mv /var/lib/talaan /var/lib/talaan.broken
mv /var/lib/talaan-restored /var/lib/talaan
systemctl start talaan
```
