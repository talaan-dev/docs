# Security: TLS, login protection, throttling

## Encryption

| Option | How |
|---|---|
| **LDAPS** (TLS from the first byte, port 3636) | set `ldap.tls_cert`, `ldap.tls_key`, `ldap.ldaps_listen` |
| **StartTLS** (upgrade a plain connection, port 3389) | available whenever `tls_cert` and `tls_key` are set; `ldapsearch -ZZ ...` |
| **Require TLS for passwords** | `security.require_tls_for_bind = true`: password binds on plain connections get `confidentialityRequired` (13) |

TLS uses rustls (no OpenSSL). Certificates are PEM files; on Kubernetes use a
`kubernetes.io/tls` secret, for example from cert-manager.

**HSTS** (0.6.0, *not released yet*): when Talaan serves HTTPS itself (`[http] tls_cert` and `tls_key`), every
response on that port carries `Strict-Transport-Security: max-age=31536000`, so browsers don't fall
back to plain HTTP for a year. Plain HTTP never sends it, so behind a proxy or ingress that ends TLS,
set the header there. `[http] hsts_max_age` changes the time (`0` turns it off);
`hsts_include_subdomains` and `hsts_preload` add those directives. Preload also needs
`include_subdomains` and a year or more, or the server refuses to start. Turn on
`include_subdomains` only if every subdomain of the host serves HTTPS.

Behind an ingress or proxy that terminates TLS, Talaan sees plain HTTP and sends no HSTS: **set it
at your ingress or proxy.** ingress-nginx, for example, sends it by default for hosts with TLS, with
`includeSubDomains`, so every subdomain of that host must serve HTTPS too (the controller's `hsts*`
settings). With Traefik, add a headers middleware:

```yaml
apiVersion: traefik.io/v1alpha1
kind: Middleware
metadata:
  name: hsts
spec:
  headers:
    stsSeconds: 31536000
```

and reference it from the route (`traefik.ingress.kubernetes.io/router.middlewares:
<namespace>-hsts@kubernetescrd` on an Ingress). Browsers ignore HSTS on a host that is an IP
address (`https://10.0.0.5:8080`), so use a name.

## Ways to log in

| Method | Notes |
|---|---|
| Simple bind (DN + password) | the standard; use TLS |
| **SASL PLAIN** (RFC 4616) | over TLS only; the login may be a DN (`dn:uid=...`), `u:name`, or a plain name |
| **SASL EXTERNAL** (RFC 4422), 0.3.0 | a TLS **client certificate** signed by `ldap.client_ca`; the certificate's `UID` (or else its `CN`) is the login name. No password crosses the wire |
| HTTP Basic | `admin`, a `uid`, or a full DN |
| HTTP Bearer | the API token; acts as the admin |

Passwords are stored as Argon2id hashes, verified at most one per CPU at a time so that a
flood of logins cannot exhaust memory.

**Client certificates** (SASL EXTERNAL):

```toml
[ldap]
tls_cert = "/etc/talaan/tls.crt"
tls_key = "/etc/talaan/tls.key"
client_ca = "/etc/talaan/client-ca.crt"   # the CA that signs your users' or services' certificates
```

<!-- e2e: id=security-sasl-external needs=skip:needs-client-certificate -->
```sh
LDAPTLS_CERT=ana.crt LDAPTLS_KEY=ana.key ldapwhoami -H ldaps://talaan:3636 -Y EXTERNAL
```

Clients without a certificate can still connect and use passwords. A certificate only logs in
an account that exists and is not disabled or locked.

**Disabled accounts** (`pwdAccountLockedTime` set, or `active: false` over SCIM) cannot log
in; they fail exactly like a wrong password, so attackers cannot tell them apart.

## Login lockout

Repeated failed logins lock the account, and separately the client address:

```toml
[security]
account_lockout_failures = 5     # failures within the window that lock an account (0 = off)
account_lockout_seconds = 300
ip_lockout_failures = 20         # failures from one address, across accounts (0 = off)
ip_lockout_seconds = 900
failure_window_seconds = 300
```

While locked, logins are refused with `busy` (51) over LDAP and `429` with `Retry-After`
over HTTP, even with the right password. A successful login clears the account's count.

> **⚠️ Warning**
>
> Account lockout lets anyone who knows a user name lock that user out for a few minutes.
> Keep `account_lockout_seconds` short; the per-address lock stops password spraying without
> that side effect.

## Throttling

