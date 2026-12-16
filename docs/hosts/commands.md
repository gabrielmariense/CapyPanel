# Commands on a host

A host's commands are the everyday jobs you'd otherwise do from a console: open a PC's C: drive,
see what's installed, message or log off whoever is using it, restart, shut down or wake it,
restart one of its services, or unstick its printing. Many also run on several hosts at once (see
[Run a command on several hosts](#commands-run-a-command-on-several-hosts)). Nothing is installed on
the other PC: every command uses Windows' own remote functions.

![The Details panel: the fixed row of buttons, the quick commands under it, then Connection, Logged on and PC facts](../images/commands-details-dark.png)

## Run a command on a host <a id="commands-run-a-command-on-a-host"></a>

1. Select the host.
2. Click a button in the Details panel, or right-click the host, or open **Commands ▾** on the
   toolbar.
3. Commands that disturb whoever is using the PC are amber, and always ask first.

The Details panel's first row is always **Refresh**, **Commands** (the
[Commands window](#the-commands-window)), **Users ▾** (log off or disconnect someone) and **Power ▾**
(restart or shut down). Your [quick commands](#choose-your-quick-commands) follow, four to a row.

??? note "Every place a command can start"

    - **Right-click a host:** **Connect** in bold, **Refresh host**, your first four quick commands,
      **All commands…**, **Open in Profile cleanup** and **Open in SSH**, then **Copy ▸**,
      **Edit…**, **Move to ▸**, **Tags ▸** and **Remove**. With several hosts selected the menu
      holds what works on all of them: **Connect**, **Refresh 3 hosts**, **Read PC facts of 3
      hosts**, the commands for several hosts in their groups (**Check**, **Folders**, **Admin
      tools**, **Users**, **Printers** and **Power**), **Open 3 hosts in Profile cleanup**, **Open 3
      hosts in SSH**, **Commands run as ▸**, **Copy ▸**, **Move to ▸**, **Tags ▸** and **Remove**.
      **Open in Profile cleanup** scans the hosts in [Profile
      cleanup](../profiles/user-profiles.md#scan-a-pcs-profiles), and **Open in SSH** opens each in
      a connection tab of [the SSH tool](../ssh/ssh.md#connect), with its port and Log in as, up to
      ten at once.
    - **The toolbar:** **Commands** opens the Commands window for the selected host. Its arrow
      lists every command by group (**Check**, **Folders**, **Admin tools**, **Users**,
      **Printers** and **Power**) and ends with **All commands…**.
    - **A person under Logged on:** right-click them in Details for **Send a message to {user}…**,
      **Disconnect {user}…** and **Log off {user}…**, then **Copy ▸**.
    - A tooltip gives each button's full name.

??? note "Which account a command uses"

    The one the Details panel's **Commands run as** names for the host: your own Windows login,
    unless an account is set for it (see
    [Use another account on some PCs](connecting.md#use-another-account-on-some-pcs)). Commands use
    file sharing, the session service, remote shutdown, the print spooler, the service manager,
    and WMI for the PC's facts, its programs and its mapped drives (see
    [How CapyPanel reads other PCs](checking.md#read-a-pcs-facts)).

    A command meant for the person at the PC, such as Send a message or the user's folder, reads
    "… (nobody signed in)" and is greyed when the host's last refresh, less than 10 minutes old,
    found nobody. Before any refresh, or once it's older, it stays usable.

## Choose your quick commands <a id="commands-choose-your-quick-commands"></a>

![The Customize the details panel window on its Quick commands tab: every command by group in the Commands window's order, four ticked](../images/customize-dark.png)

1. Open **View > Customize the details panel…**, or right-click the Details panel.
2. On the **Quick commands** tab, tick the commands you want as buttons. Every change shows on the
   panel at once.

The buttons keep the Commands window's order, on the panel and in the right-click menu, so a
command is always in the same place.

Each admin picks their own: the choice is kept in your settings on this PC, never in the list.
CapyPanel starts with **C$ share**, **User's folder**, **Computer Management** and **Send a
message…**, and **Restore default…** goes back to those. The first four are also in the host's
right-click menu.

??? note "More about quick commands"

    - **Settings > Hosts > General > Details panel > Quick commands > Choose…** opens the same tab.
    - The tab lists every command by group, in the Commands window's order, each with its
      shortcut in grey and the word its button shows; ticking one doesn't move it. A line under
      the table counts them, as in "6 of 15 ticked · 2 rows on the panel", and another says "The
      first four ticked are also in a host's right-click menu."
    - Any of these can be a quick command: Status, Logged-on users, PC facts, Installed programs, C$
      share, User's folder, Startup folder, Open a path…, Computer Management, Event Viewer,
      Services, each service you [pinned](#commands-restart-a-service), Send a message…, Mapped
      drives, Printers on this PC and Restart Print Spooler…. "Quick commands never restart or
      shut down the PC, log someone off or disconnect them: that cuts off the person at the PC."

## Open a PC's folders and admin tools <a id="commands-open-a-pcs-folders-and-admin-tools"></a>

These open something on *your* PC, pointed at the other one:

| Command | What it opens |
|---|---|
| **C$ share** (Ctrl+E) | The PC's C: drive in File Explorer |
| **{user}'s folder** (Ctrl+Shift+U) | The signed-in user's profile folder |
| **Startup folder** | The programs that start for every user who signs in |
| **Open a path…** (Ctrl+Shift+O) | Any folder on the PC, such as `D:\Logs` |
| **Computer Management** (Ctrl+Shift+M) | Windows' Computer Management, pointed at the PC |
| **Event Viewer** | The PC's event logs |
| **Services** | The PC's Windows services |

**Restart a service…**, after **Services**, restarts one service inside CapyPanel (see
[Restart a service](#commands-restart-a-service)).

??? note "More about folders and paths"

    - A folder waits for the PC to answer before File Explorer opens, because Explorer itself can
      hang for half a minute on a PC that's off. The three Windows consoles open straight away and
      show their own error when the PC can't be reached.
    - **Open a path…** takes a path the way you already have it: as File Explorer copies it, quotes
      and all (`"D:\Logs\App"`), on another drive (`D:\Logs` or `D$\Logs`), on C: alone
      (`Users\Public`), or as a whole `\\PC\share\…` path. A line under the box shows what will
      open, as in "Opens \\DESK-02\D$\Logs\App". The box keeps the last 10 folders you opened.
    - A path that isn't a folder is refused, so a file is never opened, and so run, on your own PC.
    - Opening a folder says "Opened \\DESK-02\C$" in the status bar.

## Restart a service <a id="commands-restart-a-service"></a>

1. **Admin tools > Restart a service…** opens "Restart a service on DESK-02": the PC's services
   with **Name**, **State**, **Start type** and **Service name**. **Search services** finds one by
   either name.
2. Pick a service and click **Restart…** for a running one, or **Start…** for a stopped one.
3. The question names what else it touches; click **Restart** or **Start**.

The services that depend on it, and are running, are stopped first and started again after it, and
the question names them. The list is read again once it's done. "Restart and Start ask first.
There's no Stop here: stopping the wrong service can break a PC."

To restart the same service often, pick it and click **Pin…**, then type the one word its button
shows, nine letters at most. The pin becomes the quick command **Restart Windows Update…**: a
button in Details, in **Admin tools** after **Restart a service…**, and on the right-click menu
when it's among your first four. It asks the same question before it runs. **Unpin** takes it off
everywhere.

??? note "More about services"

    - A disabled service is never stopped: **Restart…** and **Start…** are greyed for it, since
      "Windows wouldn't start them again." and "CapyPanel doesn't change a start type."
    - A service still stopping after 30 seconds isn't started again, and the result says so: try
      again in a minute. A service that doesn't start again is said to have stayed stopped, with
      the ones that stay stopped with it, and why.
    - On a host whose **Connect with** is a VNC viewer, the PC's VNC server comes first, under its
      own heading, then **All services**. Restarting any service with VNC in its name warns that
      "Anyone connected to DESK-02 through it loses the connection and has to connect again."
    - The count line says when the list was read, as in "112 services on DESK-02 · read at 2:32
      PM". **Read again** reads it afresh.
    - Pinning the Print Spooler ticks the built-in **Restart Print Spooler…** instead. A pin you
      untick in the quick commands stays pinned and listed there.
    - With several hosts selected, **Admin tools** has **Restart Windows Update on 12 hosts…** for
      each pin (see [Run a command on several hosts](#commands-run-a-command-on-several-hosts)).

## Message, log off or disconnect someone <a id="commands-message-log-off-or-disconnect-someone"></a>

- **Send a message…** pops up on the screen of everyone signed in at the PC until they click OK,
  titled "Message from {your Windows user name}". Windows shows about 255 characters of it.
- **Log off** and **Disconnect** act on one person: right-click them under **Logged on**, or open
  **Users ▾**, which lists everyone signed in with **Log off…** and **Disconnect…** under each.

Both ask first, naming the person and where they're signed in. Log off warns that "Work they
haven't saved is lost."; Disconnect keeps their programs running for next time.

To message or log off everyone on many PCs at once, select them and use **Users ▾** (see
[Run a command on several hosts](#commands-run-a-command-on-several-hosts)).

??? note "More about messages and users"

    - The message's recipients show as chips beside **To:**, whose tooltip says where each is signed
      in; disconnected sessions, and your own, aren't included.
    - **Users ▾** is greyed when nobody is signed in, or nobody was checked yet.
    - **Cancel** is the button that's ready to press in both questions.

## Restart or shut down a PC <a id="commands-restart-or-shut-down-a-pc"></a>

![The Restart question: who is signed in, When set to Now, and the message box greyed](../images/commands-restart-dark.png)

1. **Power ▾ > Restart…** or **Shut down…**.
2. Pick **When**: **Now**, or **In 1 minute**, **In 5 minutes** or **In 15 minutes**, which send the
   people signed in a message with a countdown.
3. Click the amber button: **Restart now**, or **Restart** with a delay.

A delayed restart shows in the **Status** column, as "Restart at 2:37 PM", and as an amber strip in
Details with **Cancel restart**. Once the PC answers again, a Windows notification says
"{host} is back online".

![A host with a restart waiting: the Status column and the amber strip in Details, with Cancel restart](../images/commands-restart-waiting-dark.png)

??? note "More about restarts"

    - The window names whoever is signed in and what they stand to lose. With **Now**, the message
      box greys out ("No message: it restarts right away.") and a line warns that the PC restarts
      at once, with no warning on its screen.
    - The delayed message is prefilled as "This PC restarts in 5 minutes. Please save your work."
      and is yours to change.
    - The keyboard starts on **When**: the arrow keys pick, **Tab** goes to the message, then to the
      amber button, where **Enter** runs it. Enter anywhere else is **Cancel**, the default button.
    - The amber strip reads "Restarts at 2:37 PM" and "You asked at 2:32 PM. bruno got your
      message." **Power > Cancel the pending restart** does the same as **Cancel restart**.
    - After the restart, CapyPanel looks the PC up every 15 seconds. Once it stops answering, Status
      says **Offline** and **Logged on** no longer lists the people from before; when it answers
      again, its status and who's logged on are read, with no Refresh. The notification adds "It
      restarted at 2:37 PM and answered again at 2:39 PM. Click to show it."; the click selects the
      host. CapyPanel stops watching 20 minutes after the restart time.

## Wake a PC <a id="commands-wake-a-pc"></a>

**Power ▾ > Wake** sends the signal that turns on a PC that's off (Wake on LAN). It doesn't ask
first, since waking a PC cuts no one off. The **Status** column says "Wake sent 2:32 PM" until the
PC answers, and then a Windows notification says "DESK-02 is back online". "Sent doesn't mean it's
on: CapyPanel says when the PC answers."

Wake needs the address of the PC's network card, its MAC. CapyPanel learns it when it reads the PC
facts while the PC is on, and shows it in Details as **MAC address**. A PC whose MAC isn't known
can't be woken: "read its PC facts once while it's on".

??? note "More about Wake"

    - The signal is a "magic packet" on UDP port 9, sent to your network's broadcast address and to
      the PC's own subnet's. Nothing is installed or run on the PC.
    - CapyPanel looks the PC up every 15 seconds. After 5 minutes with no answer, the cell clears
      and the status bar says the PC didn't answer, and why that may be.
    - The MAC also comes from a status check that finds the PC on your own subnet (CapyPanel asks
      your PC, which usually knows it already), or from a **MAC address** column when you
      [add hosts from a spreadsheet](host-lists.md#host-lists-add-hosts-from-a-spreadsheet). The
      newest read MAC is used; the imported one only when none was read.
    - Windows wakes from sleep and hibernation. From a full shutdown, which is what **Shut down**
      does, it wakes only if the PC's firmware keeps the network card on: Wake on LAN turned on in
      its BIOS, and on some PCs a deep sleep setting turned off.
    - A PC on another subnet wakes only if the routers between pass the signal on. **Shut down**
      on several hosts says which ones can be woken later.
    - With several hosts selected, it's **Power > Wake 12 hosts**. Wake isn't on one host's
      right-click menu and can't have a key.

## Fix a PC's printing <a id="commands-fix-a-pcs-printing"></a>

![The printers installed on a host: printer, driver, port, status and jobs, with Clear queue and Restart Print Spooler](../images/commands-printers-dark.png)

1. **Printers on this PC** lists the PC's printers: **Printer**, **Driver**, **Port**, **Status**
   and **Jobs**.
2. Pick a stuck printer and click **Clear queue…** to delete the documents waiting on it.
3. Or click **Restart Print Spooler…**, which stops every printer on that PC for a few seconds;
   documents waiting stay, and print once it's back. A spooler still stopping after 30 seconds
   isn't started, and CapyPanel says so; run it again in a minute, and it waits for the stop
   before starting the spooler. If the spooler stops and doesn't start again, CapyPanel says so,
   with Windows' reason: until it runs again, that PC can't print.

Both ask first. These are the PC's own printers, not the ones a user added from a print server, and
not the network printers of the [Printers tool](../printers/printers.md).

## See what's installed and mapped <a id="commands-see-whats-installed-and-mapped"></a>

- **Installed programs** lists the programs installed for every user of the PC: **Name**,
  **Publisher**, **Version** and **Installed on**, with **Search programs**, **Copy list**, **Export
  CSV…** and **Read again**.
- **Mapped drives** lists the network drives saved for each person signed in: **Person**,
  **Drive** and **Path**. "These are the drives that come back at every sign-in."

![Mapped drives on a host: each person signed in, their drive letters and where each one points](../images/commands-drives-dark.png)

??? note "More about programs and drives"

    - Windows' own parts and its updates are left out of the programs, and CapyPanel never asks
      Windows through `Win32_Product`, which repairs every program it lists as it goes.
    - The programs' CSV opens in the spreadsheet your PC uses for CSV files, with the same guard
      against formulas as the host report has.
    - Mapped drives are read from each person's part of the PC's registry over WMI; nothing is run
      on the PC. A person with none reads "No saved drives". **Copy list** puts the rows on the
      clipboard.

## Run a command on several hosts <a id="commands-run-a-command-on-several-hosts"></a>

1. Select the hosts in the table (Ctrl+click or Shift+click). The Details panel shows who and what
   they are (see [See several hosts at once](checking.md#hosts-checking-see-several-hosts-at-once)).
2. Right-click them, or use the buttons in Details, and pick a command from its group:
   **Check**, **Folders**, **Admin tools**, **Users**, **Printers** or **Power**. Each line says
   how many, as in **Restart 12 hosts…**.
3. Restart, shut down, cancel the pending restart, log off everyone, send a message, and restart
   the Print Spooler or a pinned service open a window that lists every PC before anything runs.
   Tick the ones to run it on, and click the amber button, as in **Restart 12 hosts now**.

The folders and the Windows consoles open on each host, "Only the first 10 open at once."; **Open a
path on 12 hosts…** asks for the path once. **Wake 12 hosts** sends at once, with no window.

The window lists each PC under **Host**, **Logged on** and **Same PC**: people at their screens
first, then the PCs with someone signed in, then the ones CapyPanel couldn't confirm, and your own
PC last. Every PC that can be ticked is, to begin with.

![The window restarting five hosts: Desk 1 with people signed in, one host left out because it answers as another PC, one CapyPanel couldn't confirm, one unreachable, and this PC last, with In 5 minutes and a message](../images/several-hosts-dark.png)

??? note "Same PC: is it the PC you meant?"

    An address can end up on another PC, so before anything runs, CapyPanel asks each PC its own
    name, without signing in to it, and compares it with the host's name.

    - **Confirmed**: the name matches.
    - "DESK-02's address answers as DESK-09": another PC has that address now. It's left out and
      never signed in to. If it's the same PC under a second name, select it and click **It's the
      same PC**: CapyPanel remembers the name and reads that PC again.
    - "Couldn't confirm it's DESK-02: the network didn't let CapyPanel read its name.": it stays
      ticked if CapyPanel can read who is signed in there, and the line on top counts it.
    - A host given by its IP address is compared with the name it gave the last time; the first
      time, the name it gives is taken as its own.

??? note "More about the window"

    - **Restart** and **Shut down** start at **Now**, as for a single host. **Log off** has no delay
      and no message: "work they haven't saved is lost."
    - From 10 ticked, you type the number to confirm, as in "Type 12 to confirm. Once sent, it
      can't be stopped.": for **Shut down** always, **Restart** with **Now**, and **Log off**,
      which counts people. Log off ticks people, not PCs.
    - **Send a message** has a **Message** box, and **Send to 12 hosts** stays greyed until
      something is typed. "Everyone logged on and connected gets it, even with the screen
      locked: it stays there until they close it. Anyone disconnected doesn't get it, not even
      when they come back." Each row says "Sent to bruno" or "No one at their screen".
    - **Shut down** adds a **Wake later** column, **Yes**, **No: another subnet** or **No: MAC not
      read**, and with **Now** a line such as "12 hosts turn off now. 9 of them can be woken
      later." (see [Wake a PC](#commands-wake-a-pc)).
    - While it runs, the top line says "Running: 3 of 12 done…", rows waiting on an answer say
      "Waiting…", and **Cancel the rest** stops the ones not started.
    - Each row's **Result** says what happened; a PC left out says "Left out". A line counts it
      all, as in "9 of 12 restart at 2:37 PM. 2 didn't answer; 1 failed." A delayed restart or
      shutdown adds "· Cancel", which calls it off on those PCs.
    - **Copy** copies the summary and every row. **Try again** runs the rows that didn't work on
      the PCs that were read; **Try another account…** asks for an account for the PCs that
      refused yours, or where it isn't an administrator. A typed account is tried on one PC at a
      time until one accepts it: if one refuses it first, the PCs left aren't tried with it.
    - Closing the window leaves the summary in the status bar.
    - Selected hosts hidden by the search or a closed group are left out, and a line says how many.
      Hosts without an address are skipped.
    - Every PC a command reaches gets a line in [the history](#commands-the-history).

## The history <a id="commands-the-history"></a>

**View > History…** (Ctrl+H) opens the history of the open list: each restart, shutdown,
cancelled restart, wake, log off, disconnect, message, restarted service or spooler and deleted
profile done from CapyPanel, by anyone using the list, newest first under day headings.

![The History window: ten lines over three days under Today, Yesterday and a date, one failed with Access denied and one profile skipped, at All PCs, All commands and Any time](../images/history-window-dark.png)

1. Read each line's **Time**, **PC**, **What**, **Result** and **By**.
2. Narrow it with **Search the history**, a PC (**All PCs**), a command (**All commands**) or a
   time (**Any time**, **Today**, **Last 7 days**, **Last 30 days**). The count on the right says
   "12 of 340 lines".
3. **Copy** copies the lines you picked, or every line shown, ready to paste into Excel.

??? note "More about the history"

    - Each line holds when, the PC and its address, what was done and how it went, and who: your
      Windows account, with "as" and the account used on the PC when it wasn't yours. A message
      keeps the people it reached, never its words. Nothing holds a password.
    - It's kept in a folder beside the list, `Clinic.history` beside `Clinic.json`, one file per
      person, so everyone who uses the list sees every line. Whoever can read the list's folder can
      read it, with the names of the people a command reached.
    - While you can't write to the list's folder, yours is kept on this PC, and the window says
      "The history is kept on this PC only: CapyPanel can't write to the list's folder." It moves
      beside the list once you can.
    - **Settings > Hosts > General > History > Keep the history for** is 90 days to begin with, from
      1 to 3650. Each person's file drops older lines the next time it's written.
    - The window stays open beside the main one and closes when you switch to another list. Your own
      lines come in as they happen; other people's are as of when you opened it. Profile cleanup's
      **Open the history** opens it on **Delete profiles**.

## The Commands window <a id="commands-the-commands-window"></a>

![The Commands window: Host, Profile, the gear and Connect on the top line, the groups on the left, every command in the middle, what the picked one found on the right](../images/commands-window-dark.png)

The Commands window holds every command for one PC, with its answer beside it. Open it with the
**Commands** button, **All commands…**, or, for an address that isn't in your list, **Connect >
Manual connection…** (Ctrl+M) or a search's **Connect to DESK-07…**.

1. Pick or type the PC in the **Host** box on top. **Profile** and **Connect**, on the same line,
   open a connection to it.
2. Pick a command in the middle (arrow keys, or type to search) and press **Enter** or **Run**.
3. Read the answer on the right.

It's a window of its own, beside the main one: you can go back to the host list and leave it open.
A double-click only picks, so a risky command never runs by accident.

??? note "More about the Commands window"

    - The **Host** box lists the hosts the Hosts panel shows, as "DESK-02 · 192.0.2.12", and under
      **Recent** the addresses you typed before; `host:port` works. Picking another host changes the
      whole window to it, its **Profile** included. The title says "Commands · DESK-02", or "Manual
      connection · 198.51.100.40" for a typed address. **Add to host list…**, at the bottom left,
      is always there. It's greyed when there's nothing to add, and its tooltip then says why: for
      a PC the open list already has, where it is, as in "Already in the list, in “Front desk”".
    - The gear between **Profile** and **Connect** ("Connection profiles…") opens **Settings >
      Hosts > Connecting**, where the profiles are made. **Connect** is blue once there's a host to
      connect to; with the box empty, a click on it puts the cursor in **Host**.
    - On the left, a **Search** box and the six groups. In the middle, each command with its
      shortcut in grey; the picked one grows to show what it does.
    - On the right, the answer laid out as the Details panel lays it out. Printers, programs and
      mapped drives show as tables: right-click a printer to clear its queue or copy the row, and a
      program to copy or export, or open the list in its own window with a search.
    - Asking for another host's Commands turns the window to that host, and each host's answers are
      kept while the window stays open.
    - It opens at 1120 × 620 the first time and can be resized: wider, the commands and the answers
      share the extra room; narrower, the answers keep their width and the command list scrolls
      sideways. It opens again at the size you left it at.

## Messages you may see <a id="commands-messages-you-may-see"></a>

![The strip above the host table after a command failed, with Try another account](../images/commands-strip-failed-dark.png)

A command that worked says so in green above the host table, as in "Message sent to bruno on
DESK-02.", and the strip closes by itself. One that failed says so in red, with Windows' own reason,
and stays until you close it.

| Message | What it means | What to do |
|---|---|---|
| <a id="command-access-denied"></a>"Couldn't log off bruno on DESK-02: access denied. It needs an admin account on that PC." | The account isn't an administrator there | **Try another account…** asks for one, and for which PCs, then runs the command again |
| <a id="command-nobody-signed-in"></a>"… (nobody signed in)" on a greyed command | The last refresh, under 10 minutes old, found nobody at the PC | Refresh the host if someone has signed in since |
| <a id="command-no-folder"></a>"there's no folder there." | The path in **Open a path…** isn't a folder | Check the path |
| <a id="command-spooler-still-stopping"></a>"The Print Spooler on DESK-02 is still stopping after 30 seconds, so it wasn't started again. Try again in a minute." | The spooler took more than 30 seconds to stop, so CapyPanel didn't start it again. Until it runs again, that PC can't print | In a minute, run **Restart Print Spooler…** again: it waits for the stop, then starts the spooler. If it's still stopping after that, restart the PC |
| <a id="command-spooler-stayed-stopped"></a>"The Print Spooler stopped on DESK-02 and didn't start again: …", or on several hosts **Stopped: didn't start again** | The spooler stopped, but Windows refused to start it again. That PC can't print until it runs | Read Windows' reason. Start it from **Services**, or restart the PC |
| <a id="command-timed-out"></a>"Couldn't … on DESK-02: it took too long to answer." | No answer came in time: the PC is busy, the network is slow, or the command got stuck there | Try again. If it keeps happening, check the PC |
| <a id="command-windows-error"></a>"Couldn't … on DESK-02: Windows error …." | Windows on that PC refused the command with a code CapyPanel has no words for | Try again. The code is one of Windows' system error codes, which Microsoft lists by number |
