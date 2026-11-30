# Upgrading to 0.6.0

<!-- e2e-page: needs=skip:upgrade-steps-for-a-real-installation -->

> **🚧 Draft for Talaan 0.6.0: not released yet.** Each item below says whether it is **planned**
> (decided, not built yet) or **done** (merged; the item links the change). Names and defaults may
> still change until 0.6.0 is tagged. This page will be the upgrade checklist at release time.

Upgrade from **0.5.1**. If you are on an older version, upgrade to 0.5.1 first and fix its
warnings: 0.6.0 turns most of them into refusals.

## Check these first: they can stop a server from starting

### Web session key under 32 characters is refused · *planned*

0.5.1 refuses a `[web] session_secret_file` under 16 characters and warns from 16 to 31. 0.6.0
refuses anything under 32. If your server logs the 0.5.1 warning, replace the key before
upgrading:

```sh
openssl rand -base64 48 > /etc/talaan/web-session.key
```

On Kubernetes, put the new value in the Secret key that `web.sessionSecretKey` names. Web logins
end once when the key changes.

### Raft in plain HTTP (the 0.4 layout) is refused · *planned*

A cluster with neither `[cluster] raft_listen` nor `[http] tls_cert` sends Raft, password hashes,
forwarded passwords and the cluster secret unencrypted on the HTTP port. 0.5.x starts it with a
warning; 0.6.0 refuses to start it unless `[cluster] legacy_raft_on_http_port = true` is set.

