# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## 2026-11-30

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
