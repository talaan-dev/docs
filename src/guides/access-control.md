# Access control

Who may read and change what is decided by **access rules**. A rule says *who* may do
*what* in *which subtree*, optionally only for some attributes.

```toml
[[acl]]
subtree = "ou=people,dc=example,dc=org"
who = "group:cn=helpdesk,ou=groups,dc=example,dc=org"
allow = ["read", "write"]
attributes = ["telephoneNumber", "mail"]     # omit for all attributes
```

## The parts of a rule

| Field | Values |
|---|---|
| `subtree` | a DN; the rule covers it and everything below. `""` covers everything. |
| `who` | `anyone`, `anonymous`, `users` (anyone logged in), `self` (the entry itself), `dn:<dn>`, `group:<dn>` (members via `member`, `uniqueMember` or `memberUid`) |
| `allow` | `read` (search, compare, history), `write` (change attributes), `add` (create entries), `delete` (delete and rename) |
| `attributes` | limit `read` and `write` to these attributes |

## How rules combine

* **Allow only.** An action is allowed when *any* rule allows it. There are no deny rules,
  so the result never depends on rule order.
* **The admin** (`cn=admin,<suffix>`, and the API token) is never limited by rules.
* **Built-in rules** apply unless you set `access.keep_default_rules = false`:
  logged-in users may read everything, and every user may change their own password.
* **Secrets are never readable.** `userPassword` is never returned, whatever the rules say.
* **Filters see only what you may read.** A search cannot probe hidden values: if you may
  read only `cn`, a filter on `mail` matches nothing. A filter on `userPassword` matches nothing for anyone
  (from 0.5.2).
* **Lockout can be the admin's.** With `[access] admin_only_account_state = true` (from 0.5.2; the default from
  0.6.0), no rule grants `talaanLockedUntil` or `pwdAccountLockedTime`: only the configured admin (or the API
  token) locks, unlocks or disables an account. Off, a rule that writes them lets its users unlock and disable.
  From 0.6.0 (*not released yet*) the same goes for writing `pwdReset` directly. But **a password reset can
  still ask for "must change at next login"**: whoever may reset that person's password (write
  `userPassword` on their entry) can mark it, even with the setting on, because it only adds a
  restriction to a password they may set anyway. Clearing the mark stays with the person's own
  password change, or the admin. With `admin_only_account_state` off (the 0.5.x default), the
  access rules decide: whoever may write `pwdReset` on an entry can also set or clear it. Turn the
  setting on if only the admin should.
* **Renaming** needs `delete` where the entry is and `add` where it goes.

## Recipes

**Lock reading down to an application account**

```toml
[access]
keep_default_rules = false

[[acl]]
subtree = "dc=example,dc=org"
who = "dn:cn=gitea,ou=services,dc=example,dc=org"
allow = ["read"]

[[acl]]
subtree = "dc=example,dc=org"
who = "self"
allow = ["read", "write"]
attributes = ["userPassword", "telephoneNumber"]
```

**A public phone book** (no login needed, names and numbers only)

```toml
[[acl]]
subtree = "ou=people,dc=example,dc=org"
who = "anonymous"
allow = ["read"]
attributes = ["cn", "telephoneNumber", "mail"]
```

**Delegated administration** of a branch: see [Several domains](multi-domain.md).

On Kubernetes, put rules under `acl.rules` in the Helm values.
