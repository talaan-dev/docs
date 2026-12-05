# Upgrading to 0.7.0

<!-- e2e-page: needs=skip:upgrade-steps-for-a-real-installation -->

Everything on this page ships in Talaan 0.7.0. It covers only what 0.7.0 changes. If you are on an older
release, read the [changelog](../reference/changelog.md) for each version you skip first.

## Check these first, before you upgrade

### Raft certificates are checked at start

Talaan 0.7.0 checks each cluster member's Raft certificate when the server starts. The check also runs on a
member that joins later. It has two outcomes.

- **Refused: the server doesn't start** (LDAP and HTTP too). The certificate is a CA certificate (basic
  constraints `CA:TRUE`), or, when `[cluster] raft_ca_file` is set, it has no `serverAuth` in its extended key
  usage. The other members refuse these in the handshake, whatever the date. Talaan 0.6.3 only warned about a CA
  certificate. In 0.7.0 a certificate without `serverAuth` that was also expired or not yet valid was only logged
  (the time problem was reported first); from 0.7.1 it is refused too.
- **Logged as an error, and the server starts.** The certificate doesn't verify against this member's
  `raft_ca_file`: it was issued by another CA, an intermediate certificate is missing from the file after it, it
  has expired, or it isn't valid yet. Some of these can pass (a clock behind a fresh certificate, a CA bundle in
  the middle of a rotation), and peers with a different bundle may accept it.

The check uses this member's own `raft_ca_file`, not its peers'. With no `raft_ca_file`, peers use the platform's
roots, and this check doesn't cover them.

**Check each member before you upgrade.** Use the command below. Replace `<raft_ca_file>` with the
`[cluster] raft_ca_file` of that member, and `<raft cert>` with its Raft certificate (`raft_tls_cert`, which
defaults to the HTTPS certificate). A certificate that verifies is reported as `OK`.

```sh
openssl verify -CAfile <raft_ca_file> -untrusted <raft cert> -purpose sslserver <raft cert>
```

If the certificate is issued through an intermediate, put that intermediate in the same file as the member
certificate, after it: Talaan reads intermediates only from there. The command above covers them, because
`-untrusted` reads that file.

If a member fails, fix its certificate or its CA file before you upgrade.

**When you rotate the Raft CA,** put the new CA in every member's `raft_ca_file` before you issue certificates
from it.

### Webhook receivers: move to `x-talaan-signature-256`

The `x-talaan-signature` header is deprecated. Talaan 0.7.0 still sends it, unchanged, so the upgrade itself
doesn't break a receiver. A later release will remove it. Before you upgrade, or as soon as you can, move each
receiver to `X-Talaan-Signature-256` and check the signed timestamp. The steps are in
[Webhooks](../guides/configuration.md#webhooks).

## Changes in behaviour

### History hides changes to attributes you can't read

For anyone but the admin, an entry's history leaves out a change that touched only attributes the access rules
hide from them. Such a change no longer shows its time or author. Additions, renames and deletions are always
listed.

The talaan-core release notes list these limits:

- An entry's current `modifyTimestamp`, if the rules let you read it, still shows when the entry last changed.
- A search with `as_of` returns each past state's `modifyTimestamp`, so stepping through past positions can show
  when hidden-only changes happened.
- The timeline (the time of every log position) is visible to any reader.
- `seq` numbers in history are global, so gaps can hint at dropped events, weakly, since other entries' writes
  also make gaps.
- After `talaan compact`, an entry's first kept event is always listed. If it changed only hidden attributes,
  its time still shows.

### Raft appends wait up to 400 ms

A Raft append that carries entries may now wait up to 400 ms for a follower's answer, where it waited 100 ms
before. A briefly busy follower is no longer counted as failed. Heartbeats stay at 100 ms, so a dead member is
still noticed as fast. No action is needed.

### SSSD users are held to a must-change

Until 0.7.0, SSSD logins succeeded without asking for a password change (see
[Choose a new password at the next sign-in](upgrading-to-0.6.0.md#choose-a-new-password-at-the-next-sign-in) in
the 0.6.0 guide). From 0.7.0, a client that sends the Password Policy control is told `changeAfterReset` for a
user whose password must change. SSSD 2.8.2 then makes the user change it. This was tested end to end in
talaan-e2e. Only clients that send the control get this answer.

Before you rely on it, test it with one account whose password must change.

## After upgrading

- Look at each member's start-up log for Raft certificate errors. A member whose certificate fails the check logs
  an error, or doesn't start.
- Send a test delivery to one webhook receiver. Check that it verifies `X-Talaan-Signature-256` and reads the
  signed `t`.
