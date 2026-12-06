import getpass
import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import shiboken6
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QWidget

from capypanel.core.hosts import commands as host_commands
from capypanel.core.i18n import _, ngettext
from capypanel.core.remote import access, checks, places, power, services, sessions, wake
from capypanel.core.remote.access import Account, Reason, RemoteError, code_text
from capypanel.core.remote.checks import Found
from capypanel.core.remote.inventory import PowerShellBlocked
from capypanel.core.remote.places import Console
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui.at_once import AT_ONCE
from capypanel.ui.checks import AccountDialog
from capypanel.ui.dialogs import run_modal
from capypanel.ui.hosts_tool import command_windows as windows
from capypanel.ui.notes import escape

if TYPE_CHECKING:
    from capypanel.ui.hosts_tool.tool import HostsTool


log = logging.getLogger(__name__)

RETRY_REASONS = (Reason.NOT_ADMIN, Reason.REJECTED)
FOLDERS: dict[str, Callable[[str], str]] = {
    "c-share": places.share,
    "startup": places.startup_folder,
}


@dataclass(frozen=True)
class HostTarget:
    key: str
    name: str
    address: str


@dataclass(frozen=True)
class Outcome:
    text: str
    error: BaseException | None = None
    retry: Callable[[], None] | None = None
    running: bool = False

    @property
    def failed(self) -> bool:
        return self.error is not None


Report = Callable[[str, Outcome], None]


@dataclass(frozen=True)
class Recorded:
    command: str
    people: tuple[str, ...] = ()
    delay: int = 0
    kept: Callable[[Any], bool] = lambda _value: True
    service: str = ""


class Job(QObject):
    done = Signal(object, object)

    def __init__(self, work: Callable[[], Any]) -> None:
        super().__init__()
        self._work = work

    def start(self) -> None:
        threading.Thread(target=self._run, name="host-command", daemon=True).start()

    def _run(self) -> None:
        try:
            value = self._work()
        except Exception as e:  # noqa: BLE001 - every failure becomes an Outcome
            if not isinstance(e, (RemoteError, TimeoutError, OSError, ValueError)):
                log.exception("A host command failed")
            self.done.emit(None, e)
        else:
            self.done.emit(value, None)


def bold(text: str) -> str:
    return f"<b>{escape(text)}</b>"


def reason_text(error: BaseException, host: str = "") -> str:
    if isinstance(error, RemoteError):
        return {
            Reason.UNREACHABLE: _(
                "it didn't answer. It's off, not on the network, or a firewall blocks file sharing."
            ),
            Reason.NOT_ADMIN: _("access denied. It needs an admin account on that PC."),
            Reason.REJECTED: _(
                "it didn't accept the account: a wrong password, a locked account, or one it "
                "doesn't trust."
            ),
            Reason.OTHER: _("Windows error {code}.").format(code=code_text(error.code)),
        }[error.reason]
    if isinstance(error, PowerShellBlocked):
        return _("Windows didn't let PowerShell start on your PC. An antivirus may block it.")
    if isinstance(error, TimeoutError):
        return _("it took too long to answer.")
    if isinstance(error, NotADirectoryError):
        return _("there's no folder there.")
    return _("{error}.").format(error=str(error).rstrip(".") or type(error).__name__)


def reason_place(error: BaseException) -> str:
    if isinstance(error, RemoteError):
        return {
            Reason.UNREACHABLE: "pc-unreachable",
            Reason.NOT_ADMIN: "command-access-denied",
            Reason.REJECTED: "pc-account-rejected",
            Reason.OTHER: "command-windows-error",
        }[error.reason]
    if isinstance(error, PowerShellBlocked):
        return "pc-powershell-blocked"
    if isinstance(error, services.NotStopped):
        return "command-spooler-still-stopping"
    if isinstance(error, services.NotStartedAgain):
        return "command-spooler-stayed-stopped"
    if isinstance(error, TimeoutError):
        return "command-timed-out"
    if isinstance(error, NotADirectoryError):
        return "command-no-folder"
    return ""


