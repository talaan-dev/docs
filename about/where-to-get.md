# Where to get Talaan

| Channel | What | Status |
|---|---|---|
| **GitHub Container Registry** | `ghcr.io/talaan-dev/talaan` (amd64, arm64, signed, with SBOM and provenance) | ✅ available |
| **GitHub Container Registry (Helm)** | `oci://ghcr.io/talaan-dev/charts/talaan` | ✅ available |
| **GitHub source** | [github.com/talaan-dev](https://github.com/talaan-dev) | ✅ available |
| **GitHub Releases** | Linux binaries (full and LDAP-only), systemd unit, example config, `SHA256SUMS` | ✅ from v0.1.0 |
| **Cargo (git)** | `talaan-core = { git = "https://github.com/talaan-dev/talaan-core", tag = "v0.1.1" }` | ✅ available |
| **crates.io** | `cargo add talaan-core` | 🗓 planned |
| **Docker Hub** | `docker.io/talaan/talaan` | 🗓 planned |
| **Quay.io** | `quay.io/talaan/talaan` | 🗓 planned |
| **Artifact Hub** | listing for the Helm chart | 🗓 planned |

## Image tags

| Tag | Meaning |
|---|---|
| `0.1.0`, `0.1` | a release |
| `edge` | the latest build of `main` |
| `sha-<commit>` | one exact build |

## Verify what you download

The images are signed with Sigstore (keyless, from GitHub Actions):

```sh
cosign verify ghcr.io/talaan-dev/talaan:0.1.0 \
  --certificate-identity-regexp 'https://github.com/talaan-dev/talaan/.github/workflows/ci.yml@.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Release binaries come with `SHA256SUMS`:

```sh
sha256sum -c SHA256SUMS --ignore-missing
```
