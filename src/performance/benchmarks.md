# Speed tests

Measured numbers, how we measured them, and how to measure them yourself. We publish the
weak spots too.

## The machine

| | |
|---|---|
| CPU | Intel Core i3-9100F, 4 cores, 3.6 GHz |
| Memory | 12 GB (WSL2 on Windows) |
| Disk | WSL2 virtual disk (ext4 on a VHDX) |
| Build | Talaan v0.2.0, release profile, all modules, mimalloc; 2026-11-29 |

A modest desktop, deliberately: if Talaan is fast here, it is fast on your server.

## The test

The [load test](https://github.com/talaan-dev/talaan-e2e) uses a real LDAP client over TCP,
on the same machine as the server:

1. **add**: create N users one after another; each add is a durable, synced write.
2. **search**: 16 connections search `(uid=benchNNN)` across the whole tree for 10 s.
3. **bind**: 16 connections log in as users (Argon2id password check) for 10 s.
4. **time travel**: 16 connections run the same search *as of* a past log position for 10 s.

## Results (v0.2)

| Operation | 1,000 users | 10,000 users |
|---|---|---|
| search by `uid` | **44,113 /s**, p50 0.29 ms, p99 1.37 ms | **45,228 /s**, p50 0.28 ms, p99 1.26 ms |
| time-travel search | **36,369 /s**, p50 0.36 ms, p99 1.50 ms | **36,730 /s**, p50 0.36 ms, p99 1.48 ms |
| bind (log in) | 120 /s, p50 125 ms | 119 /s, p50 128 ms |
| add (durable write) | 33 /s ¹, p50 4.0 ms | 207 /s, p50 3.7 ms, p99 49 ms |

**Directory size no longer matters** for searches: indexes find entries directly, and the
historical index does the same for searches in the past.

## v0.1 → v0.2 at 10,000 users

| Operation | v0.1 | v0.2 | |
|---|---|---|---|
| search by `uid` | 92 /s, p50 165 ms | 45,228 /s, p50 0.28 ms | **~490× faster** |
| time-travel search | 128 /s, p50 120 ms | 36,730 /s, p50 0.36 ms | **~290× faster** |
| peak memory | 425 MB | 233 MB | |

## Size and memory

| | |
|---|---|
| Binary, all modules | 10.0 MB |
| Binary, LDAP + LDAPS | 7.1 MB |
| Binary, LDAP only (no TLS) | 3.6 MB |
| Memory at idle | 33 MB (13 MB with `MIMALLOC_PURGE_DELAY=0`) |
| Memory peak, 1,000 / 10,000-user test | 177 MB / 233 MB |
| Data on disk | 4.8 MB per 1,000 users, including the full log and indexes |

## What the numbers mean

* **Logins are slow on purpose.** Argon2id makes each password check cost ~125 ms of CPU, so
  someone who steals the hashes, or floods the login, gets few guesses per second. Talaan
  runs at most one check per core, which also caps memory: 4 cores give ~120 logins/s.
  Add [login lockout and rate limits](../guides/security.md) on top.
* **Indexes cost disk.** The attribute, subtree and historical indexes roughly triple the data
  size compared with v0.1 (4.8 MB vs 2.1 MB per 1,000 users). Choose indexed attributes with
  `[index] attributes = [...]` if disk matters more than speed.
* ¹ **Adds wait for the disk.** Each add is synced before Talaan answers, so a crash never
  loses an acknowledged change. The median stays at 3–4 ms; the tail depends on the disk.
  On WSL2's virtual disk, with other workloads running, the same 1,000-user test has given
  33–56 adds/s in some runs and 262–375 adds/s in others. A native SSD gives steadier results.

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
