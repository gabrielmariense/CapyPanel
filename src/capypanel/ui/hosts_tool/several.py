import logging
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import shiboken6
from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from capypanel.core.hosts import several
from capypanel.core.hosts.facts_store import KeptFacts
from capypanel.core.hosts.several import ThisPc
from capypanel.core.i18n import _, ngettext
from capypanel.core.remote import identity, power, services, sessions
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.batch import Batch
from capypanel.core.remote.identity import Seen, Verdict
from capypanel.core.remote.sessions import Session
from capypanel.ui import checks as check_texts
from capypanel.ui import spacing
from capypanel.ui.dialogs import quiet_default
from capypanel.ui.hosts_tool.command_windows import (
    DELAYS,
    MAX_MESSAGE,
    delay_text,
    risky_button,
    where_text,
)
from capypanel.ui.hosts_tool.runner import HostTarget, reason_text
from capypanel.ui.notes import hint
from capypanel.ui.tables import fit_menu

if TYPE_CHECKING:
    from capypanel.ui.hosts_tool.tool import HostsTool

log = logging.getLogger(__name__)
KEY = Qt.ItemDataRole.UserRole
HOST, PEOPLE, CHECK, RESULT = range(4)
NAMED_GROUPS = 3


@dataclass(frozen=True)
class HostRead:
    seen: Seen
    found: list[Session] | None = None
    error: BaseException | None = None


@dataclass(frozen=True)
class Row:
    key: str
    target: HostTarget
    person: Session | None = None


def refused(_value: object, error: BaseException | None) -> bool:
    if isinstance(_value, HostRead):
        error = _value.error
    return isinstance(error, RemoteError) and error.reason is Reason.REJECTED


def proven(value: object, error: BaseException | None) -> bool:
    if isinstance(value, HostRead):
        return value.found is not None
    return error is None


