# First steps

<!-- e2e-page: needs=single -->

The examples use the suffix `dc=example,dc=org` and the OpenLDAP client tools
(`ldap-utils` on Debian/Ubuntu, `openldap-clients` on Fedora/RHEL).

## What you get on first start

Talaan creates the base entry and two containers:

```
dc=example,dc=org
├── ou=people     users go here
└── ou=groups     groups go here
```

The administrator is `cn=admin,dc=example,dc=org`, with the password you configured. It is
not stored as an entry, like OpenLDAP's root DN.

## Add a user and a group (LDAP)

<!-- e2e: id=first-steps-add -->
```sh
cat > juan.ldif <<'EOF'
dn: uid=juan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: Juan Dela Cruz
sn: Dela Cruz
mail: juan@example.org
userPassword: juan-initial-password

dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: engineering
member: uid=juan,ou=people,dc=example,dc=org
EOF
ldapadd -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W -f juan.ldif
```

Passwords are hashed with Argon2id as they are stored, and are never returned by a search. New
passwords must meet the server's [password rules](security.md#password-rules): 8 characters or more
by default.

## Find them

<!-- e2e: id=first-steps-search expect=stdout~uid=juan -->
```sh
ldapsearch -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W \
  -b dc=example,dc=org '(&(objectClass=inetOrgPerson)(cn=juan*))' cn mail
```

## Log in as the user

<!-- e2e: id=first-steps-whoami pw=juan-initial-password expect=stdout~uid=juan -->
```sh
ldapwhoami -H ldap://localhost:3389 -D uid=juan,ou=people,dc=example,dc=org -W
# dn:uid=juan,ou=people,dc=example,dc=org
```

## Let users change their own password

With `ldappasswd` (the Password Modify extended operation). `-A` asks for the current password,
which Talaan checks like a login; `-S` asks for the new one:

<!-- e2e: id=first-steps-passwd pw=juan-initial-password old=juan-initial-password new=juan-changed-password-1 -->
```sh
ldappasswd -H ldap://localhost:3389 -D uid=juan,ou=people,dc=example,dc=org -W -A -S
```

On a server with a certificate ([security](security.md#encryption)), add `-ZZ` (StartTLS) or use
`ldaps://localhost:3636`, so the passwords don't cross the network in clear.

A user can't change their own password with a plain modify (`ldapmodify` with
`replace: userPassword`, or SCIM): Talaan refuses it, because it can't check the current password
that way. An administrator resets someone else's password without theirs:

<!-- e2e: id=first-steps-admin-reset new=juan-reset-password-2 -->
```sh
ldappasswd -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W -S uid=juan,ou=people,dc=example,dc=org
```

## The same, over SCIM

With an API token (`api_token` / `TALAAN_API_TOKEN`), or HTTP Basic as `admin`:

<!-- e2e: id=first-steps-scim-user expect=stdout~maria -->
```sh
curl -s -u admin:'a-long-admin-passphrase' -H 'content-type: application/scim+json' \
  -d '{"userName":"maria","name":{"givenName":"Maria","familyName":"Clara"},
       "emails":[{"value":"maria@example.org"}],"password":"maria-initial-password"}' \
  localhost:8080/scim/v2/Users
```

Maria can now log in over LDAP as `uid=maria,ou=people,dc=example,dc=org`.

## Point an application at Talaan

Most applications ask for the same few settings:

| Setting | Value |
|---|---|
| Server | `ldap://talaan:3389` (or `ldaps://talaan:3636`) |
| Bind DN | a service account (an entry the [access rules](access-control.md) let read users and groups) |
| Base DN for users | `ou=people,dc=example,dc=org` |
| User filter | `(uid=%s)` or `(&(objectClass=inetOrgPerson)(uid=%s))` |
| Group base | `ou=groups,dc=example,dc=org`, membership attribute `member` |

Searches return at most 5,000 entries (50,000 when paged) for everyone but the admin. If an
application reads the whole directory, such as Keycloak, Authentik or SSSD with enumeration, put its
service account in `[limits] exempt` ([configuration](configuration.md#limits-051)).

## Next

- A browser view of the directory: the [web UI](web-ui.md), or the
  [modern one](choosing-a-web-ui.md).
- Before you rely on it: [backups](backup-restore.md) and [monitoring](monitoring.md).
- More than one server: [replication](replication.md).
- Coming from another LDAP server: [moving to Talaan](migration.md).
