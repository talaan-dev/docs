# Several domains, and child domains

## The short answer

Talaan can serve **several domains in one server** and **child domains with their own
administrators**. It is not a replacement for Active Directory *forests, trusts or Windows
domain controllers*. The table explains which parts of the Active Directory idea fit and why.

| Active Directory idea | In Talaan | Why |
|---|---|---|
| A domain (`corp.example.com`) | ✅ a **naming context** (`dc=corp,dc=example,dc=com`) | In LDAP a domain is a subtree with its own root; Talaan serves as many as you configure. |
| A child domain (`branch.corp.example.com`) | ✅ a naming context **below** another one | It is part of the parent tree, so searches from the parent include it. |
| Delegated administration of a domain or OU | ✅ [access rules](access-control.md) on a subtree | A group gets add/write/delete rights on its subtree only. |
| Several unrelated domains in one place | ✅ several naming contexts | e.g. your company and a partner's users, kept apart. |
| Domain controllers replicating to each other | ✅ partly: [primary + read replicas](replication.md) | One writer, many readers; multi-writer comes with Raft in v0.3. |
| Forests and trusts between domains | ❌ does not fit | Trusts are a Kerberos and Windows security feature, not an LDAP one. |
| Kerberos, Group Policy, joining Windows PCs | ❌ does not fit | That is a Windows domain controller. Use Active Directory or Samba AD. |
| Global Catalog (search every domain at once) | ✅ by design | One server holds all naming contexts; search each, or the parent of a child domain. |

## Configure several naming contexts

```toml
suffix = "dc=corp,dc=example,dc=com"            # the primary one; `admin` logs in here
additional_suffixes = [
  "dc=branch,dc=corp,dc=example,dc=com",        # a child domain
  "dc=partner,dc=org",                           # an unrelated domain
]
```

On first start each one gets its base entry plus `ou=people` and `ou=groups`. The root DSE
lists them all under `namingContexts`, which is how LDAP clients discover them.

## Give a child domain its own administrators

```toml
[[acl]]
subtree = "dc=branch,dc=corp,dc=example,dc=com"
who = "group:cn=branch-admins,ou=groups,dc=branch,dc=corp,dc=example,dc=com"
allow = ["read", "write", "add", "delete"]
```

Members of `branch-admins` manage everything in the branch, and nothing outside it.

## Logins in other domains

Users log in with their full DN, e.g. `uid=ana,ou=people,dc=partner,dc=org`. The short
login names that the HTTP API accepts (`ana`) refer to the primary suffix only.
