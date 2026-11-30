# Web UI

> **New in 0.4.0.** Built by [talaan-web](https://github.com/talaan-dev/talaan-web), a module of
> the server: no separate program, served under `/ui` on the HTTP port.

Browse, search, edit and time-travel the directory in a browser.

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

Make the key with `head -c 48 /dev/urandom > /etc/talaan/web-session.key` (readable by Talaan only).

Then open `https://talaan.example.org/ui` and log in with any DN or uid and its password.

With Helm:

```sh
kubectl patch secret talaan -p "{\"data\":{\"web-session-key\":\"$(base64 -w0 web-session.key)\"}}"
helm upgrade talaan talaan/talaan --reuse-values \
  --set modules.web=true --set web.sessionSecretKey=web-session-key
```

(`web.sessionSecretKey` names a key in the chart's `existingSecret`.)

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

```sh
git clone https://github.com/talaan-dev/talaan-web && cd talaan-web
cargo run --example demo
```

Open <http://127.0.0.1:8099/ui> and log in as `cn=admin,dc=example,dc=org` / `adminpw`.
