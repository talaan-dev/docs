# Changelog

Notable changes to the documentation, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), but the docs aren't versioned: the site always
documents the latest Talaan release (with what's planned marked as such), so entries are dated, not
numbered. Changes to Talaan itself are in the [changelog page](https://talaan-dev.github.io/docs/reference/changelog.html).

## 2026-11-30

### Changed
- "What makes Talaan different" is now **"Why Talaan: compared with other LDAP servers"**: a 30-second summary,
  a side-by-side table with OpenLDAP, 389 DS / FreeIPA, Active Directory, lldap, Kanidm, glauth and ApacheDS
  (each claim linked to that project's own docs), the gaps Talaan fills, where it is easier, where it is not the
  right choice yet, and the environments we build and test. Talaan's numbers are measured on 0.5.0.
- Sizes, memory and speed on the intro, modules and time-travel pages are now the 0.5.0 measurements
  (they were v0.2's). Removed two outdated "until v0.2" / "until Raft" limits.
- Earlier documentation changes for Talaan 0.3 to 0.5 are listed per release on the site's
  [changelog page](src/reference/changelog.md).

### Fixed
- The `ldapsearch` time-travel example (time-travel guide, Kodigo) did not work: OpenLDAP's `ldapsearch -e OID=value`
  base64-decodes the value, so `=:2026-…` failed with "Unable to parse value of general control". It now encodes
  the time with `base64`. Found and verified on Talaan 0.5.0 with OpenLDAP 2.6.8 by Carl.

## 2026-11-29 (v0.2)

### Changes
- Hosted on GitHub Pages with mdBook (was GitBook format).
- New pages: access control, security, replication, several domains, integrations, LDAP support, changelog; all pages updated for v0.2.

## 2026-11-29

### Added
- First version of the documentation.
