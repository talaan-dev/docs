# Using the modern web UI

> **🚧 Planned for 0.6.0: not released yet.** The screenshots come from the UI's prototype, which
> runs on sample data. Details may change before 0.6.0. To turn the modern UI on, see
> [Choosing a web UI](choosing-a-web-ui.md).

The modern web UI is for everyone in the directory: people look each other up and change their
own password, and administrators see the whole organisation, its history, groups and the cluster.
What you see depends on what the access rules let you do.

## Sign in

Open `/ui` on your Talaan server and sign in with your user name (or your full DN) and password.

![The sign-in page](images/web-ui-modern/login.png)

If you type a wrong password too many times, the page asks you to wait before trying again. It
says how long. If it keeps happening, ask an administrator.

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
- Select a manager and press Enter (or click the count badge) to show or hide their reports.
- The keyboard works everywhere: arrow keys move between people, Enter opens a profile.

![The org view](images/web-ui-modern/org.png)

## Go back in time

The **time scrubber** at the bottom of the org view shows the organisation as it was on any
date.

- Drag the handle, or use ← and →, Page Up and Page Down. **Home** goes back to now.
- The ticks on the track are real changes. The *previous* and *next change* buttons step through
  them one at a time.
- People who joined later disappear, and people who have since left come back, greyed out.

While you look at the past, the edge of the page turns blue and says *Viewing the past. Changes
are off.* You can't change anything until you press **Back to now**. The address in your browser
keeps the point in time (`?asOf=`), so you can send a colleague a link to the org as it was.

![The org view as it was in the past](images/web-ui-modern/org-past.png)

## Change your password

Open **Me**, then **Change password**.

1. Type your **current** password. It is checked like a sign-in, so a wrong one counts towards
   the account lockout.
2. Type the new password twice. The checklist shows the rules as you type, but the server has the
   last word: if it refuses the password, the message under the field says why.
3. Save. Your other sessions, in other browsers, end. You stay signed in here.

![Changing your password](images/web-ui-modern/password.png)

Administrators reset someone else's password from that person's profile, without knowing the old
one. The change is recorded with who made it.

## Groups

**Groups** lists every group you may see, with its description and how many members it has. Pick
one to see its members. All three kinds of LDAP group are shown: `groupOfNames`,
`groupOfUniqueNames` and `posixGroup`.

![The Groups page](images/web-ui-modern/groups.png)

## For administrators

- **History** lists the latest changes in the directory: who made them, when, and to which entry.
- **Cluster** (only in a cluster) shows the leader, the term, the changes this server has applied,
  and each member's role and addresses. It refreshes every 10 seconds. A single server says it
  isn't in a cluster.

![The History page](images/web-ui-modern/history.png)

![The Cluster page](images/web-ui-modern/cluster.png)

## Comfort

- **Light and dark** follow your system's setting.
- With **reduced motion** turned on in your system, sheets, dialogs and the org's lines change
  without animation.
- Every page says when it is loading. If a load fails, it explains why and offers *Try again*.
