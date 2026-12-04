# MCP: Talaan for AI assistants

> **New in 0.4.0.** Built by [talaan-mcp](https://github.com/talaan-dev/talaan-mcp), a module of
> the server, speaking MCP's Streamable HTTP transport at `POST /mcp` on the HTTP port.

Lets Claude Code, Claude Desktop and other [MCP](https://modelcontextprotocol.io) clients search and
read the directory, look at its history, and, only when you allow it, change it.

## Turn it on

```toml
[modules]
mcp = true

[mcp]
allow_writes = false   # the default: read-only
```

Helm: `--set modules.mcp=true` (and `--set mcp.allowWrites=true` for writes).

## Connect a client

The client sends `Authorization: Bearer <api token>` (as the admin) or `Basic` (as a user):

<!-- e2e: id=mcp-claude needs=skip:needs-claude-cli -->
```sh
claude mcp add --transport http talaan https://talaan.example.org/mcp \
  --header "Authorization: Bearer $TALAAN_API_TOKEN"
```

Clients that only speak stdio go through [mcp-remote](https://www.npmjs.com/package/mcp-remote):

```json
{ "mcpServers": { "talaan": {
    "command": "npx",
    "args": ["mcp-remote", "https://talaan.example.org/mcp",
             "--header", "Authorization: Bearer ${TALAAN_API_TOKEN}"],
    "env": { "TALAAN_API_TOKEN": "..." } } } }
```

Prefer a user with only the access the assistant needs over the admin token.

## Tools

| Tool | Does | Needs |
|---|---|---|
| `search_entries` | LDAP filter search, optionally `as_of` a past change or time | read access |
| `get_entry` | one entry with its server-kept attributes, optionally `as_of` | read access |
| `entry_history` | every change to an entry, newest first | own entry, or admin |
| `recent_changes` | the latest changes to the whole directory (secrets removed) | admin |
| `whoami` | the identity the tools run as | - |
| `add_entry`, `modify_entry`, `delete_entry` | change the directory | `allow_writes = true` and write access |
| `unlock_account` | unlock a locked account | `allow_writes = true`, and the admin while `[access] admin_only_account_state` is on (the default since 0.6.0) |

`as_of` takes a change number or a time like `2026-11-30T14:00:00Z` (see [Time travel](time-travel.md)).
Results are capped at 50 by default, 500 at most.

## Safety

- **Same rules as LDAP.** Access rules, lockout and rate limits apply to every call, and every change
  is recorded with the caller as the actor, so you can see in the history what the assistant did.
- **Must change at next login** (0.6.0): a user whose password was reset with that option gets
  "change your password first" from the tools that read or change the directory until they change
  it, in the web UI for example (`whoami` still answers).
- **Read-only by default.** The write tools aren't even listed until `allow_writes` is set, and they
  carry MCP's destructive hints, so clients ask before running them.
- **Passwords are never returned.**
- **Browsers:** a request with an `Origin` header must come from the server's own host (MCP's rule
  against DNS rebinding). There are no sessions; `GET /mcp` answers 405.
- **Prompt injection.** Directory values are written by people, and a description field can contain
  instructions. Talaan tells the assistant to treat values as data, but that is not a guarantee:
  keep `allow_writes` off unless the assistant's identity can change only what it should.

## Try it without a server

<!-- e2e: id=mcp-demo needs=skip:build-box -->
```sh
git clone https://github.com/talaan-dev/talaan-mcp && cd talaan-mcp
cargo run --example demo
```

It serves a sample directory at <http://127.0.0.1:8098/mcp> with the token `demo-token`.
