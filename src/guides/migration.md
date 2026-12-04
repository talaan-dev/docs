# Moving to Talaan (and away from it)

> **New in 0.4.0.** Built by [talaan-migrate](https://github.com/talaan-dev/talaan-migrate), a
> small separate program: migration is one-off work, so the server stays lean.

`talaan-migrate` reads an LDIF file or a live LDAP server, maps the entries from OpenLDAP,
389-DS, FreeIPA or Active Directory to what Talaan expects, checks every entry against Talaan's
own schema rules, tells you what will happen, and then writes LDIF or straight into Talaan.
The same tool takes everything out again, so you are never locked in.

```text
OpenLDAP / 389-DS / FreeIPA / AD ──► talaan-migrate ──► Talaan
            or an LDIF file          (map, check,       or an LDIF file
                                      report)
```

## 1. Install it

Download `talaan-migrate` for Linux, Windows or macOS from the
[releases](https://github.com/talaan-dev/talaan-migrate/releases) (check `SHA256SUMS`), or
`cargo install talaan-migrate`.

## 2. Dry run first

A dry run reads, maps and checks, writes nothing, and exits non-zero when something would fail:

<!-- e2e: id=migrate-dry-run needs=skip:example-hosts -->
```sh
talaan-migrate --from ldaps://ldap.corp.com --base dc=corp,dc=com \
  --bind-dn cn=admin,dc=corp,dc=com --password-file old-admin.pw \
  --source openldap --suffix-map dc=corp,dc=com dc=example,dc=org \
  --dry-run
```

Passwords are only ever read from files (`--password-file`, `--to-password-file`), never from the
command line, and never printed.

The report shows:

- how many users, groups and other entries will be written, and what is **left behind** (and why);
- entries Talaan would **refuse**, with the reason (e.g. `person requires the attribute sn`);
- **DN collisions**: two old entries that would land on the same new DN;
- group members and references **dropped** because their entry is not migrated;
- attributes **not carried over** (server-kept ones like `entryUUID`, `entryCSN`, `aci`);
- what happens to every **password** (see below);
- entries marked **must change password at next login** (`pwdReset: TRUE`), which Talaan 0.6.0
  enforces (talaan-migrate 0.4.1 and later; [see below](#must-change-marks-pwdreset));
- a hint to turn on [nested groups](#after-the-migration) when groups contain groups.

Fix the source (or the mapping) until it says `Result: ready.`

## 3. Write into Talaan

<!-- e2e: id=migrate-run needs=skip:example-hosts -->
```sh
talaan-migrate --from ldaps://ldap.corp.com --base dc=corp,dc=com \
  --bind-dn cn=admin,dc=corp,dc=com --password-file old-admin.pw \
  --source openldap --suffix-map dc=corp,dc=com dc=example,dc=org \
  --to ldap://talaan.example.org:389 \
  --to-bind-dn cn=admin,dc=example,dc=org --to-password-file talaan-admin.pw
```

- Parents come before children and groups come last, so members exist when their group is added.
- Entries that already exist are **skipped**, so an interrupted run can simply be run again.
  `--update` replaces their attributes instead, except `userPassword` (a second run must not undo
  passwords people changed in Talaan meanwhile); add `--update-passwords` if you really want that.
- In a [cluster](replication.md#a-cluster-with-automatic-failover-raft), a follower answers with a
  referral and the tool moves to the leader. It never follows a referral to a less protected
  connection than the one you gave (`ldaps://` or StartTLS), at most three hops;
  `--no-follow-referrals` turns this off.
- `busy` answers (rate limits) are retried with a growing pause.

Or write LDIF to look at first: `--to talaan.ldif`. The file is created readable by you only
(it holds password hashes), and an existing file is never replaced without `--force`.

### TLS with your own CA

Active Directory and FreeIPA almost always use an internal CA. Give its certificate:

<!-- e2e: id=migrate-tls needs=skip:example-hosts -->
```sh
talaan-migrate --from ldaps://dc1.corp.com --ca-file corp-ca.pem ...
talaan-migrate ... --to ldaps://talaan:636 --to-ca-file talaan-ca.pem
```

`--starttls` / `--to-starttls` upgrade an `ldap://` connection. There is deliberately no option to
skip certificate checks.

## Sources

| `--source` | What it does |
|---|---|
| `generic`, `openldap`, `389ds` | Entries as they are, with the suffix and containers mapped. Server-kept attributes are left out and counted; `nsAccountLock: TRUE` becomes a locked account. |
| `freeipa` | `cn=users,cn=accounts` → `ou=people`, `cn=groups,cn=accounts` → `ou=groups`. POSIX attributes are kept, so [SSSD](integrations.md#sssd-linux-logins) logins keep working. `ipa*`, `krb*` and `mep*` attributes and object classes are left out; hosts, services, HBAC and sudo rules are not migrated. |
| `ad` | Users become `inetOrgPerson` at `uid=<sAMAccountName>,ou=people`; groups become `groupOfNames` at `cn=<name>,ou=groups`, with their members rewritten. `objectGUID` is kept as `scimExternalId`; accounts disabled in AD (`userAccountControl` bit 2) arrive locked. Computers, OUs and containers are not migrated. |

Mapping options:

- `--suffix-map OLD NEW` replaces the naming context, e.g. `dc=corp,dc=com` with `dc=example,dc=org`.
  (Two values, because DNs contain `=`.)
- `--map-container OLD NEW` (repeatable) replaces an RDN sequence, e.g.
  `--map-container ou=staff ou=people`.

DN-valued attributes (`member`, `uniqueMember`, `manager`, `owner`, `seeAlso`, …) are rewritten with
the entries they point to. A member whose entry is not migrated is dropped and listed, never kept
pointing at nothing.

## Passwords

Talaan 0.4.0 and later check the password hashes other directories use, and replace each one with
Argon2id the first time its user logs in (the change shows in the entry's
[history](time-travel.md) as made by `cn=talaan`).

| In the old directory | In Talaan |
|---|---|
| `{ARGON2}` | kept, within the server's memory budget ([below](#argon2-hashes-and-the-memory-budget)) |
| `{SSHA}`, `{SSHA256/384/512}`, `{SHA*}` (OpenLDAP, 389-DS) | kept; upgraded at the first login |
| `{PBKDF2-SHA256/512}`, 389-DS `{PBKDF2_SHA256}` (389-DS, FreeIPA) | kept; upgraded at the first login |
| `{CRYPT}` with `$6$`, `$5$` or bcrypt `$2b$` | kept; upgraded at the first login |
| plain text | hashed on import |
| `{MD5}`, `{CRYPT}$1$`, `{CLEARTEXT}`, unknown schemes, absurd work factors | **not usable**: the user needs a new password |
| Active Directory | **none**: AD never hands out password hashes, so every user needs a new password |

Only an administrator can store an existing hash; a hash Talaan can never verify is stored as a
marker (`{UNSUPPORTED}MD5`), never as the old value.

### Argon2 hashes and the memory budget

Talaan 0.6.0 and later refuse an imported `{ARGON2}` hash that needs more memory than the server
budgets for password checks: `[limits] max_concurrent_hashes` × `[password] argon2_memory_kib`
(defaults: the CPUs, at most 4, × 19 MiB). A hash made with 64 MiB by another system is over it on a
2-CPU server. Such an entry isn't added: talaan-migrate lists it as failed (result 19) and carries on
with the rest. Before migrating such hashes, raise those settings, or plan to reset those passwords.
[Upgrading to 0.6.0](../install/upgrading-to-0.6.0.md#imported-argon2-hashes-above-the-memory-budget-stop-logging-in)
shows how to check the costs.

### Must-change marks (`pwdReset`)

An OpenLDAP export can carry `pwdReset: TRUE` from old resets, and the mark is migrated. Talaan 0.6.0
enforces it: those users can sign in, but must change their password before they can do anything
else. The report lists them. To migrate them without the mark, run again with `--clear-pwd-reset`
(or delete `pwdReset` from those entries in the source). It's a warning, not a blocker: without the
option, the migration runs with the marks kept. See
[Upgrading to 0.6.0](../install/upgrading-to-0.6.0.md#stale-pwdreset-true-marks-now-lock-users-into-a-password-change).

## After the migration

- **Users without a usable password** (always the case for AD): set one through the
  [web UI](web-ui.md) (*Set password*), SCIM, or LDAP Password Modify, or let your identity
  provider (Keycloak, Authentik) send its reset mail.
- **Nested groups** (AD, FreeIPA): if the report says groups contain groups, turn on
  `[schema] nested_groups = true` so `memberOf` and access rules follow them.
- **Point your applications** at Talaan, using the [integrations](integrations.md) settings.
- **Delete** any LDIF file you wrote: it holds password hashes.

## Leaving Talaan

<!-- e2e: id=migrate-export needs=skip:example-hosts -->
```sh
talaan-migrate --from ldap://talaan:389 --base dc=example,dc=org \
  --bind-dn cn=admin,dc=example,dc=org --password-file talaan-admin.pw --to export.ldif
```

Talaan never hands out password hashes over LDAP, so this export has none. For a complete copy
including hashes and the full history, use [`talaan backup`](backup-restore.md).

## Limits

- Values of one attribute are a set in LDAP, so their order is not kept when writing over LDAP
  (LDIF keeps it byte for byte).
- AD: no passwords, and no computers, GPOs or Kerberos. Those belong to a Windows domain
  ([why](multi-domain.md#why-not-kerberos-trusts-and-group-policy)).
- One `--suffix-map` per run; for several naming contexts, run once per context.
