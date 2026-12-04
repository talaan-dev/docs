# Upgrading to 0.6.0

<!-- e2e-page: needs=skip:upgrade-steps-for-a-real-installation -->

Everything on this page ships in Talaan 0.6.0 (chart 0.7.0). Upgrade straight to the latest 0.6.x:
it includes all of it, plus fixes. Work through "Check these first" on your 0.5.x server before you
upgrade.

Upgrade from **0.5.2**. If you are on an older version, upgrade to 0.5.2 first, fix its
warnings (0.6.0 turns most of them into refusals) and follow its security steps.

## Check these first, before you upgrade

### Web session key under 32 bytes is refused

0.5.1 refuses a `[web] session_secret_file` under 16 bytes and warns from 16 to 31. 0.6.0
refuses anything under 32 (the key `openssl rand -base64 48` makes is 64). If your server logs the 0.5.1 warning, replace the key before
upgrading:

```sh
openssl rand -base64 48 > /etc/talaan/web-session.key
```

On Kubernetes, put the new value in the Secret key that `web.sessionSecretKey` names. Web logins
end once when the key changes.

### Raft in plain HTTP (the 0.4 layout) is refused

A cluster with neither `[cluster] raft_listen` nor `[http] tls_cert` sends Raft, password hashes,
forwarded passwords and the cluster secret unencrypted on the HTTP port. 0.5.x starts it with a
warning; 0.6.0 refuses to start it unless `[cluster] legacy_raft_on_http_port = true` is set.

