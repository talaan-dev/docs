# Talahuluganan: the dictionary

*Talahuluganan (Tagalog) — a dictionary, a glossary. The words you meet around Talaan.*

> *Talahuluganan* is Tagalog for a dictionary or glossary, from *kahulugan*, "meaning".
> Here are the words you meet around Talaan, in plain language.

## Talaan words

**Talaan**
: Tagalog for a register or record book. Our directory server, which keeps a record of every
  change.

**Log** (the change log)
: The append-only list of every change ever made. The directory you see is built from it.

**Event**
: One entry in the log: what changed (`added`, `modified`, `deleted`), which entry, who did
  it, when, and the entry's state afterwards.

**Sequence number** (`seq`)
: An event's position in the log: 1, 2, 3, ... with no gaps. "As of seq 42" means "right after
  the 42nd change".

**Log position / log head**
: The `seq` of the newest event. Shown as *Log position* on the dashboard.

**Time travel**
: Searching the directory as it was at a past `seq` or time.

**As-of control**
: The LDAP control (`2.25.203361157072571637504597907948600948491`) that asks for time travel.
  The `2.25` prefix is the standard arc for identifiers made from a UUID, so it needs no
  registration. In a paged search it must be the same on every page, and from 0.8.0 the search
  time limit also bounds reading the history it asks for.

**Point-in-time restore**
: Rebuilding a directory from a backup, stopping at a chosen moment.

**Module**
: An optional part (api, scim, metrics, webhooks, otlp, ldaps), built in with a Cargo feature
  and switched with `talaan config enable|disable`.

**Primary / replica**
: The primary accepts changes; replicas copy its log and serve reads. See [Replication](../guides/replication.md).

**Referral**
: An LDAP answer saying "ask that server instead"; replicas send one for writes.

**Access rule (ACL)**
: Who may read, write, add or delete in a subtree. See [Access control](../guides/access-control.md).

**Lockout**
: Refusing logins for a while after repeated failures, per account and per address.

**Throttling**
: Refusing requests above a rate, to protect the server.

**Historical index**
: Every value every entry ever had, so searches in the past are as fast as normal ones.

**Kodigo**
: Filipino for a cheat sheet. [Ours](kodigo.md).

## LDAP words

**Directory**
: A database of people, groups and devices, organised as a tree and read far more often than
  written.

**Entry**
: One object in the directory, like a user or a group. A set of attributes plus a DN.

**DN** (distinguished name)
: An entry's full name and place in the tree, read from left (the entry) to right (the root):
  `uid=juan,ou=people,dc=example,dc=org`.

**RDN** (relative distinguished name)
: The leftmost part of a DN, e.g. `uid=juan`.

**Suffix / base DN**
: The root of your tree, e.g. `dc=example,dc=org`.

**Attribute**
: A named field with one or more values: `mail`, `cn`, `member`.

**objectClass**
: Says what kind of entry it is: `inetOrgPerson` (a person), `groupOfNames` (a group),
  `organizationalUnit` (a folder).

**Operational attribute**
: Kept by the server, not by you: `entryUUID`, `createTimestamp`, `modifyTimestamp`,
  `creatorsName`, `modifiersName`. Returned only when asked for (`+`).

**Bind**
: Logging in to LDAP with a DN and a password.

**Root DN / admin**
: The superuser, `cn=admin,<suffix>`. Not stored as an entry.

**Root DSE**
: The nameless entry (`""`) that describes the server: versions, controls, suffix.

**Filter**
: A search condition in parentheses: `(&(objectClass=inetOrgPerson)(uid=j*))`.

**Scope**
: How far a search looks: `base` (one entry), `one` (its children), `sub` (the whole subtree).

**Control**
: An optional extra attached to an LDAP request that changes how the server handles it.

**LDIF**
: The text format for LDAP entries and changes, used by `ldapadd` and `ldapmodify`.

**Naming context**
: A tree the server holds, with its own root (suffix). A server can hold several.

**Paged results**
: Asking for a large search result in pages (RFC 2696). From 0.8.0 each walk reads one snapshot of the
  directory, so writes made between pages neither skip nor repeat entries. The cookie that links the pages
  expires 15 minutes after page 1 and is signed with the key in `paging_key_file`.

**memberOf**
: The groups a user belongs to, computed from the groups' `member` values.

**SASL PLAIN**
: Logging in by sending the user name and password inside SASL (RFC 4616); only over TLS.

**Password Modify**
: The standard LDAP operation behind `ldappasswd` (RFC 3062).

**LDAPS / StartTLS**
: LDAP over TLS from the first byte (port 636; Talaan uses 3636) / upgrading a plain
  connection to TLS.

## Everything else

**SCIM**
: A standard REST API (RFC 7643/7644) for creating and managing users and groups, used by
  identity providers and SaaS apps.

**Argon2id**
: A deliberately slow, memory-hungry password hash that makes guessing passwords expensive.

**redb**
: The embedded database Talaan stores its log in. No separate server needed.

**OpenMetrics / Prometheus**
: The text format for metrics at `/metrics`, and the system that collects them.

**OpenTelemetry (OTLP)**
: The standard for sending traces; `OTLP` is its wire protocol.

**CloudEvents**
: A standard envelope for events, used by Talaan's webhooks.

**SBOM / provenance / cosign**
: A list of everything inside the image / a signed record of how it was built / the tool
  that signs and verifies images.

**Raft**
: A way for several servers to agree on one log, and to pick a new leader by themselves when one fails. Talaan clusters use it from 0.3.0 (talaan-raft).
