# LDAP support

## Operations (RFC 4511)

| Operation | Supported |
|---|---|
| Bind: simple | ✅ |
| Bind: SASL PLAIN | ✅ over TLS |
| Bind: SASL EXTERNAL | ✅ 0.3.0: TLS client certificates, when `ldap.client_ca` is set |
| Bind: SASL GSSAPI (Kerberos) | ❌ does not fit; see [Several domains](../guides/multi-domain.md#why-not-kerberos-trusts-and-group-policy) |
| Search | ✅ all scopes; filters and, or, not, =, \*, substrings, >=, <=, ~= (as =) |
| Compare | ✅ |
| Add, Modify, Delete | ✅ |
| Modify DN (rename, move) | ✅ entries and whole subtrees |
| Abandon, Unbind | ✅ |
| Extensible-match filters | ✅ talaan-ldap 0.4.3 and 0.5.1 (with talaan-core 0.4.22): the AD bitwise rules `1.2.840.113556.1.4.803` (all bits) and `1.2.840.113556.1.4.804` (any bit) on integer attributes (32-bit flag words), and `(attr:=value)` with no rule (equality). ❌ every other rule is *undefined*: it matches nothing, and so does a NOT over it |

## Controls

| Control | OID |
|---|---|
| Talaan as-of (time travel) | `2.25.203361157072571637504597907948600948491` |
| Simple paged results (RFC 2696) | `1.2.840.113556.1.4.319` |
| ManageDsaIT (RFC 3296), 0.3.0 | `2.16.840.1.113730.3.4.2` |
| Password Policy (draft-behera-ldap-password-policy-10 §6), 0.7.0 | `1.3.6.1.4.1.42.2.27.8.5.1` |

Other controls are ignored when not critical and refused (`unavailableCriticalExtension`)
when critical, as RFC 4511 requires.

**Password Policy (0.7.0).** A bind that sends the Password Policy request control gets the response control when
it succeeds. For a user whose password must change at the next login (`pwdReset: TRUE`), the response says
`changeAfterReset`. For any other user the control has an empty value. A wrong password gets no control, whatever
the account's state, and neither does a bind whose must-change lookup fails. Only `changeAfterReset` is sent: no expiry, lockout or quality warnings. SSSD 2.8.2 makes the
user change the password (tested end to end in talaan-e2e).

## Extended operations

| Operation | OID |
|---|---|
| WhoAmI (RFC 4532) | `1.3.6.1.4.1.4203.1.11.3` |
| Password Modify (RFC 3062) | `1.3.6.1.4.1.4203.1.11.1`. For your own password, give the current one (`ldappasswd -A -S`); from 0.5.1 it is required |
| StartTLS (RFC 4511 §4.14) | `1.3.6.1.4.1.1466.20037` |

## Server-managed attributes

`entryUUID`, `createTimestamp`, `modifyTimestamp`, `creatorsName`, `modifiersName`,
and the computed `memberOf`. Ask for them by name or with `+`.

## Result codes you may see

| Code | When |
|---|---|
| 3 timeLimitExceeded | 0.5.1: a search ran past `[limits] search_time_limit_ms`; the entries found so far come first |
| 4 sizeLimitExceeded | the client's size limit, or (0.5.1) `[limits] max_search_entries` / `max_paged_entries` for anyone but the admin and `exempt`; the first entries come first (on a paged search, on the last page) |
| 10 referral | a write sent to a read replica, or an operation below a [referral entry](../guides/multi-domain.md#a-child-domain-on-another-server) |
| 13 confidentialityRequired | a password bind without TLS while `require_tls_for_bind` is on |
| 19 constraintViolation | 0.6.0: a new password breaks the [password rules](../guides/security.md#password-rules) (the message names the rule), or, after a reset that asks for a change, the user tries to keep the password they were given |
| 49 invalidCredentials | wrong password, unknown user, or a disabled account |
| 50 insufficientAccessRights | an access rule does not allow it |
| 51 busy | rate-limited, a locked account or address, or (0.5.1) too many password checks at once |
| 53 unwillingToPerform | e.g. removing an entry's RDN value, changing your own `userPassword` with Modify instead of Password Modify (0.5.1), Password Modify of your own password without the current one (0.5.1), time travel to before a [compaction](../guides/backup-restore.md#compaction-dropping-old-history), or (0.6.0) any operation but bind, reading the root DSE and changing their own password, by a user whose password must change at the next login ("change your password first") |
| 65 objectClassViolation | 0.3.0 schema check: a required attribute is missing, or a value has the wrong syntax |

## Binary values (0.3.0)

`jpegPhoto`, `userCertificate`, `cACertificate`, `userSMIMECertificate` and the other binary
attributes keep their bytes exactly. Certificate attributes are returned as `;binary`
(RFC 4522), and `userCertificate;binary` in a request means the same attribute. Over HTTP and
SCIM, binary values are base64.

## Schema (0.3.0)

Standard object classes need their required attributes (`person` needs `cn` and `sn`,
`posixAccount` needs `uid`, `uidNumber`, `gidNumber` and `homeDirectory`, and so on), and
well-known attributes are checked for their syntax (integers, DNs, GeneralizedTime, LDAP URLs).
Classes and attributes Talaan does not know are stored as they are, so applications can keep
their own. Turn the checks off with `[schema] enforce = false`.

## Subschema and computed attributes (0.4.0)

`cn=Subschema` (named by the root DSE's `subschemaSubentry`) lists the attribute types, object
classes, syntaxes and matching rules Talaan knows, with their standard OIDs:

<!-- e2e: id=subschema-anonymous needs=single fresh expect=stdout~objectClasses -->
```sh
ldapsearch -H ldap://localhost:3389 -x -b cn=Subschema -s base '(objectClass=*)' +
```

The schema stays open: attributes Talaan does not list are still stored. Ask by name or with `+`
for the computed attributes `entryDN`, `hasSubordinates`, `numSubordinates` (children you may read
only), `structuralObjectClass` and `subschemaSubentry`. With `[schema] nested_groups = true`,
`memberOf` and access rules that name a group also follow groups inside groups.

## Not supported

Password Policy responses other than `changeAfterReset` (expiry, lockout and quality warnings) are not sent
(see [Controls](#controls)). Lockout and disabled accounts are covered by [Security](../guides/security.md)
and `pwdAccountLockedTime`.
