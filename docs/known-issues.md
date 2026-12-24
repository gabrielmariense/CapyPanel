# Known issues

This page lists what CapyPanel is known to get wrong today, by what you see, and what it doesn't do
on purpose, with the reason.

It describes CapyPanel 0.33.0 and is checked at each release. An issue leaves the page when its fix
ships, and What's new says so. Only issues someone measured or reported are listed, so a problem
that isn't here may just not have been found yet: please
[report it](getting-started.md#start-get-help-or-report-a-problem). A device set up wrong on one
site isn't a CapyPanel issue and isn't listed.

## Something's wrong <a id="issues-somethings-wrong"></a>

### Windows says the publisher is unknown <a id="issues-windows-says-the-publisher-is-unknown"></a>

The first time you run CapyPanel, Windows SmartScreen may say it protected your PC and that the
publisher is unknown. CapyPanel's releases aren't signed yet: CapyPanel is applying for free code
signing, as the [Code signing policy](code-signing.md) says. Until then, click **More info**, then
**Run anyway**, and [check the download's SHA-256](download.md#download-get-capypanel) to know the
zip is the one GitHub built. Since 0.26.0; open until the signing application is accepted.

### An UltraVNC server refuses your PC <a id="issues-an-ultravnc-server-refuses-your-pc"></a>

UltraVNC servers up to 1.6.1 refuse a PC after six connections that don't log in, saying the
connection was rejected after too many attempts. UltraVNC fixed this from 1.8.2.6. Since 0.30.0
CapyPanel's own checks no longer make such connections, but a server can still refuse yours. The
block lifts at the first connection that logs in after a quiet minute: wait a minute and open the
host once from UltraVNC Viewer itself, or restart its UltraVNC service. See
[Connecting](hosts/connecting.md#connecting-connect-to-a-host).

### Wake doesn't turn on a PC that was shut down <a id="issues-wake-doesnt-turn-on-a-pc-that-was-shut-down"></a>

**Wake** sends the magic packet, but Windows wakes only from sleep and hibernation. From a full
shutdown, which is what **Shut down** does, a PC wakes only if its firmware keeps the network card
on: Wake on LAN turned on in its BIOS, and on some PCs a deep sleep setting turned off. A PC on
another subnet wakes only if the routers between pass the signal on. Nothing is planned in
CapyPanel for this, and Wake hasn't been checked on a real PC yet. See
[Wake a PC](hosts/commands.md#commands-wake-a-pc). Since 0.32.0.

### Shut down says "No: another subnet" when it can't tell <a id="issues-shut-down-says-no-another-subnet-when-it-cant-tell"></a>

When you shut down several hosts, the **Wake later** column can say **No: another subnet** for a
host listed by its name whose only MAC came from an imported list. CapyPanel doesn't know that
host's subnet, so it can't really tell, and the PC may wake. The fix is a third answer that says it
can't tell; it waits until Wake is checked on a real PC. A bug since 0.32.0, open.

### Clear queue isn't in the history <a id="issues-clear-queue-isnt-in-the-history"></a>

Every command that changes another PC leaves a line in the
[history](hosts/commands.md#commands-the-history), except **Clear queue…**, which deletes the
documents waiting on a printer and leaves none. The fix is a history line for it. Since 0.32.0,
open.

### A screen reader can't read the SSH terminal <a id="issues-a-screen-reader-cant-read-the-ssh-terminal"></a>

Screen readers can't read the SSH tool's terminal, and Windows' contrast themes don't change it.
[Connect in a separate window](ssh/ssh.md#ssh-connect-in-a-separate-window) opens the host in
Windows' own terminal for those. Since 0.29.0, open.

## What CapyPanel doesn't do, and why <a id="issues-what-capypanel-doesnt-do-and-why"></a>

### Keep a saved UltraVNC password off the command line <a id="issues-keep-a-saved-ultravnc-password-off-the-command-line"></a>

UltraVNC Viewer takes a password only on its command line, so a profile that saves the password in
CapyPanel puts it there: other admins of your PC can see it while the viewer runs, and security
software and Windows' own auditing may log it. Since 0.31.1 a new install's UltraVNC profile leaves
the password to the viewer's own window, saving it in CapyPanel asks first, and RealVNC Viewer gets
its password through a private pipe. Profiles already on a PC keep what they had, since an update
never changes what a person made. Nothing more is planned while UltraVNC takes a password no other
way. See [Connecting](hosts/connecting.md#connecting-connect-to-a-host).

### Show a change to updating in the same update <a id="issues-show-a-change-to-updating-in-the-same-update"></a>

The version you already have runs the update, so a change to how CapyPanel updates itself works from
the update after the one that brings it.

### Connect over Telnet or a serial cable <a id="issues-connect-over-telnet-or-a-serial-cable"></a>

The [SSH tool](ssh/ssh.md) runs Windows' own ssh.exe, so it connects over SSH only.
