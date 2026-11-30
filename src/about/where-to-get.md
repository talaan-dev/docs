# Where to get Talaan

| Channel | What | Status |
|---|---|---|
| **GitHub Container Registry** | `ghcr.io/talaan-dev/talaan` (amd64, arm64, signed, with SBOM and provenance) | ✅ available |
| **GitHub Container Registry (Helm)** | `oci://ghcr.io/talaan-dev/charts/talaan` | ✅ available |
| **GitHub source** | [github.com/talaan-dev](https://github.com/talaan-dev) | ✅ available |
| **GitHub Releases** | binaries for Linux (full and LDAP-only), Windows, macOS (Apple silicon and Intel), systemd unit, example config, `SHA256SUMS` | ✅ |
| **GitHub Releases (migration tool)** | [talaan-migrate](https://github.com/talaan-dev/talaan-migrate/releases) for Linux, Windows and macOS, with `SHA256SUMS` | ✅ |
| **Cargo (git)** | `talaan-core = { git = "https://github.com/talaan-dev/talaan-core", tag = "v{{core_version}}" }` | ✅ available |
| **crates.io** | `cargo add talaan-core`, `cargo install talaan`, `cargo install talaan-migrate` (every `talaan-*` crate) | ✅ available |
| **Docker Hub** | `docker.io/aice0927/talaan` (same images as GHCR) | ✅ available |
| **Artifact Hub** | [talaan](https://artifacthub.io/packages/helm/talaan/talaan) Helm chart listing | ✅ listed |
| **Quay.io** | `quay.io/talaan/talaan` | 🗓 planned |
| **Docs** | [talaan-dev.github.io/docs](https://talaan-dev.github.io/docs/) | ✅ |

## Image tags

| Tag | Meaning |
|---|---|
| `{{talaan_version}}`, `{{talaan_minor}}` | the latest release (`0.2.0` and older stay available) |
| `edge` | the latest build of `main` |
| `sha-<commit>` | one exact build |

## Verify what you download

The images are signed with Sigstore (keyless, from GitHub Actions):

<!-- e2e: id=where-cosign needs=skip:needs-cosign-and-ghcr -->
```sh
cosign verify ghcr.io/talaan-dev/talaan:{{talaan_version}} \
  --certificate-identity-regexp 'https://github.com/talaan-dev/talaan/.github/workflows/ci.yml@.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Release binaries come with `SHA256SUMS`:

<!-- e2e: id=where-sha256 needs=skip:needs-release-files -->
```sh
sha256sum -c SHA256SUMS --ignore-missing
```
