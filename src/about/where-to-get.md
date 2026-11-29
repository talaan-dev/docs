# Where to get Talaan

| Channel | What | Status |
|---|---|---|
| **GitHub Container Registry** | `ghcr.io/talaan-dev/talaan` (amd64, arm64, signed, with SBOM and provenance) | ✅ available |
| **GitHub Container Registry (Helm)** | `oci://ghcr.io/talaan-dev/charts/talaan` | ✅ available |
| **GitHub source** | [github.com/talaan-dev](https://github.com/talaan-dev) | ✅ available |
| **GitHub Releases** | Linux binaries (full and LDAP-only), systemd unit, example config, `SHA256SUMS` | ✅ |
| **Cargo (git)** | `talaan-core = { git = "https://github.com/talaan-dev/talaan-core", tag = "v0.2.0" }` | ✅ available |
| **crates.io** | `cargo add talaan-core` (every `talaan-*` crate) | ⏳ ready; published when the project's crates.io token is set |
| **Docker Hub** | `docker.io/<namespace>/talaan` | ⏳ ready; pushed when the Docker Hub token is set |
| **Artifact Hub** | listing for the Helm chart | ⏳ ready; listed once the repository is registered |
| **Quay.io** | `quay.io/talaan/talaan` | 🗓 planned |
| **Docs** | [talaan-dev.github.io/docs](https://talaan-dev.github.io/docs/) | ✅ |

## Image tags

| Tag | Meaning |
|---|---|
| `0.3.3`, `0.3` | the latest release (`0.2.0` and older stay available) |
| `edge` | the latest build of `main` |
| `sha-<commit>` | one exact build |

## Verify what you download

The images are signed with Sigstore (keyless, from GitHub Actions):

```sh
cosign verify ghcr.io/talaan-dev/talaan:0.3.3 \
  --certificate-identity-regexp 'https://github.com/talaan-dev/talaan/.github/workflows/ci.yml@.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Release binaries come with `SHA256SUMS`:

```sh
sha256sum -c SHA256SUMS --ignore-missing
```
