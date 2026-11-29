# What Talaan solves

| Problem | How it shows up | What Talaan does |
|---|---|---|
| **"Who changed this?"** | An account is locked, a group lost a member, a manager's email changed. Nobody knows who did it. | Every change records the actor and time. `GET /api/v1/history?dn=...` shows an entry's full story. |
| **"What did it look like then?"** | An incident review needs the directory as it was during the incident. | Any search can run **as of** a past time, from `ldapsearch` or over HTTP. See [Time travel](../guides/time-travel.md). |
| **"Undo that import."** | A bad script or sync job damaged hundreds of entries. Restoring last night's backup loses today's good changes. | Restore the log up to the minute before the mistake: `talaan restore --until <time>`. |
| **Two systems for one list of users** | LDAP for old apps, SCIM for new SaaS provisioning, and a sync job that drifts between them. | LDAP and SCIM 2.0 read and write the same entries. A user created over SCIM logs in over LDAP immediately. |
| **Heavy to run** | A directory plus an identity provider plus a database plus a sync job. | One 9.5 MB binary with embedded storage. Runs on a small VM, a container or Kubernetes. |
| **Hard to observe** | "Is LDAP slow, or is it the app?" | Prometheus metrics for every operation, a ready-made Grafana dashboard, alerts, OpenTelemetry traces. |
| **Hard to react to changes** | Other systems poll the directory to notice new users. | A signed webhook (CloudEvents) for every change, plus a durable change feed to catch up. |

## Who it is for

* **Small and mid-size teams** that need LDAP for Linux logins, VPNs, wikis, Git servers or
  mail, and want an audit trail without extra tools.
* **Homelabs and edge sites** where memory and operational effort are scarce.
* **Platform engineers** who want a directory that fits GitOps, Prometheus and Kubernetes.

## Who it is not for (yet)

* Very large directories (hundreds of thousands of entries): searches scan every entry until
  indexes arrive in v0.2. See [Speed tests](../performance/benchmarks.md).
* Setups that need automatic failover today: replicas work, but promoting one is manual until Raft lands.
* Windows domains: use Active Directory or Samba AD.
