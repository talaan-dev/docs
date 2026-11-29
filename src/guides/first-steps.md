# First steps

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

Passwords are hashed with Argon2id as they are stored, and are never returned by a search.

## Find them

```sh
ldapsearch -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W \
  -b dc=example,dc=org '(&(objectClass=inetOrgPerson)(cn=juan*))' cn mail
```

## Log in as the user

```sh
ldapwhoami -H ldap://localhost:3389 -D uid=juan,ou=people,dc=example,dc=org -W
# dn:uid=juan,ou=people,dc=example,dc=org
```

## Let users change their own password

With `ldappasswd` (the Password Modify extended operation):

```sh
ldappasswd -H ldap://localhost:3389 -ZZ -D uid=juan,ou=people,dc=example,dc=org -W -A -S
```

Or by replacing `userPassword` directly:

```sh
ldapmodify -H ldap://localhost:3389 -D uid=juan,ou=people,dc=example,dc=org -W <<'EOF'
dn: uid=juan,ou=people,dc=example,dc=org
changetype: modify
replace: userPassword
userPassword: a-new-long-password
EOF
```

## The same, over SCIM

With an API token (`api_token` / `TALAAN_API_TOKEN`), or HTTP Basic as `admin`:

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
| Bind DN | a service account, or `cn=admin,dc=example,dc=org` |
| Base DN for users | `ou=people,dc=example,dc=org` |
| User filter | `(uid=%s)` or `(&(objectClass=inetOrgPerson)(uid=%s))` |
| Group base | `ou=groups,dc=example,dc=org`, membership attribute `member` |
