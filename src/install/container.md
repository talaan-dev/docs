# With a container

The image is `ghcr.io/talaan-dev/talaan`: distroless, non-root (UID 65532), for amd64 and
arm64, signed, with an SBOM and build provenance attached.

**Docker / Podman / nerdctl**

<!-- e2e: id=container-run needs=skip:starts-the-image-itself -->
```sh
docker volume create talaan
docker run -d --name talaan \
  -p 3389:3389 -p 8080:8080 \
  -v talaan:/var/lib/talaan \
  -e TALAAN_SUFFIX=dc=example,dc=org \
  -e TALAAN_ADMIN_PASSWORD='a-long-admin-passphrase' \
  ghcr.io/talaan-dev/talaan:{{talaan_version}}
docker logs -f talaan
```


**Compose**

```yaml
services:
  talaan:
    image: ghcr.io/talaan-dev/talaan:{{talaan_version}}
    ports: ["3389:3389", "8080:8080"]
    environment:
      TALAAN_SUFFIX: dc=example,dc=org
      TALAAN_ADMIN_PASSWORD_FILE: /run/secrets/talaan_admin
    secrets: [talaan_admin]
    volumes: ["talaan:/var/lib/talaan"]
    restart: unless-stopped
secrets:
  talaan_admin:
    file: ./admin-password.txt
volumes:
  talaan: {}
```

The image sets `TALAAN_DATA_DIR=/var/lib/talaan`, and environment variables override the config
file, so a `data_dir` in a mounted `talaan.toml` is ignored: always mount the data volume at
`/var/lib/talaan`.


## Settings

Everything is set with environment variables (`TALAAN_*`); see
[Configuration](../guides/configuration.md). Prefer `TALAAN_ADMIN_PASSWORD_FILE` with a
secret over a plain variable.

## LDAPS

Mount a certificate and key, and add:

<!-- e2e: id=container-ldaps-flags needs=skip:fragment-of-docker-run -->
```sh
-p 3636:3636 -v ./tls:/etc/talaan/tls:ro \
-e TALAAN_LDAPS_LISTEN=0.0.0.0:3636 \
-e TALAAN_TLS_CERT=/etc/talaan/tls/tls.crt -e TALAAN_TLS_KEY=/etc/talaan/tls/tls.key
```

## A smaller image

Build with only the modules you need:

<!-- e2e: id=container-build needs=skip:build-box -->
```sh
git clone https://github.com/talaan-dev/talaan && cd talaan
docker build --build-arg FEATURES="ldaps,metrics" -t talaan:slim .
```
