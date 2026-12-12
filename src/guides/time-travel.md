# Time travel and history

<!-- e2e-page: needs=single after=first-steps-add -->

Talaan never overwrites. Every change is appended to the log with a **sequence number**
(`seq`), the **time**, and the **actor** who made it. That gives you three tools.

## 1. Search the past

Attach the **as-of control** to any search. Its value is a log sequence number (`42`) or an
RFC 3339 time (`2026-11-29T10:00:00Z`).

**ldapsearch**

<!-- e2e: id=time-travel-ldap now=2026-11-29T10:00:00Z expect=stdout~juan@example.org -->
```sh
ldapsearch -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W -b dc=example,dc=org \
  -e "2.25.203361157072571637504597907948600948491=$(printf %s 2026-11-29T10:00:00Z | base64)" \
  '(uid=juan)' mail
```
`-e OID=value` is OpenLDAP's syntax for sending any control. Its `ldapsearch` base64-decodes
the value, so encode the time (or log position) with `base64` as above.


**HTTP**

<!-- e2e: id=time-travel-http now=2026-11-29T10:00:00Z expect=stdout~juan@example.org -->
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

In a [paged search](../reference/ldap-support.md#paged-results), send the same as-of value on every page; a
different value on a later page is refused (protocolError, 2). From 0.8.0, the search time limit
(`[limits] search_time_limit_ms`) also covers the replay of history: an as-of search that runs past it stops
at the limit: the search returns timeLimitExceeded (LDAP result 3), the same as a search past its time limit.

## 2. An entry's story

<!-- e2e: id=time-travel-history expect=stdout~uid=juan -->
```sh
curl -s -u admin:"$PW" 'localhost:8080/api/v1/history?dn=uid=juan,ou=people,dc=example,dc=org' | jq
```

```json
[
  { "seq": 4, "at_ms": 1764410000000, "actor": "cn=admin,dc=example,dc=org", "kind": "added",    "entry": { "...": "..." } },
  { "seq": 9, "at_ms": 1764413600000, "actor": "cn=api",                     "kind": "modified", "entry": { "...": "..." } }
]
```

Each event carries the full entry *after* the change, without the password hash. Anyone who
may read an entry may read its history, with every value it ever had: under the default access
rules, that is every logged-in user, for every entry. Users may also read their own entry's
history, and the admin may read anyone's. Old values stay until you erase them
([keeping history, and erasing it](#keeping-history-and-erasing-it)), so decide what to store
with that in mind.

From 0.6.0, each event shows only the attributes the reader may read, as search does. Up to
0.5.1, a user's own history also showed attributes the rules hide from them. A user still sees
every change to their own entry, with when and by whom, even a change that touched only hidden
attributes ([where we are](../about/where-we-are.md)).

## 3. The change feed

Every change, in order, for other systems to follow:

<!-- e2e: id=time-travel-events expect=stdout~"seq" -->
```sh
curl -s -u admin:"$PW" 'localhost:8080/api/v1/events?after=0&limit=100'
```

Store the last `seq` you processed and ask for `after=<that seq>` next time. Unlike webhooks,
the feed never misses anything.

## Keeping history, and erasing it

History keeps every value an entry ever had, deleted entries included, and anyone who may read an
entry today may read its past values too. To erase personal data for good:

1. Remove the history before a point with `talaan compact` on a single server ([backup and
   restore](backup-restore.md#compaction-dropping-old-history); up to 0.6.2, compaction could also
   leave gaps in the history after the cut-off, see the known issue there). A deleted entry's values go; a
   one-line delete record stays (its DN, who deleted it and when), so replicas that were behind
   still learn it is gone. A DN such as `uid=juan,...` can itself be personal data.
2. Delete or let expire the backups made before that point: they still hold the old values.

On a cluster, run `talaan compact` on a member: from 0.8.0 the leader cuts the same history on every member
(see [backup and restore](backup-restore.md#compaction-dropping-old-history)). Before 0.8.0, restore into a
single server and start a new cluster from it.

## How fast is it?

A time-travel search uses the historical index (since v0.2), so it does not slow down as the
directory grows: on 0.5.0, about 9,800 searches/s with 1,000 or 10,000 users. See
[Speed tests](../performance/benchmarks.md).
