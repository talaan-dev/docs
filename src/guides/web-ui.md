# Web UI

> **New in 0.4.0.** Built by [talaan-web](https://github.com/talaan-dev/talaan-web), a module of
> the server: no separate program, served under `/ui` on the HTTP port.

Browse, search, edit and time-travel the directory in a browser. This page is the classic UI, the
default. Talaan 0.6.0 adds an optional modern one, with an org chart and a page of your own with a
password change:
[choosing a web UI](choosing-a-web-ui.md).

- **Browse and search.** A bare word finds people by uid, name or mail; `(filter)` syntax works too.
- **History.** Every change to an entry: who made it, when, and which attributes it touched.
- **Time travel.** See any entry, and what was under it, as it was at a change number or a moment
  (`2026-11-30T14:00:00Z`). The page turns amber, so you can't mistake the past for now. See
  [Time travel](time-travel.md).
- **Change.** Edit attributes as `name: value` lines, add and delete entries, set passwords,
  unlock accounts.

## Turn it on

```toml
[modules]
web = true

[web]
# Signs the login cookies. Without it, a random key per process: logins end at every restart.
session_secret_file = "/etc/talaan/web-session.key"
# secure_cookie = true   # see "Behind an ingress" below
```

Make the key with `openssl rand -base64 48 > /etc/talaan/web-session.key` (readable by Talaan
only). It must be at least 32 bytes.

Then open `https://talaan.example.org/ui` and log in with any DN or uid and its password.

With Helm:

<!-- e2e: id=web-ui-helm needs=k8s after=k8s-install -->
```sh
openssl rand -base64 48 > web-session.key   # the key, the same for every pod
kubectl -n talaan patch secret talaan -p "{\"data\":{\"web-session-key\":\"$(base64 -w0 web-session.key)\"}}"
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} --reuse-values \
  --set modules.web=true --set web.sessionSecretKey=web-session-key
```

(`web.sessionSecretKey` names a key in the chart's `existingSecret`.)

## Using it, step by step

The screenshots come from talaan-web's demo directory (`dc=example,dc=org`, see the end of this
page), logged in as the admin.

### 1. Log in

Open `/ui` and log in with a user name (`uid`), a full DN, or `admin`. Wrong passwords count
towards the same [lockout](security.md#login-lockout) as LDAP binds.

![The login page](images/web-ui/01-login.png)

### 2. Browse

You start at the top of the directory. *Under this entry* lists the entries one level down;
click one to go there. The trail above the DN takes you back up. *Kept by the server* opens the
attributes Talaan maintains itself (timestamps, `entryUUID`, `memberOf`).

![The top of the directory, with ou=groups and ou=people under it](images/web-ui/02-browse.png)

### 3. Search

Type in the box at the top: a bare word finds people by `uid`, name or mail; an LDAP filter such
as `(mail=*@example.org)` works too.

![Search results for "alice"](images/web-ui/03-search.png)

### 4. Look at an entry

An entry page shows its attributes, what is under it, and on the right everything you can do
with it.

![Alice's entry](images/web-ui/04-entry.png)

### 5. See its history

*Every change to this entry* lists each change: its change number, what it touched, who made it
and when. Changes the server makes itself (here a lockout after failed logins) are recorded as
`cn=talaan`.

![Three changes to bong, numbered #5, #8 and #9: created, title changed, locked by the server](images/web-ui/05-history.png)

### 6. Travel in time

*See it then* (or a change number or a time in *As it was at*) shows the entry, and everything
under it, as it was right after that change. The page turns amber so you can't mistake the
past for now; *Back to now* leaves it. Nothing can be changed while you look at the past.

The numbers are the directory's change numbers, which count every change to any entry, so they
jump (#5, #8, #9 for bong). Time travel uses the same number: *See it then* on #5 opens the amber
page at "change #5". (Up to Talaan 0.4 the history numbered an entry's own changes 1, 2, 3, which
didn't match.)

![The entry uid=bong as it was after change 5, on an amber page](images/web-ui/06-time-travel.png)

### 7. Edit attributes

*Edit attributes* opens the entry as `name: value` lines. Repeat a name for more values, delete a
line to remove a value, then *Save*. The access rules decide what you may change.

![Editing carmen: a title line added](images/web-ui/07-edit.png)

The entry shows the change at once, and its history records you as the one who made it.

![Carmen's entry with the new title](images/web-ui/08-saved.png)

### 8. Add an entry

*Add an entry under it* creates a child of the entry you are on: give the first part of the DN
(`uid=dana`) and the attributes. `objectClass: inetOrgPerson` needs `cn` and `sn`.

![Adding uid=dana under ou=people](images/web-ui/09-add.png)

### 9. Set a password, unlock an account

On a person's entry, *New password* and *Set password* replace the password (it must meet the
server's [password rules](security.md#password-rules), 8 characters or more by default; it is stored as an
Argon2id hash and never shown). On **your own** entry you also type
your current password (from 0.5.1): a wrong one counts as a failed login, and your other web
sessions end once the change is made. An administrator setting someone else's password does not
need theirs; that change is recorded with who made it, and it ends all of that person's web
sessions too (so does a change through LDAP or SCIM). An account locked by failed logins
says so in a red bar, and *Unlock account* lifts the lock at once.

**Ask for a new password at the next login** (0.6.0, unchecked; shown only when the server enforces
it, and never for your own password) makes the person choose a new password before anything else.
They land on *Change your password* ("Your password was reset. Choose a new one to continue.")
right after logging in, and every other page sends them back there until they've changed it. Linux
logins through `nslcd` fail until then. SSSD logins let them in until 0.7.0, which holds SSSD users to the change too
([details](../install/upgrading-to-0.6.0.md), [0.7.0](../install/upgrading-to-0.7.0.md)).

![A locked account, with a new password typed in and the Unlock button](images/web-ui/10-change.png)

To delete an entry, tick *I'm sure* and press *Delete entry*; it stays in the history, so time
travel can still show it.

## Who can do what

Every page runs as the logged-in user: the same [access rules](access-control.md), lockout and rate
limits as LDAP, and every change is recorded with that user as the actor. A user who may only read
their own entry sees only that; the *Edit*, *Delete* and *Unlock* buttons do nothing for someone
the rules don't allow.

## Security

- Logins are signed cookies: HttpOnly, SameSite=Strict, valid 8 hours. Every form carries a CSRF
  token.
- The pages contain no scripts, and the Content-Security-Policy forbids them.
- Passwords are never shown, not even as hashes.

### Behind an ingress or load balancer

The cookie gets the `Secure` flag automatically when Talaan itself serves HTTPS (`[http] tls_cert`).
When an ingress or load balancer terminates HTTPS in front of Talaan, Talaan only sees plain HTTP,
so tell it:

```toml
[web]
secure_cookie = true
```

Helm: `--set web.secureCookie=true`. Without it the login cookie is sent without `Secure`.

## In a cluster

Give every member the **same** `session_secret_file` (the chart does this from the Secret), so a
login works on whichever member the load balancer picks. Reads are answered by any member; a change
made on a follower says which member is the leader, so you can repeat it there.

## Try it without a server

<!-- e2e: id=web-ui-demo needs=skip:build-box -->
```sh
git clone https://github.com/talaan-dev/talaan-web && cd talaan-web
cargo run --example demo
```

Open <http://127.0.0.1:8099/ui> and log in as `cn=admin,dc=example,dc=org` / `adminpw`.