Better: [move to `raft_listen` with TLS](../guides/replication.md#moving-a-running-04-cluster)
before upgrading, then
[rotate the cluster secret](../guides/replication.md#rotating-the-cluster-secret). On Kubernetes,
chart 0.6.1 already refuses this layout unless `cluster.legacyRaftOnHttpPort=true`.

### `data_dir` in your config file now wins over the image default · *planned*

Up to 0.5.x the container image sets `TALAAN_DATA_DIR=/var/lib/talaan`, and environment variables
override the config file, so a `data_dir` in a mounted `talaan.toml` was ignored
([container guide](container.md)). From 0.6.0 the image no longer sets `TALAAN_DATA_DIR`; its
`/var/lib/talaan` becomes a fallback. The order, first match wins:

1. `TALAAN_DATA_DIR`, if **you** set it (unchanged);
2. `data_dir` in the config file;
3. the image's default, `/var/lib/talaan`;
4. `./data` (outside the image).

`talaan config show` prints the `data_dir` in use and where it came from.

**Who must act:** you run the image with a `talaan.toml` you mounted yourself (Docker, Podman, or
your own ConfigMap), its `data_dir` is **not** `/var/lib/talaan`, and your volume is mounted at
`/var/lib/talaan`. Today the image forces `/var/lib/talaan`, so your data is found. After 0.6.0 the
file wins, so Talaan starts on an empty directory and your entries seem gone. They aren't deleted,
just not read. **Before upgrading,** make `data_dir` match where the volume is mounted, or remove the
line from the file.

The Helm chart is not affected: it writes `data_dir = "/var/lib/talaan"` and mounts the volume
there.

**With systemd:** the unit up to 0.5.x sets `TALAAN_DATA_DIR=/var/lib/talaan`, which still wins
over the file. The 0.6.0 unit sets `TALAAN_DEFAULT_DATA_DIR=/var/lib/talaan` instead, like the
image, so a `data_dir` in `talaan.toml` wins. *Planned.*

- An **existing install keeps its old unit**: upgrading the binary doesn't replace a unit you copied
  to `/etc/systemd/system`, so nothing changes until you install the new unit.
- **When you switch to the new unit,** make `data_dir` in `talaan.toml` match where your data is
  (normally `/var/lib/talaan`), or remove the line. Otherwise Talaan starts on the file's directory,
  which is probably empty, just as with containers.
- The unit is sandboxed (`ProtectSystem=strict`, `StateDirectory=talaan`): only `/var/lib/talaan`
  is writable. A `data_dir` anywhere else also needs a drop-in, or start-up fails with a
  permission error naming the path:

  ```sh
  sudo systemctl edit talaan
  # [Service]
  # ReadWritePaths=/srv/talaan
  ```

## Changes in behaviour

### Search limits are on by default · *planned*

0.5.1 added search limits, off by default. 0.6.0 turns them on (the values recommended for 0.5.1:
5,000 entries per search, 50,000 for a paged search, 10 s) for everyone but the admin and the
accounts in `[limits] exempt`.

**Before upgrading,** put your sync accounts in `exempt`: Keycloak, Authentik, SSSD with
enumeration, and any provisioning tool that reads the whole directory:

```toml
[limits]
exempt = ["cn=sync-accounts,ou=groups,dc=example,dc=org"]
```

Without that, LDAP clients get the first entries and `sizeLimitExceeded`, and SCIM lists are
refused with `400 tooMany`. To keep 0.5.1's behaviour, set the three limits to `0`.
[Configuration: limits](../guides/configuration.md).

### After upgrading: remove any optioned `userPassword` · *planned*

Up to 0.5.x, a user with a write-everything access rule could store a password under an attribute
option, such as `userPassword;x`. Such a value was neither hashed nor hidden: every reader saw it,
and so did the change feed and webhooks. 0.6.0 refuses options on `userPassword` (and on the lock
and server-kept attributes), and stops serving any such value already stored. It stays only in the
admin's backups and in each entry's stored history.

**If non-admins had write-everything rules, or a tool ever wrote `userPassword` with an option,**
clean up after upgrading:

1. Take a backup and look for them:

   ```sh
   talaan backup -o backup.jsonl
   grep -i 'userpassword;' backup.jsonl
   ```

2. As the configured admin, delete each value found (only the admin may), for example:

   ```sh
   ldapmodify -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W <<'EOF'
   dn: uid=juan,ou=people,dc=example,dc=org
   changetype: modify
   delete: userPassword;x
   EOF
   ```

3. Change those users' passwords: the values were readable.
4. The old values stay stored in history and in older backups until you compact
   (`talaan compact`, [backup and restore](../guides/backup-restore.md)) and replace old backups.

### Only the admin unlocks or disables accounts · *planned*

Up to 0.5.x, a user whose access rules let them write every attribute (a "directory manager", or
a helpdesk with broad write rules) could unlock or disable an account by changing its lock
attributes directly. From 0.6.0 only the configured admin, and the server itself after failed
logins, may set or clear `talaanLockedUntil` and `pwdAccountLockedTime`, whatever the rules say:

- a plain LDAP modify, add or rename of those attributes by anyone else is refused;
- a SCIM change of `active` by anyone but the admin gets `403`. Provisioning tools that disable
  leavers through SCIM must use the API token (`Authorization: Bearer …`), which acts as the
  admin; such changes are recorded with the actor `cn=api`. A directory login over Basic gets
  `403`.

**Before upgrading,** check whether a helpdesk or a provisioning tool unlocks or disables accounts
today. Give that job to the admin, or wait for the planned delegated unlock right (0.7.0).

### Password resets follow the access rules · *planned*

Whoever an access rule lets **write `userPassword`** on someone else's entry may reset that
person's password, in the web UIs too (the admin always may). There is no separate "reset" right.
A helpdesk is one rule:

```toml
[[acl]]
who = "group:cn=helpdesk,ou=groups,dc=example,dc=org"
allow = ["write"]
attributes = ["userPassword"]
```

Resets are audited, and they end the person's web sessions. **After upgrading,** check which of your
`[[acl]]` rules allow `write` on `userPassword` (or `write` with no `attributes`, which includes it),
because each such rule is now also a reset right in the modern web UI.

### "Choose a new password at the next sign-in" · *planned*

Whoever resets a password will be able to require the person to choose a new one at their next
sign-in. *Planned; details to follow.* The design isn't settled yet, including how LDAP
clients behave until the password is changed. This section will say exactly which operations still
work, and what your applications need to handle.

### Password-quality policy · *planned*

Rules (length, character classes, not containing the username) are checked whenever a password is
set, through LDAP, SCIM, Password Modify and the web UI. A password that breaks them is refused.
Tools that set passwords (provisioning, scripts) may need to generate stronger ones.

### A configurable Argon2id cost · *planned*

`[security]` can raise the cost of password hashing above the OWASP minimum, never below it.
Existing hashes are re-hashed at each user's next login. A higher cost means slower logins and more
memory per check, so size `[limits] max_concurrent_hashes` and the memory limit with it.

## New, optional

### A modern web UI · *planned*

An optional second web UI with an org chart, a time scrubber and self-service. It is one setting:
`[web] ui = "tailwind"` (chart: `web.ui: tailwind`). The classic UI stays the default. A
"Choosing a web UI" guide comes with 0.6.0.

## After upgrading

- `talaan --version` and the root DSE's `vendorVersion` both say 0.6.0.
- `talaan config show` prints what the server runs with: check `data_dir`, `[limits]` and
  `[cluster]`.
- In a cluster: `talaan cluster status` on any member shows a leader and every voter.
- The [alerts](../guides/monitoring.md#the-alerts) stay quiet.
