# Integrations: Keycloak and other tools

Talaan speaks standard LDAP and SCIM, so most tools that support "an LDAP server" or "SCIM
provisioning" work with it. The table says honestly how each was checked.

| Tool | How it connects | Checked |
|---|---|---|
| **Keycloak** (user federation) | LDAP, read and write | ✅✅ **against a real Keycloak 26.0.8** on Kubernetes (2026-11-30), and its queries in the [end-to-end tests](https://github.com/talaan-dev/talaan-e2e) |
| **Microsoft Entra ID, Okta** (provisioning) | SCIM 2.0 with PATCH | ✅ their PATCH forms, in the end-to-end tests |
| SSSD (Linux logins) | LDAP + StartTLS | ✅ **real SSSD**, Talaan 0.4.4 / chart 0.5.2 (30 Nov 2026), StartTLS against a CA: `getent`, `id`, PAM login, wrong password refused ([test](https://github.com/talaan-dev/talaan-e2e/blob/main/cluster/sssd-test.sh)) |
| Gitea 1.22 / Forgejo | LDAP (via BindDN) | ✅ **real Gitea**, Talaan 0.4.4 / chart 0.5.2 (30 Nov 2026), plain LDAP: login, `memberOf` admin filter, lockout and SCIM-disabled users refused ([test](https://github.com/talaan-dev/talaan-e2e/blob/main/cluster/gitea-test.sh)) |
| Grafana 11.3 | LDAP | ✅ **real Grafana**, Talaan 0.4.4 / chart 0.5.2 (30 Nov 2026), plain LDAP: login, group → role mapping, roles follow group changes ([test](https://github.com/talaan-dev/talaan-e2e/blob/main/cluster/grafana-test.sh)) |
| Authentik 2024.12 | LDAP source | ✅ **real Authentik**, Talaan 0.4.4 / chart 0.5.2 (30 Nov 2026), plain LDAP: users, groups and membership synced, login checks the password against Talaan ([test](https://github.com/talaan-dev/talaan-e2e/blob/main/cluster/authentik-test.sh)) |
| Nextcloud 30 | LDAP backend | ✅ **real Nextcloud**, Talaan 0.4.4 / chart 0.5.2 (30 Nov 2026), plain LDAP: login, groups from `member`, SCIM-disabled users refused ([test](https://github.com/talaan-dev/talaan-e2e/blob/main/cluster/nextcloud-test.sh)) |
| Traefik, nginx, Caddy, Envoy, Emissary, Kong | forward auth (0.3.0) | ✅ **Traefik, nginx and Envoy in CI** from 0.6.0 ([test](https://github.com/talaan-dev/talaan-e2e/blob/main/.github/workflows/real-gateways.yml)); the others by hand. See [API gateways](api-gateways.md) |

The examples use port 3389 (a host install). **On Kubernetes, use the Service**:
`talaan.<namespace>.svc`, port **389** (636 for LDAPS).

Found a tool that misbehaves? Please [open an issue](https://github.com/talaan-dev/talaan/issues)
with the tool's version and its LDAP log.

## On Talaan 0.6.0: three things to set first

- **Search limits are on.** A tool that reads the whole directory (Keycloak's full sync, Authentik's
  sync, SSSD with enumeration, a provisioning tool) stops at 5,000 entries, or 50,000 when paged,
  unless its service account is in `[limits] exempt` ([configuration](configuration.md#limits-051)).
- **New passwords must meet the [password rules](security.md#password-rules)** (8 characters or more
  by default), including passwords a tool sets: Keycloak's registration and resets, SCIM provisioning.
- **Only the admin disables accounts.** A tool that disables leavers (SCIM `active: false`,
  `pwdAccountLockedTime`) must use the API token or the admin, not a directory login
  (`[access] admin_only_account_state`).

[Upgrading to 0.6.0](../install/upgrading-to-0.6.0.md) has the details.

## What tools rely on, and Talaan provides

| Need | Talaan |
|---|---|
| Paged searches (RFC 2696) | ✅ |
| `entryUUID` as a stable id | ✅ on every entry |
| `createTimestamp` / `modifyTimestamp` for incremental sync | ✅ |
| `memberOf` on users | ✅ computed from groups' `member`; filterable |
| Object-class inheritance (`inetOrgPerson` is also `person`) | ✅ |
| Password Modify extended operation (RFC 3062) | ✅ |
| Renames (modrdn) | ✅, and group members follow |
| StartTLS, LDAPS, SASL PLAIN | ✅; SASL EXTERNAL (client certificates) from 0.3.0 |
| Referrals (RFC 3296) | ✅ writes on a replica; from 0.3.0, subtrees held by another server |
| `jpegPhoto`, `userCertificate;binary` | ✅ from 0.3.0 |
| Disabled accounts | ✅ `pwdAccountLockedTime` / SCIM `active` |

## Keycloak

**User federation → Add LDAP provider**:

| Setting | Value |
|---|---|
| Vendor | Other |
| Connection URL | `ldap://talaan-primary.talaan.svc:389` (writable mode needs the primary) |
| Enable StartTLS | on, if Talaan has a certificate |
| Bind DN / credentials | `cn=admin,dc=example,dc=org` or a dedicated service account |
| Edit mode | `WRITABLE` (Keycloak creates and changes users) or `READ_ONLY` |
| Users DN | `ou=people,dc=example,dc=org` |
| Username LDAP attribute | `uid` |
| RDN LDAP attribute | `uid` |
| UUID LDAP attribute | `entryUUID` |
| User object classes | `inetOrgPerson, organizationalPerson` |
| Search scope | Subtree |
| Pagination | on |
| Use password modify extended operation | on (Advanced settings) |
| Sync | "Periodic changed users sync" works; it filters on `modifyTimestamp` |

**What the real test covered** (Talaan from the published Helm chart, Keycloak 26.0.8, a
throwaway namespace): *Test connection* and *Test authentication*; full sync imported every
user; the group mapper put users in their LDAP groups; logins through Keycloak bind to Talaan
and wrong passwords are refused; a user registered in Keycloak is created in Talaan; a password
reset in Keycloak (Password Modify) works against Talaan directly; an edit in Keycloak is written
to Talaan, and Talaan's history names Keycloak's service account as the actor; changed-users sync
works.

> **ℹ️ Note**
>
> Keycloak's default mapper for vendor *Other* writes **first name to `cn`**, not `givenName`.
> To keep `cn` as the full name, edit the *first name* mapper and set its LDAP attribute to
> `givenName`.

**Groups**: add a *group-ldap-mapper* with LDAP Groups DN `ou=groups,dc=example,dc=org`,
group name attribute `cn`, object class `groupOfNames`, membership attribute `member`,
membership type `DN`, and "User groups retrieve strategy" `LOAD_GROUPS_BY_MEMBER_ATTRIBUTE`
(or `GET_GROUPS_FROM_USER_MEMBEROF_ATTRIBUTE`, which Talaan also supports).

With [replicas](replication.md), point a read-only Keycloak at the load-balanced `talaan`
Service, and a writable one at `talaan-primary`.

## Microsoft Entra ID, Okta and other SCIM provisioners

| Setting | Value |
|---|---|
| Tenant / base URL | `https://talaan.example.org/scim/v2` (put TLS in front of port 8080) |
| Authentication | Bearer token: Talaan's `api_token` |

Supported: Users and Groups; create, get, list with `filter=userName eq "..."`, replace (PUT),
**PATCH** (including `active`, `emails[type eq "work"].value`, member add/remove), delete.
Setting `active` to false disables the login. Changing `userName` renames the entry and keeps
its id. Paths Talaan does not map return `400 invalidPath` rather than being dropped.

## SSSD (Linux logins)

Users need POSIX attributes: `objectClass: posixAccount` with `uidNumber`, `gidNumber`,
`homeDirectory`, `loginShell`. Groups need **both** `objectClass: groupOfNames` and
`posixGroup` (with `gidNumber`), and list their members in `member` as DNs.

```ini
[domain/example]
id_provider = ldap
auth_provider = ldap
ldap_uri = ldap://talaan.example.org:3389
ldap_id_use_start_tls = true
ldap_tls_reqcert = demand
ldap_tls_cacert = /etc/sssd/talaan-ca.crt        # the CA of Talaan's certificate; StartTLS fails without it
ldap_search_base = dc=example,dc=org
ldap_user_search_base = ou=people,dc=example,dc=org
ldap_group_search_base = ou=groups,dc=example,dc=org
ldap_default_bind_dn = cn=sssd,ou=services,dc=example,dc=org
ldap_default_authtok = ...
ldap_schema = rfc2307bis
ldap_group_member = member
ldap_group_object_class = groupOfNames           # without it SSSD looks for posixGroup only
```

`sssd.conf` must be mode `0600`, or SSSD refuses to start. Turn on
`security.require_tls_for_bind` in Talaan, so a client that forgets StartTLS cannot send
passwords in the clear.

## Gitea / Forgejo

*Site administration → Authentication sources → LDAP (via BindDN)*: host and port of Talaan,
security protocol StartTLS, bind DN of a service account, user search base
`ou=people,dc=example,dc=org`, user filter `(&(objectClass=inetOrgPerson)(uid=%s))`,
admin filter `(memberOf=cn=gitea-admins,ou=groups,dc=example,dc=org)`, username attribute `uid`,
first name `givenName`, surname `sn`, email `mail`. Or from the command line:

<!-- e2e: id=integrations-gitea needs=skip:third-party-app -->
```sh
gitea admin auth add-ldap --name talaan --security-protocol starttls \
  --host talaan.example.org --port 3389 \
  --bind-dn cn=gitea,ou=services,dc=example,dc=org --bind-password '...' \
  --user-search-base ou=people,dc=example,dc=org \
  --user-filter '(&(objectClass=inetOrgPerson)(uid=%s))' \
  --admin-filter '(memberOf=cn=gitea-admins,ou=groups,dc=example,dc=org)' \
  --username-attribute uid --firstname-attribute givenName --surname-attribute sn \
  --email-attribute mail --synchronize-users --active
```

Talaan's lockout and disabled accounts apply to Gitea logins too. The test ran over plain LDAP
(`--security-protocol unencrypted`); StartTLS is expected to work as for SSSD but was not part
of it.

## Grafana

```toml
[[servers]]
host = "talaan.example.org"
port = 3389
start_tls = true
bind_dn = "cn=grafana,ou=services,dc=example,dc=org"
bind_password = "..."
search_filter = "(uid=%s)"
search_base_dns = ["ou=people,dc=example,dc=org"]

[servers.attributes]
name = "givenName"
surname = "sn"
username = "uid"
email = "mail"
member_of = "memberOf"

[[servers.group_mappings]]
group_dn = "cn=grafana-admins,ou=groups,dc=example,dc=org"
org_role = "Admin"

[[servers.group_mappings]]
group_dn = "*"                 # everyone else who can log in
org_role = "Viewer"
```

Turn it on with `GF_AUTH_LDAP_ENABLED=true`, `GF_AUTH_LDAP_CONFIG_FILE=/etc/grafana/ldap.toml`
and `GF_AUTH_LDAP_ALLOW_SIGN_UP=true`. Keep `ldap.toml` in a Secret: it holds the bind password.
Roles follow group changes at the user's next login. `GET /api/admin/ldap/status` checks the
connection. The test ran with `start_tls = false`.

## Authentik (LDAP source)

*Directory → Federation and Social login → Create → LDAP Source*, or `POST /api/v3/sources/ldap/`:

| Setting | Value |
|---|---|
| Server URI | `ldap://talaan.example.org:3389` |
| Bind CN / password | a service account, e.g. `cn=authentik,ou=services,dc=example,dc=org` |
| Base DN | `dc=example,dc=org` |
| Addition user DN / group DN | `ou=people` / `ou=groups` |
| User object filter | `(objectClass=inetOrgPerson)` |
| Group object filter | `(objectClass=groupOfNames)` |
| Group membership field | `member` |
| Object uniqueness field | `entryUUID` |
| Sync users / groups | on; *sync users' passwords* off (logins check the password against Talaan) |
| User property mappings | the built-in *default-name*, *default-mail*, *openldap-uid*, *openldap-cn* |
| Group property mappings | *openldap-cn* |

> **ℹ️ Note**
>
> Authentik 2024.12 does not sync right after you save the source: syncing runs every two
> hours. Press *Sync* in the source's page, or run `ak ldap_sync <source-slug>` in the worker.

> **⚠️ Warning**
>
> **Use Talaan 0.4.4 or later with Authentik** (or 0.3.x). Authentik's client checks every
> attribute it asks for against Talaan's schema, and 0.4.0 to 0.4.3 don't list
> `distinguishedName`, so the sync fails with *invalid attribute type distinguishedName*. Keep *sync users' passwords* off: it asks for
> Active Directory attributes (`pwdProperties`, `sAMAccountName`) that no non-AD schema defines.

## Nextcloud

Enable the *LDAP user and group backend* app, then:

<!-- e2e: id=integrations-nextcloud needs=skip:third-party-app -->
```sh
occ ldap:create-empty-config                 # prints the config id, e.g. s01
occ ldap:set-config s01 ldapHost talaan.example.org
occ ldap:set-config s01 ldapPort 3389
occ ldap:set-config s01 ldapAgentName cn=nextcloud,ou=services,dc=example,dc=org
occ ldap:set-config s01 ldapAgentPassword '...'
occ ldap:set-config s01 ldapBase dc=example,dc=org
occ ldap:set-config s01 ldapBaseUsers ou=people,dc=example,dc=org
occ ldap:set-config s01 ldapBaseGroups ou=groups,dc=example,dc=org
occ ldap:set-config s01 ldapUserFilter '(objectClass=inetOrgPerson)'
occ ldap:set-config s01 ldapLoginFilter '(&(objectClass=inetOrgPerson)(uid=%uid))'
occ ldap:set-config s01 ldapGroupFilter '(objectClass=groupOfNames)'
occ ldap:set-config s01 ldapGroupMemberAssocAttr member
occ ldap:set-config s01 ldapUserDisplayName cn
occ ldap:set-config s01 ldapEmailAttribute mail
occ ldap:set-config s01 ldapExpertUsernameAttr uid        # otherwise Nextcloud names users by a UUID
occ ldap:set-config s01 ldapExpertUUIDUserAttr entryUUID
occ ldap:set-config s01 ldapExpertUUIDGroupAttr entryUUID
occ ldap:set-config s01 ldapConfigurationActive 1
occ ldap:test-config s01                     # "The configuration is valid"
```

Nextcloud's user search matches the **start** of names by default ("Mar" finds Maria, "a" does
not). That is a Nextcloud setting, not a Talaan limit.
