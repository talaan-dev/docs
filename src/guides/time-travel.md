# Time travel and history

Talaan never overwrites. Every change is appended to the log with a **sequence number**
(`seq`), the **time**, and the **actor** who made it. That gives you three tools.

## 1. Search the past

Attach the **as-of control** to any search. Its value is a log sequence number (`42`) or an
RFC 3339 time (`2026-11-29T10:00:00Z`).

**ldapsearch**

```sh
ldapsearch -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W -b dc=example,dc=org \
  -e "2.25.203361157072571637504597907948600948491=$(printf %s 2026-11-29T10:00:00Z | base64)" \
  '(uid=juan)' mail
```
`-e OID=value` is OpenLDAP's syntax for sending any control. Its `ldapsearch` base64-decodes
the value, so encode the time (or log position) with `base64` as above.


**HTTP**

```sh
curl -s -u admin:"$PW" \
  'localhost:8080/api/v1/search?filter=(uid=juan)&attrs=mail&asOf=2026-11-29T10:00:00Z'
```


**Rust (ldap3)**

```rust
use ldap3::controls::RawControl;
let ctrl = RawControl {
    ctype: "2.25.203361157072571637504597907948600948491".into(),
    crit: true,
    val: Some(b"2026-11-29T10:00:00Z".to_vec()),
};
let (entries, _) = ldap.with_controls(ctrl)
    .search("dc=example,dc=org", Scope::Subtree, "(uid=juan)", vec!["mail"])
    .await?.success()?;
```


The root DSE lists the control under `supportedControl`, so clients can detect it.

## 2. An entry's story

```sh
curl -s -u admin:"$PW" 'localhost:8080/api/v1/history?dn=uid=juan,ou=people,dc=example,dc=org' | jq
```

```json
[
  { "seq": 4, "at_ms": 1764410000000, "actor": "cn=admin,dc=example,dc=org", "kind": "added",    "entry": { "...": "..." } },
  { "seq": 9, "at_ms": 1764413600000, "actor": "cn=api",                     "kind": "modified", "entry": { "...": "..." } }
]
```

Each event carries the full entry *after* the change, without the password hash. Users may
read their own history; the admin may read anyone's.

## 3. The change feed

Every change, in order, for other systems to follow:

```sh
curl -s -u admin:"$PW" 'localhost:8080/api/v1/events?after=0&limit=100'
```

Store the last `seq` you processed and ask for `after=<that seq>` next time. Unlike webhooks,
the feed never misses anything.

## How fast is it?

A time-travel search rebuilds the directory up to the requested point by replaying the log.
For small directories this is as fast as a normal search; it slows down as the log grows.
Snapshots in v0.2 will keep it fast. See [Speed tests](../performance/benchmarks.md).
