# Several domains, and child domains

## The short answer

Talaan can serve **several domains in one server**, give **child domains their own
administrators**, and, from 0.3.0, point a **child domain at another server** with a referral.
It does not replace Active Directory's *forests, trusts or Windows domain controllers*. The
table says which parts of the Active Directory idea fit, and why.

| Active Directory idea | In Talaan | Why |
|---|---|---|
| A domain (`corp.example.com`) | ✅ a **naming context** (`dc=corp,dc=example,dc=com`) | In LDAP a domain is a subtree with its own root; Talaan serves as many as you configure. |
| A child domain (`branch.corp.example.com`) | ✅ a naming context **below** another one | It is part of the parent tree, so searches from the parent include it. |
| A child domain on **its own server** | ✅ 0.3.0: a **referral** entry (RFC 3296) | The parent stores one entry that says "this subtree lives at `ldap://branch...`"; clients follow it. |
| Delegated administration of a domain or OU | ✅ [access rules](access-control.md) on a subtree | A group gets add/write/delete rights on its subtree only. |
| Several unrelated domains in one place | ✅ several naming contexts | e.g. your company's and a partner's users, kept apart. |
| Global Catalog (search every domain at once) | ✅ by design | One server holds all its naming contexts; a search of the parent also returns referrals to child servers. |
| Domain controllers replicating to each other | ✅ [primary + read replicas](replication.md), or from 0.3.0 a [Raft cluster](replication.md#a-cluster-with-automatic-failover-raft) | One writer at a time; a cluster elects a new one by itself when it fails. |
| Several writable masters at once | ❌ not planned | Two writers can accept conflicting changes. One ordered log is what makes Talaan's history and time travel exact. |
| Forests and trusts between domains | ❌ does not fit | A trust is a Kerberos and Windows security feature, not an LDAP one. |
| Kerberos, Group Policy, joining Windows PCs | ❌ does not fit | That is a Windows domain controller. Use Active Directory or Samba AD. |

## The best way, by situation

| You want | Do this | Why this and not something else |
|---|---|---|
| A few domains or companies, one team runs them | **One server, several naming contexts** | One place to back up, monitor and search. Access rules keep each domain's admins inside it. |
| A branch or subsidiary manages its own users | **Child naming context + access rules** on the same server | Same as above, plus delegation. No second server to keep in sync. |
| A branch must run its own server (another site, another owner, its own uptime) | **A referral** in the parent pointing at the branch server | The parent's tree stays whole for clients, and each server owns its own data and history. |
| The branch must keep working when the link to head office is down | The branch runs **its own server** for its subtree, and head office holds a referral | Each subtree has its own writer, so nothing waits on the WAN. |
| Many readers near users at many sites | **Read replicas** of the server that owns the data | Reads stay local; writes get a referral to the primary. |
| Single sign-on across domains, "trusts" | An **identity provider** (Keycloak, Authentik) with one LDAP provider per domain | Trust is about who may log in where. An IdP does that with OIDC or SAML; LDAP has no trust protocol. |
| Windows PCs, Kerberos tickets, Group Policy | **Active Directory or Samba AD** | Those need a Kerberos KDC, DNS and SMB. Talaan can still hold the non-Windows users. |

## Configure several naming contexts

```toml
suffix = "dc=corp,dc=example,dc=com"            # the primary one; `admin` logs in here
additional_suffixes = [
  "dc=branch,dc=corp,dc=example,dc=com",        # a child domain
  "dc=partner,dc=org",                           # an unrelated domain
]
```

With Helm, escape the commas (Helm splits `--set` values at commas):
`--set 'additionalSuffixes={dc=branch\,dc=corp\,dc=example\,dc=com}'`, or use a values file.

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

## A child domain on another server

> **New in 0.3.0.**

On the **branch server**, make the branch its own suffix:

```toml
suffix = "ou=branch,dc=corp,dc=example,dc=com"
```

On the **parent server**, add one referral entry where the branch hangs in the tree:

```ldif
dn: ou=branch,dc=corp,dc=example,dc=com
objectClass: referral
objectClass: extensibleObject
ou: branch
ref: ldap://branch.example.com:3389/ou=branch,dc=corp,dc=example,dc=com
```

What clients then see from the parent:

| Request | Answer |
|---|---|
| A subtree search from `dc=corp,...` | the parent's entries, plus a *search continuation reference* to the branch server |
| Anything at or below `ou=branch,...` (read or write) | result `referral` (10) with the branch server's URL |
| The same with the **ManageDsaIT** control | the referral entry itself, so you can read, change or delete it |

Most LDAP clients follow referrals when asked to: `ldapsearch -C`, `ldap.OPT_REFERRALS` in
python-ldap, `Context.REFERRAL = "follow"` in Java (JNDI). A client that ignores them simply
does not see the branch.

## Logins in other domains

Users log in with their full DN, e.g. `uid=ana,ou=people,dc=partner,dc=org`. The short
login names that the HTTP API and [API gateways](api-gateways.md) accept (`ana`) refer to the
primary suffix only. Users of a branch on another server log in to that server.

## Why not Kerberos, trusts and Group Policy

These are what make Active Directory a *Windows domain controller*, not a directory:

- **Kerberos** needs a ticket service (KDC), service keys for every host, and clocks kept in
  step. That is a second security system with its own attacks to defend. Talaan stays small by
  doing LDAP and SCIM well. For single sign-on, put an identity provider in front of it.
- **Trusts** let one Kerberos realm accept another's tickets. Without Kerberos there is nothing
  to trust. The LDAP way is a referral (where data lives); the web way is an IdP federating
  several directories (who may log in).
- **Group Policy** is Windows configuration delivered over SMB. Use Ansible, Puppet or an MDM
  for Linux and macOS, and AD for Windows PCs.

If you need any of these, run Active Directory or Samba AD for the Windows side. Talaan can
still be the directory for everything else, and Keycloak can read both.
