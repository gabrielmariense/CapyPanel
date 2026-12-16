# Security

This page is for a security team deciding whether to let CapyPanel in. It lists every port
CapyPanel uses and what for, every Windows function it calls on another PC, every file it writes,
what it keeps in Windows Credential Manager, how updates arrive, and what it never does. Each
"never" names the test or the code that holds it, so you can check it in the
[source code](https://github.com/gabrielmariense/CapyPanel).

It describes CapyPanel 0.32.1 and is checked at each release. It covers what CapyPanel itself does:
the viewers it starts (UltraVNC, RealVNC, Remote Desktop, Windows' ssh.exe) are programs of
their own.

## In short <a id="security-in-short"></a>

- CapyPanel runs on the admin's own PC. It listens on no network port, and it installs and runs
  nothing on the PCs it manages: it calls Windows' own remote functions, as Windows' own tools do.
- It uses the admin's Windows account, or another account the admin types for those PCs.
- It sends no usage data. It contacts GitHub for updates and, only if you add an account for it,
  Doc360 MPS. Everything else it contacts is in your lists.
- Passwords are kept in Windows Credential Manager: logins only when **Remember it on this
  computer** is ticked, and the printer accounts typed in Settings always. No CapyPanel file holds
  one.

## Network <a id="security-network"></a>

All of it goes out from the admin's PC. Nothing listens: the only servers are two local named
pipes, one so a second start finds the first, and one that hands RealVNC Viewer its password (see
[Accounts and passwords](#security-accounts-and-passwords)).

| What | Protocol and port | When |
|---|---|---|
| Name lookup | Windows' resolver | Each check of a host given by name |
| Ping | ICMP echo, IPv4 | Status, and before each read of a PC's logged-on users or PC facts; after a restart from CapyPanel, when the PC stops answering and when it answers again |
| Status knock | TCP connect, then close with no data, to 445, 22 and each connection tool's port (3389 with the built-in tools). Never a VNC port: UltraVNC may count a knock as a failed login | As Ping |
| Reachability check | TCP connect to 445, then close | Before each read or command on a PC; every 15 seconds after Wake (for up to 5 minutes) or a restart (up to 20 minutes), until the PC answers |
| Sessions, power, services, printers, Last restart | Windows RPC, over the SMB named pipes on 445 | Logged-on users, commands, PC facts |
| WMI | DCOM: 135, then a port Windows picks. WMI used directly asks for packet privacy (encrypted); through PowerShell, Windows picks the level | PC facts, installed programs, services, mapped drives, Profile cleanup |
| The C$ admin share | SMB, 445 | Free on C:, Profile cleanup's folder sizes and deletes |
| Same-PC check | TCP 445: an SMB2 negotiate, then a session setup holding an NTLM negotiate message, and CapyPanel reads the name in the challenge. Never an authenticate, so there is no logon. Else UDP 137, a NetBIOS node status query | The several-hosts window, before it reads who is signed in |
| ARP | Windows' ARP table, else one ARP request from Windows | Status of a PC on one of the admin PC's own subnets |
| Wake | UDP 9, a magic packet to 255.255.255.255, and to the subnet's directed broadcast when the subnet is known | **Wake**, with no question first |
| SNMP | UDP 161, v2c (community in clear, `public` to begin with) or v3 (signed when the account has an authentication protocol, encrypted with AES-128 when it has a privacy protocol) | Printers' Refresh |
| Doc360 MPS | HTTPS to `mps.doc360.com.br` | Printers' Refresh, once, when a printer being refreshed takes its page counts from Doc360. It downloads the account's page-count export |
| Update check | HTTPS GET to `api.github.com` | At every start (and once a day while CapyPanel stays open), once a day, once a week, or **Off**, as **Settings > CapyPanel > General > Updates > Check for updates** says |
| Update download | HTTPS from GitHub's hosts only | Only after **Install and restart** |
| VNC login types | TCP to the VNC port: reads the server's greeting, answers with its own version, reads the list of login types and closes, without logging in | Connect with an UltraVNC profile that saves a user and password, once per server while CapyPanel runs |
| SSH status | TCP connect to the SSH port | The SSH tool's Refresh |

- Windows decides which ports its RPC calls and WMI use beyond 135 and 445, and whether a logon
  goes over Kerberos or NTLM. CapyPanel sets neither.
- **Refresh** signs in to each online PC that has an account CapyPanel can use without asking, for
  **Free on C:** and **Last restart**. That PC logs a network logon
  from that account each time. **Refresh status by itself** doesn't sign in.
- A printer's web page and **Report a problem** open in your browser. CapyPanel sends nothing
  itself.
- When WMI can't be used directly from the admin's PC, CapyPanel starts powershell.exe on that
  same PC to read over WMI, still DCOM. **Settings > Hosts > Connecting > Read other PCs with**
  picks **Automatic (recommended)**, **WMI directly** or **WMI through PowerShell**
  (`test_auto_falls_back_to_powershell_only_when_wmi_cant_be_used_here`, in
  `tests/core/remote/test_wmi.py`).
- Not used anywhere: the Remote Registry service, WinRM or PowerShell remoting, PsExec,
  Win32_Process, scheduled tasks.

## On another PC <a id="security-on-another-pc"></a>

Nothing is installed, copied or run there (`test_nothing_runs_a_program_on_the_pc`, in
`tests/core/hosts/test_commands.py`). Most of these need an administrator account on that PC;
Windows decides which.

What CapyPanel reads:

- **Who is signed in:** `WTSEnumerateSessions` and `WTSQuerySessionInformation`.
- **PC facts:** WMI's Win32_ComputerSystem, Win32_BIOS, Win32_OperatingSystem and
  Win32_NetworkAdapterConfiguration; the Windows version from the registry through WMI's
  StdRegProv; `NetStatisticsGet` for **Last restart**; `GetDiskFreeSpaceEx` on C$ for **Free on
  C:**.
- **Installed programs:** the Uninstall keys through StdRegProv, never Win32_Product, which makes
  Windows check every program it lists (`src/capypanel/core/remote/inventory.py`).
- **Services:** WMI's Win32_Service. **Printers:** `EnumPrinters`. **Mapped drives:** each
  signed-in person's keys through StdRegProv.
- **Profiles:** WMI's Win32_UserProfile and Win32_UserAccount, the ProfileList key, folder sizes
  over C$, and `LookupAccountSid` to name a folder's owner.

What CapyPanel changes, only when someone runs the command. The risky ones ask first:

| Command | Windows function |
|---|---|
| Log off, Disconnect, a message | `WTSLogoffSession`, `WTSDisconnectSession`, `WTSSendMessage` |
| Restart, Shut down, cancel the pending restart | `InitiateSystemShutdownEx`, `AbortSystemShutdown` |
| Restart a service, start a stopped one | The Service Control Manager: stop and start. Restart a service also stops and starts the services that depend on it. A disabled service is never stopped (`test_a_disabled_service_is_never_stopped`, in `tests/core/remote/test_services.py`) |
| Restart Print Spooler | The Service Control Manager: stop and start the Print Spooler alone |
| Clear queue | `SetPrinter` with purge: deletes the documents waiting on that printer |
| Delete a user profile | WMI's `Win32_UserProfile.Delete`, StdRegProv's `DeleteKey` on the profile's ProfileList and ProfileGuid entries, and the leftover folder under `C$\Users`. It never follows a link (`test_a_folder_that_is_a_link_itself_is_never_removed`, in `tests/core/remote/test_user_profiles.py`) |

The folders and consoles open on the admin's PC, pointed at that PC: File Explorer on its C$ or a
folder, Computer Management, Services and Event Viewer.

The [history](hosts/commands.md#commands-the-history) keeps one line for each command that changes
another PC, but **Clear queue** isn't recorded yet.

## Accounts and passwords <a id="security-accounts-and-passwords"></a>

- **The admin's own Windows account** is used by default.
- **Another account** is a network-only logon (`LOGON32_LOGON_NEW_CREDENTIALS`): only the calls to
  other PCs use it, and each PC checks the password, not the admin's PC
  (`test_another_account_only_changes_the_network_identity`, in
  `tests/core/remote/test_sessions.py`).
- **A typed password** stays in memory until CapyPanel closes, unless **Remember it on this
  computer** is ticked, and every login window starts with it unticked
  (`test_every_login_window_has_remember_unticked`, in `tests/ui/test_saved_passwords.py`).
- **A new account is tried on one PC at a time** until one accepts it. Once a PC refuses it, the
  other PCs aren't tried (`test_a_rejected_typed_account_is_never_tried_on_the_other_hosts`, in
  `tests/ui/test_refresh.py`).
- **How a viewer gets a saved password:**
    - RealVNC Viewer: through a named pipe that only the admin's Windows account can open, read
      once, never on disk or the command line
      (`test_a_password_file_comes_through_a_pipe_never_the_command_line`, in
      `tests/core/tools/test_connect.py`).
    - UltraVNC Viewer: on its command line, the only way UltraVNC takes one. Security software
      often logs command lines, and other admins of the PC can see them. The UltraVNC profile a
      new install starts with leaves the password to the viewer's own window; a profile on a PC
      from before 0.31.1 keeps what it had, so it may still save one. The profile window says so
      before you save one (see [Connecting](hosts/connecting.md)).
    - Remote Desktop: CapyPanel passes no password.
- **A viewer starts with a list of arguments**, never a line of shell text: an address like `pc1 &
  calc.exe` stays one harmless argument (`test_an_address_is_one_argument_never_split_into_more`, in
  `tests/core/tools/test_definitions.py`).
- **SSH** runs Windows' own ssh.exe, which asks for its passwords itself. An address or login
  ssh.exe could take as an option, such as `-oProxyCommand=…` (CVE-2023-51385), or with a character
  ssh.exe 9.5 refuses, is refused before anything starts
  (`test_an_address_ssh_exe_would_misread_is_refused`,
  `test_an_address_with_a_character_ssh_exe_9_5_refuses_is_refused`, in
  `tests/core/test_ssh_launch.py`).
- A profile's viewer settings file is copied to `%TEMP%\capypanel-*.vnc` with any password
  emptied, and deleted after 60 seconds.
- A password for other PCs goes only to them, through Windows' own logon. SNMP secrets go only to
  the printer's address, and the Doc360 login only to Doc360 MPS.

Windows Credential Manager holds the logins **Remember it on this computer** keeps, and the
printer accounts typed in **Settings > Printers > Connecting**, which always go there. They're
generic credentials of the Windows user, on this PC only (they don't roam):

| Name | Holds |
|---|---|
| `CapyPanel/account/<user>` | An account's password for other PCs |
| `CapyPanel/profile/<id>` | A connection profile's viewer login |
| `CapyPanel/printers/snmp-community` | The SNMP v2c community |
| `CapyPanel/printers/snmp-v3` | The SNMP v3 user's passwords and protocols |
| `CapyPanel/printers/doc360` | The Doc360 MPS login |

## Files <a id="security-files"></a>

Everything is in `C:\ProgramData\CapyPanel`, or in `userdata` beside the app in
[portable mode](settings-and-files.md#settings-portable-mode). The full list is in
[Where CapyPanel keeps its files](settings-and-files.md#settings-where-capypanel-keeps-its-files).

| Where | Holds | Who can read it |
|---|---|---|
| `users\<you@DOMAIN>\` | Your settings, which account goes with which hosts (no password), your own lists; in `facts\` and `history\`, the PC facts and history of a list whose folder you can't write, and `history\no list.history` for commands run with no list open | You, administrators and Windows. CapyPanel refuses a folder someone else created in your name (`test_a_user_folder_made_by_someone_else_is_refused`, in `tests/core/test_settings.py`) |
| `lists\`, `profiles\`, `tools\` | Shared lists, connection profiles, where each viewer is installed, how other PCs are read, the update setting | Everyone on the PC. Only the creator and administrators can change a file, and a file made by another user who isn't an administrator is ignored |
| A list, anywhere you keep it | Hosts: name, address, group, tags, notes, SSH port and login, MAC address. Printers: also brand, model, serial number, asset tag and where the page counts come from. Refresh fills an empty brand, model or serial number with what the printer reports, marks it, and keeps the fields it marked up to date; typed values stay | Whoever can read the list's folder |
| `<List>.facts` beside the list | Each host's PC facts, MAC address and subnet, the name the PC gave, and when profiles were last deleted there. No one's name | Whoever can read the list's folder |
| `<List>.history\` beside the list | One file per admin: each command's time, PC, address, result, the admin's Windows account, the account used on the PC, the people a command reached, a restart's or shutdown's delay, the service's name, the reason and Windows' error text, and a run id. Never a password or a message's words. Lines older than 90 days are dropped (1 to 3650) | Whoever can read the list's folder |
| `logs\` | Each admin's log, and their Profile cleanup log: whose profile was deleted, its SID and path, and the registry values deleted with it. No passwords | Every user of that PC: the folder takes its parent folder's permissions |
| `%LOCALAPPDATA%\CapyPanel\update\` | An update's download and the old copy, deleted once the new version runs | You |

CapyPanel writes nothing to the registry of the admin's PC, and nothing starts with Windows.

## Updates <a id="security-updates"></a>

- **The check** is one HTTPS request to `api.github.com` for the newest release, sending nothing
  else. One setting covers the whole PC; a setting file made by another user who isn't an
  administrator is ignored. A copy run from source code never checks on its own.
- **Windows checks GitHub's certificate**, with the host name, as Edge does, so company certificate
  authorities count too (`test_github_s_certificate_is_checked_by_windows_with_the_host_name`, in
  `tests/core/test_updates.py`).
- **The download** starts only when you click **Install and restart**. It comes over HTTPS from
  GitHub's hosts only, and its SHA-256 must match the `.sha256` file of the same release. The new
  version tests itself before it replaces the old one, which is put back if it fails.
- **Releases aren't code-signed yet** (see the [code signing policy](code-signing.md)). The
  SHA-256 comes from the same release, so it proves the file arrived whole, not who built it.
  CapyPanel doesn't check a signature.
- **Anyone whose account can write the app's folder can update it**, with no administrator rights:
  there's no installer and no service.

## What CapyPanel never does <a id="security-never"></a>

| Never | Held by |
|---|---|
| Installs or runs a program on another PC | `test_nothing_runs_a_program_on_the_pc` (`tests/core/hosts/test_commands.py`) |
| Sends usage data | The code: only `src/capypanel/core/updates.py` (GitHub) and `src/capypanel/core/printers/doc360.py` (Doc360 MPS) make web requests |
| Sets anything on a printer over SNMP | `test_the_client_can_only_build_read_requests` (`tests/core/printers/test_snmp.py`) |
| Logs on to a PC to check its name | `test_the_name_is_read_over_file_sharing_without_any_account` (`tests/core/remote/test_identity.py`) |
| Knocks on a VNC port for status | `test_status_never_connects_to_a_vnc_port` (`tests/ui/test_refresh.py`), `test_the_tools_ports_join_the_usual_ones_but_never_a_vnc_port` (`tests/core/remote/test_checks.py`) |
| Sends a Windows password to a server that wants a VNC password | `test_a_windows_password_is_never_sent_to_a_server_that_wants_a_vnc_password` (`tests/ui/test_connect.py`) |
| Keeps a password in a CapyPanel file | `test_passwords_are_kept_in_memory_only_unless_remember_is_ticked` (`tests/ui/test_saved_passwords.py`), `test_settings_keeps_the_community_in_the_vault_only` (`tests/ui/test_printer_status.py`), `test_settings_keeps_the_doc360_account_in_the_vault_only` (`tests/ui/test_printer_doc360.py`), `test_links_never_go_in_the_shared_list` (`tests/ui/test_accounts.py`); for the accounts in your settings, the code (`src/capypanel/core/hosts/accounts.py`, `dump`) |
| Writes a password or a message's words to a log | `test_the_password_never_reaches_the_log` (`tests/core/tools/test_connect.py`), `test_redacted_hides_the_password_everywhere` (`tests/core/tools/test_definitions.py`), `test_the_log_has_no_secrets` (`tests/core/printers/test_doc360.py`), `test_each_power_command_leaves_a_log_line_with_the_host_but_never_the_message` (`tests/core/remote/test_power.py`) |
| Writes a message's words to the history | `test_commands_that_change_a_pc_leave_a_line_the_history_window_shows` (`tests/ui/test_history.py`), `test_one_message_reaches_everyone_at_their_screen_with_each_pcs_result` (`tests/ui/test_several_hosts.py`) |
| Puts a password on the command line of PowerShell or RealVNC Viewer | `test_the_host_and_password_go_in_through_standard_input` (`tests/core/remote/test_inventory.py`), `test_a_password_file_comes_through_a_pipe_never_the_command_line` (`tests/core/tools/test_connect.py`). UltraVNC Viewer is the exception (see [Accounts and passwords](#security-accounts-and-passwords)) |
| Asks for a password during a status Refresh | `test_a_host_whose_password_isnt_known_is_never_asked_for_by_a_status_refresh` (`tests/ui/test_fact_refresh.py`) |
| Writes over another person's changes to a list | `test_save_refuses_when_someone_else_changed_the_file` (`tests/core/hosts/test_listfile.py`) |
| Uses a shared file made by another user who isn't an administrator | `test_a_shared_list_made_by_another_user_is_untrusted` (`tests/core/hosts/test_locations.py`), `test_a_paths_file_another_user_made_is_ignored` (`tests/core/tools/test_catalog.py`), `test_files_another_user_made_are_ignored` (`tests/core/tools/test_profile_store.py`) |
| Downloads an update from outside GitHub, or one whose SHA-256 doesn't match | `test_downloads_come_only_from_github_and_stop_when_asked`, `test_the_downloaded_zip_is_checked_against_its_sha256` (`tests/core/test_updates.py`) |
| Reads Win32_Product | The code: `src/capypanel/core/remote/inventory.py` |
| Puts your user or computer name in a problem report | `test_a_problem_report_carries_no_user_or_computer_name` (`tests/ui/test_about.py`) |
| Stops a disabled service | `test_a_disabled_service_is_never_stopped` (`tests/core/remote/test_services.py`) |
| Passes an SSH address or login that ssh.exe would read as an option | `test_an_address_ssh_exe_would_misread_is_refused`, `test_a_login_or_port_ssh_exe_would_misread_is_refused` (`tests/core/test_ssh_launch.py`) |
| Writes what you type in an SSH terminal to the log | `test_typed_pasted_and_shown_text_never_reaches_the_log` (`tests/ui/test_ssh_terminal.py`) |
| Splits an address into more than one viewer argument | `test_an_address_is_one_argument_never_split_into_more` (`tests/core/tools/test_definitions.py`) |
| Looks in the current folder to find a viewer: neither an install record with no folder nor Windows' PATH search can point there | `test_an_uninstall_command_without_a_folder_never_means_the_current_one` (`tests/core/tools/test_detect.py`) |

## Not measured <a id="security-not-measured"></a>

- How many network logons one Refresh makes on each PC.
- Whether UltraVNC counts the login-types read as a wrong password. Up to 1.6.1 it counts any
  connection that doesn't log in, and this read is one, once per server while CapyPanel runs.
- Which ports Windows' RPC calls use, and whether a logon goes over Kerberos or NTLM: Windows
  decides.
- Which Windows functions need an administrator account: Windows decides, and CapyPanel has no
  test for each one.
- SNMP v3 hasn't been tried on a real printer yet.

## New in 0.32.1 <a id="security-new-in-0-32-1"></a>

- Before it reads a PC's logged-on users or PC facts, CapyPanel checks its status (Ping and the
  status knock). After a restart from CapyPanel, it checks again when the PC stops answering and
  when it answers again.
- CapyPanel reads only the viewer definitions it ships. A `.json` in `ProgramData\CapyPanel\tools`
  is no longer read, and nothing deletes it; `_paths.json` and `_reads.json` there still count,
  each only when an administrator made it.
- CapyPanel no longer copies files from versions before 0.26.0 at start.

## New in 0.32 <a id="security-new-in-0-32"></a>

- Every **Refresh** you start signs in to each online PC that has an account CapyPanel can use
  without asking, for **Free on C:** and **Last restart**. **Refresh status by itself** doesn't.
- PC facts also read the network card (Win32_NetworkAdapterConfiguration).
- CapyPanel reads each PC's list of services (WMI's Win32_Service) and can restart or start any of
  them, with the services that depend on it. 0.31.1 could only restart the Print Spooler.
- The `.facts` file and the `.history` folder beside each host list.
- **Wake**'s packets, the ARP read during status, and the same-PC check before a command on
  several hosts.
- Printers' Refresh writes the brand, model and serial number into the printer list.
