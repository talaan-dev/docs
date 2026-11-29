# Speed tests

Measured numbers, how we measured them, and how to measure them yourself. We publish the
weak spots too.

## The machine

| | |
|---|---|
| CPU | Intel Core i3-9100F, 4 cores, 3.6 GHz |
| Memory | 12 GB (WSL2 on Windows) |
| Disk | WSL2 virtual disk (ext4 on a VHDX) |
| Build | Talaan v0.1.0, release profile, all modules, mimalloc; date 2026-11-29 |

A modest desktop, deliberately: if Talaan is fast here, it is fast on your server.

## The test

The [benchmark tool](https://github.com/talaan-dev/talaan-e2e) uses a real LDAP client over
TCP, on the same machine as the server:

1. **add**: create N users one after another; each add is a durable, synced write.
2. **search**: 16 connections search `(uid=benchNNN)` across the whole tree for 10 s.
3. **bind**: 16 connections log in as users (Argon2id password check) for 10 s.
4. **time travel**: 16 connections run the same search *as of* a past log position for 10 s.

## Results: 1,000 users

| Operation | Throughput | p50 | p95 | p99 |
|---|---|---|---|---|
| add (durable write) | 34–56 /s ¹ | 3.0 ms | 99–124 ms ¹ | 184–200 ms ¹ |
| search by `uid` | **815–902 /s** | 15–16 ms | 37–41 ms | 49–58 ms |
| bind (log in) | **108–116 /s** | 132–139 ms | 168–208 ms | 249–264 ms |
| time-travel search | **1,289–1,325 /s** | 8.6–9.0 ms | 28–29 ms | 39–41 ms |

Ranges cover three runs.

## Results: 10,000 users

| Operation | Throughput | p50 | p95 | p99 |
|---|---|---|---|---|
| add (durable write) | 375 /s | 2.3 ms | 4.4 ms | 9.1 ms |
| search by `uid` | 92 /s | 165 ms | 218 ms | 246 ms |
| bind (log in) | 111 /s | 135 ms | 239 ms | 332 ms |
| time-travel search | 128 /s | 120 ms | 164 ms | 196 ms |

## Size and memory

| | |
|---|---|
| Binary, all modules | 9.5 MB |
| Binary, LDAP + LDAPS | 7.1 MB |
| Binary, LDAP only (no TLS) | 3.6 MB |
| Memory at idle | 33 MB (13 MB with `MIMALLOC_PURGE_DELAY=0`) |
| Memory peak under the 1,000-user test | 150–161 MB |
| Memory peak under the 10,000-user test | 425 MB |
| Data on disk | 2.1 MB per 1,000 users (the full log included) |

## What the numbers mean

* **Logins are slow on purpose.** Argon2id makes each password check cost ~130 ms of CPU, so an
  attacker who steals the hashes, or floods the login, gets few guesses per second. Talaan
  runs at most one check per core, which caps memory; 4 cores give about 110 logins/s.
* **Searches scan every entry in v0.1.** They are fast at 1,000 entries and slow at 10,000
  (throughput drops about 10×). Indexes in **v0.2** fix this; until then Talaan suits
  directories up to a few thousand entries best.
* **Time travel costs about the same as a normal search** at these sizes, because it replays
  only part of a short log. With a long log it gets slower; log snapshots in v0.2 address that.
* ¹ **Adds wait for the disk.** Each add is synced to disk before Talaan answers, so a crash
  never loses an acknowledged change. The median stays at 2–3 ms; the tail depends on the
  disk. On WSL2's virtual disk, with other workloads running, the same 1,000-user test gave
  34–56 adds/s in these runs and 262–273 adds/s in earlier ones; the 10,000-user run reached
  375 adds/s with a 9 ms p99. A native SSD gives steadier results.

## What we found and fixed while testing

The first runs showed memory climbing to **601 MB** and never coming down. The cause was the
system allocator (glibc) keeping freed Argon2 blocks and search buffers in per-thread
caches. Switching to **mimalloc** cut the peak to about 150 MB, returned memory after load,
and made searches about 30% faster.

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
