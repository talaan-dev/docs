# Choosing a web UI

> New in Talaan 0.6.0. On Talaan 0.5.x, use the [classic web UI](web-ui.md).

From 0.6.0, Talaan offers two web UIs at `/ui`. Both are optional, and you run one of them at a
time.

| | Classic | Modern |
|---|---|---|
| Built by | [talaan-web](https://github.com/talaan-dev/talaan-web), inside the server | [talaan-web-tailwind](https://github.com/talaan-dev/talaan-web-tailwind), static files that the server serves |
| Pages | rendered on the server, no scripts | a single-page app (React) |
| Best for | administrators: browse, search, edit any entry, history, time travel | everyone: an org chart, their own page and password change; directory managers also get people, groups, history and the time scrubber |
| Org chart ("who reports to whom") | no | yes, from the `manager` attribute |
| Time travel | per entry, by change number or time | the whole org view, with a scrubber (directory managers in 0.6.0; everyone planned for 0.7.0) |
| Edit any attribute, add and delete entries | yes | no (planned later) |
| Works with scripts turned off | yes | no |
| Extra install | none | the UI's files (the Helm chart adds them for you) |
| Default | **yes** | no |

The classic UI stays the default. Choose the modern one if your users should find people, see the
org chart and change their own password in a friendlier interface. Keep the classic one if you
mostly edit entries by hand, or need a UI with no scripts.

## Switching to the modern UI

### On Kubernetes (Helm)

```yaml
modules:
  web: true
web:
  ui: tailwind               # chart 0.7.0 (Talaan 0.6.0); default: classic
  sessionSecretKey: web-session-secret
  uiImage:
    tag: "0.1.0"             # required: the UI version to run
    digest: "sha256:…"       # required: from that talaan-web-tailwind release
```

The chart then adds an init container that copies the UI's files from the image
`ghcr.io/talaan-dev/talaan-web-tailwind` into an `emptyDir` volume, which Talaan mounts read-only
and serves under `/ui` (its JSON API is under `/ui/api`). The init container only copies files: it
runs as a non-root user, with a read-only root file system, no capabilities and no privilege
escalation.

**You choose the UI's version** with `web.uiImage.tag` **and** `web.uiImage.digest`, both
required. The digest matters: the UI is code your administrators' browsers run on Talaan's own
login origin, so a re-tagged image could act in their session. Pinning the digest means only the
exact image you chose runs. Take both from the talaan-web-tailwind release notes. Upgrading the
chart doesn't change the UI; change the tag and the digest together to upgrade it.

The chart refuses `ui: tailwind` without `modules.web`, without the tag or the digest, or with a
Talaan image older than 0.6.0. `web.uiImage.allowUnpinned: true` lifts the digest requirement,
for testing only.

### On a host or in a container

Put the UI's built files in a directory, and point Talaan at it:

```toml
[modules]
web = true

[web]
ui = "tailwind"                    # Talaan 0.6.0; default "classic"
assets_dir = "/srv/talaan-ui"      # the built files (index.html and assets/)
session_secret_file = "/etc/talaan/web-session.key"
```

The files come from the talaan-web-tailwind image; there's no separate download. Run the image
once, with the directory mounted at `/assets`: it copies the UI there (as user 65532) and exits.
Take the version and digest from the
[talaan-web-tailwind release notes](https://github.com/talaan-dev/talaan-web-tailwind/releases):

<!-- e2e: id=tailwind-assets needs=skip:needs-a-released-talaan-web-tailwind-image -->
```sh
sudo install -d -o 65532 -g 65532 /srv/talaan-ui
docker run --rm --read-only --cap-drop ALL -v /srv/talaan-ui:/assets \
  ghcr.io/talaan-dev/talaan-web-tailwind:VERSION@sha256:DIGEST
```

Talaan only reads the directory: mount it read-only for Talaan's user, or make it read-only after the
copy. It must hold real files, not links: Talaan refuses to start when anything under `assets_dir`
is a symlink (or another non-regular file), so that nothing it serves can point outside the
directory. The image's copy (`cp -RL`) resolves links, so its output is always accepted.

**To upgrade the UI,** empty the directory first, then run the same command with the new version and
digest, and restart Talaan. Otherwise the old build's files pile up next to the new ones:

<!-- e2e: id=tailwind-assets-upgrade needs=skip:needs-a-released-talaan-web-tailwind-image -->
```sh
sudo find /srv/talaan-ui -mindepth 1 -delete
```

### Going back

Set `web.ui: classic` (Helm) or `ui = "classic"` (TOML), or remove the setting, and restart.
Nothing in the directory changes: both UIs read and write the same entries through the same
access rules. Switching needs a restart. Both UIs use the same session cookie and key, so with
`[web] session_secret_file` set, people stay signed in across it until their session's 8 hours run
out. Without it, every restart signs everyone out, whichever UI you run.

## How the modern UI is kept safe

The same rules as the classic UI, plus a few that a single-page app needs. Each one is a
requirement for 0.6.0, reviewed by our security reviewer.

- **Same origin, no tokens in the browser.** The UI is served at `/ui` by Talaan itself and talks
  to it at `/ui/api`. It logs in with the same session cookie as the classic UI: `HttpOnly`,
  `SameSite=Strict`, limited to `/ui`, and `Secure` over HTTPS. No API token or password is stored
  in the browser; only UI preferences (theme, a collapsed menu) are kept in local storage.
- **The cookie never reaches the other APIs.** `/api/v1` and `/scim` accept only an API token or a
  directory login, never the web session cookie.
- **Every change is protected against cross-site requests.** Each write carries a CSRF token, and
  Talaan also checks that the request comes from its own origin. A write refused for that reason
  is never applied.
- **A strict Content Security Policy.** Scripts load only from Talaan itself, with no inline
  scripts and no `eval`. The one inline style that the UI's dialogs need is allowed with a fresh
  random value on every page load, not with `unsafe-inline`. Fonts and images are served by Talaan
  too, so the UI never loads anything from another site.
- **The server decides.** The UI hides buttons you can't use, but every request runs as the
  logged-in user, with the same access rules, lockout and rate limits as LDAP.
- **No hints for attackers.** A locked account and too many attempts give the same answer, so the
  login form doesn't reveal whether an account exists or is locked.

See [Security](security.md) for TLS and lockout, and [the classic web UI](web-ui.md#security) for
the session cookie behind an ingress or load balancer. The same advice applies to both UIs.