def failed_text(action: str, host: str, error: BaseException) -> str:
    return _("Couldn't {action} on {host}: {reason}").format(
        action=action, host=escape(host), reason=escape(reason_text(error, host))
    )


def stayed_stopped(
    service: str, host: str, error: services.NotStartedAgain, *, rich: bool = True
) -> str:
    def wrap(text: str) -> str:
        return escape(text) if rich else text

    named = bold(service) if rich else service
    reason = wrap(reason_text(error.error, host))
    if not error.dependents:
        text = _("{service} stopped on {host} and didn't start again: {reason}")
        return text.format(service=named, host=wrap(host), reason=reason)
    text = ngettext(
        "{service} stopped on {host} and didn't start again, so {names} stays stopped too: "
        "{reason}",
        "{service} stopped on {host} and didn't start again, so {names} stay stopped too: {reason}",
        len(error.dependents),
    )
    names = ", ".join(wrap(dependent.display) for dependent in error.dependents)
    return text.format(service=named, host=wrap(host), names=names, reason=reason)


def spooler_stayed_stopped(host: str, error: services.NotStartedAgain, *, rich: bool = True) -> str:
    wrap = escape if rich else str
    text = _("The Print Spooler stopped on {host} and didn't start again: {reason}")
    return text.format(host=wrap(host), reason=wrap(reason_text(error.error, host)))


def person(session: Session) -> str:
    return session.user


def own_session(session: Session) -> bool:
    try:
        me = getpass.getuser()
    except (OSError, KeyError):
        return False
    return session.user.casefold() == me.casefold()


def recipients(found: Sequence[Session]) -> list[Session]:
    return [s for s in check_texts.by_state(found) if s.state == "active" and not own_session(s)]


def folder_user(found: Sequence[Session] | None) -> Session | None:
    people = check_texts.by_state(found or ())
    for session in people:
        if session.kind == "console" and session.state == "active":
            return session
    return people[0] if people else None


