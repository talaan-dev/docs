# Using the modern web UI

> New in Talaan 0.6.0. The screenshots use sample data. To turn the modern UI
> on, see [Choosing a web UI](choosing-a-web-ui.md).

The modern web UI is for everyone in the directory: people look each other up and change their
own password, and administrators see the whole organisation, its history, groups and the cluster.
What you see depends on what the access rules let you do.

## Sign in

Open `/ui` on your Talaan server and sign in with your username (or your full DN) and password.
What you see depends on your access. Everyone has **Org** and **Me**. Directory managers also
have **People**, **Groups** and **History**, and the configured admin also has **Cluster** ([who counts as an administrator](#who-counts-as-an-administrator)).
A page outside your access, typed in or opened from a link, says *This page isn't available to
you* and loads nothing from the server.

![The sign-in page](images/web-ui-modern/login.png)

If you type a wrong password too many times, the page asks you to wait before trying again, and
says how long. On a cluster, or after the server restarts, the lock may instead look like a wrong
password, even with the right one, until it expires. If it keeps happening, ask an administrator.

## Find a person

- **People** lists everyone you may see. Type in the filter to narrow the list, and pick a person
  to open their profile on the right: details, manager, direct reports, groups and history.
- From any page, press **Ctrl K** (**⌘ K** on a Mac) to open the command palette, then type a
  name. The palette also runs actions, such as *Change password*.

![The People list with a profile open](images/web-ui-modern/people.png)

## See who reports to whom

**Org** draws the organisation from each person's `manager` attribute. People without a manager
are at the top.

- Drag to move around, scroll to zoom, or use the buttons to zoom and fit.
- Select a manager and press Space (or click the count badge) to show or hide their reports.
- The keyboard moves through the tree: ↓ and ↑ go to the next or previous person shown. → shows a
  manager's reports, or goes to the first report if they're already shown; ← hides them, or goes
  to the manager if they're already hidden. Home and End go to the first and last person. + and −
  zoom, 0 fits the org, and Enter opens a profile. (These keys are new in UI 0.1.1; before, ↑ went
  to the manager, ↓ to the first report, and ← and → to colleagues.)

![The org view](images/web-ui-modern/org.png)

## Go back in time

The **time scrubber** at the bottom of the org view shows the organisation as it was on any
date. In 0.6.0 it appears for directory managers and the admin, who may read the whole change
history; other users see the org as it is now. Time travel for everyone is planned, with no release set yet.

- Drag the handle, or focus it and use ← and → to step one change at a time. **Home** jumps to
  the earliest change, **End** back to now. After [`talaan compact`](backup-restore.md#compaction-dropping-old-history),
  the earliest is the compaction point. Up to 0.6.2, the history just after that point may be
  incomplete ([known issue](backup-restore.md#compaction-dropping-old-history), fixed in 0.6.3).
- The ticks on the track are real changes. The arrow buttons on either side also step through
  them one at a time, and the line under the track says which change you are on.
- People who joined later disappear. People who have since left come back with a dashed outline
  and *Has since left* instead of their title.

While you look at the past, the frame around the org turns blue and a banner says *You're viewing
the past. Changes are off until you go back to now.* Press **Back to now** to return. The address
in your browser keeps the point in time, so you can send a colleague a link to the org as it was.

![The org view as it was in the past](images/web-ui-modern/org-past.png)

## Change your password

Open **Me**, then **Change password**.

1. Type your **current** password. It is checked like a sign-in, so a wrong one counts towards
   the account lockout.
2. Type the new password twice. The checklist shows your server's
   [password rules](security.md#password-rules) as you type, and only the ones it has: a minimum
   length, how many kinds of character, or *Does not contain your username or name*. The server
   has the last word: if it refuses the password, the message under the field says why.
3. Press **Change password**. *Password changed* appears. You stay signed in here; other
   browsers and devices are signed out.

![Changing your password](images/web-ui-modern/password.png)

If your password was reset with that option, you land on *Choose a new password to continue*
right after signing in: "Your password was reset, so the rest of Talaan opens once you've changed
it." Type the password you were given, then your new one.

## Reset someone else's password

If the access rules allow you to (administrators, or a helpdesk that may write `userPassword` on
that person's entry), the person's profile has a **Reset password** button. Without that right,
you don't see it.

1. Open the person's profile and press **Reset password**. The dialog names the person, so you
   can check you have the right one, and says they'll be signed out everywhere. Press **Continue**.

   ![Reset Carla Ramos's password? The confirm step](images/web-ui-modern/people-reset.png)

2. Let it generate a temporary password, or type one. It is checked against the same rules as any
   new password. **Make *name* choose a new password at the next sign-in** (unchecked; shown
   only when your Talaan server supports it) makes the person change it before they can do
   anything else. The hint under it says: *Turn on for people who sign in through this web UI.
   With Talaan 0.7.0 or later, SSSD sign-ins also ask for a new password; nslcd can't log the
   person in until they change it here.* (Before 0.7.0, SSSD lets them in without asking.)
3. Confirm. The temporary password is shown **once**, with a *Copy* button. Talaan doesn't keep it
   anywhere you can see it again, so pass it to the person now.
4. Ask the person to change it after signing in. Their other sessions end at once, and the reset
   is recorded with who made it.

Unlocking a locked account stays an administrator task, done in the
[classic web UI](web-ui.md#9-set-a-password-unlock-an-account).

## Groups

**Groups** lists every group you may see, with its description and how many members it has. Pick
one to see its members. All three kinds of LDAP group are shown: `groupOfNames`,
`groupOfUniqueNames` and `posixGroup`.

![The Groups page](images/web-ui-modern/groups.png)

## For administrators

### Who counts as an administrator

Two kinds of people get the administrator pages:

- **the configured admin** (`admin_dn` in the configuration, `cn=admin,…` by default);
- **directory managers:** users whom the [access rules](access-control.md) let read **and** write
  every attribute of every entry, in every naming context (suffix) the server serves. In practice
  that's a rule like `who = "group:cn=directory-admins,ou=groups,dc=example,dc=org"`,
  `allow = ["read", "write"]` with no `attributes` list, covering each suffix.

Talaan works this out on every request and never stores it. Remove someone from the group, or
narrow the rule, and they lose the administrator pages at once, with no sign-out needed. A rule
that lets a person manage only their own entry doesn't make them a manager, even if their entry
sits at the top of a suffix.

| | Configured admin | Directory manager | Everyone else |
|---|---|---|---|
| Org, Me | yes | yes | yes |
| People, Groups | yes | yes | no (the org view and profiles show what their access rules let them read) |
| History (the change feed) | yes | yes | no |
| Cluster | yes | no | no |
| Unlock or disable an account (incl. SCIM `active`) | yes, in the [classic web UI](web-ui.md#9-set-a-password-unlock-an-account), over LDAP or SCIM (not in this UI) | no | no |
| Backups, the raw log, configuration | yes | no | no |

Resetting someone else's password follows the access rules for everyone (see
[above](#reset-someone-elses-password)).

### The administrator pages

- **History** (administrators and directory managers) lists every change, newest first. Each one shows its number, a plain sentence
  (*Carla Ramos now reports to Paolo Garcia*), when it happened and who made it, and a *Show org as
  of this* link that opens the org view at that point.
- **Cluster** (the configured admin only, and only in a cluster) shows the leader, the term, the changes applied on the server that
  answered, and each member's role (leader, voter or learner) and addresses. It refreshes every 10
  seconds. It is one member's view: it doesn't report each member's health yet. A single server
  says it isn't in a cluster.

![The History page](images/web-ui-modern/history.png)

![The Cluster page](images/web-ui-modern/cluster.png)

## Sign out

Use the sign-out button in the top bar, or *Sign out* in the command palette (Ctrl K). It ends
your session in this browser only. To sign out everywhere else, change your password.

When a session ends on its own, the next page you open goes back to sign-in, which says *Your
session has ended. Sign in again.* (UI 0.1.1). After you sign in, you're back on that page.

## Comfort

- **Light and dark** follow your system's setting. The theme button in the top bar switches
  between system, light and dark.
- With **reduced motion** turned on in your system, sheets, dialogs and the org's lines change
  without animation.
- Every page says when it is loading. If a load fails, it explains why and offers *Try again*.
