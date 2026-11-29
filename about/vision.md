# Vision: why we built Talaan

## The vision

**A directory you can trust because it can show its work.**

Every company keeps a list of who its people are and what they may do. That list decides
who can log in to email, servers, wikis and payroll. Yet in most organisations nobody can
answer simple questions about it:

* *Who removed Maria from the `finance` group, and when?*
* *Could Juan log in to the VPN last Tuesday at 3 pm?*
* *Somebody's bulk import broke 400 accounts an hour ago. Can we go back to just before it?*

We think a directory should answer all three, out of the box, from any client that already
speaks LDAP. That is Talaan: a register that keeps its own history.

## Why we built it

**Directories were built before audit trails were expected.** OpenLDAP and 389 Directory
Server are fast and proven, but they store only the present. History is an add-on you have
to configure (`accesslog`, the retro changelog), and even then you cannot *search the past*.

**Modern alternatives traded LDAP away to get simplicity.** lldap is small and friendly, but
handles only users and groups. Kanidm is excellent, but its LDAP side is read-only. Many
applications, appliances and Linux tools still need a full read/write LDAP server.

**Running an identity stack is too heavy for small teams.** A typical setup is a directory,
an identity provider in front of it, a sync job between them, and backups of each. That is
a lot of moving parts for a team of five, or a homelab.

## What we believe

1. **History is a feature, not a log file.** If the server keeps every change, it should let
   you use them: search the past, see an entry's story, restore to a moment.
2. **Small is a feature.** One binary, no runtime, no database to install. Pick only the
   modules you need.
3. **Standards over lock-in.** LDAP, SCIM, OpenMetrics, OpenTelemetry, CloudEvents, OCI,
   Helm. Talaan should plug into what you already run.
4. **Safe by default.** Memory-safe Rust, Argon2id passwords, secrets never returned or logged,
   non-root containers.
