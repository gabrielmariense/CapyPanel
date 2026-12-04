"""No command installs or runs a program on the PC."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from capypanel.core.i18n import N_


class Need(StrEnum):
    READ = "read"
    OPEN_HERE = "open-here"
    ASK_WINDOWS = "ask-windows"
    WAKE = "wake"
    SETTING = "setting"


class Group(StrEnum):
    CHECK = "check"
    FOLDERS = "folders"
    ADMIN = "admin"
    USERS = "users"
    PRINTERS = "printers"
    POWER = "power"


GROUP_NAMES = {
    Group.CHECK: N_("Check"),
    Group.FOLDERS: N_("Folders"),
    Group.ADMIN: N_("Admin tools"),
    Group.USERS: N_("Users"),
    Group.PRINTERS: N_("Printers"),
    Group.POWER: N_("Power"),
}


NO_ACCOUNT_ASK = "no-account-ask"


@dataclass(frozen=True)
class HostCommand:
    id: str
    group: Group
    name: str
    description: str
    icon: str
    need: Need
    risky: bool = False
    needs_user: bool = False
    per_person: bool = False
    apart: bool = False
    service: str = ""


COMMANDS: tuple[HostCommand, ...] = (
    HostCommand(
        "all-checks", Group.CHECK, N_("Refresh host"),
        N_("Status, logged-on users and PC facts, one after the other."), "list-check",
        Need.READ,
    ),
    HostCommand(
        "status", Group.CHECK, N_("Status"),
        N_("Whether the PC answers on the network."), "activity", Need.READ,
    ),
    HostCommand(
        "users", Group.CHECK, N_("Logged-on users"),
        N_("Who is signed in to the PC, and since when."), "users", Need.READ,
    ),
    HostCommand(
        "facts", Group.CHECK, N_("PC facts"),
        N_("Windows version, model, serial number, memory, free space and last restart."),
        "device-desktop-analytics", Need.READ,
    ),
    HostCommand(
        "programs", Group.CHECK, N_("Installed programs"),
        N_("The programs installed for every user of the PC."), "apps", Need.READ,
        apart=True,
    ),
    HostCommand(
        NO_ACCOUNT_ASK, Group.CHECK, N_("Don't ask for another account"),
        N_("When this PC refuses your account, Refresh doesn't ask for another one; the User "
           "column still says why. Kept only on this computer."), "user-x", Need.SETTING,
        apart=True,
    ),
    HostCommand(
        "c-share", Group.FOLDERS, N_("C$ share"),
        N_("The PC's C: drive in File Explorer."), "folder-share", Need.OPEN_HERE,
    ),
    HostCommand(
        "user-folder", Group.FOLDERS, N_("User's folder"),
        N_("The logged-on user's profile folder."), "folder-person", Need.OPEN_HERE,
        needs_user=True,
    ),
    HostCommand(
        "startup", Group.FOLDERS, N_("Startup folder"),
        N_("The programs that start for every user who signs in."), "rocket", Need.OPEN_HERE,
    ),
    HostCommand(
        "path", Group.FOLDERS, N_("Open a path…"),
        N_("Any folder on the PC, such as D:\\Logs."), "folder-search", Need.OPEN_HERE,
    ),
    HostCommand(
        "computer-management", Group.ADMIN, N_("Computer Management"),
        N_("Windows' Computer Management, pointed at the PC."), "device-desktop-cog",
        Need.OPEN_HERE,
    ),
    HostCommand(
        "event-viewer", Group.ADMIN, N_("Event Viewer"),
        N_("The PC's event logs."), "list-search", Need.OPEN_HERE,
    ),
    HostCommand(
        "services", Group.ADMIN, N_("Services"),
        N_("The PC's Windows services."), "services-play", Need.OPEN_HERE,
    ),
    HostCommand(
        "restart-service", Group.ADMIN, N_("Restart a service…"),
        N_("The PC's services in a list: restart one, or start one that's stopped."),
        "service-restart", Need.ASK_WINDOWS, risky=True,
    ),
    HostCommand(
        "message", Group.USERS, N_("Send a message…"),
        N_("A pop-up on the screen of everyone signed in."), "message", Need.ASK_WINDOWS,
        needs_user=True,
    ),
    HostCommand(
        "drives", Group.USERS, N_("Mapped drives"),
        N_("The network drives of the people signed in: each letter and where it points."),
        "server-2", Need.READ, needs_user=True, apart=True,
    ),
    HostCommand(
        "disconnect", Group.USERS, N_("Disconnect…"),
        N_("Ends a user's session connection; their programs keep running."), "plug-connected-x",
        Need.ASK_WINDOWS, risky=True, needs_user=True, per_person=True,
    ),
    HostCommand(
        "log-off", Group.USERS, N_("Log off…"),
        N_("Signs a user out; unsaved work is lost."), "logout", Need.ASK_WINDOWS,
        risky=True, needs_user=True, per_person=True,
    ),
    HostCommand(
        "printers", Group.PRINTERS, N_("Printers on this PC"),
        N_("The printers installed on the PC, their queues and problems."), "printer",
        Need.ASK_WINDOWS,
    ),
    HostCommand(
        "spooler", Group.PRINTERS, N_("Restart Print Spooler…"),
        N_("Restarts Windows' printing service, which unsticks most queues."), "spooler-restart",
        Need.ASK_WINDOWS, risky=True,
    ),
    HostCommand(
        "wake", Group.POWER, N_("Wake"),
        N_("Sends the signal that turns on a PC that's off. Nothing is installed or run on it."),
        "sunrise", Need.WAKE,
    ),
    HostCommand(
        "restart", Group.POWER, N_("Restart…"),
        N_("Restarts Windows, now or after a delay with a message."), "refresh",
        Need.ASK_WINDOWS, risky=True,
    ),
    HostCommand(
        "shut-down", Group.POWER, N_("Shut down…"),
        N_("Turns the PC off; someone has to turn it back on."), "power", Need.ASK_WINDOWS,
        risky=True,
    ),
    HostCommand(
        "cancel-restart", Group.POWER, N_("Cancel the pending restart"),
        N_("Stops a restart or shutdown that is still waiting."), "clock-x", Need.ASK_WINDOWS,
        apart=True,
    ),
)  # fmt: skip

QUICK = ("c-share", "user-folder", "computer-management", "message")
# Quick commands never cut a person off or delete their files.
CAN_BE_QUICK = (
    "status", "users", "facts", "programs", "c-share", "user-folder", "startup", "path",
    "computer-management", "event-viewer", "services", "message", "drives", "printers",
    "spooler",
)  # fmt: skip
MENU_QUICK = 4
PINNED = "service:"
WORD_MOST = 9


@dataclass(frozen=True)
class Pin:
    name: str
    display: str
    word: str

    @property
    def id(self) -> str:
        return PINNED + self.name.casefold()


_pins: tuple[Pin, ...] = ()


def set_pins(pins: Sequence[Pin]) -> None:
    global _pins  # noqa: PLW0603 - one admin's pins, as their quick commands are
    _pins = tuple(pins)


def pins() -> tuple[Pin, ...]:
    return _pins


def pin_of(command_id: str) -> Pin | None:
    return next((pin for pin in _pins if pin.id == command_id), None)


def pins_from(kept: object) -> tuple[Pin, ...]:
    found: dict[str, Pin] = {}
    for entry in kept if isinstance(kept, list) else ():
        if not isinstance(entry, dict):
            continue
        name, display, word = (entry.get(key) for key in ("name", "display", "word"))
        if all(isinstance(text, str) and text.strip() for text in (name, display, word)):
            pin = Pin(str(name).strip(), str(display).strip(), str(word).strip()[:WORD_MOST])
            found.setdefault(pin.id, pin)
    return tuple(found.values())


def pins_data(pins: Sequence[Pin]) -> list[dict[str, str]]:
    return [{"name": pin.name, "display": pin.display, "word": pin.word} for pin in pins]


def can_be_quick(command_id: str) -> bool:
    return command_id in CAN_BE_QUICK or pin_of(command_id) is not None


def quick_from(kept: object) -> tuple[str, ...]:
    """None ever chosen: the starting four; an empty choice stays empty."""
    if not isinstance(kept, list):
        return QUICK
    picked: list[str] = []
    for command_id in CAN_BE_QUICK:
        if command_id in kept:
            picked.append(command_id)
        if command_id == "services":
            picked.extend(pin.id for pin in _pins if pin.id in kept)
    return tuple(picked)


def pin_command(pin: Pin) -> HostCommand:
    return HostCommand(
        pin.id, Group.ADMIN, N_("Restart {service}…"), N_("Restarts the {service} service."),
        "service-restart", Need.ASK_WINDOWS, risky=True, service=pin.display,
    )  # fmt: skip


def command(command_id: str) -> HostCommand:
    found = _BY_ID.get(command_id)
    if found is not None:
        return found
    pin = pin_of(command_id)
    if pin is None:
        raise KeyError(command_id)
    return pin_command(pin)


def in_group(group: Group) -> list[HostCommand]:
    found = [c for c in COMMANDS if c.group is group and not c.per_person]
    if group is Group.ADMIN:
        found.extend(pin_command(pin) for pin in _pins)
    return found


_BY_ID = {c.id: c for c in COMMANDS}
