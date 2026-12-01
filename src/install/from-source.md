# From source

<!-- e2e-page: needs=skip:build-box -->

Needs Rust 1.88 or newer and a C compiler (`build-essential` on Debian/Ubuntu).

```sh
git clone https://github.com/talaan-dev/talaan
cd talaan
cargo build --release                                   # all modules
cargo build --release --no-default-features --features ldaps   # LDAP and LDAPS only
./target/release/talaan --version
```

The modules (`talaan-core`, `talaan-ldap`, ...) are fetched from their GitHub repositories at
the tags listed in `Cargo.toml`.

## Working on a module and the server together

Clone the module next to `talaan` and point Cargo at it in `talaan/.cargo/config.toml`
(do not commit this file):

```toml
[patch."https://github.com/talaan-dev/talaan-core"]
talaan-core = { path = "../talaan-core" }
```

Every module must agree on the same `talaan-core` tag; otherwise Cargo builds two copies
and the types will not match.