class Work(QObject):
    one = Signal(str, object, object)
    finished = Signal()

    def __init__(
        self,
        parts: Sequence[tuple[Account | None, Sequence[str]]],
        work: Callable[[str, Account | None], object],
    ) -> None:
        super().__init__()
        self._parts = [(account, list(keys)) for account, keys in parts]
        self._work = work
        self._batches: list[Batch[str, object]] = []
        self._stop = threading.Event()
        self.halted = False

    def start(self) -> None:
        threading.Thread(target=self._run, name="several-hosts", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        for batch in list(self._batches):
            batch.stop()

    def _run(self) -> None:
        try:
            for account, keys in self._parts:
                if self._stop.is_set():
                    break
                typed = account is not None
                batch = Batch(
                    keys,
                    lambda key, a=account: self._work(key, a),
                    self._report,
                    halts=refused if typed else lambda _r, _e: False,
                    proves=proven if typed else None,
                )
                self._batches.append(batch)
                batch.run()
                self.halted = self.halted or batch.halted
        finally:
            self.finished.emit()

    def _report(self, key: str, value: object, error: Exception | None) -> None:
        self.one.emit(key, value, error)


def by_account(
    keys: Sequence[str], account_of: Callable[[str], Account | None]
) -> list[tuple[Account | None, list[str]]]:
    parts: dict[str, tuple[Account | None, list[str]]] = {}
    for key in keys:
        account = account_of(key)
        name = account.user.casefold() if account is not None else ""
        parts.setdefault(name, (account, []))[1].append(key)
    return list(parts.values())


def where_line(count: int, groups: Sequence[str]) -> str:
    hosts = ngettext("{n} host", "{n} hosts", count).format(n=count)
    if not groups:
        return hosts
    places = ngettext("{n} group", "{n} groups", len(groups)).format(n=len(groups))
    if len(groups) > NAMED_GROUPS:
        return _("{hosts} in {groups}").format(hosts=hosts, groups=places)
    return _("{hosts} in {groups}: {names}").format(
        hosts=hosts, groups=places, names=", ".join(groups)
    )


class NoEnter(QObject):
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            return event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        return False


class SeveralDialog(QDialog):
    def __init__(
        self,
        parent: QWidget | None,
        tool: "HostsTool",
        command_id: str,
        targets: Sequence[HostTarget],
        *,
        accounts: Mapping[str, Account | None],
        kept: Mapping[str, KeptFacts],
        groups: Sequence[str] = (),
        hidden: int = 0,
        this_pc: ThisPc | None = None,
    ) -> None:
        super().__init__(parent)
        self.tool, self.command_id = tool, command_id
        self.targets = {t.key: t for t in targets}
        self._order = [t.key for t in targets]
        self._accounts = dict(accounts)
        self._kept = dict(kept)
        self._groups, self._hidden = list(groups), hidden
        self._this_pc = this_pc or ThisPc.read()
        self.reads: dict[str, HostRead] = {}
        self._ticks: dict[str, bool] = {}
        self.results: dict[str, tuple[str, bool]] = {}
        self._names: dict[str, tuple[str, str]] = {}
        self._ran: list[str] = []
        self._reading: Work | None = None
        self._running: Work | None = None
        self._asked = datetime.now(UTC)
        self._fill_rows: list[Row] = []

        self.setWindowTitle(self._title())
        self.lines = hint()
        self.table = QTreeWidget()
        self.table.setObjectName("grid")
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setHeaderLabels([_("Host"), _("Signed in"), _("Same PC"), _("Result")])
        self.table.setColumnWidth(HOST, 150)
        self.table.setColumnWidth(PEOPLE, 210)
        self.table.setColumnWidth(CHECK, 200)
        fit_menu(self.table)
        self.table.itemChanged.connect(self._ticked)
        self.table.currentItemChanged.connect(lambda *_a: self._update())

        self.when = QComboBox()
        self.box = QPlainTextEdit()
        self.box.setTabChangesFocus(True)
        self.box.setFixedHeight(56)
        self._typed_message = False
        options = QFormLayout()
        if command_id in ("restart", "shut-down"):
            for delay in DELAYS:
                self.when.addItem(delay_text(delay), delay)
            self.when.setCurrentIndex(DELAYS.index(several.SEVERAL_DELAY))
            when_label, message_label = QLabel(_("&When:")), QLabel(_("&Message to them:"))
            when_label.setBuddy(self.when)
            message_label.setBuddy(self.box)
            options.addRow(when_label, self.when)
            options.addRow(message_label, self.box)
            self.when.currentIndexChanged.connect(self._delay_changed)
            self.box.textChanged.connect(self._message_edited)
        self.note = hint()
        self.typed_label = QLabel()
        self.typed = QLineEdit()
        self.typed.setMaximumWidth(80)
        self.typed.installEventFilter(NoEnter(self.typed))
        self.typed_label.setBuddy(self.typed)
        self.typed.textChanged.connect(lambda _t: self._update())
        typed_row = QHBoxLayout()
        typed_row.addWidget(self.typed_label)
        typed_row.addWidget(self.typed)
        typed_row.addStretch(1)

        self.same = QPushButton(_("It's the same &PC"))
        self.same.setAutoDefault(False)
        self.same.clicked.connect(self._same_pc)
        self.copy = QPushButton(_("&Copy"))
        self.copy.setAutoDefault(False)
        self.copy.clicked.connect(self._copy)
        self.again = QPushButton(_("&Try again"))
        self.again.setAutoDefault(False)
        self.again.clicked.connect(self._try_again)
        self.action = risky_button("")
        self.action.setAutoDefault(True)
        self.action.clicked.connect(self.go)
        self.cancel = QPushButton(_("Cancel"))
        quiet_default(self.cancel)
        self.cancel.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addWidget(self.same)
        buttons.addStretch(1)
        for button in (self.copy, self.again, self.action, self.cancel):
            buttons.addWidget(button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(spacing.WINDOW, spacing.WINDOW, spacing.WINDOW, spacing.WINDOW)
        layout.setSpacing(8)
        layout.addWidget(self.lines)
        layout.addWidget(self.table, 1)
        layout.addLayout(options)
        layout.addWidget(self.note)
        layout.addLayout(typed_row)
        layout.addLayout(buttons)
        self.copy.hide()
        self.again.hide()
        self._delay_changed()
        self.resize(820, 520)
        self._fill()
        self.cancel.setFocus()
        self._read()

    def _title(self) -> str:
        return {
            "restart": _("Restart hosts"),
            "shut-down": _("Shut down hosts"),
            "cancel-restart": _("Cancel pending restarts"),
            "log-off": _("Log off"),
            "spooler": _("Restart Print Spooler"),
        }[self.command_id]

    def delay(self) -> int:
        data = self.when.currentData()
        return int(data) if data is not None else 0

    def message(self) -> str:
        return self.box.toPlainText().strip()[:MAX_MESSAGE] if self.delay() else ""

    def _restarts(self) -> bool:
        return self.command_id == "restart"

    def _delay_changed(self) -> None:
        if self.command_id not in ("restart", "shut-down"):
            self._update()
            return
        delay = self.delay()
        self.box.setEnabled(delay > 0)
        self.box.blockSignals(True)
        if not delay:
            self.box.clear()
            self._typed_message = False
        elif not self._typed_message:
            minutes = delay // 60
            text = (ngettext("This PC restarts in {n} minute. Please save your work.",
                             "This PC restarts in {n} minutes. Please save your work.", minutes)
                    if self._restarts()
                    else ngettext("This PC shuts down in {n} minute. Please save your work.",
                                  "This PC shuts down in {n} minutes. Please save your work.",
                                  minutes))  # fmt: skip
            self.box.setPlainText(text.format(n=minutes))
        self.box.blockSignals(False)
        self._update()

    def _message_edited(self) -> None:
        self._typed_message = self._typed_message or self.box.hasFocus()

    def _read(self, keys: Sequence[str] | None = None) -> None:
        wanted = list(keys) if keys is not None else list(self._order)
        parts = by_account(wanted, self._accounts.get)
        self._reading = Work(parts, self._read_one)
        self._reading.one.connect(self._got_read)
        self._reading.finished.connect(self._reads_finished)
        self._reading.start()

    def _read_one(self, key: str, account: Account | None) -> HostRead:
        target = self.targets[key]
        kept = self._kept.get(key)
        known = kept.name if kept is not None else ""
        also = kept.also if kept is not None else frozenset[str]()
        seen = identity.check(target.address, known, also)
        if seen.verdict is Verdict.OTHER:
            return HostRead(seen)
        try:
            return HostRead(seen, sessions.read_sessions(target.address, account))
        except (RemoteError, OSError, ValueError) as e:
            return HostRead(seen, None, e)

    def _alive(self) -> bool:
        return shiboken6.isValid(self) and shiboken6.isValid(self.table)

    def _got_read(self, key: str, value: object, error: object) -> None:
        if not self._alive():
            return
        if isinstance(value, HostRead):
            read = value
        else:
            read = HostRead(
                Seen(Verdict.UNKNOWN), None, error if isinstance(error, BaseException) else None
            )
        self.reads[key] = read
        target = self.targets[key]
        users_error = read.error if isinstance(read.error, RemoteError) else None
        if read.found is not None or users_error is not None:
            found = tuple(read.found) if read.found is not None else None
            self.tool.keep_users(key, found, users_error)
        if read.seen.verdict is Verdict.SAME and read.seen.name:
            self._names[key] = (target.address, read.seen.name)
        self._fill()

    def _reads_finished(self) -> None:
        if not self._alive():
            return
        self._keep_names()
        self._reading = None
        self._update()

    def _keep_names(self) -> None:
        if self._names:
            self.tool.keep_names(self._names)
            self._names = {}

    def _is_this_pc(self, key: str) -> bool:
        read = self.reads.get(key)
        seen = read.seen.name if read is not None else ""
        return self._this_pc.is_it(self.targets[key].address, seen)

    def _place(self, key: str) -> several.Place:
        read = self.reads.get(key)
        return several.place(
            read.found if read is not None else None,
            read.seen.verdict if read is not None else None,
            this_pc=self._is_this_pc(key),
        )

    def rows(self) -> list[Row]:
        keys = sorted(self._order, key=lambda k: (self._place(k), self._order.index(k)))
        found: list[Row] = []
        for key in keys:
            target, read = self.targets[key], self.reads.get(key)
            if self.command_id == "log-off" and read is not None and read.found:
                for person in check_texts.by_state(read.found):
                    found.append(Row(f"{key}/{person.session_id}", target, person))
            else:
                found.append(Row(key, target))
        return found

    def tickable(self, row: Row) -> bool:
        read = self.reads.get(row.target.key)
        if row.key in self.results:
            return False
        if read is None:
            return self.command_id != "log-off"
        if read.seen.verdict is Verdict.OTHER:
            return False
        if isinstance(read.error, RemoteError) and read.error.reason is Reason.UNREACHABLE:
            return False
        return row.person is not None if self.command_id == "log-off" else True

    def ticked(self) -> list[Row]:
        return [r for r in self._fill_rows if self.tickable(r) and self._ticks.get(r.key, True)]

    def _fill(self) -> None:
        current = self.table.currentItem()
        current_key = current.data(HOST, KEY) if current is not None else None
        self.table.blockSignals(True)
        self.table.clear()
        self._fill_rows = self.rows()
        for row in self._fill_rows:
            item = QTreeWidgetItem([
                row.target.name, self._people_text(row), self._check_text(row),
                self.results.get(row.key, ("", False))[0],
            ])  # fmt: skip
            item.setData(HOST, KEY, row.key)
            for column in (PEOPLE, CHECK, RESULT):
                item.setToolTip(column, item.text(column))
            flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if self.tickable(row) and self._running is None:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
            item.setFlags(flags)
            checked = self.tickable(row) and self._ticks.get(row.key, True)
            item.setCheckState(HOST, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.table.addTopLevelItem(item)
            if row.key == current_key:
                self.table.setCurrentItem(item)
        self.table.blockSignals(False)
        self._update()

    def _people_text(self, row: Row) -> str:
        if row.person is not None:
            return f"{check_texts.user_name(row.person)} ({where_text(row.person)})"
        read = self.reads.get(row.target.key)
        if read is None or read.seen.verdict is Verdict.OTHER:
            return ""
        if read.error is not None:
            if isinstance(read.error, RemoteError):
                return check_texts.users_text(None, read.error)
            return _("Couldn't read")
        people = check_texts.by_state(read.found or [])
        if not people:
            return _("No one")
        return "; ".join(f"{check_texts.user_name(s)} ({where_text(s)})" for s in people)

    def _check_text(self, row: Row) -> str:
        read = self.reads.get(row.target.key)
        if read is None:
            return _("Reading…")
        host, seen = row.target.name, read.seen
        if seen.verdict is Verdict.UNKNOWN:
            return _("Couldn't confirm it's {host}: the network didn't let CapyPanel read its "
                     "name.").format(host=host)  # fmt: skip
        if seen.verdict is Verdict.OTHER:
            return _("{host}'s address answers as {name}").format(host=host, name=seen.name)
        kept = self._kept.get(row.target.key)
        if identity.is_ip(row.target.address) and not (kept and kept.name):
            return _("Answers as {name}").format(name=seen.name)
        return _("Confirmed")

    def _ticked(self, item: QTreeWidgetItem, column: int) -> None:
        if column == HOST:
            self._ticks[item.data(HOST, KEY)] = item.checkState(HOST) == Qt.CheckState.Checked
            self._update()

    def _current_row(self) -> Row | None:
        item = self.table.currentItem()
        key = item.data(HOST, KEY) if item is not None else None
        return next((r for r in self._fill_rows if r.key == key), None)

    def count(self) -> int:
        return len(self.ticked())

    def _update(self) -> None:
        if not self._alive():
            return
        n = self.count()
        reading = sum(1 for key in self._order if key not in self.reads)
        lines = [where_line(len(self._order), self._groups)]
        if self._hidden:
            lines.append(ngettext(
                "{n} selected host is hidden by the search or a closed group, and is left out.",
                "{n} selected hosts are hidden by the search or a closed group, and are left out.",
                self._hidden).format(n=self._hidden))  # fmt: skip
        other = sum(1 for r in self.reads.values() if r.seen.verdict is Verdict.OTHER)
        if other:
            lines.append(ngettext("{n} host answers under another name and is left out.",
                                  "{n} hosts answer under another name and are left out.",
                                  other).format(n=other))  # fmt: skip
        unknown = sum(1 for row in self._fill_rows if row.person is None and self.tickable(row)
                      and (read := self.reads.get(row.key)) is not None
                      and read.seen.verdict is Verdict.UNKNOWN)  # fmt: skip
        if unknown:
            text = ngettext("{n} host couldn't be confirmed.", "{n} hosts couldn't be confirmed.",
                            unknown)  # fmt: skip
            lines.append(text.format(n=unknown))
        if any(self._is_this_pc(key) for key in self._order):
            lines.append(_("This PC: it goes last."))
        if reading and self._reading is not None:
            lines.append(ngettext("Still reading {n} host…", "Still reading {n} hosts…",
                                  reading).format(n=reading))  # fmt: skip
        if self._ran:
            lines.append(self._summary())
        self.lines.setText("\n".join(lines))

        typed = not self._ran and several.needs_typed_number(self.command_id, n, self.delay())
        self.note.setVisible(not typed and not self._ran)
        self.note.setText(self._note_text())
        self.typed_label.setVisible(typed)
        self.typed.setVisible(typed)
        self.typed_label.setText(_("&Type {n} to confirm. Nothing can take this back.").format(n=n))
        matches = not typed or self.typed.text().strip() == str(n)
        self.action.setText(self._action_text(n))
        self.action.setEnabled(n > 0 and matches and self._running is None)
        self.action.setVisible(not self._ran)
        row = self._current_row()
        read = self.reads.get(row.target.key) if row is not None else None
        self.same.setVisible(not self._ran)
        self.same.setEnabled(read is not None and read.seen.verdict is Verdict.OTHER)

    def _note_text(self) -> str:
        if self.command_id in ("restart", "shut-down"):
            if self.delay():
                return _("Windows shows the message with a countdown. You can cancel until then.")
            if self._restarts():
                return _("Now restarts them at once, with no warning on their screens. Pick a "
                         "delay to send them a message first.")  # fmt: skip
            return _("Now shuts them down at once, with no warning on their screens. Pick a "
                     "delay to send them a message first.")  # fmt: skip
        if self.command_id == "log-off":
            return _("A log off can't wait: work they haven't saved is lost.")
        if self.command_id == "spooler":
            return _("Every printer on these PCs stops for a few seconds. Documents waiting in "
                     "the queues stay and print once it's back.")  # fmt: skip
        return _("A PC with nothing waiting is left as it is.")

    def _action_text(self, n: int) -> str:
        now = self.delay() == 0
        if self.command_id == "restart":
            text = (ngettext("&Restart {n} host now", "&Restart {n} hosts now", n) if now
                    else ngettext("&Restart {n} host", "&Restart {n} hosts", n))  # fmt: skip
        elif self.command_id == "shut-down":
            text = (ngettext("&Shut down {n} host now", "&Shut down {n} hosts now", n) if now
                    else ngettext("&Shut down {n} host", "&Shut down {n} hosts", n))  # fmt: skip
        elif self.command_id == "cancel-restart":
            text = ngettext("Cancel the &pending restart on {n} host",
                            "Cancel the &pending restart on {n} hosts", n)  # fmt: skip
        elif self.command_id == "log-off":
            text = ngettext("&Log off {n} person", "&Log off {n} people", n)
        else:
            text = ngettext("&Restart Print Spooler on {n} host",
                            "&Restart Print Spooler on {n} hosts", n)  # fmt: skip
        return text.format(n=n)

    def _same_pc(self) -> None:
        row = self._current_row()
        read = self.reads.get(row.target.key) if row is not None else None
        if row is None or read is None or read.seen.verdict is not Verdict.OTHER:
            return
        target = row.target
        self.tool.keep_second_name(target, read.seen.name)
        kept = self._kept.get(target.key) or KeptFacts(target.address)
        self._kept[target.key] = KeptFacts(
            kept.address, kept.quick_at, kept.space, kept.restarted, kept.pc_at, kept.pc,
            kept.name_at, kept.name, kept.also | {read.seen.name},
        )  # fmt: skip
        self.reads.pop(target.key, None)
        self._ticks[target.key] = True
        self._fill()
        self._read([target.key])

    def go(self) -> None:
        if not self.action.isEnabled() or self._running is not None:
            return
        rows = self.ticked()
        unread = [r for r in rows if r.target.key not in self.reads]
        for row in unread:
            self.results[row.key] = (_("Skipped: not read in time"), False)
        if self._reading is not None:
            self._reading.stop()
        self._keep_names()
        self._start([r for r in rows if r.target.key in self.reads])

    def _start(self, rows: Sequence[Row]) -> None:
        if not rows:
            self._fill()
            return
        self._asked = datetime.now(UTC)
        self._by_key = {r.key: r for r in rows}
        mine = [r.key for r in rows if self._is_this_pc(r.target.key)]
        others = [r.key for r in rows if r.key not in mine]
        account_of = lambda key: self._accounts.get(self._by_key[key].target.key)  # noqa: E731
        parts = by_account(others, account_of) + by_account(mine, account_of)
        self._ran = list(dict.fromkeys([*self._ran, *(r.key for r in rows)]))
        self._running = Work(parts, self._do)
        self._running.one.connect(self._got_result)
        self._running.finished.connect(self._run_finished)
        self.cancel.setText(_("Close"))
        self._fill()
        self._running.start()

    def _do(self, key: str, account: Account | None) -> object:
        row = self._by_key[key]
        address = row.target.address
        if self.command_id == "restart":
            power.restart(address, self.delay(), self.message(), account)
        elif self.command_id == "shut-down":
            power.shut_down(address, self.delay(), self.message(), account)
        elif self.command_id == "cancel-restart":
            return power.cancel(address, account)
        elif self.command_id == "log-off":
            assert row.person is not None
            sessions.log_off(address, row.person.session_id, account)
        else:
            services.restart_service(address, services.SPOOLER, account)
        return None

    def _got_result(self, key: str, value: object, error: object) -> None:
        if not self._alive():
            return
        row = self._by_key[key]
        if isinstance(error, BaseException):
            self.results[key] = (self._failed_text(row, error), True)
        else:
            self.results[key] = (self._done_text(row, value), False)
            self._tell_tool(row, value)
        self._fill()

    def _done_text(self, row: Row, value: object) -> str:
        host = row.target.name
        if self.command_id in ("restart", "shut-down"):
            restart = self._restarts()
            if self.delay():
                at = check_texts.clock_text(self._asked + timedelta(seconds=self.delay()))
                text = (
                    _("{host} restarts at {when}.")
                    if restart
                    else _("{host} shuts down at {when}.")
                )
                return text.format(host=host, when=at)
            text = _("{host} is restarting.") if restart else _("{host} is shutting down.")
            return text.format(host=host)
        if self.command_id == "cancel-restart":
            text = (_("The restart or shutdown of {host} is cancelled.") if value
                    else _("Nothing was waiting to restart or shut down {host}."))  # fmt: skip
            return text.format(host=host)
        if self.command_id == "log-off":
            assert row.person is not None
            return _("Logged off {user} on {host}.").format(user=row.person.user, host=host)
        return _("Print Spooler restarted on {host}.").format(host=host)

    def _failed_text(self, row: Row, error: BaseException) -> str:
        if isinstance(error, RemoteError) and power.already_pending(error):
            return _("A restart or shutdown is already on its way. Cancel it first.")
        if isinstance(error, services.NotStopped) and error.state == "stopping":
            return _("The Print Spooler is still stopping after {seconds} seconds, so it wasn't "
                     "started again. Try again in a minute.").format(
                         seconds=f"{services.STOP_TIMEOUT:.0f}")  # fmt: skip
        reason = reason_text(error, row.target.name)
        return _("Failed: {reason}").format(reason=reason[:1].upper() + reason[1:])

    def _tell_tool(self, row: Row, value: object) -> None:
        target = row.target
        if self.command_id in ("restart", "shut-down"):
            read = self.reads.get(target.key)
            people = [s.user for s in (read.found if read and read.found else [])
                      if s.state == "active"]  # fmt: skip
            at = self._asked + timedelta(seconds=self.delay())
            told = people if self.message() else []
            self.tool.power_started(target, restart=self._restarts(), at=at, asked=self._asked,
                                    told=told)  # fmt: skip
        elif self.command_id == "cancel-restart" and value:
            self.tool.power_cancelled(target)
        elif self.command_id == "log-off":
            self.tool.check_target(target, status=False, users=True, report=None)

    def _run_finished(self) -> None:
        if not self._alive() or self._running is None:
            return
        halted = self._running.halted
        for key in self._by_key:
            if key not in self.results:
                text = (_("Not run: the account was turned down on another host, so it wasn't "
                          "tried again.") if halted else _("Not run."))  # fmt: skip
                self.results[key] = (text, True)
        self._running = None
        self.copy.show()
        self.again.setVisible(any(failed for _t, failed in self.results.values()))
        self._fill()

    def _summary(self) -> str:
        done = sum(1 for key in self._ran if key in self.results and not self.results[key][1])
        failed = sum(1 for key in self._ran if key in self.results and self.results[key][1])
        if self._running is not None:
            return _("Running on {n} of {total}…").format(n=len(self._ran) - done - failed,
                                                          total=len(self._ran))  # fmt: skip
        text = ngettext("{n} done.", "{n} done.", done).format(n=done)
        if failed:
            text += " " + ngettext("{n} failed.", "{n} failed.", failed).format(n=failed)
        return text

    def _copy(self) -> None:
        lines = [f"{row.target.name}\t{self.results[row.key][0]}"
                 for row in self._fill_rows if row.key in self.results]  # fmt: skip
        QGuiApplication.clipboard().setText("\n".join(lines))

    def _try_again(self) -> None:
        if self._running is not None:
            return
        rows = [r for r in self._fill_rows if self.results.get(r.key, ("", False))[1]]
        for row in rows:
            self.results.pop(row.key, None)
            go, account = self.tool.accounts.account_for(row.target, self)
            if not go:
                return
            self._accounts[row.target.key] = account
        self.again.hide()
        self._start(rows)

    def done(self, result: int) -> None:
        for work in (self._reading, self._running):
            if work is not None:
                work.stop()
        self._keep_names()
        super().done(result)
