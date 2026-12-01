from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from capypanel.core.hosts.history import Line, Result
from capypanel.core.i18n import _, npgettext, pgettext
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.inventory import PowerShellBlocked
from capypanel.ui import checks as check_texts
from capypanel.ui.hosts_tool.runner import reason_text
from capypanel.ui.icons import tabler_icon
from capypanel.ui.notes import Elided, hint
from capypanel.ui.themes import engine as themes

MARK = 14
LAST = 5
REASON_ROWS = 2


def error_fields(error: BaseException) -> tuple[str, str]:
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


class HistoryLine(QWidget):
    def __init__(self, line: Line) -> None:
        super().__init__()
        failed = line.result is Result.FAILED
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(1)
        self.mark = QLabel()
        name, color = ("circle-x", "stopped") if failed else ("circle-check", "online")
        if line.result is Result.SKIPPED:
            name, color = "alert-triangle", "attention"
        icon = tabler_icon(name, QColor(themes.status_color(color)), MARK)
        self.mark.setPixmap(icon.pixmap(MARK, MARK))
        self.mark.setFixedWidth(MARK)
        grid.addWidget(self.mark, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        self.what = Elided(what_text(line))
        grid.addWidget(self.what, 0, 1)
        self.when = hint(check_texts.clock_text(line.at))
        self.when.setWordWrap(False)
        self.when.setToolTip(check_texts.when_text(line.at))
        grid.addWidget(self.when, 0, 2, Qt.AlignmentFlag.AlignRight)
        self.who = Elided(who_text(line))
        self.who.setObjectName("hint")
        grid.addWidget(self.who, 1, 1, 1, 2)
        self.reason: QLabel | None = None
        if failed:
            words = reason_words(line)
            if not words.startswith(line.host):
                words = words[:1].upper() + words[1:]
            self.reason = hint(words)
            self.reason.setToolTip(words)
            rows = self.reason.fontMetrics().lineSpacing() * REASON_ROWS
            self.reason.setMaximumHeight(rows)
            grid.addWidget(self.reason, 2, 1, 1, 2)
        grid.setColumnStretch(1, 1)
