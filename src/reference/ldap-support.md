# LDAP support

## Operations (RFC 4511)

| Operation | Supported |
|---|---|
| Bind: simple | ✅ |
| Bind: SASL PLAIN | ✅ over TLS |
| Bind: SASL EXTERNAL, GSSAPI | ❌ (EXTERNAL with client certificates is planned) |
| Search | ✅ all scopes; filters and, or, not, =, \*, substrings, >=, <=, ~= (as =) |
| Compare | ✅ |
| Add, Modify, Delete | ✅ |
| Modify DN (rename, move) | ✅ entries and whole subtrees |
| Abandon, Unbind | ✅ |
| Extensible-match filters | ❌ evaluated as *undefined* (match nothing) |

## Controls

| Control | OID |
|---|---|
| Talaan as-of (time travel) | `2.25.203361157072571637504597907948600948491` |
| Simple paged results (RFC 2696) | `1.2.840.113556.1.4.319` |

Other controls are ignored when not critical and refused (`unavailableCriticalExtension`)
when critical, as RFC 4511 requires.

## Extended operations

| Operation | OID |
|---|---|
| WhoAmI (RFC 4532) | `1.3.6.1.4.1.4203.1.11.3` |
| Password Modify (RFC 3062) | `1.3.6.1.4.1.4203.1.11.1` |
| StartTLS (RFC 4511 §4.14) | `1.3.6.1.4.1.1466.20037` |

## Server-managed attributes

`entryUUID`, `createTimestamp`, `modifyTimestamp`, `creatorsName`, `modifiersName`,
and the computed `memberOf`. Ask for them by name or with `+`.

## Result codes you may see

| Code | When |
|---|---|
| 10 referral | a write sent to a read replica |
| 13 confidentialityRequired | a password bind without TLS while `require_tls_for_bind` is on |
| 49 invalidCredentials | wrong password, unknown user, or a disabled account |
| 50 insufficientAccessRights | an access rule does not allow it |
| 51 busy | rate-limited, or a locked account or address |
| 53 unwillingToPerform | e.g. removing an entry's RDN value, binary values |

## Not supported yet

Binary attribute values (`jpegPhoto`, `userCertificate`), schema validation of attribute
syntax, `ppolicy` controls, and SASL EXTERNAL. See [Where we are now](../about/where-we-are.md)
for the plan for each.