```toml
[limits]
requests_per_second_per_ip = 50   # LDAP operations and HTTP requests together (0 = off)
burst = 100                       # short bursts above the rate (default: twice the rate)
max_connections = 4096            # open LDAP connections in total (0 = unlimited)
max_connections_per_ip = 64       # per client address (0 = unlimited)
```

Over the rate, LDAP operations get `busy` (51) and HTTP requests get `429 Too Many Requests`
with `Retry-After`. Over a connection cap, the connection receives a *Notice of Disconnection*
and is closed.

Everything refused is counted in `talaan_throttled_total{protocol,reason}` and shown in the
dashboard's *Protection* row; `TalaanLoginLockouts` alerts on a wave of lockouts. From 0.5.1,
`TalaanPasswordCheckBusy` and `TalaanPasswordCheckTimeouts` fire when password checks are turned
away or time out ([alerts](monitoring.md#the-alerts)).

> **ℹ️ Note**
>
> Behind a load balancer or proxy, every client may appear to come from the proxy's address,
> so one client's failures lock everyone out. Give Talaan the real addresses instead:
> [Behind a TCP load balancer](#behind-a-tcp-load-balancer-proxy-protocol).
> With replicas, **account** lockouts apply on every server (0.3.0); per-address locks and
> rate limits are counted by each server for itself.

## Behind a TCP load balancer (PROXY protocol)

> **New in 0.4.0.** Built by [talaan-proxy](https://github.com/talaan-dev/talaan-proxy).

A TCP load balancer (HAProxy, nginx `stream`, Traefik TCP, AWS NLB, …) hides the client: every
connection seems to come from the balancer, so the per-address lockout, rate limit and connection
caps above would hit every client at once. With the
[PROXY protocol](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt) (v1 text or v2
binary) the balancer writes the real client address at the start of each connection, and Talaan
uses it for lockout and throttling.

```toml
[proxy]
trusted = ["10.0.0.10", "10.0.1.0/24"]   # your balancers (IPs or CIDRs)
# header_timeout = "5s"                  # how long a balancer may take to send the header
# listeners = ["ldap"]                   # LDAP and LDAPS (the default); see the warning for "http"
```

- **Only `trusted` peers may state an address.** Everyone else is taken at their TCP address, and
  a header they send is not believed, so clients can't fake their address.
- **A trusted peer must send the header.** A connection from a balancer without one is refused, so
  a missing `send-proxy` shows at once instead of every client quietly sharing one address. A
  `LOCAL` header (the balancer's own health check) is accepted as the balancer itself.
- The header comes **before** TLS: with LDAPS and StartTLS the balancer passes TLS through and
  Talaan terminates it.
- Until `trusted` is set, nothing changes.

HAProxy (`send-proxy-v2` on every server line; `check-send-proxy` makes its health checks send
the header too):

```haproxy
frontend ldap
    mode tcp
    bind :389
    default_backend talaan
backend talaan
    mode tcp
    server t1 10.0.0.21:3389 send-proxy-v2 check check-send-proxy
    server t2 10.0.0.22:3389 send-proxy-v2 check check-send-proxy
```

nginx (`stream` module):

```nginx
stream {
    upstream talaan { server 10.0.0.21:3389; server 10.0.0.22:3389; }
    server { listen 389; proxy_pass talaan; proxy_protocol on; }
}
```

> **⚠️ Warning**
>
> Add `"http"` to `listeners` only for an HTTP port that **nothing else** reaches from a trusted
> address. The HTTP port also carries the health probes and, in a
> [cluster](replication.md#a-cluster-with-automatic-failover-raft), Raft between members; none of
> them send a header, so if `trusted` covers their addresses they are refused. In a cluster, Talaan logs a
> warning when `http` is listed. For HTTP, put an ingress or reverse proxy in front instead
> (the [gateway](api-gateways.md) endpoint reads `X-Forwarded-For` from `[gateway] trusted_proxies`).

With Helm: `--set-json 'proxy.trusted=["10.0.0.10"]'` (and `proxy.headerTimeout`).

### On Kubernetes with MetalLB: no PROXY needed

The chart's `lanService` (a LoadBalancer Service for clients outside the cluster) uses
`externalTrafficPolicy: Local` by default, so traffic goes straight to a node that runs Talaan and
keeps the client's source address. Lockout then works without the PROXY protocol:

```yaml
lanService:
  enabled: true
  annotations:
    metallb.universe.tf/loadBalancerIPs: 10.20.20.230
  externalTrafficPolicy: Local
  ports: [ldap]
```

Use `[proxy]` when another load balancer (HAProxy, a cloud NLB) sits in front instead.

