# Speed tests

Measured numbers, how we measured them, and how to measure them yourself. We publish the
weak spots too.

## The test

The [load test](https://github.com/talaan-dev/talaan-e2e) (`src/bin/bench.rs`) uses a real LDAP
client over TCP, on the same machine as the server:

1. **add**: create N users one after another; each add is a durable, synced write.
2. **search**: 16 connections search `(uid=benchNNN)` across the whole tree for 10 s.
3. **bind**: 16 connections log in as users (Argon2id password check) for 10 s.
4. **time travel**: 16 connections run the same search *as of* a past log position for 10 s.

Each user count starts from an empty data directory.

## Results (v0.5.0)

| | |
|---|---|
| CPU | Intel Core i3-7100T, 2 cores / 4 threads, 3.4 GHz (a 35 W desktop part) |
| Memory | 7 GB; the container is capped at **512 MiB** (`--memory 512m`, no swap) |
| Disk | NVMe SSD (Samsung MZVLW256), ext4 on LVM |
| Build | the released image `ghcr.io/talaan-dev/talaan:0.5.0`, all modules; 2026-11-30 |
| How | rootless podman with `--network host`, server and load test on the same host |
| **Shared host** | this is a **live Kubernetes worker** of our homelab, not an idle machine: its load average was 2.6–3.7 during the run, so the server and the load test competed with other workloads for the 4 threads |

| Operation | 1,000 users | 10,000 users |
|---|---|---|
| search by `uid` | **17,893 /s**, p50 0.74 ms, p99 2.92 ms | **17,281 /s**, p50 0.74 ms, p99 3.13 ms |
| time-travel search | **9,835 /s**, p50 1.35 ms, p99 4.85 ms | **9,808 /s**, p50 1.36 ms, p99 4.95 ms |
| bind (log in) | 69 /s, p50 215 ms | 69 /s, p50 214 ms |
| add (durable write) | 539 /s, p50 0.53 ms, p99 27 ms | 1,213 /s, p50 0.66 ms, p99 1.9 ms |
| memory: idle / peak | 29 MiB / 114 MiB | 34 MiB / 170 MiB |
| data on disk | 4.8 MB | 48 MB |

**Directory size still does not matter** for searches, present or past: 10× the users, the
same speed.

These numbers are **not comparable** with the v0.2 numbers below: a different CPU, a native
NVMe disk instead of WSL2's virtual disk, a 512 MiB memory cap, and a busy host. Logins show
the shared host most: the Argon2id check is pure CPU work, so its median rose from ~125 ms
(v0.2, an idle i3-9100F) to ~215 ms here.

*Port forwarding matters too.* The same run with rootless podman's `-p` port forwarding (a
userland proxy between client and server) gave 11,765–12,403 searches/s (p50 1.12 ms). Use host
networking, or a real network, when you measure.

## Results (v0.2)

Measured on Talaan v0.2.0 (2026-11-29), an Intel Core i3-9100F (4 cores, 3.6 GHz) with 12 GB of
memory under WSL2 on Windows, on a WSL2 virtual disk (ext4 on a VHDX); release build, all
modules, mimalloc, no memory cap.

| Operation | 1,000 users | 10,000 users |
|---|---|---|
| search by `uid` | **44,113 /s**, p50 0.29 ms, p99 1.37 ms | **45,228 /s**, p50 0.28 ms, p99 1.26 ms |
| time-travel search | **36,369 /s**, p50 0.36 ms, p99 1.50 ms | **36,730 /s**, p50 0.36 ms, p99 1.48 ms |
| bind (log in) | 120 /s, p50 125 ms | 119 /s, p50 128 ms |
| add (durable write) | 33 /s ¹, p50 4.0 ms | 207 /s, p50 3.7 ms, p99 49 ms |

## v0.1 → v0.2 at 10,000 users

| Operation | v0.1 | v0.2 | |
|---|---|---|---|
| search by `uid` | 92 /s, p50 165 ms | 45,228 /s, p50 0.28 ms | **~490× faster** |
| time-travel search | 128 /s, p50 120 ms | 36,730 /s, p50 0.36 ms | **~290× faster** |
| peak memory | 425 MB | 233 MB | |

## Size and memory

| | v0.5.0 | v0.2 |
|---|---|---|
| Binary, all modules (`talaan-linux-x86_64`) | 14.1 MiB | 10.0 MB |
| Binary, LDAP + LDAPS (`talaan-minimal-linux-x86_64`) | 7.7 MiB | 7.1 MB |
| Binary, LDAP only (no TLS) | not built for releases | 3.6 MB |
| Container image (`linux/amd64`) | 41.9 MiB | — |
| Memory at idle | 29–34 MiB | 33 MB (13 MB with `MIMALLOC_PURGE_DELAY=0`) |
| Memory peak, 1,000 / 10,000-user test | 114 / 170 MiB | 177 / 233 MB |
| Data on disk | 4.8 MB per 1,000 users, including the full log and indexes | the same |

v0.5.0 sizes are the [release assets](https://github.com/talaan-dev/talaan/releases/tag/v0.5.0).
The peak stayed well under the 512 MiB cap (no OOM kill in either run).

## What the numbers mean

* **Logins are slow on purpose.** Argon2id makes each password check cost ~125 ms of CPU on an
  idle 3.6 GHz core (~215 ms on the busy v0.5.0 host), so someone who steals the hashes, or
  floods the login, gets few guesses per second. Talaan runs at most one check per core,
  which also caps memory: 4 cores give ~70–120 logins/s.
  Add [login lockout and rate limits](../guides/security.md) on top.
* **Indexes cost disk.** The attribute, subtree and historical indexes roughly triple the data
  size compared with v0.1 (4.8 MB vs 2.1 MB per 1,000 users). Choose indexed attributes with
  `[index] attributes = [...]` if disk matters more than speed.
* ¹ **Adds wait for the disk.** Each add is synced before Talaan answers, so a crash never
  loses an acknowledged change. The median stays at 3–4 ms; the tail depends on the disk.
  On WSL2's virtual disk, with other workloads running, the same 1,000-user test has given
  33–56 adds/s in some runs and 262–375 adds/s in others. A native SSD gives steadier results:
  on v0.5.0's NVMe disk the median add was 0.5–0.7 ms.

## What we found and fixed while testing

* **v0.1:** memory climbed to 601 MB under load and never came down. The system allocator kept
  freed Argon2 blocks and search buffers; switching to **mimalloc** cut the peak to ~150 MB
  and made searches 30% faster.
* **v0.2:** the first index version combined a broad `objectClass` index with a precise `uid`
  index, building a 5,000-entry set to keep one. Planning the selective clause first made
  `(&(objectClass=…)(uid=…))` searches as fast as plain `uid` ones.

## Run it yourself

```sh
git clone https://github.com/talaan-dev/talaan-e2e && cd talaan-e2e
export TALAAN_ADMIN_PASSWORD='bench-admin-password'
TALAAN_DATA_DIR=$(mktemp -d) talaan &          # a server to test
cargo run --release --bin bench -- --url ldap://127.0.0.1:3389 \
  --suffix dc=example,dc=org --users 1000 --concurrency 16 --seconds 10
```

Please share your numbers, especially from real servers, in a
[GitHub issue](https://github.com/talaan-dev/docs/issues).

## Not measured yet

We have not run OpenLDAP or 389 DS on the same machine, so we publish no comparison. When we
do, the method and the raw numbers will be here.