class Runner(QObject):
    facts_changed = Signal(str)

    def __init__(self, tool: "HostsTool") -> None:
        super().__init__(tool)
        self._tool = tool
        self._jobs: set[Job] = set()
        self._parent: QWidget | None = None

    def _start(
        self,
        work: Callable[[], Any],
        done: Callable[[Any], None],
        failed: Callable[[BaseException], None],
    ) -> None:
        job = Job(work)
        self._jobs.add(job)

        def finish(value: object, error: object) -> None:
            self._jobs.discard(job)
            if isinstance(error, BaseException):
                failed(error)
            else:
                done(value)

        job.done.connect(finish)
        job.start()

    def busy(self) -> bool:
        return bool(self._jobs)

    def _start_as(
        self,
        target: HostTarget,
        work: Callable[[Account | None], Any],
        done: Callable[[Any], None],
        failed: Callable[[BaseException], None],
        *,
        ask: bool = True,
        record: Recorded | None = None,
    ) -> bool:
        go, account = self._tool.accounts.account_for(target, self._window() if ask else None)
        if go:
            if record is not None:
                done, failed = self._recording(target, account, record, done, failed)
            self._start(lambda: work(account), done, failed)
        return go

    def _recording(
        self,
        target: HostTarget,
        account: Account | None,
        record: Recorded,
        done: Callable[[Any], None],
        failed: Callable[[BaseException], None],
    ) -> tuple[Callable[[Any], None], Callable[[BaseException], None]]:
        tool = self._tool

        def recorded_done(value: Any) -> None:
            if record.kept(value):
                tool.record([tool.history_line(target, record, account)])
            done(value)

        def recorded_failed(error: BaseException) -> None:
            tool.record([tool.history_line(target, record, account, error)])
            failed(error)

        return recorded_done, recorded_failed

    def _fail(
        self,
        report: Report,
        command_id: str,
        action: str,
        target: HostTarget,
        error: BaseException,
        again: Callable[[], None],
    ) -> None:
        retry = None
        if isinstance(error, RemoteError) and error.reason in RETRY_REASONS:
            retry = lambda: self.another_account(target, error, again)  # noqa: E731
        text = failed_text(action, target.name, error)
        report(command_id, Outcome(text, error, retry))

    def another_account(
        self, target: HostTarget, error: BaseException | None, again: Callable[[], None]
    ) -> None:
        accounts = self._tool.accounts
        current = accounts.link_for(target)
        if isinstance(error, RemoteError) and error.reason is Reason.REJECTED and current:
            text = _("{host} didn't accept “{user}”. Type the password again, or use another "
                     "account.").format(host=target.name, user=current.user)  # fmt: skip
        else:
            text = _(
                "Use an account that is an administrator of {host}, such as a domain admin."
            ).format(host=target.name)
        uses = accounts.uses_for([target])
        dialog = AccountDialog(
            self._parent_widget(),
            text,
            current.user if current else "",
            saved=current is not None and accounts.saved(current.user),
            uses=uses,
        )
        if current is not None:
            for index, (_label, link) in enumerate(uses):
                if link.same_place(current):
                    dialog.use_for.setCurrentIndex(index)
        if run_modal(dialog) == QDialog.DialogCode.Accepted:
            link = dialog.link()
            assert link is not None
            accounts.use(link, dialog.account(), remember=dialog.remember.isChecked())
            again()

    def _parent_widget(self) -> QWidget:
        window = self._tool.window()
        active = window.window() if window is not None else None
        return active if isinstance(active, QWidget) else self._tool

    def with_sessions(
        self,
        target: HostTarget,
        then: Callable[[Sequence[Session] | None, BaseException | None], None],
        *,
        fresh: bool = False,
    ) -> None:
        known = None if fresh else self._tool.users_found(target.key)
        if known is not None and known[0] is not None:
            then(known[0], None)
            return

        def read(account: Account | None) -> list[Session]:
            return sessions.read_sessions(target.address, account)

        def done(found: list[Session]) -> None:
            self._tool.keep_users(target.key, tuple(found), None)
            then(found, None)

        def failed(error: BaseException) -> None:
            if isinstance(error, RemoteError):
                self._tool.keep_users(target.key, None, error)
            then(None, error)

        self._start_as(target, read, done, failed)

    def run(
        self,
        command_id: str,
        target: HostTarget,
        report: Report,
        *,
        parent: QWidget | None = None,
        session: Session | None = None,
    ) -> None:
        self._parent = parent
        handler = {
            "all-checks": self._all_checks,
            "status": lambda t, r: self._tool.check_target(t, users=False, report=r),
            "users": lambda t, r: self._tool.check_target(t, users=True, report=r),
            "facts": lambda t, r: self.read_facts(t, report=r),
            "programs": self._programs,
            "c-share": lambda t, r: self._open(t, r, "c-share", lambda: places.share(t.address)),
            "startup": lambda t, r: self._open(
                t, r, "startup", lambda: places.startup_folder(t.address)
            ),
            "path": self._open_path,
            "user-folder": self._user_folder,
            "computer-management": lambda t, r: self._console(t, Console.COMPUTER_MANAGEMENT),
            "event-viewer": lambda t, r: self._console(t, Console.EVENT_VIEWER),
            "services": lambda t, r: self._console(t, Console.SERVICES),
            "message": lambda t, r: self._message(t, r, session),
            "restart": lambda t, r: self._power(t, r, restart=True),
            "shut-down": lambda t, r: self._power(t, r, restart=False),
            "cancel-restart": self._cancel_restart,
            "wake": self._wake,
            "printers": self._printers,
            "spooler": self._spooler,
            "restart-service": self._services,
            "drives": self._drives,
            host_commands.NO_ACCOUNT_ASK: self._tool.switch_account_ask,
        }
        if command_id in ("log-off", "disconnect"):
            if session is not None:
                self._session_action(command_id, target, report, session)
            return
        pin = host_commands.pin_of(command_id)
        if pin is not None:
            self.restart_service(target, report, pin.name, pin.display, then=lambda _ran: None)
            return
        handler[command_id](target, report)

    def _window(self) -> QWidget:
        if self._parent is not None and shiboken6.isValid(self._parent):
            return self._parent
        return self._parent_widget()

    def _all_checks(self, target: HostTarget, report: Report) -> None:
        self._tool.check_target(target, users=True, report=report)
        self.read_facts(target, report=report)

    def _open(
        self, target: HostTarget, report: Report, command_id: str, where: Callable[[], str],
        note: str = "",
    ) -> None:  # fmt: skip
        """Once the PC answers: Explorer can hang for half a minute on a PC that's off."""
        name = _(host_commands.command(command_id).name)

        def check() -> str:
            access.check_reachable(target.address)
            path = where()
            places.require_folder(path)  # never a file: opening one would run it here
            return path

        def done(path: str) -> None:
            try:
                places.open_folder(path)
            except OSError as e:
                failed(e)
                return
            opened = _("Opened {path}").format(path=path)
            self._tool.say(f"{opened} · {note}" if note else opened)

        def failed(error: BaseException) -> None:
            action = _("open {what}").format(what=escape(name))
            again = lambda: self._open(target, report, command_id, where, note)  # noqa: E731
            self._fail(report, command_id, action, target, error, again)

        self._start(check, done, failed)

    def _open_path(self, target: HostTarget, report: Report) -> None:
        dialog = windows.OpenPathDialog(self._window(), target.name, self._tool.recent_paths())
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return
        typed = dialog.typed()
        self._tool.remember_path(typed)
        self._open(target, report, "path", lambda: places.typed_path(target.address, typed))

    def open_tools(
        self, command_id: str, targets: Sequence[HostTarget], report: Report, note: str = ""
    ) -> None:
        first = list(targets[:AT_ONCE])
        if not first:
            return
        if command_id in FOLDERS:
            for target in first:
                self._open(target, report, command_id,
                           lambda t=target: FOLDERS[command_id](t.address), note)  # fmt: skip
            return
        if command_id != "path":
            for target in first:
                self.run(command_id, target, report)
            if note:
                self._tool.say(note)
            return
        dialog = windows.OpenPathDialog(
            self._window(), first[0].address, self._tool.recent_paths(), several=len(first),
            more=len(targets) > len(first),
        )  # fmt: skip
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return
        typed = dialog.typed()
        self._tool.remember_path(typed)
        for target in first:
            self._open(target, report, "path",
                       lambda t=target: places.typed_path(t.address, typed), note)  # fmt: skip

    def _user_folder(self, target: HostTarget, report: Report) -> None:
        def go(found: Sequence[Session] | None, error: BaseException | None) -> None:
            who = folder_user(found)
            if who is None:
                text = _("No one is signed in to {host}, so there's no user's folder to open.")
                failure = error or RemoteError(Reason.OTHER)
                report("user-folder", Outcome(text.format(host=escape(target.name)), failure))
                return
            self._open(
                target,
                report,
                "user-folder",
                lambda: places.user_folder(target.address, person(who)),
            )

        self.with_sessions(target, go)

    def _console(self, target: HostTarget, console: Console) -> None:
        try:
            places.open_console(target.address, console)
        except OSError as e:
            self._tool.say(_("Couldn't open it: {error}").format(error=e))

    def _message(self, target: HostTarget, report: Report, only: Session | None) -> None:
        def ask(found: Sequence[Session] | None, error: BaseException | None) -> None:
            if found is None:
                action = _("send a message")
                again = lambda: self._message(target, report, only)  # noqa: E731
                self._fail(report, "message", action, target, error or RemoteError(Reason.OTHER),
                           again)  # fmt: skip
                return
            to = [only] if only is not None else recipients(found)
            dialog = windows.MessageDialog(self._window(), target.name, to)
            if run_modal(dialog) == QDialog.DialogCode.Accepted and to:
                self._send(target, report, to, dialog.text())

        if only is not None:
            ask([only], None)
        else:
            self.with_sessions(target, ask)

    def _send(self, target: HostTarget, report: Report, to: Sequence[Session], text: str) -> None:
        names = ", ".join(bold(person(s)) for s in to)
        title = _("Message from {user}").format(user=sender())

        def send(account: Account | None) -> None:
            for session in to:
                sessions.send_message(target.address, session.session_id, title, text, account)

        def done(_value: object) -> None:
            text_ = _("Message sent to {names} on {host}.")
            report("message", Outcome(text_.format(names=names, host=escape(target.name))))

        def failed(error: BaseException) -> None:
            again = lambda: self._send(target, report, to, text)  # noqa: E731
            action = _("send the message to {names}").format(names=names)
            self._fail(report, "message", action, target, error, again)

        record = Recorded("message", tuple(person(s) for s in to))
        self._start_as(target, send, done, failed, record=record)

    def _session_action(
        self, command_id: str, target: HostTarget, report: Report, session: Session
    ) -> None:
        log_off = command_id == "log-off"
        if not windows.ask_session_action(self._window(), target.name, session, log_off=log_off):
            return
        self._do_session_action(command_id, target, report, session)

    def _do_session_action(
        self, command_id: str, target: HostTarget, report: Report, session: Session
    ) -> None:
        log_off = command_id == "log-off"
        call = sessions.log_off if log_off else sessions.disconnect
        who = bold(person(session))

        def act(account: Account | None) -> None:
            call(target.address, session.session_id, account)

        def done(_value: object) -> None:
            text = (
                _("Logged off {user} on {host}.")
                if log_off
                else _("Disconnected {user} on {host}.")
            )
            report(command_id, Outcome(text.format(user=who, host=escape(target.name))))
            self._tool.check_target(target, users=True, report=None)

        def failed(error: BaseException) -> None:
            action = (_("log off {user}") if log_off else _("disconnect {user}")).format(user=who)
            again = lambda: self._do_session_action(command_id, target, report, session)  # noqa: E731
            self._fail(report, command_id, action, target, error, again)

        self._start_as(target, act, done, failed, record=Recorded(command_id, (person(session),)))

    def _drives(self, target: HostTarget, report: Report) -> None:
        from capypanel.ui.hosts_tool.drive_windows import DrivesDialog

        run_modal(DrivesDialog(self._window(), self, target))

    def _power(self, target: HostTarget, report: Report, *, restart: bool) -> None:
        def ask(found: Sequence[Session] | None, error: BaseException | None) -> None:
            dialog = windows.PowerDialog(self._window(), target.name, found, restart=restart)
            if run_modal(dialog) == QDialog.DialogCode.Accepted:
                people = [s for s in found or () if s.state == "active"]
                self._shut_down(target, report, restart, dialog.delay(), dialog.message(), people)

        self.with_sessions(target, ask)

    def _shut_down(
        self,
        target: HostTarget,
        report: Report,
        restart: bool,
        delay: int,
        message: str,
        people: Sequence[Session],
    ) -> None:
        command_id = "restart" if restart else "shut-down"
        call = power.restart if restart else power.shut_down
        asked = datetime.now(UTC)

        def act(account: Account | None) -> None:
            call(target.address, delay, message, account)

        def done(_value: object) -> None:
            at = asked + timedelta(seconds=delay)
            host = escape(target.name)
            clock = check_texts.clock_text(at)
            if delay:
                text = (_("{host} restarts at {when}.") if restart
                        else _("{host} shuts down at {when}."))  # fmt: skip
                text = text.format(host=host, when=clock)
            else:
                text = (_("{host} is restarting.") if restart
                        else _("{host} is shutting down.")).format(host=host)  # fmt: skip
            report(command_id, Outcome(text))
            told = [person(p) for p in people] if message else []
            self._tool.power_started(target, restart=restart, at=at, asked=asked, told=told)

        def failed(error: BaseException) -> None:
            if isinstance(error, RemoteError) and power.already_pending(error):
                error = RemoteError(Reason.OTHER, error.code)
                text = _("Couldn't {action} on {host}: a restart or shutdown is already on its "
                         "way. Cancel it first.")  # fmt: skip
                action = _("restart it") if restart else _("shut it down")
                report(command_id, Outcome(text.format(action=action, host=escape(target.name)),
                                           error))  # fmt: skip
                return
            action = _("restart it") if restart else _("shut it down")
            again = lambda: self._shut_down(target, report, restart, delay, message, people)  # noqa: E731
            self._fail(report, command_id, action, target, error, again)

        minutes = -(-delay // 60)
        self._start_as(target, act, done, failed, record=Recorded(command_id, delay=minutes))

    def _wake(self, target: HostTarget, report: Report) -> None:
        host = escape(target.name)
        card = self._tool.wake_card(target.key)
        if card is None:
            text = _("No MAC address is known for {host}: read its PC facts once while it's on.")
            report("wake", Outcome(text.format(host=host), LookupError(target.name)))
            return
        try:
            wake.send(*card)
        except OSError as e:
            self._tool.record([self._tool.history_line(target, Recorded("wake"), None, e)])
            text = _("The wake signal for {host} couldn't be sent: {error}")
            report("wake", Outcome(text.format(host=host, error=escape(str(e))), e))
            return
        self._tool.record([self._tool.history_line(target, Recorded("wake"), None)])
        self._tool.wake_sent(target)
        when = check_texts.clock_text(datetime.now(UTC))
        text = _("Wake sent to {host} at {when}. CapyPanel says when it answers.")
        report("wake", Outcome(text.format(host=host, when=when)))

    def _cancel_restart(self, target: HostTarget, report: Report) -> None:
        def act(account: Account | None) -> bool:
            return power.cancel(target.address, account)

        def done(cancelled: bool) -> None:
            host = escape(target.name)
            text = (_("The restart or shutdown of {host} is cancelled.") if cancelled
                    else _("Nothing was waiting to restart or shut down {host}."))  # fmt: skip
            report("cancel-restart", Outcome(text.format(host=host)))
            self._tool.power_cancelled(target)

        def failed(error: BaseException) -> None:
            again = lambda: self._cancel_restart(target, report)  # noqa: E731
            self._fail(report, "cancel-restart", _("cancel the restart"), target, error, again)

        record = Recorded("cancel-restart", kept=bool)
        self._start_as(target, act, done, failed, record=record)

    def _printers(self, target: HostTarget, report: Report) -> None:
        dialog = windows.PrintersDialog(self._window(), self, target, report)
        run_modal(dialog)

    def _spooler(self, target: HostTarget, report: Report) -> None:
        if windows.ask_spooler(self._window(), target.name):
            self.restart_spooler(target, report)

    def restart_spooler(
        self, target: HostTarget, report: Report, then: Callable[[], None] | None = None
    ) -> None:
        def act(account: Account | None) -> None:
            services.restart_service(target.address, services.SPOOLER, account)

        def done(_value: object) -> None:
            text = _("Print Spooler restarted on {host}.").format(host=escape(target.name))
            report("spooler", Outcome(text))
            if then is not None:
                then()

        def failed(error: BaseException) -> None:
            if isinstance(error, services.NotStopped) and error.state == "stopping":
                text = _(
                    "The Print Spooler on {host} is still stopping after {seconds} seconds, so it "
                    "wasn't started again. Try again in a minute."
                ).format(host=escape(target.name), seconds=f"{services.STOP_TIMEOUT:.0f}")
                report("spooler", Outcome(text, error))
                return
            if isinstance(error, RemoteError) and error.code == services.DISABLED:
                text = _("The Print Spooler on {host} is disabled, so it was left as it is: "
                         "Windows wouldn't start it again.")  # fmt: skip
                report("spooler", Outcome(text.format(host=escape(target.name)), error))
                return
            if isinstance(error, services.NotStartedAgain):
                report("spooler", Outcome(spooler_stayed_stopped(target.name, error), error))
                return
            again = lambda: self.restart_spooler(target, report, then)  # noqa: E731
            action = _("restart the Print Spooler")
            self._fail(report, "spooler", action, target, error, again)

        self._start_as(target, act, done, failed, record=Recorded("spooler"))

    def _services(self, target: HostTarget, report: Report) -> None:
        from capypanel.ui.hosts_tool.services_window import ServicesDialog

        vnc = self._tool.connects_by_vnc(target)
        dialog = ServicesDialog(self._window(), self, target, report, vnc=vnc, pinning=self._tool)
        run_modal(dialog)

    def restart_service(
        self,
        target: HostTarget,
        report: Report,
        name: str,
        display: str,
        *,
        then: Callable[[bool], None],
        parent: QWidget | None = None,
    ) -> None:
        from capypanel.ui.hosts_tool.services_window import ask_restart_service

        service, host = bold(display), escape(target.name)
        action = _("restart {service}").format(service=service)

        def again() -> None:
            self.restart_service(target, report, name, display, then=then, parent=parent)

        def read(account: Account | None) -> tuple[services.Dependent, ...]:
            return services.running_dependents(target.address, name, account)

        def ask(found: tuple[services.Dependent, ...]) -> None:
            names = [dependent.display for dependent in found]
            vnc = services.is_vnc(name, display)
            asked = ask_restart_service(parent or self._window(), target.name, display, names,
                                        vnc=vnc)  # fmt: skip
            if not asked or not self._start_as(target, act, done, failed, record=record):
                then(False)

        def act(account: Account | None) -> None:
            services.restart_service(target.address, name, account, dependents=True)

        def done(_value: object) -> None:
            text = _("{service} restarted on {host}.").format(service=service, host=host)
            report("restart-service", Outcome(text))
            then(True)

        def failed(error: BaseException) -> None:
            if isinstance(error, services.NotStopped) and error.state == "stopping":
                text = _(
                    "{service} on {host} is still stopping after {seconds} seconds, so it wasn't "
                    "started again. Try again in a minute."
                ).format(service=service, host=host, seconds=f"{services.STOP_TIMEOUT:.0f}")
                report("restart-service", Outcome(text, error))
            elif isinstance(error, services.NotStartedAgain) and error.restarted:
                names = ", ".join(escape(d.display) for d in error.dependents)
                text = ngettext(
                    "{service} restarted on {host}, but {names} didn't start again: {reason}",
                    "{service} restarted on {host}, but {names} didn't start again: {reason}",
                    len(error.dependents),
                ).format(service=service, host=host, names=names,
                         reason=escape(reason_text(error.error, target.name)))  # fmt: skip
                report("restart-service", Outcome(text, error.error))
            elif isinstance(error, services.NotStartedAgain):
                text = stayed_stopped(display, target.name, error)
                report("restart-service", Outcome(text, error.error))
            elif isinstance(error, RemoteError) and error.code == services.DISABLED:
                text = _("{service} on {host} is disabled, so it was left as it is: Windows "
                         "wouldn't start it again.").format(service=service, host=host)  # fmt: skip
                report("restart-service", Outcome(text, error))
            else:
                cause = error.error if isinstance(error, services.NotStartedAgain) else error
                self._fail(report, "restart-service", action, target, cause, again)
            then(True)

        def unread(error: BaseException) -> None:
            self._fail(report, "restart-service", action, target, error, again)
            then(False)

        record = Recorded("service-restart", service=display)
        if not self._start_as(target, read, ask, unread):
            then(False)

    def start_service(
        self,
        target: HostTarget,
        report: Report,
        name: str,
        display: str,
        *,
        then: Callable[[bool], None],
        parent: QWidget | None = None,
    ) -> None:
        from capypanel.ui.hosts_tool.services_window import ask_start_service

        service, host = bold(display), escape(target.name)

        def act(account: Account | None) -> None:
            services.start_service(target.address, name, account)

        def done(_value: object) -> None:
            text = _("{service} started on {host}.").format(service=service, host=host)
            report("restart-service", Outcome(text))
            then(True)

        def failed(error: BaseException) -> None:
            if isinstance(error, RemoteError) and error.code == services.DISABLED:
                text = _("{service} on {host} is disabled, so it wasn't started.")
                report("restart-service", Outcome(text.format(service=service, host=host), error))
            else:
                again = lambda: self.start_service(  # noqa: E731
                    target, report, name, display, then=then, parent=parent
                )
                action = _("start {service}").format(service=service)
                self._fail(report, "restart-service", action, target, error, again)
            then(True)

        if not ask_start_service(parent or self._window(), target.name, display):
            then(False)
            return
        record = Recorded("service-start", service=display)
        if not self._start_as(target, act, done, failed, record=record):
            then(False)

    def call(
        self,
        work: Callable[[Account | None], Any],
        done: Callable[[Any], None],
        failed: Callable[[BaseException], None],
        target: HostTarget | None = None,
    ) -> None:
        if target is None:
            self._start(lambda: work(None), done, failed)
        else:
            self._start_as(target, work, done, failed)

    def read_facts(self, target: HostTarget, *, report: Report | None = None) -> None:
        go, account = self._tool.accounts.account_for(
            target, self._window() if report is not None else None
        )
        if not go:
            return
        self._tool.facts_reading(target)
        self.facts_changed.emit(target.key)
        from capypanel.core.remote import inventory

        def quick() -> tuple[Any, Any]:
            return (inventory.disk_space(target.address, account),
                    inventory.last_restart(target.address, account))  # fmt: skip

        def slow() -> Any:
            return inventory.pc_facts(target.address, account)

        def quick_done(found: tuple[Any, Any]) -> None:
            self._tool.keep_facts(target, quick=found)
            self.facts_changed.emit(target.key)
            self._start(slow, slow_done, slow_failed)

        def quick_failed(error: BaseException) -> None:
            windows.log_failed("Disk space and last restart", target.name, error)
            self._tool.keep_facts(target, quick_error=error)
            self.facts_changed.emit(target.key)
            if isinstance(error, RemoteError) and error.reason is Reason.UNREACHABLE:
                self._tool.keep_facts(target, slow_error=error)
                self._facts_failed(target, error, report)
                return
            self._start(slow, slow_done, slow_failed)

        def slow_done(found: Any) -> None:
            self._tool.keep_facts(target, slow=found)
            self.facts_changed.emit(target.key)

        def slow_failed(error: BaseException) -> None:
            windows.log_failed("PC facts", target.name, error)
            self._tool.keep_facts(target, slow_error=error)
            self.facts_changed.emit(target.key)
            self._facts_failed(target, error, report)

        def probed(found: Found) -> None:
            self._tool.keep_status(target.key, found)
            if found.status is Status.ONLINE:
                self._start(quick, quick_done, quick_failed)
                return
            gone = RemoteError(Reason.UNREACHABLE)
            self._tool.keep_facts(target, quick_error=gone, slow_error=gone)
            self.facts_changed.emit(target.key)
            self._facts_failed(target, gone, report)

        def unprobed(error: BaseException) -> None:
            windows.log_failed("Status", target.name, error)
            self._start(quick, quick_done, quick_failed)

        wanted = self._tool.status_check()
        self._start(lambda: checks.run(target.address, wanted), probed, unprobed)

    def read_light_facts(self, target: HostTarget) -> None:
        from capypanel.core.remote import inventory

        def read(account: Account | None) -> tuple[Any, Any]:
            return (inventory.disk_space(target.address, account),
                    inventory.last_restart(target.address, account))  # fmt: skip

        def done(found: tuple[Any, Any]) -> None:
            self._tool.keep_light_facts(target, found)
            self.facts_changed.emit(target.key)

        self._start_as(target, read, done, lambda _error: None, ask=False)

    def _facts_failed(
        self, target: HostTarget, error: BaseException, report: Report | None
    ) -> None:
        if report is not None:
            again = lambda: self.read_facts(target, report=report)  # noqa: E731
            self._fail(report, "facts", _("read the PC facts"), target, error, again)

    def _programs(self, target: HostTarget, report: Report) -> None:
        dialog = windows.ProgramsDialog(self._window(), self, target, self._tool.csv_folder)
        run_modal(dialog)


def sender() -> str:
    try:
        return getpass.getuser()
    except (OSError, KeyError):
        return "IT"
