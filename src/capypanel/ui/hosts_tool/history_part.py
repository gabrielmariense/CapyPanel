from collections.abc import Callable

from capypanel.core.hosts.history import Line, Result
from capypanel.core.i18n import _, npgettext, pgettext
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.inventory import PowerShellBlocked
from capypanel.core.remote.services import NotStartedAgain
from capypanel.ui.hosts_tool.runner import reason_text

MARK = 14


def error_fields(error: BaseException) -> tuple[str, str]:
    if isinstance(error, NotStartedAgain):
        return error_fields(error.error)
    if isinstance(error, RemoteError):
        return error.reason.value, str(error.code) if error.code else ""
    if isinstance(error, PowerShellBlocked):
        return "powershell", ""
    if isinstance(error, TimeoutError):
        return "timeout", ""
    return "error", str(error)


def reason_words(line: Line) -> str:
    if line.reason in {reason.value for reason in Reason}:
        code = int(line.text) if line.text.isdigit() else 0
        return reason_text(RemoteError(Reason(line.reason), code))
    if line.reason == "powershell":
        return reason_text(PowerShellBlocked(OSError()))
    if line.reason == "timeout":
        return reason_text(TimeoutError())
    return reason_text(RuntimeError(line.text))


def what_text(line: Line) -> str:
    person, service = ", ".join(line.people), line.service
    if line.result is Result.FAILED:
        failed: dict[str, Callable[[], str]] = {
            "restart": lambda: _("Couldn't restart"),
            "shut-down": lambda: _("Couldn't shut down"),
            "cancel-restart": lambda: _("Couldn't cancel the pending restart"),
            "wake": lambda: _("Couldn't send the wake signal"),
            "log-off": lambda: _("Couldn't log off {person}").format(person=person),
            "disconnect": lambda: _("Couldn't disconnect {person}").format(person=person),
            "message": lambda: _("Couldn't send the message"),
            "spooler": lambda: _("Couldn't restart the Print Spooler"),
            "delete-profile": lambda: _("Couldn't delete profile {user}").format(user=person),
            "service-restart": lambda: _("Couldn't restart {service}").format(service=service),
            "service-start": lambda: _("Couldn't start {service}").format(service=service),
        }
        return failed.get(line.command, lambda: line.command)()
    if line.command == "delete-profile":
        if line.result is Result.SKIPPED:
            return _("Profile skipped: {user}").format(user=person)
        return _("Profile deleted: {user}").format(user=person)
    n = line.delay
    done: dict[str, Callable[[], str]] = {
        "restart": lambda: (
            npgettext("history", "Restart in {n} minute", "Restart in {n} minutes", n).format(n=n)
            if n
            else pgettext("history", "Restarted")
        ),
        "shut-down": lambda: (
            npgettext("history", "Shutdown in {n} minute", "Shutdown in {n} minutes", n).format(n=n)
            if n
            else pgettext("history", "Shut down")
        ),
        "cancel-restart": lambda: pgettext("history", "Pending restart cancelled"),
        "wake": lambda: pgettext("history", "Wake sent"),
        "log-off": lambda: pgettext("history", "Logged off {person}").format(person=person),
        "disconnect": lambda: pgettext("history", "Disconnected {person}").format(person=person),
        "message": lambda: pgettext("history", "Message sent to {people}").format(people=person),
        "spooler": lambda: pgettext("history", "Print Spooler restarted"),
        "service-restart": lambda: pgettext("history", "{service} restarted").format(
            service=service
        ),
        "service-start": lambda: pgettext("history", "{service} started").format(service=service),
    }
    return done.get(line.command, lambda: line.command)()


def who_text(line: Line) -> str:
    if line.as_account:
        return _("{who} as {account}").format(who=line.by, account=line.as_account)
    return line.by
