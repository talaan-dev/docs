# API gateways: Talaan as the login check

> **New in 0.3.0.** Built by the [talaan-gateway](https://github.com/talaan-dev/talaan-gateway) module.

Many gateways can ask another service "may this request through?" before passing it on. This is
called *forward auth*. Talaan can answer that question. The gateway sends it the request's
`Authorization` header, and Talaan checks the login and, if you ask, the user's groups.

```text
client ──► gateway ──► your app
              │  ▲
   Authorization │ 200 + X-Talaan-User / -Dn / -Group-Dns
              ▼  │     (or 401, 403, 429)
            Talaan  /gateway/auth
```

## Turn it on

The module is **off by default**: it is one more place that checks passwords, so you choose to
open it.

```toml
[modules]
gateway = true

[gateway]
cache_ttl = "30s"                  # reuse a "yes" this long; "0s" turns the cache off
trusted_proxies = ["10.42.0.0/16"] # your gateway's addresses (see below)
# change_password_url = "https://id.example.org/ui/change-password"   # 0.6.0: see below
```

Or `talaan config enable gateway`. With Helm:

<!-- e2e: id=gateway-helm needs=k8s after=k8s-install -->
```sh
helm upgrade talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version {{chart_version}} --reuse-values \
  --set modules.gateway=true --set 'gateway.trustedProxies={10.42.0.0/16}'
```

The container image and the release binaries include the module. If you build from source, add
the `gateway` feature: `cargo build --release --features gateway`.

## The two endpoints

| Endpoint | For | Who decides on groups |
|---|---|---|
| `/gateway/auth?group=cn=admins,ou=groups,dc=example,dc=org&group=cn=ops,ou=groups,dc=example,dc=org&mode=any` | Traefik, nginx, Caddy, APISIX, Kong (forward auth) | Talaan, from the query (`mode=all` needs every group; the default is any) |
| `/gateway/auth/<original path>` | Envoy, Emissary, Istio `ext_authz` (HTTP) | the gateway, from `X-Talaan-Group-Dns`; the query is ignored so a client cannot choose its own policy |

Name groups by DN: `?group=cn=admins,ou=groups,dc=example,dc=org`. A bare name (`?group=admins`)
must be the `cn` of exactly one group in the directory (from 0.5.1). If none match, it matches nobody
and Talaan logs an error naming the group. If several match, it also matches nobody, and from 0.7.0
Talaan logs a warning with the count. Both are logged when the name is looked up, normally once per
`cache_ttl` per name (0.7.0 caches bare names), so check the log after deploying a policy. (Before 0.5.1, a bare name matched any group with that name, so a user who may
create groups somewhere could pass with a look-alike.)

**Answers:**

- **200** with `X-Talaan-User`, `X-Talaan-Dn`, `X-Talaan-Group-Dns` (the user's group DNs: authorize on
  these; the form is set by `group_dns_header`, [below](#the-group-dn-header-070)) and `X-Talaan-Groups` (comma-separated names, kept for
  compatibility only: two groups in different branches can share a name). Pass them on to your app.
- **401** with `WWW-Authenticate: Basic`: no login, or a wrong one.
- **403**: logged in, but not in a required group.
- **403 with `X-Talaan-Reason: password-change-required`** (0.6.0): the password was
  reset with "ask for a new password at the next login", and the person hasn't changed it yet. No
  `X-Talaan-*` identity headers are sent. It's checked on every request, so the person's own
  change (in the web UI) ends it at once. With `[gateway] change_password_url` set, the answer is
  a **303** to that address instead (for example the web UI's `/ui/change-password`), so a browser
  lands on the form. It must be an `http://` or `https://` URL, or a path starting with a single
  `/` (not `//`), without spaces; anything else stops the server from starting. `[gateway] allow_pending_password_change = true` (default `false`) lets such
  users through, for apps that can't send them anywhere.

  Traefik `forwardAuth` and Caddy `forward_auth` pass the 303 to the browser. **nginx
  `auth_request` doesn't:** it accepts only 2xx, 401 and 403 and turns anything else into a 500.
  With nginx, leave `change_password_url` unset and redirect on the reason header, so that people
  who are only missing a group still get a plain 403:

  ```nginx
  location / {
      auth_request /_auth;
      auth_request_set $talaan_reason $upstream_http_x_talaan_reason;
      error_page 403 = @talaan_denied;
      proxy_pass http://app;   # the app must be proxied: a `return` here would skip auth_request
  }
  location @talaan_denied {
      if ($talaan_reason = "password-change-required") {
          return 303 https://id.example.org/ui/change-password;
      }
      return 403;
  }
  ```
- **429** with `Retry-After`: the account or address is locked out.

The `Authorization` header can be a Basic login (`ana` or a full DN, and the password) or
`Bearer <api_token>`.

## The group-DN header (0.7.0)

By default, `X-Talaan-Group-Dns` is one header with the group DNs joined by `;`. Choose another form in the
configuration:

```toml
[gateway]
group_dns_header = "semicolon"   # the default: one header, DNs joined by ";"
# group_dns_header = "json"      # one header holding a JSON array of DNs
# group_dns_header = "repeated"  # one header per group
```

With Helm, set `gateway.groupDnsHeader` (chart 0.9.0 or later, image 0.7.0 or later: the chart refuses `json` or
`repeated` for an older image). An unknown value stops the server at start-up.

With `semicolon`, split the list only on a `;` that is not preceded by an unescaped `\`, because a DN can contain an escaped `\;`.
The `json` and `repeated` forms don't need that split.

## Same protection as LDAP

- [Login lockout and rate limits](security.md) count these logins exactly like LDAP binds.
  With replicas, a lockout on one server applies on all of them.
- A cached "yes" is dropped as soon as the user, their password or one of their groups changes,
  so `cache_ttl` only delays what nothing changed.
- `X-Forwarded-For` is believed **only** from `trusted_proxies`. Without it, every request seems
  to come from the gateway, and one bad client could lock the gateway's address out for everyone.
- The policy never comes from request headers, because some gateways forward every header the
  client sends.

## Examples

**Traefik**

```yaml
http:
  middlewares:
    talaan:
      forwardAuth:
        address: "http://talaan.talaan.svc:8080/gateway/auth?group=cn=admins,ou=groups,dc=example,dc=org"
        authResponseHeaders: ["X-Talaan-User", "X-Talaan-Group-Dns"]
```

**nginx**

```nginx
location = /_auth {
    internal;
    proxy_pass http://talaan:8080/gateway/auth?group=cn=admins,ou=groups,dc=example,dc=org;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
}
location / {
    auth_request /_auth;
    auth_request_set $user $upstream_http_x_talaan_user;
    proxy_set_header X-User $user;
    proxy_pass http://app;
}
```

**Caddy**

```caddy
forward_auth talaan:8080 {
    uri /gateway/auth?group=cn=admins,ou=groups,dc=example,dc=org
    copy_headers X-Talaan-User X-Talaan-Group-Dns
}
```

**Emissary**

```yaml
apiVersion: getambassador.io/v3alpha1
kind: AuthService
metadata: { name: talaan }
spec:
  auth_service: "talaan.talaan.svc:8080"
  path_prefix: "/gateway/auth"
  allowed_request_headers: ["authorization"]
  allowed_authorization_headers: ["x-talaan-user", "x-talaan-group-dns"]
```

## Gateways that already speak LDAP

Kong `ldap-auth`, APISIX `ldap-auth` and nginx-ldap-auth do not need this module: point them at
Talaan's LDAP port as described in [Integrations](integrations.md).

## How it was checked

The talaan-gateway crate has its own tests against a real directory, DN matching and bare-name
resolution included (0.5.1). On 0.4 the binary was checked by hand against a running server: a
user in `devs` got 200, `?group=devs` gave 200, `?group=ops` gave 403, a wrong password and a
missing login gave 401, and the Envoy path gave 200 without reading the query.

From 0.6.0, CI runs Talaan behind real Traefik (`forwardAuth`), nginx (`auth_request`) and Envoy
(`ext_authz`): no credentials, a good login (the app sees `X-Talaan-User`), a wrong password, a user
outside the group (a policy by DN), and must change at next login (the 403, the 303, and nginx's
documented redirect). With Envoy (login only, as documented above), CI checks the logins and the
must-change 403; group policies aren't enforced there ([the workflow](https://github.com/talaan-dev/talaan-e2e/blob/main/.github/workflows/real-gateways.yml)).
