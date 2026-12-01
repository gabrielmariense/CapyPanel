"""One short word, nine letters at most in any language."""

from capypanel.core.hosts import commands as host_commands
from capypanel.core.hosts.commands import HostCommand
from capypanel.core.i18n import _, pgettext


def fixed_labels() -> dict[str, str]:
    return {
        "refresh": pgettext("button", "Refresh"),
        "commands": pgettext("button", "Commands"),
        "users": pgettext("button", "Users"),
        "power": pgettext("button", "Power"),
    }


def short_labels() -> dict[str, str]:
    return {
        "status": pgettext("button", "Status"),
        "users": pgettext("button", "Logged on"),
        "facts": pgettext("button", "PC facts"),
        "programs": pgettext("button", "Programs"),
        "c-share": pgettext("button", "C$"),
        "user-folder": pgettext("button", "Folder"),
        "startup": pgettext("button", "Startup"),
        "path": pgettext("button", "Path"),
        "computer-management": pgettext("button", "Manage"),
        "event-viewer": pgettext("button", "Events"),
        "services": pgettext("button", "Services"),
        "message": pgettext("button", "Message"),
        "drives": pgettext("button", "Drives"),
        "printers": pgettext("button", "Queues"),
        "spooler": pgettext("button", "Spooler"),
    }


def short_label(command_id: str) -> str:
    pin = host_commands.pin_of(command_id)
    return pin.word if pin is not None else short_labels()[command_id]


def words() -> list[str]:
    return [*short_labels().values(), *(pin.word for pin in host_commands.pins())]


def command_name(command: HostCommand) -> str:
    if command.service:
        return _(command.name).format(service=command.service)
    return _(command.name)


def command_description(command: HostCommand) -> str:
    if command.service:
        return _(command.description).format(service=command.service)
    return _(command.description)
