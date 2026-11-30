# Upgrading to 0.6.0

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

The container image sets `TALAAN_DATA_DIR=/var/lib/talaan`, and up to 0.5.x environment variables
override the config file, so a `data_dir` in a mounted `talaan.toml` was ignored
([container guide](container.md)). From 0.6.0, a `data_dir` you set in the file wins over the
image's default; a `TALAAN_DATA_DIR` that **you** set still wins over the file.

**Check before upgrading:** if your mounted `talaan.toml` has a `data_dir` that is **not**
`/var/lib/talaan`, 0.6.0 will use that directory, which is probably empty. Either remove the line or
set it to `/var/lib/talaan`. A server that starts on an empty directory looks like a new, empty
directory. Your data is not lost, but clients will see no entries until you fix the path.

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

### Password resets follow the access rules · *planned*

Resetting someone else's password is allowed by the access rules (a reset right in core), not only
for administrators, so a helpdesk group can be given exactly that right. Resets are audited, and
they end the person's web sessions. Check your `[[acl]]` rules after upgrading: who may reset
whose password. *(Exact rule names: to be confirmed when the core change merges.)*

### "Choose a new password at the next sign-in" · *planned*

Whoever resets a password can require the person to choose a new one at their next sign-in.
*(Which clients enforce it, and how LDAP binds behave until then: to be confirmed when the change
merges.)*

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
