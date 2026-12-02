# Getting started

This page takes you from a first start to your first list of PCs, checked and connected. The guide
CapyPanel shows the first time each screen opens points out the window itself.

## Run CapyPanel <a id="start-run-capypanel"></a>

1. [Download the zip](download.md#download-capypanel) and unzip it.
2. Run **CapyPanel.exe**. A splash with the capybara and the version shows while it loads.

CapyPanel runs on Windows 10 22H2 or Windows 11. Remote Desktop works out of the box. For VNC you
also need a viewer: [UltraVNC](https://uvnc.com) or
[RealVNC Viewer](https://www.realvnc.com/en/connect/download/viewer/).

![The Home page: the sidebar on the left, the capybara and the app's name, and a tile for each tool](images/home-dark.png)

CapyPanel opens on its Home page, with a tile for each tool: **Hosts** (Ctrl+1), **Printers**
(Ctrl+2), **Profile cleanup** (Ctrl+3) and **SSH** (Ctrl+4). Click **Hosts** to start.

The first time each screen opens, a guide of a few cards shows what's on it, on a sample PC or
printer that goes away when it ends. The rest of the window is dimmed until you finish or click
**Skip**. **Help > Guide to this screen** shows it again.

![Hosts' first guide card, Your lists, beside the list dropdown on the dimmed window, with the sample PC picked](images/guide-card-dark.png)

??? note "More about starting"

    - The title bar shows the version, as in "Default — CapyPanel 0.26.1". **Help > About
      CapyPanel** adds the build number and the commit, as in "Build: build 518 · commit abc1234";
      a bigger build number is a newer build. Click the version there to copy both, and quote it
      when you report a problem.
    - The first start speaks the language Windows is shown in: Portuguese for any Portuguese,
      English for the rest. **Settings > CapyPanel > General > Language** changes it.
    - One copy runs per Windows user. Starting CapyPanel again brings the open window to the front,
      out of the tray too.
    - While a guide runs, only its card's buttons work, and nothing is read from the sample or
      saved. Someone who used CapyPanel before 0.26 doesn't get the guides on their own; **Help >
      Show all the guides again** brings them all back, each the next time its screen opens.
    - Home is the top button on the sidebar, **View > Home**, and **Ctrl+0**. Every tool is always
      there; there's nothing to turn on. To start somewhere else, set **Settings > CapyPanel >
      General > Open on startup** to the last used tool, or to one by name.
    - The tiles say what each tool is for: Hosts "Your computers: connect, see who's logged on,
      check them.", Printers "Your printers: status and toner, web pages, reports.",
      Profile cleanup "A PC's Windows profiles: see which can be deleted.", SSH "Your servers and
      switches: connect over SSH, see which answer." The tiles sit in two even rows, Hosts and
      Printers above Profile cleanup and SSH; a narrow window wraps them into more rows.

## Add your first hosts <a id="start-add-your-first-hosts"></a>

![The Hosts window: groups on the left, the hosts in the middle, one host's details on the right](images/main-window-dark.png)

1. **Inventory > Add host…** (Ctrl+N).
2. Type a **Name** and an **Address**, a computer name or IP address. Leave the address blank if
   the name *is* the computer name (e.g. `PC-1234`).
3. Pick a **Group**, add **Tags** if you like (type one and press Enter), and click **Add**.

Edits are saved to the list file at once; there's no Save button. To add many hosts at once, from a
spreadsheet or another inventory, see
[Add hosts from a spreadsheet](hosts/host-lists.md#add-hosts-from-a-spreadsheet). To make groups,
see [Host lists](hosts/host-lists.md).

??? note "More about adding hosts"

    - A new list starts with one group, **Default group**. **Inventory > Add group…**
      (Ctrl+Shift+N) creates another; with a group selected, the new one goes inside it. The **+**
      beside the **Groups** heading, and a right-click on the heading or on empty space, add one at
      the top level instead.
    - **No group** is a choice too, for a host that doesn't belong anywhere yet.
    - **Connection profile** says how to reach the host; "From group" follows the group's profile
      (see [Connecting](hosts/connecting.md)).
    - In the Tags box, Backspace on an empty box brings the last tag back for editing.
    - An empty list shows **Add host…** and **Import hosts…** buttons right there.

## Check them and connect <a id="start-check-them-and-connect"></a>

1. Click **Refresh all** on the toolbar (F5). The **Status** column says which hosts are online,
   and **User** who is logged on.
2. Select a host: the Details panel shows its buttons, its connection, who's logged on and what the
   PC is.
3. Double-click the host, or press **Enter**, to open its screen.

See [Checking hosts](hosts/checking.md), [Connecting](hosts/connecting.md) and
[Commands on a host](hosts/commands.md) for what comes next.

??? note "The window, part by part"

    | Part | What it shows |
    |---|---|
    | **The sidebar** (left edge) | **Home** (Ctrl+0) at the top, then one icon per tool, **Hosts** (Ctrl+1), **Printers** (Ctrl+2), **Profile cleanup** (Ctrl+3) and **SSH** (Ctrl+4), and the **?** for help (F1) and **Settings** (Ctrl+,) at the bottom. Where you are has a tinted square behind its icon |
    | **Toolbar** (top) | The buttons of the tool you're in. For Hosts: **Connect**, **Refresh all**, **Read PC facts**, **Commands**, **Inventory** and **Report** |
    | **Groups panel** (left) | The open list's name on top, as a dropdown that switches lists. Then "All hosts" with how many hosts the list has, and "No group" with how many are in none. Then **Groups**, with a **+** button to add one, and **Tags**; drag the line above Tags to give either more room, and it's remembered |
    | **Hosts panel** (middle) | The search box above the hosts in the selected group or tag, with their **Status** and **User** |
    | **Details panel** (right) | The selected host: its name and status, a grid of buttons for its [commands](hosts/commands.md), then **Connection**, who's **logged on**, the **PC facts**, its **tags** and its **notes**. Click any value to copy it. With nothing selected, how many hosts are shown, and how many are online, offline, not found or not checked; with several, who and what they are (see [See several hosts at once](hosts/checking.md#hosts-checking-see-several-hosts-at-once)) |
    | **Status bar** | The open list and its counts, as in "Shared · Clinic · 8 hosts · 3 online · 1 selected". Rest the mouse on it to see the list's file path; a click copies it |

    The menu bar is the same in every tool. **File** opens **Settings…** (Ctrl+,) and **Exit**
    (Ctrl+Q). **View** goes to **Home** and each tool, then shows or hides the panels, the
    **Toolbar** and the **Status bar**; in Hosts it also holds **Customize the details panel…**,
    **Show users' domain** and **History…** (Ctrl+H, see
    [The history](hosts/commands.md#commands-the-history)). In Hosts, Printers and SSH it also has
    **Sort by** and **Columns** for the tool's table, and Profile cleanup has **Sort by** for the
    tab in front. It stays open while you tick. **Help** has **Guide to this screen**,
    **Show all the guides again**, **Help for this screen**, **Documentation**, **Report a
    problem**, **Check for updates…** and **About CapyPanel**. When a newer release is out, an
    **Update** button shows at the menu bar's right end (see [Update
    CapyPanel](download.md#update-capypanel)).

??? note "Arranging the window"

    - Drag the edge between two panels to move it, or **double-click** the right edge of the
      **Groups panel** or the **Hosts panel** to fit that panel to what's in it.
    - Right-click the host table's column titles, or use **View > Columns**, to choose which
      columns show, or **Fit columns to content** to fit them all to their text; double-clicking a
      column's edge fits that one. The name and **Status** always show: they're ticked and greyed
      there.
    - Drag a column's title to move it; the name stays first. **Restore column order**, in the same
      menu, puts them back. **Sort by** and **Copy ▸** follow the order on screen. Each tool keeps
      its own order, in your own settings.
    - When the window is too narrow for the columns, **Address** narrows first, cut in the middle
      so both ends show, and **Status** keeps its whole width.
    - **Settings > CapyPanel > General > Rows** set to **Compact** makes the tables'
      rows about a quarter lower and brings Details' lines closer, so more fit on the screen.
    - Widths are saved for next time, and nothing resizes them behind your back, not a Refresh and
      not switching lists.

??? note "The host's right-click menu"

    Right-click a host to connect, to refresh it with **Refresh host**, to run one of your first
    four quick commands or open **All commands…**, to copy a column through **Copy ▸**, or to edit,
    move or remove it. With several hosts selected, the menu also picks the account their commands
    run as, from **Commands run as ▸**. **Copy** lists every column the table shows, one line per
    selected host, and **Address** keeps Ctrl+Shift+C. Right-clicking empty space offers **Add
    group…** in the groups panel, and **Add host…** and **Add group…** in the host list.

## Hide parts of the Details panel <a id="start-hide-parts-of-the-details-panel"></a>

1. **View > Customize the details panel…**, or right-click the Details panel.
2. On the **Information** tab, untick what you don't use: **Connection**, **Logged-on users**, **PC
   facts**, **Tags** or **Notes**.

"Hiding a part never stops a check." The foot of the panel then says how many are hidden, as in
"2 parts hidden · Customize…". The host's name, its status and a pending restart's warning always
show. The choice is "Only for you, on this PC." The other tab, **Quick commands**, picks your
buttons (see [Choose your quick commands](hosts/commands.md#choose-your-quick-commands)).

## Close CapyPanel, or keep it in the tray <a id="start-close-capypanel-or-keep-it-in-the-tray"></a>

1. Click the window's **✕**. CapyPanel asks "Keep CapyPanel running in the tray?"
2. Click **Keep in tray** to keep it working in the background, or **Quit** to close it.
3. To stop the question, tick **Don't ask again**, or pick an answer in **Settings > CapyPanel >
   General > When closing**.

**File > Exit** (Ctrl+Q) and Windows logging off always quit. In the tray, the Printers tool's
[Refresh on its own](printers/checking.md#have-printers-checked-on-their-own) and warnings keep
working; quitting stops them.

In the tray, CapyPanel's icon carries the same red count as the sidebar. A click opens the window
again.

![The tray menu: Open CapyPanel, the printers that need attention, and Quit CapyPanel](images/tray-menu-dark.png)

??? note "More about the tray and quitting"

    - Under the question: "Refresh on its own and warnings keep working while CapyPanel is in the
      tray. Quit stops them." **Keep in tray** is the default, and **Cancel** keeps the window open.
    - **When closing** has **Ask each time** (the default, which asks on every ✕), **Keep running in
      the tray** and **Quit**; the last two never ask.
    - The tray menu holds **Open CapyPanel** in bold, a line per tool with something to report, as
      in "3 printers need attention…", which opens that tool with just those items listed, and
      **Quit CapyPanel**.
    - Quitting while Profile cleanup is deleting profiles asks first: "Quitting now cancels
      the profiles still queued. The profile being deleted on each host finishes first; CapyPanel
      quits after that." **Cancel the rest and quit** does that; **Continue** keeps CapyPanel open
      (see [Delete profiles](profiles/user-profiles.md#delete-profiles)).
    - Quitting with SSH connections open asks once, as in "Quit CapyPanel with 2 connections
      open?" (see [When a connection ends](ssh/ssh.md#when-a-connection-ends)).

## Get help, or report a problem <a id="start-get-help-or-report-a-problem"></a>

- **Help > Help for this screen** (F1), or the **?** at the bottom of the sidebar, opens this site
  at the part for what's shown: Getting started from Home, a tool's page from the tool. In Settings,
  the **?** under the page list and F1 open the part for the page shown, and most windows have a
  **?** first in their button row for their own part.
- A warning or an error has **What does this mean?** under its text, and F1 does the same: it opens
  the message's row under "Messages you may see", tinted, with what it means and what to do. A
  failed command's red strip has the link too.
- **Help > Documentation** opens this site, in Portuguese when the app is in Portuguese.
- **Help > Guide to this screen** shows the current screen's guide again, and **Help > Show all the
  guides again** brings every guide back.
- **Help > Check for updates…** looks for a newer release (see
  [Download and updates](download.md#update-capypanel)).
- **Help > Report a problem** opens a new issue on GitHub with the version, Windows, the theme, the
  language, Qt and Python already in it. It never includes a user name, a computer, a domain or a
  path.
- **Help > About CapyPanel** opens Settings on its **About** page, with the version to copy, the
  licenses, where CapyPanel keeps its files, and **Open log folder** (see
  [Settings and files](settings-and-files.md#about)).

## Keyboard shortcuts <a id="start-keyboard-shortcuts"></a>

These are the keys CapyPanel starts with. **Settings > CapyPanel > Keyboard shortcuts** changes
them, except F1, Esc, Ctrl+F, Tab and Ctrl+Shift+W, which are kept for CapyPanel itself (see
[Settings and files](settings-and-files.md#capypanel-keyboard-shortcuts)).

| Shortcut | Action |
|---|---|
| Enter (in the host list) | Open a connection to the selected hosts |
| Ctrl+F / Esc | Search the whole list / end the search |
| F5 | Refresh the hosts shown, checking what the Refresh button's panel has ticked |
| Ctrl+M | The Commands window for an address that isn't in the list |
| Ctrl+E | Open the selected host's C$ share |
| Ctrl+Shift+O | Open a path on the selected host |
| Ctrl+Shift+U | Open the logged-on user's folder |
| Ctrl+Shift+M | Computer Management, pointed at the selected host |
| Ctrl+Shift+C | Copy the selected hosts' addresses |
| Ctrl+N / Ctrl+Shift+N | Add host / Add group |
| F2 / Del | Edit / remove the selection |
| Ctrl+0 / Ctrl+1 / Ctrl+2 / Ctrl+3 / Ctrl+4 | Home / the Hosts tool / the Printers tool / Profile cleanup / the SSH tool |
| Ctrl+O | Open a host list file |
| F1 | Help for the screen you're on |
| Ctrl+, | Settings |
| Ctrl+Q | Exit |

??? note "Working from the keyboard alone"

    - **Tab** goes through each window in reading order. A ring in the theme's accent shows where
      the keyboard is: always on a field, and on anything else once a key moved the keyboard
      there. In a table it goes round the current row.
    - The menu key, or **Shift+F10**, opens the menu a right-click opens: at a table's current row,
      at the current tab, at the cursor in an SSH terminal, or at the text cursor in a field.
    - The sidebar is one Tab stop, and so is Settings' page list: **Up** and **Down** move along
      it, and **Enter** or **Space** opens what the ring is on. From Settings' list, Tab goes on
      into the page shown.
    - On Home, the arrow keys move between the tiles, and Enter or Space opens one.
    - A row of tabs is one stop: **Left** and **Right** go to the next tab, **Home** and **End** to
      the first and last.
    - Each link in a line of text is a stop of its own. A scrolling area, such as Details or a
      Settings page, is a stop only while it has more to scroll.
    - **View > Sort by** sorts the tool's table, and **View > Columns** picks its columns, as the
      column titles do with a click and a right-click.

## Messages you may see <a id="start-messages-you-may-see"></a>

| Message | What it means | What to do |
|---|---|---|
| <a id="app-error-logged"></a>"Something went wrong. The details were saved to the app log." | Something failed inside CapyPanel itself | **Copy all** and paste it into **Report a problem**. A second error joins the same window, and a repeat is counted ("This error happened 3 times:") |
| <a id="hosts-list-empty"></a>"This list has no hosts yet. Add one, or import several at once." | The list is empty | **Add host…** or **Import hosts…** |
| <a id="already-running"></a>"CapyPanel is already running for EXAMPLE\user, but its window couldn't be brought forward: …" | Your other copy is open in another Windows session, or isn't answering | Close it there, or end it in Task Manager, then start CapyPanel again |
| <a id="start-folder-other-user"></a>"The folder “…” was created by another user, so CapyPanel won't use it. Ask an administrator to delete it; it will be created again." | A folder CapyPanel keeps its files in was made by someone else, so its files can't be trusted | Ask an administrator to delete the folder the message names. CapyPanel makes it again |