Better: [move to `raft_listen` with TLS](../guides/replication.md#moving-a-running-04-cluster)
before upgrading, then
[rotate the cluster secret](../guides/replication.md#rotating-the-cluster-secret). On Kubernetes,
chart 0.6.1 already refuses this layout unless `cluster.legacyRaftOnHttpPort=true`.

### `data_dir` in your config file now wins over the image default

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
image, so a `data_dir` in `talaan.toml` wins.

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

### Stale `pwdReset: TRUE` marks now lock users into a password change

0.6.0 enforces `pwdReset: TRUE` ("must change at next login", `[password] enforce_must_change`,
on by default): until the person changes their own password, everything but that gets LDAP error
53. To keep 0.5.x's behaviour, where the mark does nothing, set `enforce_must_change = false`. Entries migrated from OpenLDAP may still
carry the mark from old resets nobody followed up, and up to 0.5.x it did nothing. **Before
upgrading,** find them as the admin:

```sh
ldapsearch -H ldap://talaan:3389 -D cn=admin,dc=example,dc=org -W \
  -b dc=example,dc=org '(pwdReset=TRUE)' dn
```

For each one that shouldn't have to change its password, remove the mark:

```sh
ldapmodify -H ldap://talaan:3389 -D cn=admin,dc=example,dc=org -W <<'LDIF'
dn: uid=juan,ou=people,dc=example,dc=org
changetype: modify
delete: pwdReset
LDIF
```

What a marked user sees depends on the client: SSSD logins still succeed without asking; `nslcd`
logins fail ("Authentication failure") until the password is changed in the web UI or with
`ldappasswd -A -S`.
If you are still migrating, `talaan-migrate` 0.4.1 lists marked entries in its report, and
`--clear-pwd-reset` imports them without the mark.

### Passwords written under a numeric attribute name: find them before upgrading

Up to 0.5.3, a client that wrote `userPassword` by its OID (`2.5.4.35`) instead of its name stored a
separate value, **in clear text and readable** by anyone who could read the entry; the real password
didn't change. Only the admin or a rule that writes every attribute could do it, so this usually means
a provisioning tool configured with OIDs. 0.6.0 refuses such writes and hides any such value from every
search, the admin's included, but it **stays in the event log and in backups**.

**Before upgrading,** as the admin, look for them (0.6.0 hides them from this search):

```sh
ldapsearch -x -LLL -H ldap://talaan:3389 -D cn=admin,dc=example,dc=org -W \
  -b dc=example,dc=org '(2.5.4.35=*)' dn
```

Delete each one (this also works after the upgrade, for an entry whose DN you know):

```sh
ldapmodify -x -H ldap://talaan:3389 -D cn=admin,dc=example,dc=org -W <<'LDIF'
dn: uid=ora,ou=people,dc=example,dc=org
changetype: modify
delete: 2.5.4.35
LDIF
```

Then **change those users' passwords**: treat the value as disclosed. The same search and delete work
for the OIDs of `pwdReset` (`1.3.6.1.4.1.42.2.27.8.1.22`), `pwdAccountLockedTime`
(`1.3.6.1.4.1.42.2.27.8.1.17`) and `talaanLockedUntil`
(`2.25.203361157072571637504597907948600948491.1.1`), before or after upgrading; those values aren't
secret and never had an effect, so deleting them is enough. Tested against 0.5.3 and the fixed build
(talaan-e2e#12).

From 0.6.1, `talaan restore` and replicas drop such values when they replay old events, and restore
logs how many attributes it dropped. A backup file made before you deleted them still holds them, so keep
treating it as containing those passwords.

### Imported Argon2 hashes above the memory budget stop logging in

0.6.0 never checks a stored Argon2 hash that needs more memory than the server budgets for password
checks: `[limits] max_concurrent_hashes` times `[password] argon2_memory_kib`. With the defaults (the
number of CPUs, at most 4, times 19 MiB) that's about 76 MiB on 4 or more CPUs, 38 MiB on 2 and 19 MiB
on 1. A hash also needs `t` of 10 or less and `p` of 16 or less. Hashes Talaan made itself are always
within the budget; **hashes imported from another system may not be**: one made with 64 MiB
(`m=65536`, a common setting) doesn't log in on a 2-CPU server. To the user, the login fails like a
wrong password. The server logs a warning naming the account, the hash's cost and the budget (at
most once every 10 minutes per account), counts it in `talaan_password_checks_skipped_total`, and the
chart's `TalaanPasswordChecksSkipped` alert fires.

**Before upgrading,** if you imported Argon2 hashes, check their costs in a backup (as the admin; the
file holds the hashes, so delete it afterwards):

```sh
talaan backup -o backup.jsonl
grep -o 'm=[0-9]*,t=[0-9]*,p=[0-9]*' backup.jsonl | sort | uniq -c
```

If any `m` is above your budget (in KiB), either set `[limits] max_concurrent_hashes` (for example
`4`) and `[password] argon2_memory_kib` so that their product covers it, sizing the memory limit to
match ([the hash cost](../guides/security.md#the-hash-cost-argon2id)), or reset those users'
passwords. Hashes within the budget are re-made at the configured cost at the next login.

## Changes in behaviour

### Search limits are on by default

0.5.1 added search limits, off by default. 0.6.0 turns them on (the values recommended for 0.5.1:
5,000 entries per search, 50,000 for a paged search, 10 s) for everyone but the admin and the
accounts in `[limits] exempt`.

**Before upgrading,** put your sync accounts in `exempt`: Keycloak, Authentik, SSSD with
enumeration, and any provisioning tool that reads the whole directory:

```toml
[limits]
exempt = ["cn=sync-accounts,ou=groups,dc=example,dc=org"]
```

On Kubernetes, the chart's values are `limits.exempt`, and from chart 0.7.0 the limits and
`acl.adminOnlyAccountState` default to the image's own defaults. **If you upgrade with
`helm upgrade --reuse-values` from chart 0.6.x**, the old explicit `0` and `false` stay, so the
limits stay off and the rules still decide about unlocking. The chart's install notes warn about
it. Upgrade with `-f my-values.yaml` instead, or drop the old values:

```text
--set limits.maxSearchEntries=null,limits.maxPagedEntries=null,limits.searchTimeLimitMs=null,acl.adminOnlyAccountState=null
```

Without that, LDAP clients get the first entries and `sizeLimitExceeded`, and SCIM lists are
refused with `400 tooMany`. To keep 0.5.1's behaviour, set the three limits to `0`.
[Configuration: limits](../guides/configuration.md).

### Coming from before 0.5.2: password hashes

0.5.2 fixed a search filter that let any logged-in user read password hashes
([GHSA-g898-9h32-wpw2](https://github.com/talaan-dev/talaan/security/advisories/GHSA-g898-9h32-wpw2)),
and the storing of `userPassword` under an option (`userPassword;x`). If you upgrade straight
from an older version, follow 0.5.2's steps too: change passwords (hashes imported from other
directories, administrator and service accounts that are directory entries first), and remove any optioned `userPassword` as the
admin. The [changelog](../reference/changelog.md) has the commands.

### Only the admin unlocks or disables accounts

Up to 0.5.x, a user whose access rules let them write every attribute (a "directory manager", or
a helpdesk with broad write rules) could unlock or disable an account by changing its lock
attributes directly. From 0.6.0 only the configured admin, and the server itself after failed
logins, may set or clear `talaanLockedUntil` and `pwdAccountLockedTime`, whatever the rules say:

- a plain LDAP modify, add or rename of those attributes by anyone else is refused;
- a SCIM change of `active` by anyone but the admin gets `403`. Provisioning tools that disable
  leavers through SCIM must use the API token (`Authorization: Bearer …`), which acts as the
  admin; such changes are recorded with the actor `cn=api`. A directory login over Basic gets
  `403`.

0.5.2 already has the switch, `[access] admin_only_account_state` (off by default there, with a
start-up warning); 0.6.0 turns it on. Turn it on in 0.5.2 to find out early what breaks.

**Before upgrading,** check whether a helpdesk or a provisioning tool unlocks or disables accounts
today. Give that job to the admin, or wait for the planned delegated unlock right (no release yet).

### Password resets follow the access rules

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

### "Choose a new password at the next sign-in"

Whoever resets a password can require the person to choose a new one at their next sign-in:

- **in the modern web UI**, with the **Must change at next login** option of **Reset password**
  (unchecked by default in 0.6.0, because `nslcd` logins would fail);
- **over LDAP**, when the admin writes `pwdReset: TRUE` together with the new `userPassword`;
- **for every password someone else sets**, provisioning over LDAP and SCIM included, when
  `[password] must_change_after_reset = true` (off by default).

The person's sign-in still succeeds and doesn't reveal it. Until they change their own password
(Password Modify with the current one, `ldappasswd -A -S`, or the web UI), **everything else they
do over LDAP gets error 53 (`unwillingToPerform`) "change your password first", searches
included**. The admin and the API token are never affected.

In a cluster, during the rolling upgrade, a reset may not mark the account until every member runs
0.6.0; if it matters, reset again afterwards.

**What a Linux sign-in does depends on the client** until the password-policy bind control
(shipped in 0.7.0: see [Upgrading to 0.7.0](upgrading-to-0.7.0.md#sssd-users-are-held-to-a-must-change)). We tested both on Debian 12 (sssd 2.8.2, nslcd 0.9.12):

- **SSSD** (with `ldap_default_bind_dn`): the login **succeeds** normally, with no prompt or
  warning. **SSSD users are not forced to change their password until 0.7.0**; only the web UI and
  clients like `nslcd` hold them to it.
- **nss-pam-ldapd (`nslcd`)**: the login **fails** with the usual "Authentication failure", and
  nslcd's log says `Server is unwilling to perform: change your password first`. Leave the option
  off for these users.

User and group lookups (`getent`, `id`) keep working on both. Once the person changes the password
(in the web UI, or `ldappasswd -A -S`), the next login works on both, with no restart.

### Password rules

New passwords must meet `[password]` rules wherever they are set: LDAP, Password Modify, SCIM and
the web UIs, **the admin's resets and provisioning included**. You can require character classes
and forbid the user's own name. A refused password gets LDAP `constraintViolation` (19) or SCIM
`400`. Hashes the admin imports are exempt, and existing passwords keep working.
[Password rules](../guides/security.md#password-rules) explains each one.

**The default minimum, 8 characters, is already a change:** up to 0.5.x, provisioning over LDAP or
SCIM and the admin's resets accepted any length. **Before upgrading,** check that your provisioning
tools and scripts set passwords of 8 characters or more. Otherwise let the server generate one
(Password Modify without a new password), or set `[password] min_length` lower (at least 1).

### A configurable Argon2id cost

`[password]` `argon2_memory_kib`, `argon2_iterations` and `argon2_parallelism` raise the cost of
password hashing above the OWASP minimum (the default), never below it. Each user's hash is re-made
at their next login, which ends their other web sessions once. A higher cost means slower logins
and more memory per check. Talaan refuses to start when `argon2_memory_kib` times
`[limits] max_concurrent_hashes` (when 0: the CPUs, at most 4), plus 64 MiB, is more than the
memory limit of its container or systemd unit (`MemoryMax=`); the defaults need 140 MiB.

## New, optional

### A modern web UI

An optional second web UI with an org chart and a page of your own with a password change;
directory managers also get a time scrubber. It is one setting: `[web] ui = "tailwind"` (chart:
`web.ui: tailwind`). The classic UI stays the default. See
[Choosing a web UI](../guides/choosing-a-web-ui.md).

## After upgrading

- `talaan --version` and the root DSE's `vendorVersion` both say the 0.6.x version you installed.
- `talaan config show` prints what the server runs with: check `data_dir`, `[limits]` and
  `[cluster]`.
- In a cluster: `talaan cluster status` on any member shows a leader and every voter.
- The [alerts](../guides/monitoring.md#the-alerts) stay quiet.
