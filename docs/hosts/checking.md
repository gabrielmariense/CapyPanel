# Checking hosts

CapyPanel can check whether your PCs are on, who is logged on to them, and what each PC is. The
answers show in the **Status** and **User** columns and in the Details panel. Status and users are
kept in memory only and are gone when CapyPanel closes; to keep them, export them with **Report**
(see [Export hosts to a spreadsheet](host-lists.md#export-hosts-to-a-spreadsheet)). The PC facts
are kept in a file beside the list, so they're still there the next time (see
[Read a PC's facts](#hosts-checking-read-a-pcs-facts)). Editing a host's address clears them all.

## Check your hosts <a id="hosts-checking-check-your-hosts"></a>

1. Click **Refresh all** on the toolbar (**F5**). It checks every host the table shows: the group
   you picked with its subgroups, a tag, All hosts, No group, or a search's results.
2. To check only some, right-click one host for **Refresh host**, several for **Refresh 3
   hosts**, or a group for **Refresh group**.
3. The status bar shows the progress, 8 hosts at a time, with a **Stop** button.

??? note "More about Refresh"

    - **Refresh all** and **F5** always check the status and logged-on users of every host shown.
      F5 is ignored while a check is already running.
    - **Refresh host** reads one host's status, logged-on users and PC facts. Every other Refresh
      you start, the Report's included, also reads each online PC's **Last restart** and **Free on
      C:**, whatever is ticked. The other PC facts come from **Read PC facts** (see
      [Read the facts of many PCs](#hosts-checking-read-the-facts-of-many-pcs)).
    - For those two facts CapyPanel signs in to each PC with the account it already uses there, and
      never asks for one: a PC whose password it doesn't have yet gets its status only, and once a
      PC turns down an account you typed, so do the PCs left. Each PC it signs in to records it in
      its security log as a network logon, as it already did with logged-on users ticked. Status
      checked by itself reads neither.
    - Checking who is logged on to more than 50 hosts asks first.
    - A host without an address, whose name isn't a computer name, is skipped with a note in the
      status bar.

## Read a host's status <a id="hosts-checking-read-a-hosts-status"></a>

| Status | What it means |
|---|---|
| **Online** | A ping, or one of the ports CapyPanel connects to, answered |
| **Offline** | Nothing answered within 2 seconds |
| **Host not found** | The name or address doesn't exist |
| **Not checked** (grey) | Nobody has refreshed it yet. These hosts sort last |

Hover over a status to see when it was checked and which address answered. The Details panel says it
under the host's name, as "Online · checked 10:41". Status uses no account and needs no
administrator rights. Every read of a PC, its logged-on users or its PC facts, checks its status
first: a PC that doesn't answer shows **Offline** and isn't read.

??? note "How status is checked"

    The ports are 445 (Windows file sharing), 22 (SSH) and each tool's own port, such as 3389 for
    Remote Desktop, but never a VNC tool's: UltraVNC servers up to 1.6.1 count each connection that
    doesn't log in as a failed login, and refuse the PC after six. A refused connection counts as an
    answer. Every address the name has is tried, cable and Wi-Fi alike: a PC that answers only on
    its Wi-Fi address may have its cable out.

    When a PC didn't answer, Details says so once under its name, as "Offline · checked 10:41",
    and **Logged on** and **PC facts** show a single dash or one line with the reason.

## Have status checked on its own <a id="hosts-checking-have-status-checked-on-its-own"></a>

**Settings > Hosts > General > Refresh status by itself** checks the status of the hosts shown
every **minute**, **5**, **15** or **30 minutes**, or a **Custom…** interval from 1 to 120. It's
**Off** to begin with. "Only ping and ports, so no account is needed. Refresh in the toolbar always
works."

## See who is logged on <a id="hosts-checking-see-who-is-logged-on"></a>

The **User** column shows who is logged on, as `DOMAIN\user`, with "(disconnected)" for a
disconnected session, or **No one**. The Details panel lists each session under **Logged on**: the
user, an **Active** or **Disconnected** badge, whether they're at the computer (**Console**) or on
**Remote Desktop**, which PC they came from, and since when.

This needs an administrator account on each host. Nothing is installed on the hosts, and it works
whatever their language.

??? note "More about logged-on users"

    - Active sessions come first. Before any check the section says **Not checked**; with nobody
      logged on, **No one logged on**; and when a check failed, the reason (see the table at the
      end), with the full explanation in its tooltip.
    - **View > Show users' domain** is on and remembered. Turn it off to see just `user` in the
      column, the Details panel and searches; hovering still shows the whole `DOMAIN\user`, so a
      local "admin" can't pass for the domain's.
    - After someone logs off, they may show as disconnected for a while or disappear, the same as
      in Task Manager's Users tab. That's how Windows reports it.
    - CapyPanel reads this through Windows' own remote session service.

## When a host refuses your account <a id="hosts-checking-when-a-host-refuses-your-account"></a>

By default CapyPanel uses your own Windows account. When hosts answer **No admin rights** or
**Account rejected**:

1. Once the Refresh ends, CapyPanel asks for another account in **Account for other PCs**, naming
   the hosts it's for (the first five, then how many more).
2. Type it in. It's tried on one host at a time until one accepts it; if a host rejects it before
   that, CapyPanel stops and asks again, so a mistyped password can't lock the account out.
3. Those hosts are checked again, and the account becomes a row of **Settings > Hosts >
   Credentials > Accounts**.

Once one host has accepted the account, a host that still refuses it shows its error and the
Refresh carries on. Hosts that refused last time are tried last, so they can't stop the next
Refresh before it starts.

To stop CapyPanel asking for a PC, select it and tick **Commands ▾ > Check > Don't ask for another
account**, or click **Don't ask** for it in the [Commands
window](commands.md#commands-the-commands-window). For several hosts, right-click them for **Don't
ask for another account for 3 hosts**; on hosts that are all marked, it asks again. A marked PC is
still read at each Refresh: when it answers **No admin rights** the User column says so, but
**Account for other PCs** leaves it out. A rejected password still asks, and so do commands run on
it. The mark is kept on this computer only.

The Details panel's **Commands run as** names the account each host ends up with. See
[Accounts for other PCs](connecting.md#use-another-account-on-some-pcs) to give a PC, a group, a tag or
every PC its own account.

## Read a PC's facts <a id="hosts-checking-read-a-pcs-facts"></a>

![The PC facts section in the Details panel: last restart, free space, Windows, model, serial, memory and BIOS](../images/commands-pc-facts-dark.png)

Select a host and stay on it for a moment: the Details panel ends with **PC facts**, what the PC
says about itself. That's **Last restart**, **Free on C:**, **Windows** (as in "Windows 11 Pro 25H2
· 26200.9168"), **Model**, **Serial**, **Memory** and **BIOS**. **Read again** reads them afresh. A
PC that doesn't answer shows **Offline**, and its PC facts say **Unreachable**.

CapyPanel keeps them, so they're there the next time it starts, with the time they were read in the
heading, as in "PC facts · 5:40 PM". Every Refresh keeps **Last restart** and **Free on C:** up to
date.

To see them in the table, tick them in **View > Columns**, or right-click the column titles. There
are eight, off until you tick them: **Serial**, **Model**, **Windows**, **Memory**, **BIOS**, **Free
on C:**, **Last restart** and **Facts read**. Each cell's tooltip says when it was read.
**Memory**, **Free on C:**, **Last restart** and **Facts read** sort by size and time, with PCs
never read last, and the search looks in the ones shown.

??? note "More about PC facts"

    - Until they're read, the section says "Not read yet", with a **Read** button. The free space
      and the last restart come in first, while the heading says "PC facts · reading…"; the rest
      follows a few seconds later.
    - Each fact is read on its own, so one that fails doesn't take the others with it: a fact that
      couldn't be read says why in amber in its place. Click that line to copy it. The app log
      names the part that failed.
    - **Refresh host**, and **Commands ▾ > Check > PC facts** on the toolbar or in the Commands
      window, read them too (see [Commands on a host](commands.md)).
    - A read that fails keeps the facts of the last good one. Details gives the reason, then
      "Showing what was read 5:40 PM.", with the kept facts under it.
    - The heading's time is the oldest read among the facts shown. Today's times are the time
      alone; another day's have the date too.
    - Facts are kept only for the address they were read from. A host you remove, or whose address
      you change, loses them. A PC restarted from CapyPanel shows **Offline** once it stops
      answering, and when it answers its status, who's logged on, **Last restart** and **Free on
      C:** are read again.

## Read the facts of many PCs <a id="hosts-checking-read-the-facts-of-many-pcs"></a>

1. Click **Read PC facts** on the toolbar to read every host the table shows.
2. To read only some, select them and right-click for **Read PC facts of 3 hosts**, or right-click
   a group for **Read PC facts of the group**. Both sit right under Refresh.
3. The status bar shows the progress, as in "Reading PC facts: 3 of 12…", 8 hosts at a time, with
   a **Stop** button.

When it ends, the status bar says how many were read, "PC facts read on 11 hosts.", and names the
ones that weren't, as in "1 host couldn't be read: DESK-07." Each of those says why in Details and
keeps the facts it had; a PC that didn't answer its status check shows **Offline**.

??? note "More about reading many PCs"

    - More than 50 hosts asks first: "Read the PC facts of 120 hosts?"
    - It signs in with the account each PC uses, as a command does. When a PC turns down an
      account you typed, that account isn't tried on the others, and CapyPanel asks for another in
      **Account for other PCs**, as Refresh does.
    - **Read PC facts** has no key to begin with. Give it one in **Settings > CapyPanel > Keyboard
      shortcuts** (see
      [Keyboard shortcuts](../settings-and-files.md#settings-capypanel-keyboard-shortcuts)).
    - The file the facts are kept in is described in
      [Where CapyPanel keeps its files](../settings-and-files.md#settings-where-capypanel-keeps-its-files).

??? note "How CapyPanel reads other PCs"

    Status uses ping and ports, and logged-on users use Windows' remote session service. The PC
    facts, the installed programs, the mapped drives and
    [Profile cleanup](../profiles/user-profiles.md) read the PC over **WMI**, Windows' own
    management service, which every Windows PC answers. Nothing is installed or started on the other
    PC.

    On your own PC, CapyPanel talks WMI itself, through Windows' scripting objects. It starts
    PowerShell for this only when it can't do that on your PC at all, and never because one PC's
    read failed. The app log says at each start which way it reads.

    **Settings > Hosts > Connecting > Read other PCs with** sets the way for everyone on your PC:

    | Choice | What it does |
    |---|---|
    | **Automatic (recommended)** | WMI directly, and through PowerShell only when that can't be used on this PC. "in use:" beside it names the way it's using |
    | **WMI directly** | Always talks WMI itself and never starts PowerShell, even when it can't, in which case the reads fail and say why |
    | **WMI through PowerShell** | Starts PowerShell on your PC to talk WMI, as CapyPanel did before 0.24. A way back, in case reading directly misbehaves on your network |

    Both ways ask the other PC the same questions and get the same answers; only what starts on
    your own PC changes.

## See several hosts at once <a id="hosts-checking-see-several-hosts-at-once"></a>

Select several hosts and the Details panel sums them up from what CapyPanel already knows, so you
can see what a command will reach before you run it:

- "12 hosts selected", with the groups they're in under it, as in "In 2 groups: Lab A, No group".
- When they were checked, as in "Checked between 9:02 AM and 9:20 AM.": "From each host's last
  Refresh. A command's window reads them again before anything runs."
- **Status**: "9 online, 2 offline, 1 not checked". Each host counts once, so the counts add up to
  the heading. An amber line counts the hosts with a pending restart.
- **Logged on**: "7 people on 5 hosts: 5 active, 2 disconnected.", then "No one on 4 hosts; 3 not
  read." A host whose users weren't read counts as not read, never as no one.
- **Hosts**: every selected host, one line each, with its status, its name, who is signed in, or
  "not read", and a pending restart's time. People at their screens come first, then the hosts
  with someone signed in, then the ones offline or not checked, then the rest. A click on a line
  leaves the selection as it is.

The buttons on top are one host's, in the same places: **Refresh**, **Commands**, **Users** and
**Power**, then your quick commands, each running on every host selected (see
[Run a command on several hosts](commands.md#commands-run-a-command-on-several-hosts)). A quick
command that works on one host at a time is greyed: "One host at a time: select just one to use
it."

??? note "More about several hosts"

    - Selecting reads nothing from the PCs: **Refresh** brings it up to date. While a Refresh runs,
      the panel catches up about once a second.
    - Before any check it says "Not checked: use Refresh".
    - From more than three groups, the line gives only how many, as in "In 5 groups".

## Messages you may see <a id="hosts-checking-messages-you-may-see"></a>

| Message | What it means | What to do |
|---|---|---|
| <a id="pc-unreachable"></a>**Unreachable**, or after a command: "it didn't answer. It's off, not on the network, or a firewall blocks file sharing." | Port 445 (Windows file sharing) didn't answer: the PC is off, off the network, blocks file sharing, or isn't Windows | Check the PC is on and on the network |
| <a id="pc-no-admin-rights"></a>**No admin rights** | The account isn't an administrator on that host | Use another account (see above) |
| <a id="pc-account-rejected"></a>**Account rejected**, or after a command: "it didn't accept the account: a wrong password, a locked account, or one it doesn't trust." | The host refused the account | Check the account, or use another one |
| <a id="pc-couldnt-read"></a>**Couldn't read** | The host answered, but the sessions couldn't be read | Hover for the reason; try again later |
| <a id="pc-no-access"></a>"No access: needs an admin account on this PC" | A PC fact needs an administrator account | Use an administrator account for that host |
| <a id="pc-powershell-blocked"></a>"Couldn't read: Windows didn't let PowerShell start on your PC (an antivirus may block it)", or after a command: "Windows didn't let PowerShell start on your PC. An antivirus may block it." | Your own PC refused to start PowerShell, not the one you were reading | Check your PC's antivirus, or set **Read other PCs with** to **WMI directly** |
