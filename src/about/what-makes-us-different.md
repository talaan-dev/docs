# Why Talaan: compared with other LDAP servers

## In 30 seconds

- **It keeps every change.** Search the directory as it was at any past time, from ordinary
  `ldapsearch`; read one entry's full history (who, when, what); restore to a point in time.
  Active Directory can mount a snapshot taken earlier and read it over LDAP (`dsamain`); we
  found no other server that answers a search against the live directory as of any past time.
- **LDAP, SCIM 2.0 and a REST API over one store**, in one binary, all on by default, plus a web UI:
  the classic one, or the optional [modern one](../guides/choosing-a-web-ui.md) (0.6.0) with an org
  chart and a time scrubber that shows the organisation on any past date (for directory managers
  in 0.6.0).
- **Safe out of the box** (0.6.0): [password rules](../guides/security.md#password-rules) on every
  path, a stronger-only Argon2id cost, must change at next login, search limits on, and only the
  admin unlocks or disables accounts.
- **High availability is a few Helm values and two Secrets**: a Raft cluster with automatic
  failover, where any member accepts writes. There is no replication agreement to configure.
- **Configured with one TOML file**, not LDIF changes to `cn=config`. Written in Rust.
- **Choose something else** if you need Kerberos, Group Policy or Windows domain join (Active
  Directory, Samba AD, FreeIPA), several writable masters, password history or the `ppolicy`
  responses beyond `changeAfterReset`, or a server with decades of production use.

Details: [side by side](#side-by-side) · [gaps Talaan fills](#gaps-in-other-servers-that-talaan-fills) ·
[where it is easier](#where-talaan-is-easier) · [when not to choose it](#where-talaan-is-not-the-right-choice-yet) ·
[supported environments](#supported-environments)

## What Talaan is

Talaan is an LDAPv3 directory server for the people who run their own logins: homelabs, small
and medium organisations, and platform teams on Kubernetes. Applications such as SSSD, Gitea,
Grafana, Authentik, Nextcloud and Keycloak log in against it over LDAP. Provisioning tools write
to it over SCIM. Every change is kept, so the directory can answer "what did this look like last
Tuesday, and who changed it?".

## Side by side

Everything here is from each project's own documentation, read on 30 November 2026, and is
linked under [Sources](#sources). "—" means we did not find it in that project's documentation;
it does **not** mean "impossible". Talaan's column covers **0.7.x**.
[Tell us](https://github.com/talaan-dev/docs/issues) if we got something wrong.

| | Talaan 0.7 | OpenLDAP 2.6 | 389 DS / FreeIPA | Active Directory | lldap | Kanidm | glauth | ApacheDS |
|---|---|---|---|---|---|---|---|---|
| Language | Rust | C | C | closed source | Rust | Rust | Go | Java |
| Configuration | one TOML file (+ env) | `cn=config` in LDIF (`slapd.conf` deprecated) | `cn=config`, `dsconf` CLI / `ipa` CLI | Windows Server roles, GUI and PowerShell | TOML (+ env) | `server.toml` (+ env) | TOML-style file | LDIF in `ou=config` |
| LDAP writes | all operations | yes (`ldapadd`, `ldapmodify`) | yes | not checked | not found (users and passwords through the web UI / GraphQL) | **read-only** LDAP | — | yes (`ldapmodify -a`) |
| Web UI | in the server (`/ui`): browse, search, history, time travel, edit, unlock; optional modern UI (0.6.0) with an org chart and a time scrubber | — | Cockpit plugin (389 DS); web UI (FreeIPA) | Windows admin tools (ADAC, ADUC) | user management | self-service (admin by CLI) | stats and health only | Directory Studio (desktop app) |
| SCIM 2.0 server | yes | — | — | — | — | inbound sync only | — | — |
| HTTP API | REST + SCIM | — | design doc, "work in progress" (389 DS); JSON-RPC (FreeIPA) | PowerShell | GraphQL | JSON over HTTP, Bearer API tokens | stats API | — |
| History of changes | every change, per entry, queryable | accesslog / auditlog overlays | not checked | Recycle Bin (deleted objects, 180 days by default); change auditing with old and new values (event 5136) | — | recycle bin (deleted entries, 1 week) | — | changelog, in memory only |
| Search **as of a past time** | yes (LDAP control, HTTP `asOf`) | — | — | snapshots taken in advance, read-only (`dsamain`) | — | — | — | — |
| Point-in-time restore | yes (`talaan backup`, then `talaan restore --backup-file … --until <time>`) | — | — | not checked | — | — | — | not checked |
| High availability | Raft: one leader, automatic failover, writes on any member; read replicas | syncrepl, delta-syncrepl, N-way multi-provider, mirror mode | multi-supplier (multi-master) | every domain controller replicates changes | — | two-node replication, both accept writes | several instances on a shared backend | multi-master (RFC 4533) |
| Kubernetes | official Helm chart (OCI) | — | official images + StatefulSet guide (389 DS) | — | official image; third-party manifests | official image | Helm chart mentioned in its HA docs | — |
| Metrics / tracing | OpenMetrics `/metrics` (every login by protocol, result and transport, 0.6.0), OTLP traces, Grafana dashboard, alerts | `cn=Monitor` | SNMP (389 DS) | not checked | — | OTLP traces; monitoring described as "in its infancy" | stats web UI | not checked |
| Password-quality policy | yes (0.6.0): length, character classes, not the user's own name, must change at next login, a stronger-only Argon2id cost; no history; 0.7.0 adds the Password Policy bind control (`changeAfterReset` only) | `ppolicy` overlay | yes | yes, including fine-grained policies | — | minimum length, zxcvbn quality check, badlist | — | yes (most of the ppolicy draft) |
| Kerberos / Group Policy | **no** | — | Kerberos, AD trusts (FreeIPA) | yes | — | — | — | — |
| License | Apache-2.0 | OpenLDAP Public License 2.8 | GPLv3 with exception (389 DS) | commercial: Windows Server, per core plus CALs | GPL-3.0 | MPL-2.0 | MIT | Apache-2.0 |

Also in Talaan (0.5.0 and later), all in the default build: webhooks as CloudEvents (on by default), and, switched
on in `[modules]`, an MCP server for AI assistants (read-only unless allowed) and a forward-auth
endpoint for API gateways. A separate
migration tool, `talaan-migrate`, moves directories from OpenLDAP, 389 DS, FreeIPA and Active
Directory.

### Footprint (Talaan, measured)

| Talaan 0.5.0 | 1,000 users | 10,000 users |
|---|---|---|
| Binary, all modules / LDAP + LDAPS only | 14.2 MiB / 7.7 MiB | |
| Container image (`linux/amd64`) | 41.9 MiB | |
| Memory at idle / peak under load | 29 / 114 MiB | 34 / 170 MiB |
| Searches by `uid` | 17,893 /s (p50 0.74 ms) | 17,281 /s (p50 0.74 ms) |
| Searches as of a past time | 9,835 /s | 9,808 /s |
| Logins: 25 ms per check (Argon2id at the OWASP minimum, not configurable in 0.5.0), 16 connections | 69 /s | 69 /s |
| Data on disk | 4.8 MB | 48 MB |

Measured on 30 November 2026 with the released 0.5.0 image, capped at 512 MiB, on an Intel
i3-7100T (2 cores, 4 threads) with an NVMe SSD. That host is a busy Kubernetes worker, so treat
the numbers as a floor. Method and caveats: [speed tests](../performance/benchmarks.md).

We publish only our own measurements. For the others, see their own docs.

## Gaps in other servers that Talaan fills

Each gap is documented by the project itself; each Talaan answer is a released feature (0.5.0 or 0.6.0).

**OpenLDAP**
- The [accesslog overlay](https://www.openldap.org/doc/admin26/overlays.html) records changes into
  another database, but the admin guide has no way to search the directory as of a past time or
  to restore it to one. Talaan: [time travel](../guides/time-travel.md), and
  `talaan backup -o backup.jsonl` then `talaan restore --backup-file backup.jsonl --until <time>`.
- Configuration is [LDIF changes to `cn=config`](https://www.openldap.org/doc/admin26/slapdconf2.html);
  `slapd.conf` is deprecated. Talaan: one TOML file ([reference](../guides/configuration.md)).
- [Replication](https://www.openldap.org/doc/admin26/replication.html) means choosing between
  syncrepl, delta-syncrepl, multi-provider and mirror mode, and configuring each server. Talaan:
  one Raft cluster mode ([how](../guides/replication.md)).
- No SCIM, HTTP API or web UI in the [admin guide](https://www.openldap.org/doc/admin26/);
  monitoring is the [`cn=Monitor`](https://www.openldap.org/doc/admin26/monitoringslapd.html)
  backend. Talaan: SCIM 2.0, REST, `/ui`, OpenMetrics and OTLP; from 0.6.0, every login counted by
  protocol and transport, so you can see which clients still send passwords in clear text
  ([`TalaanPlainLdapBinds`](../guides/monitoring.md#the-alerts)) before you require TLS.

**389 Directory Server / FreeIPA**
- The [REST API](https://www.port389.org/docs/389ds/design/ldap-rest-api.html) is a design
  document marked "work in progress"; there is no SCIM. Talaan: REST and SCIM 2.0.
- Monitoring is [SNMP](https://www.port389.org/docs/389ds/howto/howto-snmpmonitoring.html).
  Talaan: `/metrics` for Prometheus, a Grafana dashboard and alert rules in the chart.
- Containers are [documented for OpenShift with a StatefulSet](https://www.port389.org/docs/389ds/howto/howto-deploy-389ds-on-openshift.html);
  there is no Helm chart. Talaan: `helm install` from GHCR.
- Already has: multi-supplier replication, password policy, a web UI (Cockpit, FreeIPA). FreeIPA
  also has Kerberos and AD trusts, which Talaan does not.

**Active Directory**
- Runs as a [Windows Server role](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/deploy/install-active-directory-domain-services--level-100-).
  Talaan ships binaries for Linux, macOS and Windows, and container images
  ([supported environments](#supported-environments)).
- Microsoft's [SCIM support](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/use-scim-to-provision-users-and-groups)
  is in Microsoft Entra ID, not in on-premises AD DS. Talaan serves SCIM 2.0 itself.
- Already has: Kerberos, [Group Policy](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/group-policy/group-policy-overview),
  domain join. For Windows domains, use AD.

**lldap**
- "The goal is *not* to provide a full LDAP server", and "LLDAP is not a fully-featured LDAP
  server, intentionally so" ([README](https://github.com/lldap/lldap)); users and passwords are
  managed through its web UI. Talaan: every LDAP operation, including writes, and `cn=Subschema`.
- No replication or HA documented ([FAQ](https://github.com/lldap/lldap/blob/main/docs/faq.md)).
  Talaan: a Raft cluster.
- Already has: a friendly web UI and a GraphQL API.

**Kanidm**
- Its [LDAP interface is read-only](https://kanidm.github.io/kanidm/stable/integrations/ldap.html).
  Talaan: LDAP writes, so tools that write over LDAP keep working.
- [SCIM is only for syncing in from another IdP](https://kanidm.github.io/kanidm/stable/supported_features.html).
  Talaan: a SCIM 2.0 server for provisioning tools.
- Already has much that Talaan does not: OAuth2/OIDC, passkeys, RADIUS. If you want a full
  identity provider rather than a directory, look at Kanidm.

**glauth**
- Its [limitations page](https://glauth.github.io/docs/limitations.html) lists missing schema and
  unsupported search scopes. Its [web UI](https://glauth.github.io/docs/web-ui.html) shows
  statistics, not users. Talaan: `cn=Subschema`, and a web UI for the entries.

**Apache Directory Server**
- The latest release on [its site](https://directory.apache.org/apacheds/news.html) is the milestone
  2.0.0.AM27 (October 2023). Talaan is in active development ({{talaan_version}}, December 2026).
- The GUI is [Apache Directory Studio](https://directory.apache.org/studio/), a separate desktop
  application. Talaan: a web UI in the server.

## Where Talaan is easier

Each Talaan command below works on 0.5.0 and later.

**Add a user.** OpenLDAP's [quick start](https://www.openldap.org/doc/admin26/quickstart.html)
writes an LDIF file and runs `ldapadd -f`. That works on Talaan too
([first steps](../guides/first-steps.md)). Talaan also takes one SCIM request, or the form in the
web UI at `/ui`:

<!-- e2e: id=why-scim-user needs=single fresh expect=stdout~maria -->
```sh
curl -s -u admin:'a-long-admin-passphrase' -H 'content-type: application/scim+json' \
  -d '{"userName":"maria","name":{"givenName":"Maria","familyName":"Clara"},"password":"maria-initial-password"}' \
  localhost:8080/scim/v2/Users
```

**See the past.** Active Directory can mount a snapshot taken earlier with `ntdsutil` and read it
over LDAP with [`dsamain`](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2008-R2-and-2008/cc753609(v=ws.10)).
On Talaan there is nothing to prepare: any LDAP client that can send a control searches the
live directory as of any past time (OpenLDAP's `ldapsearch` base64-decodes control values,
hence the `base64`):

<!-- e2e: id=why-time-travel needs=single after=first-steps-add now=2026-11-29T10:00:00Z expect=stdout~uid=juan -->
```sh
ldapsearch -H ldap://localhost:3389 -D cn=admin,dc=example,dc=org -W -b dc=example,dc=org \
  -e "2.25.203361157072571637504597907948600948491=$(printf %s 2026-11-29T10:00:00Z | base64)" '(uid=juan)' mail
curl -s -u admin:"$PW" 'localhost:8080/api/v1/history?dn=uid=juan,ou=people,dc=example,dc=org'
```

In the optional [modern web UI](../guides/web-ui-modern.md#go-back-in-time) (0.6.0), directory
managers drag a time scrubber to see the org chart on any past date.

**High availability.** OpenLDAP's [N-way multi-provider](https://www.openldap.org/doc/admin26/replication.html)
setup gives every server a `serverID`, a syncrepl stanza per peer and `olcMultiProvider`. On
Kubernetes, a Talaan cluster is a few Helm values and two Secrets: the `talaan` Secret (admin
password, API token, cluster secret) and a TLS Secret for Raft (a `kubernetes.io/tls` Secret with
`ca.crt`, naming `*.talaan-headless.talaan.svc`; [see how](../guides/replication.md)):

<!-- e2e: id=why-cluster-install needs=skip:needs-raft-tls-secret-first -->
```sh
kubectl -n talaan create secret generic talaan \
  --from-literal=admin-password='a-long-admin-passphrase' \
  --from-literal=api-token="$(openssl rand -hex 32)" \
  --from-literal=cluster-secret="$(openssl rand -hex 32)"
helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} \
  --set suffix='dc=example\,dc=org' --set cluster.enabled=true --set replicaCount=3 \
  --set cluster.raftPort=7946 --set cluster.raftTlsSecret=talaan-raft-tls
```

Any member accepts writes and forwards them to the leader. If the leader dies, the others elect
a new one.

**Change a setting.** OpenLDAP changes `cn=config` with `ldapmodify` and LDIF. Talaan reads one
TOML file (`talaan config init` writes a starting one; `talaan config show` prints what it runs
with).

## Where Talaan is not the right choice (yet)

- **Windows domains:** no Kerberos, Group Policy or domain join, and none is planned
  ([why](../guides/multi-domain.md#why-not-kerberos-trusts-and-group-policy)). Use Active
  Directory, Samba AD or FreeIPA.
- **Several writable masters:** not planned. Talaan has one leader at a time, and any member
  accepts writes and forwards them ([where we are](where-we-are.md)).
- **Password history, and most `ppolicy` responses:** not planned yet. 0.6.0 has [password rules](../guides/security.md#password-rules) (length, character classes, not the user's own name), must change at next login, and a configurable hash cost. 0.7.0 sends only the Password Policy bind control's `changeAfterReset`.
- **Case-exact matching** for the few attributes that need it: planned, no release yet.
- **Compacting a cluster's history:** not in 0.8.0 (`talaan compact` on a member is refused), no release yet. Compact a standalone server offline; a cluster's history can't be shrunk yet.
- **A full identity provider** (OIDC, passkeys): Talaan is a directory. Pair it with Keycloak or
  Authentik ([integrations](../guides/integrations.md)), or look at Kanidm.
- **Maturity:** Talaan is young (first release on 29 November 2026) and has a small team and a small
  ecosystem. OpenLDAP and 389 DS have decades of production use behind them.

All open items, with a plan for each: [where we are now](where-we-are.md).

## Supported environments

Only what we build or test. "Built, not tested" means we ship it but no test runs on it.

| | Status |
|---|---|
| Linux x86_64 binary (`talaan-linux-x86_64`) | tested: unit tests in CI, integration tests below |
| Linux x86_64 minimal binary (`talaan-minimal-linux-x86_64`, LDAP + LDAPS) | built; compiles in CI, not tested |
| Windows x86_64 (`talaan-windows-x86_64.exe`) | built; unit tests in CI |
| macOS arm64 (`talaan-macos-arm64`) | built; unit tests in CI |
| macOS x86_64 (`talaan-macos-x86_64`) | built, not tested |
| Container image `ghcr.io/talaan-dev/talaan`, linux/amd64 | tested |
| Container image, linux/arm64 | built, not tested |
| Kubernetes, chart 0.6.0 | tested on Kubernetes 1.36 (containerd 2.3, Ubuntu 26.04, Ceph RBD volumes) |
| Docker / Podman | tested with Podman (`hosts/` tests) |
| systemd | `talaan.service` shipped with the release |

Every release asset is listed in `SHA256SUMS`. The images carry SBOM and provenance attestations.

**Clients tested end to end** on 0.5.0 / chart 0.6.0 ([talaan-e2e](https://github.com/talaan-dev/talaan-e2e)):
SSSD, Gitea, Grafana, Authentik and Nextcloud logins, migration from OpenLDAP, a 0.4 → 0.5
cluster upgrade, write forwarding, and seeding a cluster from a server's data.

**API gateways:** from 0.6.0, forward auth is tested in CI behind real Traefik, nginx and Envoy.
The [guide](../guides/api-gateways.md) has configurations for those and others.

**Resources:** our 0.5.0 load test ran with a 512 MiB memory cap and peaked at 170 MiB with
10,000 users, on 2 cores / 4 threads ([speed tests](../performance/benchmarks.md)). We have not
measured smaller limits.

## The four ideas behind it

### 1. The log is the database

Every change is appended to a log, and the current entries are a projection of that log,
both written in one transaction. Nothing is overwritten. From that one design choice come
time travel, history and point-in-time restore, without extra components.

### 2. Time travel through a standard LDAP control

LDAP lets a client attach a *control* to a request. Talaan defines one, the **as-of control**
(`2.25.203361157072571637504597907948600948491`). Attach it to any search with a log position
or a time, and the server answers from the directory as it was then. Existing tools like
`ldapsearch` can send it today, without any plugin.

### 3. Many small pieces

Talaan is a set of small crates in separate repositories: a pure core and one adapter per
protocol or integration. You build only what you need. The LDAP-only server is a few megabytes
and has no HTTP stack at all.

### 4. Standards everywhere

LDAPv3, SCIM 2.0, OpenMetrics, OpenTelemetry, CloudEvents, RFC 9457 problem details, OCI
images with SBOM and provenance, Sigstore signatures, Helm. Nothing proprietary to learn.

## Sources

Read on 30 November 2026.

- **OpenLDAP:** [admin guide 2.6](https://www.openldap.org/doc/admin26/),
  [configuration](https://www.openldap.org/doc/admin26/slapdconf2.html),
  [overlays (accesslog, auditlog, ppolicy)](https://www.openldap.org/doc/admin26/overlays.html),
  [replication](https://www.openldap.org/doc/admin26/replication.html),
  [monitoring](https://www.openldap.org/doc/admin26/monitoringslapd.html),
  [license](https://www.openldap.org/software/release/license.html),
  [source](https://git.openldap.org/openldap/openldap).
- **389 DS:** [features](https://www.port389.org/docs/389ds/FAQ/features.html),
  [install (dsconf, Cockpit)](https://www.port389.org/docs/389ds/howto/howto-install-389.html),
  [REST API design](https://www.port389.org/docs/389ds/design/ldap-rest-api.html),
  [SNMP](https://www.port389.org/docs/389ds/howto/howto-snmpmonitoring.html),
  [OpenShift](https://www.port389.org/docs/389ds/howto/howto-deploy-389ds-on-openshift.html),
  [licensing](https://www.port389.org/docs/389ds/FAQ/licensing.html).
- **FreeIPA:** [home](https://www.freeipa.org/), [web UI](https://www.freeipa.org/page/Web_UI),
  [trusts](https://www.freeipa.org/page/Trusts), [quick start](https://www.freeipa.org/page/Quick_Start_Guide).
- **Active Directory:** [AD DS overview](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/get-started/virtual-dc/active-directory-domain-services-overview),
  [install](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/deploy/install-active-directory-domain-services--level-100-),
  [Group Policy](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/group-policy/group-policy-overview),
  [New-ADUser](https://learn.microsoft.com/en-us/powershell/module/activedirectory/new-aduser),
  [Entra SCIM](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/use-scim-to-provision-users-and-groups),
  [dsamain (snapshots over LDAP)](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2008-R2-and-2008/cc753609(v=ws.10)),
  [Recycle Bin and fine-grained password policy](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/get-started/adac/advanced-ad-ds-management-using-active-directory-administrative-center--level-200-),
  [directory change auditing](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/audit-directory-service-changes),
  [Windows Server pricing](https://www.microsoft.com/en-us/windows-server/pricing).
- **lldap:** [README](https://github.com/lldap/lldap), [install](https://github.com/lldap/lldap/blob/main/docs/install.md),
  [scripting (GraphQL)](https://github.com/lldap/lldap/blob/main/docs/scripting.md),
  [FAQ](https://github.com/lldap/lldap/blob/main/docs/faq.md).
- **Kanidm:** [LDAP](https://kanidm.github.io/kanidm/stable/integrations/ldap.html),
  [supported features](https://kanidm.github.io/kanidm/stable/supported_features.html),
  [recycle bin](https://kanidm.github.io/kanidm/stable/recycle_bin.html),
  [server configuration](https://kanidm.github.io/kanidm/stable/server_configuration.html),
  [monitoring](https://kanidm.github.io/kanidm/stable/monitoring_the_platform.html),
  [replication](https://kanidm.github.io/kanidm/stable/repl/index.html),
  [the whole book (account policy, support, service accounts)](https://kanidm.github.io/kanidm/stable/print.html),
  [repository](https://github.com/kanidm/kanidm).
- **glauth:** [repository](https://github.com/glauth/glauth), [backends](https://glauth.github.io/docs/backends.html),
  [limitations](https://glauth.github.io/docs/limitations.html), [web UI](https://glauth.github.io/docs/web-ui.html),
  [high availability](https://glauth.github.io/docs/high-availability.html).
- **ApacheDS:** [home](https://directory.apache.org/apacheds/), [news](https://directory.apache.org/apacheds/news.html),
  [adding entries](https://directory.apache.org/apacheds/basic-ug/2.1.1-adding-entries.html),
  [password policy](https://directory.apache.org/apacheds/advanced-ug/4.3-password-policy.html),
  [configuration](https://directory.apache.org/apacheds/configuration/ads-2.0-configuration.html),
  [Directory Studio](https://directory.apache.org/studio/), [license](https://www.apache.org/licenses/).
