# The Profile cleanup tool

Every person who signs in to a Windows PC leaves a profile behind: a folder under `C:\Users` and an
entry in the registry. On shared PCs they pile up for years and fill the disk. **Profile
cleanup** (**Ctrl+3**) shows a PC's profiles, says which can be deleted and why the others
can't, counts their size, and deletes the ones you tick, on several PCs at once.

It uses the hosts of the list open in Hosts, and reads each PC with the account its **Commands run
as** names, which must be an administrator there (see
[Use another account on some PCs](../hosts/connecting.md#use-another-account-on-some-pcs)). Nothing
is installed or run on the PCs, and scanning only reads.

![The warning before Profile cleanup's first use: This tool deletes user profiles, the box to tick, and Continue greyed](../images/profiles-warning-dark.png)

The first time you open it, a warning says what it deletes: "each person's folder under C:\Users,
with every file in it, and the profile's entry in the registry. A deleted profile can't be brought
back." **Continue** stays greyed until you tick "I understand it deletes user profiles on the PCs I
pick"; **Cancel** keeps you where you were. Then a guide shows the tool on a sample PC with
made-up profiles; **Help > Guide to this screen** shows it again.

## Scan a PC's profiles <a id="profiles-scan-a-pcs-profiles"></a>

![The Hosts tab: the hosts of the picked group with their status, profiles, how many can be deleted and their scan; Progress and the selected host on the right](../images/profiles-hosts-tab-dark.png)

1. On the **Hosts** tab, pick a group on the left.
2. Double-click a host, or press **Enter**, to scan it in a tab of its own.
3. To scan several, pick them and click **Scan** on the toolbar ("Scan 3 hosts"): each opens in a
   tab behind.

From Hosts, right-click a host for **Open in Profile cleanup**, or several for **Open 3 hosts in
Profile cleanup**: CapyPanel comes here and opens each in a tab of its own, scanned. A host that
already has a tab isn't read again. If the warning above hasn't been agreed to yet, it comes
first, and cancelling it opens nothing.

A host that isn't in the list can be scanned too: type its name or address in the search box.
While no host of the list has that name or address, the table offers **Scan** with it, as in
**Scan DESK-09**: under the rows when some match (DESK-1 shows DESK-10), or alone when none do.
Case doesn't matter.

??? note "More about the Hosts tab and tabs"

    - The table shows **Name**, **Address**, **Status**, **Profiles**, **Can be deleted**
      (**Deletable** when narrow), **Last cleaned** (**Cleaned** when narrow) and **Scan**, which
      says when a host was scanned or where its scan is ("scanning…", "deleting 2 of 3", "didn't
      answer").
    - **Last cleaned** is when CapyPanel last deleted profiles on the host: the time today, the
      date before. It's kept beside the list, so everyone who opens the list sees the same date,
      and stays empty for a host CapyPanel never cleaned. While you can't write to the list's
      folder, it's kept on this PC, and the status bar says so. The **Search name, address** box
      looks through every host of the list, whatever the group. The tab never scans by itself.
    - **Middle-click** a host, or press **Ctrl+Enter**, to open it in a tab behind and stay on the
      list. Right-click a host for **Open**, **Scan**, **Refresh host**, **Copy name** and **Copy
      address**. **Refresh all** checks whether each host shown answers, as in Hosts.
    - On the right, **Progress** follows every host in a tab, as in "4 hosts in tabs · 2 working · 2
      done". Under it, **Hosts shown** sums up the picked group, and **Ticked in tabs** lists the
      hosts with profiles ticked; a click goes to its tab. When a card has more lines than fit, they
      scroll: **Progress** shows four at a time, and **Ticked in tabs** takes the card's free
      height. With a host picked, the card shows its **Address**, **Group**, **Scanned at** and
      **As**, the account.
    - The Groups panel is read only here: groups are made in Hosts.
    - Tabs never reorder themselves: a new one opens at the right end, and the **▾** at the end of
      the tab bar lists them all; when they don't fit, the arrows beside it scroll the bar.
      Right-click a tab for **Close**, **Close the others** and **Close the finished ones**; a
      middle-click closes one too, and so do **Ctrl+W** and **Ctrl+Shift+W** for the tab in front,
      as in SSH. A tab can't be closed while it's deleting.
    - Up to four hosts are read or counted at a time, across every tab; the others wait their turn.

## See which profiles can be deleted <a id="profiles-see-which-profiles-can-be-deleted"></a>

![A host's tab: the filters, the profiles table with three ticked rows outlined in amber, and Ticked to delete on the right](../images/profiles-host-tab-dark.png)

A host's tab lists its profiles with **User**, **Last used**, **Size** and **State**:

| State | What it means |
|---|---|
| **Can be deleted** | "Nobody is signed in to it, it isn't one of Windows' own, and it's in the Users folder." |
| **In use** | "This person is signed in now. It can only be deleted after they sign out." |
| **Protected** | "It's one of Windows' own. It's never deleted here." The built-in Administrator is one of them |
| **Outside Users** | The folder isn't in the Users folder, and CapyPanel only deletes profiles there |
| **Failed to load** | "A .bak entry: a profile that failed to load. It can be deleted like the others: its folder and this entry." |

Rows that can't be deleted are greyed and have no tick box. To see the old ones first, set **Unused
for:** to 3 or 6 months, or a year.

??? note "The filters and the columns"

    - **Hide Windows' own**, on to begin with: "Public, Default, the built-in Administrator and the
      like: never deleted here".
    - **Only leftovers**: "Only registry entries without a folder and folders without a registry
      entry".
    - **Unused for:** **Any time**, or at least 1, 3 or 6 months, or 1 year. A profile with no date
      at all is left out once this is set. At the right end, how many rows show ("12 of 15 shown"),
      or how many are ticked.
    - **User** is the account, as `DOMAIN\user`; one Windows no longer knows shows its folder's name
      and "(unknown)". **Last used** is when the person last signed in or out, or the folder's own
      date when Windows wrote none. For a `.bak` entry it's that person's newest sign-in on the PC:
      while a profile fails to load, Windows writes their sign-ins to their other entry. So **Unused
      for:** doesn't offer a `.bak` entry while they still sign in, though it can still be ticked by
      hand. Its **Kind**, in its details, is **Profile**, **Registry entry, no folder**, **Folder,
      no registry entry** or **.bak registry entry**.
    - The tab's header names the host, as "User profiles on DESK-03", with its address, when it was
      scanned and the account it was read as. **Scan again** reads the host afresh.

??? note "A profile's details"

    ![A profile's details: its state, account and SID, folder, last used, size and kind, with Tick to delete](../images/profiles-details-dark.png)

    The **ⓘ** at the end of a row, **Enter**, or the row's right-click **Details…** opens a window
    with its **State** and why, the **Account** and its **SID**, the **Folder** with its **Path**,
    **Last used**, **Folder changed**, **Size** and **Kind**. "Windows no longer knows this
    account; it was probably deleted." says so for an account that's gone. **Tick to delete**, at
    its foot, ticks the row from there.

## Count their size <a id="profiles-count-their-size"></a>

Click **Calculate sizes** on the toolbar: it counts the size of each profile shown, and only reads.
**Stop the count** stops it at once, keeping the sizes already counted.

## Delete profiles <a id="profiles-delete-profiles"></a>

1. **Tick** the profiles to delete: the box, a double-click on the row, or **Space** on the selected
   rows. Select several with Ctrl or Shift and a click, Shift and the arrows, or Ctrl+A; Space then
   ticks them all, or unticks them when all are ticked. A ticked row is outlined in amber and reads
   **Will be deleted**; the **Ticked to delete** card on the right lists them with the total, as in
   "3 profiles · 12.4 GB".
2. Click **Delete 3 profiles…**, at the foot of the right panel or on the toolbar.
3. Read the list, type **DELETE** in the box, and click the amber button.

"This is **final**. With local profiles, each person's desktop and documents go too: there's no
recycle bin and no copy."

![Deleting on a host: one profile deleted, one being deleted, one queued, and the Deleting profiles card with Cancel the rest](../images/profiles-deleting-dark.png)

??? note "While it deletes"

    - Each host deletes one profile at a time, and checks the host again before each one: "anyone
      who signed in since the scan is skipped". The rows go from **Queued** to **Deleting…** to
      **Deleted**, **Skipped** or **Failed**, and the **Deleting profiles** card counts them.
    - **Cancel the rest** lets the profile under way finish and starts no other. When it's over,
      the card reads **Deletion finished**, with what was freed, and **Open the history**.
    - Windows' own profiles and the built-in Administrator are never deleted. A `.bak` entry goes
      like the others: its folder, unless another entry names it, then the entry. If a file stays
      in the folder, the entry stays too, and the next delete finishes it.
    - Until **DELETE** is typed, **Cancel** is the default button; then Enter presses the amber one.
    - Quitting CapyPanel while a host is deleting asks first (see
      [Getting started](../getting-started.md#close-capypanel-or-keep-it-in-the-tray)).

??? note "The history"

    Every profile deleted, skipped or failed goes into the history of the list its tab came from,
    beside that list, with when, on which PC, whose profile, who deleted it and how it ended. **Open
    the history**, on the card at the end, opens it on **Delete profiles**; **View > History…** in
    Hosts (Ctrl+H) shows it with every other command (see [The
    history](../hosts/commands.md#commands-the-history)). CapyPanel still writes its own log,
    `logs\<you@DOMAIN>.user-profiles.log` in its folder (see [Settings and
    files](../settings-and-files.md#where-capypanel-keeps-its-files)).

??? note "How profiles are read and deleted"

    Profiles are read over WMI, and deleted by Windows' own profile removal on that PC, asked
    through WMI too (see [How CapyPanel reads other PCs](../hosts/checking.md#read-a-pcs-facts)).

## Messages you may see <a id="profiles-messages-you-may-see"></a>

When a host can't be read, its tab says why in red, with **Try again**.

| Message | What it means | What to do |
|---|---|---|
| <a id="profiles-host-no-answer"></a>"{host} didn't answer" | The PC is off or unreachable | Check it's on, then **Try again** |
| <a id="profiles-account-refused"></a>"{host} refused the account {account}" | The account isn't accepted there | **Try another account…** |
| <a id="profiles-powershell-blocked"></a>"PowerShell couldn't start on your PC" | Your own PC stopped PowerShell, often an antivirus | See [How CapyPanel reads other PCs](../hosts/checking.md#read-a-pcs-facts) |
| <a id="profiles-host-waiting"></a>"{host} waits for its turn" | Four hosts are already being read or counted | Nothing: it starts by itself |
| <a id="profiles-search-no-match"></a>"No host of the list with “…”." | The name you typed isn't in the list | **Scan** it anyway with the button offered |
