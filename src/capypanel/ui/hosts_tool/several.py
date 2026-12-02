import logging
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, ClassVar

import shiboken6
from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent, QPalette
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

from capypanel.core.hosts import commands as host_commands
from capypanel.core.hosts import history, several
from capypanel.core.hosts.facts_store import KeptFacts
from capypanel.core.hosts.several import ThisPc
from capypanel.core.i18n import _, ngettext, npgettext, pgettext
from capypanel.core.remote import identity, power, services, sessions, wake
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.batch import Batch
from capypanel.core.remote.identity import Seen, Verdict
from capypanel.core.remote.sessions import Session
from capypanel.ui import checks as check_texts
from capypanel.ui import spacing
from capypanel.ui.checks import AccountDialog
from capypanel.ui.dialogs import quiet_default, run_modal
from capypanel.ui.hosts_tool.command_windows import (
    DELAYS,
    MAX_MESSAGE,
    delay_text,
    risky_button,
    where_text,
)
from capypanel.ui.hosts_tool.runner import (
    RETRY_REASONS,
    HostTarget,
    Recorded,
    person,
    reason_text,
    recipients,
    sender,
    spooler_stayed_stopped,
    stayed_stopped,
)
from capypanel.ui.notes import escape, hint
from capypanel.ui.tables import fit_menu

if TYPE_CHECKING:
    from capypanel.ui.hosts_tool.tool import HostsTool

log = logging.getLogger(__name__)
KEY = Qt.ItemDataRole.UserRole
HOST, PEOPLE, CHECK, RESULT, WAKE = range(5)
NAMED_GROUPS = 3
CHECK_MOST = 240
POWER = ("restart", "shut-down")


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


@dataclass(frozen=True)
class Result:
    text: str
    error: BaseException | None = None
    skipped: str = ""
    value: object = None
    tip: str = ""

    @property
    def done(self) -> bool:
        return self.error is None and not self.skipped


def refused(value: object, error: BaseException | None) -> bool:
    if isinstance(value, HostRead):
        error = value.error
    return isinstance(error, RemoteError) and error.reason is Reason.REJECTED


def proven(value: object, error: BaseException | None) -> bool:
    if isinstance(value, HostRead):
        return value.found is not None
    return error is None


def unanswered(error: BaseException | None) -> bool:
    return isinstance(error, RemoteError) and error.reason is Reason.UNREACHABLE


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
        turned_down: set[str] = set()
        try:
            for account, keys in self._parts:
                if self._stop.is_set():
                    break
                typed = account is not None
                name = account.user.casefold() if account is not None else ""
                if name in turned_down:
                    self.halted = True
                    continue
                batch = Batch(
                    keys,
                    lambda key, a=account: self._work(key, a),
                    self._report,
                    halts=refused if typed else lambda _r, _e: False,
                    proves=proven if typed else None,
                )
                self._batches.append(batch)
                if self._stop.is_set():
                    break
                batch.run()
                if batch.halted:
                    self.halted = True
                    turned_down.add(name)
        finally:
            self.finished.emit()

    def _report(self, key: str, value: object, error: Exception | None) -> None:
        self.one.emit(key, value, error)


class Recorder(QObject):
    """Qt drops a signal's link to a deleted window's methods; this outlives the window, so
    commands already sent when it closes still get their History lines."""

    running: ClassVar[set["Recorder"]] = set()

    def __init__(
        self, got: Callable[[str, object, object], None], finished: Callable[[], None]
    ) -> None:
        super().__init__()
        self._got, self._finished = got, finished
        Recorder.running.add(self)

    def one(self, key: str, value: object, error: object) -> None:
        self._got(key, value, error)

    def done(self) -> None:
        try:
            self._finished()
        finally:
            Recorder.running.discard(self)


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


def people_line(found: Sequence[Session], hosts: int) -> str:
    active = sum(1 for s in found if s.state == "active" and not s.locked)
    locked = sum(1 for s in found if s.state == "active" and s.locked)
    away = sum(1 for s in found if s.state == "disconnected")
    idle = len(found) - active - locked - away
    states = [
        text.format(n=n)
        for n, text in (
            (active, ngettext("{n} active", "{n} active", active)),
            (locked, ngettext("{n} locked", "{n} locked", locked)),
            (away, ngettext("{n} disconnected", "{n} disconnected", away)),
            (idle, ngettext("{n} idle", "{n} idle", idle)),
        )
        if n
    ]
    return _("{people} on {hosts}: {states}.").format(
        people=ngettext("{n} person", "{n} people", len(found)).format(n=len(found)),
        hosts=ngettext("{n} host", "{n} hosts", hosts).format(n=hosts),
        states=", ".join(states),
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
        self.tool, self.command_id, self.doing = tool, command_id, command_id
        self._pin = host_commands.pin_of(command_id)
        self.targets = {t.key: t for t in targets}
        self._order = [t.key for t in targets]
        self._accounts = dict(accounts)
        self._kept = dict(kept)
        self._groups, self._hidden = list(groups), hidden
        self._this_pc = this_pc or ThisPc.read()
        self.reads: dict[str, HostRead] = {}
        self._ticks: dict[str, bool] = {}
        self.results: dict[str, Result] = {}
        self._names: dict[str, tuple[str, str]] = {}
        self._rows_by_key: dict[str, Row] = {}
        self._fill_rows: list[Row] = []
        self.run_keys: list[str] = []
        self._ran = False
        self._run = ""
        self._reading: Work | None = None
        self._running: Work | None = None
        self._asked = datetime.now(UTC)
        self._sent_delay = 0
        self._text = ""

        self.setWindowTitle(self._title())
        self.where = QLabel()
        self.where.setWordWrap(True)
        self.where.setTextFormat(Qt.TextFormat.RichText)
        self.where.linkActivated.connect(lambda _link: self._cancel_sent())
        self.lines = hint()
        self.table = QTreeWidget()
        self.table.setObjectName("grid")
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        headers = [_("Host"), _("Logged on"), _("Same PC"), _("Result")]
        self._local: list[str] = []
        if command_id == "shut-down":
            headers.append(_("Wake later"))
            try:
                self._local = wake.local_subnets()
            except OSError as e:
                log.info("This PC's subnets couldn't be read: %s", e)
        self.table.setHeaderLabels(headers)
        if command_id == "shut-down":
            self.table.header().moveSection(WAKE, RESULT)
        self.table.setColumnWidth(HOST, 150)
        self.table.setColumnWidth(PEOPLE, 210)
        self.table.setColumnHidden(RESULT, True)
        fit_menu(self.table)
        self.table.itemChanged.connect(self._ticked)
        self.table.currentItemChanged.connect(lambda *_a: self._update())

        self.when = QComboBox()
        self.box = QPlainTextEdit()
        self.box.setTabChangesFocus(True)
        self.box.setFixedHeight(56)
        self._typed_message = False
        options = QFormLayout()
        if command_id in POWER:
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
        elif command_id == "message":
            message_label = QLabel(_("&Message:"))
            message_label.setBuddy(self.box)
            self.box.setFixedHeight(72)
            options.addRow(message_label, self.box)
            self.box.textChanged.connect(self._update)
        self.note = hint()
        self.wake_line = hint()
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

        self.same = self._button(_("It's the same &PC"), self._same_pc)
        self.copy = self._button(_("&Copy"), self._copy)
        self.another = self._button(_("Try &another account…"), self._another_account)
        self.again = self._button(_("&Try again"), self._try_again)
        self.stop = self._button(_("Cancel the rest"), self._stop_run)
        self.action = risky_button("")
        self.action.setAutoDefault(True)
        self.action.clicked.connect(self.go)
        self.cancel = QPushButton(_("Cancel"))
        quiet_default(self.cancel)
        self.cancel.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addWidget(self.same)
        buttons.addStretch(1)
        for button in (self.copy, self.another, self.again, self.stop, self.action, self.cancel):
            buttons.addWidget(button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(spacing.WINDOW, spacing.WINDOW, spacing.WINDOW, spacing.WINDOW)
        layout.setSpacing(8)
        layout.addWidget(self.where)
        layout.addWidget(self.lines)
        layout.addWidget(self.table, 1)
        layout.addLayout(options)
        layout.addWidget(self.note)
        layout.addWidget(self.wake_line)
        layout.addLayout(typed_row)
        layout.addLayout(buttons)
        self._delay_changed()
        self.resize(820, 520)
        self._fill()
        (self.box if command_id == "message" else self.cancel).setFocus()
        self._read()

    def _button(self, text: str, slot: Callable[[], None]) -> QPushButton:
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(slot)
        button.hide()
        return button

    def _title(self) -> str:
        if self._pin is not None:
            return _("Restart {service}").format(service=self._pin.display)
        return {
            "restart": _("Restart hosts"),
            "shut-down": _("Shut down hosts"),
            "cancel-restart": _("Cancel pending restarts"),
            "log-off": _("Log off"),
            "spooler": _("Restart Print Spooler"),
            "message": _("Send a message"),
        }[self.command_id]

    def delay(self) -> int:
        data = self.when.currentData()
        return int(data) if data is not None else 0

    def message(self) -> str:
        if self.delay() or self.command_id == "message":
            return self.box.toPlainText().strip()[:MAX_MESSAGE]
        return ""

    def _restarts(self) -> bool:
        return self.command_id == "restart"

    def _delay_changed(self) -> None:
        if self.command_id not in POWER:
            self._update()
            return
        delay = self.delay()
        self.box.setEnabled(delay > 0 and not self._ran)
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
        self._reading = Work(by_account(wanted, self._accounts.get), self._read_one)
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
            failure = error if isinstance(error, BaseException) else None
            read = HostRead(Seen(Verdict.UNKNOWN), None, failure)
        self.reads[key] = read
        users_error = read.error if isinstance(read.error, RemoteError) else None
        if read.found is not None or users_error is not None:
            found = tuple(read.found) if read.found is not None else None
            self.tool.keep_users(key, found, users_error)
        if read.seen.verdict is Verdict.SAME and read.seen.name:
            kept = self._kept.get(key)
            if not (kept and identity.cut_short(read.seen.name, kept.name)):
                self._names[key] = (self.targets[key].address, read.seen.name)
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
        if self._ran:
            return False
        read = self.reads.get(row.target.key)
        if read is None:
            return self.command_id != "log-off"
        if read.seen.verdict is Verdict.OTHER or unanswered(read.error):
            return False
        return row.person is not None if self.command_id == "log-off" else True

    def ticked(self) -> list[Row]:
        return [r for r in self._fill_rows if self.tickable(r) and self._ticks.get(r.key, True)]

    def _fill(self) -> None:
        current = self.table.currentItem()
        current_key = current.data(HOST, KEY) if current is not None else None
        muted = self.table.palette().color(QPalette.ColorRole.PlaceholderText)
        self.table.blockSignals(True)
        self.table.clear()
        self._fill_rows = self.rows()
        self._rows_by_key.update({row.key: row for row in self._fill_rows})
        waiting = _("Waiting…") if self._running is not None else ""
        for row in self._fill_rows:
            result = self.results.get(row.key)
            in_run = row.key in self.run_keys
            item = QTreeWidgetItem([
                row.target.name, self._people_text(row), self._check_text(row),
                result.text if result is not None else waiting if in_run else self._left_text(row),
                *([self._wake_text(row)] if self.command_id == "shut-down" else []),
            ])  # fmt: skip
            item.setData(HOST, KEY, row.key)
            for column in range(PEOPLE, self.table.columnCount()):
                item.setToolTip(column, item.text(column))
            if result is not None and result.tip:
                item.setToolTip(RESULT, result.tip)
            flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if self.tickable(row):
                item.setFlags(flags | Qt.ItemFlag.ItemIsUserCheckable)
                ticked = self._ticks.get(row.key, True)
                state = Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked
                item.setCheckState(HOST, state)
            else:
                item.setFlags(flags)
                item.setData(HOST, Qt.ItemDataRole.CheckStateRole, None)
                if result is None and not in_run:
                    for column in range(self.table.columnCount()):
                        item.setForeground(column, muted)
            self.table.addTopLevelItem(item)
            if row.key == current_key:
                self.table.setCurrentItem(item)
        self.table.blockSignals(False)
        if self.command_id == "shut-down":
            self._fit_check()
        self._update()

    def _left_text(self, row: Row) -> str:
        read = self.reads.get(row.target.key)
        if not self._ran or read is None:
            return ""
        left = read.seen.verdict is Verdict.OTHER or unanswered(read.error)
        return _("Left out") if left else ""

    def _fit_check(self) -> None:
        self.table.resizeColumnToContents(CHECK)
        self.table.setColumnWidth(CHECK, min(self.table.columnWidth(CHECK), CHECK_MOST))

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

    def _wakes(self, row: Row) -> bool | None:
        card = self.tool.wake_card(row.target.key)
        if card is None:
            return None
        return not self._local or wake.reaches(card, row.target.address, self._local)

    def _wake_text(self, row: Row) -> str:
        wakes = self._wakes(row)
        if wakes is None:
            return _("No: MAC not read")
        return _("Yes") if wakes else _("No: another subnet")

    def _wake_line_text(self, n: int) -> str:
        if self.command_id != "shut-down" or self.delay() or self._ran or not n:
            return ""
        woken = sum(1 for row in self.ticked() if self._wakes(row))
        off = ngettext("{n} host turns off now.", "{n} hosts turn off now.", n).format(n=n)
        if n == 1:
            later = _("It can be woken later.") if woken else _("It can't be woken later.")
        elif not woken:
            later = _("None of them can be woken later.")
        else:
            later = ngettext("{n} of them can be woken later.", "{n} of them can be woken later.",
                             woken).format(n=woken)  # fmt: skip
        return f"{off} {later}"

    def _ticked(self, item: QTreeWidgetItem, column: int) -> None:
        if column == HOST:
            self._ticks[item.data(HOST, KEY)] = item.checkState(HOST) == Qt.CheckState.Checked
            self._update()

    def _current_row(self) -> Row | None:
        item = self.table.currentItem()
        key = item.data(HOST, KEY) if item is not None else None
        return self._rows_by_key.get(key) if isinstance(key, str) else None

    def count(self) -> int:
        return len(self.ticked())

    def _others(self) -> int:
        return sum(1 for r in self.reads.values() if r.seen.verdict is Verdict.OTHER)

    def _update(self) -> None:
        if not self._alive():
            return
        n = self.count()
        running = self._running is not None
        self.where.setText(self._where_text())
        self.lines.setText("\n".join(self._lines()))
        self.lines.setVisible(bool(self.lines.text()))

        typed = not self._ran and several.needs_typed_number(self.command_id, n, self.delay())
        self.note.setText(self._note_text())
        self.note.setVisible(not self._ran)
        self.wake_line.setText(self._wake_line_text(n))
        self.wake_line.setVisible(bool(self.wake_line.text()))
        self.typed_label.setVisible(typed)
        self.typed.setVisible(typed)
        typed_text = _("&Type {n} to confirm. Once sent, it can't be stopped.")
        self.typed_label.setText(typed_text.format(n=n))
        matches = not typed or self.typed.text().strip() == str(n)
        written = self.command_id != "message" or bool(self.message())
        self.action.setText(self._action_text(n))
        self.action.setEnabled(n > 0 and matches and written and not running)
        self.action.setVisible(not self._ran)
        self.when.setEnabled(not self._ran)
        open_box = self.delay() > 0 or self.command_id == "message"
        self.box.setEnabled(not self._ran and open_box)

        row = self._current_row()
        read = self.reads.get(row.target.key) if row is not None else None
        self.same.setVisible(not self._ran and self._others() > 0)
        self.same.setEnabled(read is not None and read.seen.verdict is Verdict.OTHER)
        finished = self._ran and not running
        self.stop.setVisible(running)
        self.copy.setVisible(finished)
        self.again.setVisible(finished and bool(self._not_reached()))
        self.another.setVisible(finished and bool(self._refused_rows()))

    def _where_text(self) -> str:
        lines = []
        if self._running is not None:
            done = sum(1 for k in self.run_keys if k in self.results)
            lines.append(escape(_("Running: {n} of {total} done…").format(
                n=done, total=len(self.run_keys))))  # fmt: skip
        elif self._ran:
            lines.append(escape(self._summary()))
            if sent := self._sent_line():
                lines.append(f'{escape(sent)} · <a href="cancel">{escape(_("Cancel"))}</a>')
        lines.append(escape(where_line(len(self._order), self._groups)))
        if self.command_id in ("log-off", "message"):
            hosts = [r for r in self.reads.values() if r.found]
            people = [s for r in hosts for s in r.found or []]
            if people:
                lines.append(escape(people_line(people, len(hosts))))
        return "<br>".join(lines)

    def _lines(self) -> list[str]:
        lines = []
        if self._hidden:
            lines.append(ngettext(
                "{n} selected host is hidden by the search or a closed group, and is left out.",
                "{n} selected hosts are hidden by the search or a closed group, and are left out.",
                self._hidden).format(n=self._hidden))  # fmt: skip
        if (other := self._others()) and not self._ran:
            lines.append(ngettext(
                "{n} host answers under another name and is left out. If it's the same PC, "
                "select it and click It's the same PC.",
                "{n} hosts answer under another name and are left out. If one is the same PC, "
                "select it and click It's the same PC.", other).format(n=other))  # fmt: skip
        unknown = sum(1 for row in self._fill_rows if row.person is None and self.tickable(row)
                      and (read := self.reads.get(row.key)) is not None
                      and read.seen.verdict is Verdict.UNKNOWN)  # fmt: skip
        if unknown:
            text = ngettext("{n} host couldn't be confirmed.", "{n} hosts couldn't be confirmed.",
                            unknown)  # fmt: skip
            lines.append(text.format(n=unknown))
        if any(self._is_this_pc(key) for key in self._order) and not self._ran:
            lines.append(_("This PC: it goes last."))
        reading = sum(1 for key in self._order if key not in self.reads)
        if reading and self._reading is not None:
            lines.append(ngettext("Still reading {n} host…", "Still reading {n} hosts…",
                                  reading).format(n=reading))  # fmt: skip
        return lines

    def _note_text(self) -> str:
        if self.command_id in POWER:
            if self.delay():
                return _("Windows shows the message with a countdown. You can cancel until then.")
            if self._restarts():
                return _("Now restarts them at once, with no warning on their screens. Pick a "
                         "delay to send them a message first.")  # fmt: skip
            return _("Now shuts them down at once, with no warning on their screens. Pick a "
                     "delay to send them a message first.")  # fmt: skip
        if self.command_id == "log-off":
            return _("No delay and no message: work they haven't saved is lost.")
        if self.command_id == "message":
            return _("Everyone logged on and connected gets it, even with the screen locked: "
                     "it stays there until they close it. Anyone disconnected doesn't get it, "
                     "not even when they come back.")  # fmt: skip
        if self._pin is not None:
            lines = [_("It stops for a few seconds on each PC, then starts again. The services "
                       "that depend on it restart with it.")]  # fmt: skip
            if services.is_vnc(self._pin.name, self._pin.display):
                lines.append(_("Anyone connected to these PCs through it loses the connection and "
                               "has to connect again."))  # fmt: skip
            return " ".join(lines)
        if self.command_id == "spooler":
            return _("Every printer on these PCs stops for a few seconds, and on a print server "
                     "everyone printing through it waits too. Documents waiting in the queues "
                     "stay and print once the Print Spooler is back.")  # fmt: skip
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
            text = ngettext("Cancel the pending &restart on {n} host",
                            "Cancel the pending &restart on {n} hosts", n)  # fmt: skip
        elif self.command_id == "log-off":
            text = ngettext("&Log off {n} person", "&Log off {n} people", n)
        elif self.command_id == "message":
            text = ngettext("&Send to {n} host", "&Send to {n} hosts", n)
        elif self._pin is not None:
            text = ngettext("&Restart {service} on {n} host", "&Restart {service} on {n} hosts", n)
            return text.format(service=self._pin.display.replace("&", "&&"), n=n)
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
        for row in rows:
            if row.target.key not in self.reads:
                self.results[row.key] = Result(_("Skipped: not read in time"), skipped="late")
        self._keep_names()
        self._start([r for r in rows if r.target.key in self.reads], fresh=True)

    def _start(self, rows: Sequence[Row], *, fresh: bool = False) -> None:
        self._ran = True
        self._run = history.run_id()
        keys = [r.key for r in rows]
        kept = [] if fresh else [k for k in self.run_keys if k not in keys]
        self.run_keys = kept + keys
        self._asked = datetime.now(UTC)
        self._sent_delay = self.delay() if self.doing in POWER else 0
        self._text = self.message()
        self.table.setColumnHidden(RESULT, False)
        self._fit_check()
        self.cancel.setText(_("Close"))
        if not rows:
            self._fill()
            return
        mine = [r.key for r in rows if self._is_this_pc(r.target.key)]
        others = [r.key for r in rows if r.key not in mine]
        account_of = lambda key: self._accounts.get(self._rows_by_key[key].target.key)  # noqa: E731
        parts = by_account(others, account_of) + by_account(mine, account_of)
        work = Work(parts, self._do)
        recorder = Recorder(self._got_result, self._run_finished)
        work.one.connect(recorder.one)
        work.finished.connect(recorder.done)
        self._running = work
        self._fill()
        work.start()

    def _do(self, key: str, account: Account | None) -> object:
        row = self._rows_by_key[key]
        address = row.target.address
        if self.doing == "restart":
            power.restart(address, self._sent_delay, self._text, account)
        elif self.doing == "shut-down":
            power.shut_down(address, self._sent_delay, self._text, account)
        elif self.doing == "cancel-restart":
            return power.cancel(address, account)
        elif self.doing == "log-off":
            assert row.person is not None
            sessions.log_off(address, row.person.session_id, account)
        elif self.doing == "message":
            read = self.reads.get(row.target.key)
            to = recipients(read.found or []) if read is not None else []
            title = _("Message from {user}").format(user=sender())
            for session in to:
                sessions.send_message(address, session.session_id, title, self._text, account)
            return tuple(person(s) for s in to)
        elif self._pin is not None:
            services.restart_service(address, self._pin.name, account, dependents=True)
        else:
            services.restart_service(address, services.SPOOLER, account)
        return None

    def _got_result(self, key: str, value: object, error: object) -> None:
        row = self._rows_by_key[key]
        failed = error if isinstance(error, BaseException) else None
        if failed is not None:
            tip = self._failed_tip(row, failed)
            self.results[key] = Result(self._failed_text(row, failed), failed, tip=tip)
        else:
            self.results[key] = Result(self._done_text(row, value), value=value)
            self._tell_tool(row, value)
        if failed is not None or self.doing not in ("cancel-restart", "message") or value:
            people = (row.person.user,) if row.person is not None else ()
            if self.doing == "message" and isinstance(value, tuple):
                people = tuple(str(name) for name in value)
            minutes = -(-self._sent_delay // 60) if self.doing in POWER else 0
            record = Recorded(self.doing, people, minutes)
            if self._pin is not None:
                record = Recorded("service-restart", service=self._pin.display)
            account = self._accounts.get(row.target.key)
            line = self.tool.history_line(row.target, record, account, failed, run=self._run)
            self.tool.record([line])
        if self._alive():
            self._fill()

    def _done_text(self, row: Row, value: object) -> str:
        host = row.target.name
        if self.doing in POWER:
            restart = self.doing == "restart"
            if self._sent_delay:
                at = check_texts.clock_text(self._asked + timedelta(seconds=self._sent_delay))
                text = (_("{host} restarts at {when}.") if restart
                        else _("{host} shuts down at {when}."))  # fmt: skip
                return text.format(host=host, when=at)
            text = _("{host} is restarting.") if restart else _("{host} is shutting down.")
            return text.format(host=host)
        if self.doing == "cancel-restart":
            return _("Cancelled") if value else _("Nothing waiting")
        if self.doing == "log-off":
            assert row.person is not None
            return _("Logged off {user} on {host}.").format(user=row.person.user, host=host)
        if self.doing == "message":
            names = ", ".join(str(name) for name in value) if isinstance(value, tuple) else ""
            if not names:
                return _("No one at their screen")
            return _("Sent to {people}").format(people=names)
        if self._pin is not None:
            return pgettext("row", "Restarted")
        return _("Print Spooler restarted on {host}.").format(host=host)

    def _failed_text(self, row: Row, error: BaseException) -> str:
        if isinstance(error, RemoteError) and power.already_pending(error):
            return _("A restart or shutdown is already on its way. Cancel it first.")
        if isinstance(error, services.NotStartedAgain) and not error.restarted:
            return pgettext("row", "Stopped: didn't start again")
        if self._pin is not None and isinstance(error, services.NotStartedAgain):
            names = ", ".join(dependent.display for dependent in error.dependents)
            text = npgettext("row", "Not started again: {names}", "Not started again: {names}",
                             len(error.dependents))  # fmt: skip
            return text.format(names=names)
        if isinstance(error, RemoteError) and error.code == services.DISABLED:
            return pgettext("row", "Not restarted: disabled")
        if self._pin is not None and isinstance(error, services.NotStopped):
            return pgettext("row", "Not started: still stopping")
        if isinstance(error, services.NotStopped) and error.state == "stopping":
            return _("The Print Spooler is still stopping after {seconds} seconds, so it wasn't "
                     "started again. Try again in a minute.").format(
                         seconds=f"{services.STOP_TIMEOUT:.0f}")  # fmt: skip
        return _("Failed: {reason}").format(reason=reason_text(error, row.target.name))

    def _failed_tip(self, row: Row, error: BaseException) -> str:
        if self._pin is None:
            if isinstance(error, services.NotStartedAgain):
                return spooler_stayed_stopped(row.target.name, error, rich=False)
            return ""
        service, host = self._pin.display, row.target.name
        if isinstance(error, services.NotStopped):
            text = _("{service} on {host} is still stopping after {seconds} seconds, so it wasn't "
                     "started again. Try again in a minute.")  # fmt: skip
            return text.format(service=service, host=host, seconds=f"{services.STOP_TIMEOUT:.0f}")
        if isinstance(error, services.NotStartedAgain) and not error.restarted:
            return stayed_stopped(service, host, error, rich=False)
        if isinstance(error, RemoteError) and error.code == services.DISABLED:
            text = _("{service} on {host} is disabled, so it was left as it is: Windows wouldn't "
                     "start it again.")  # fmt: skip
            return text.format(service=service, host=host)
        if isinstance(error, services.NotStartedAgain) and error.restarted:
            names = ", ".join(dependent.display for dependent in error.dependents)
            text = ngettext(
                "{service} restarted on {host}, but {names} didn't start again: {reason}",
                "{service} restarted on {host}, but {names} didn't start again: {reason}",
                len(error.dependents),
            )
            return text.format(service=service, host=host, names=names,
                               reason=reason_text(error.error, host))  # fmt: skip
        return ""

    def _tell_tool(self, row: Row, value: object) -> None:
        target = row.target
        if self.doing in POWER:
            read = self.reads.get(target.key)
            people = [s.user for s in (read.found if read and read.found else [])
                      if s.state == "active"]  # fmt: skip
            at = self._asked + timedelta(seconds=self._sent_delay)
            told = people if self._text else []
            self.tool.power_started(target, restart=self.doing == "restart", at=at,
                                    asked=self._asked, told=told)  # fmt: skip
        elif self.doing == "cancel-restart" and value:
            self.tool.power_cancelled(target)
        elif self.doing == "log-off":
            self.tool.check_target(target, status=False, users=True, report=None)

    def _stop_run(self) -> None:
        if self._running is not None:
            self._running.stop()
            self.stop.setEnabled(False)

    def _run_finished(self) -> None:
        if self._running is None:
            return
        halted = self._running.halted
        for key in self.run_keys:
            if key not in self.results:
                text = (_("Not run: another host refused the account, so it wasn't tried "
                          "here.") if halted else _("Not run."))  # fmt: skip
                self.results[key] = Result(text, skipped="not-run")
        self._running = None
        if not self._alive():
            self.tool.keep_saying(self._summary())
            return
        self.stop.setEnabled(True)
        self._fill()

    def _first_pass(self) -> bool:
        return self.doing == self.command_id

    def _late(self) -> list[str]:
        if not self._first_pass():
            return []
        return [k for k, r in self.results.items() if r.skipped == "late"]

    def _left_out(self) -> tuple[int, int]:
        if not self._first_pass() or self.command_id == "log-off":
            return 0, 0
        late = set(self._late())
        reads = [read for key, read in self.reads.items() if key not in late]
        unreached = sum(1 for r in reads if unanswered(r.error))
        return unreached, sum(1 for r in reads if r.seen.verdict is Verdict.OTHER)

    def _summary(self) -> str:
        results = [self.results[k] for k in self.run_keys if k in self.results]
        n = sum(1 for r in results if r.done)
        unreached, other = self._left_out()
        total = len(results) + len(self._late()) + unreached + other
        if self.doing == "cancel-restart":
            n = sum(1 for r in results if r.done and r.value)
            head = _("Cancelled on {n} of {total}.")
        elif self.doing == "log-off":
            head = ngettext("{n} of {total} person logged off.",
                            "{n} of {total} people logged off.", total)  # fmt: skip
        elif self.doing == "spooler":
            head = _("Print Spooler restarted on {n} of {total}.")
        elif self._pin is not None and self.doing == self.command_id:
            head = _("{service} restarted on {n} of {total}.")
        elif self.doing == "message":
            n = sum(1 for r in results if r.done and r.value)
            head = _("Message sent to {n} of {total}.")
        elif self.doing == "restart":
            head = (ngettext("{n} of {total} restarts at {when}.",
                             "{n} of {total} restart at {when}.", n) if self._sent_delay
                    else ngettext("{n} of {total} is restarting.",
                                  "{n} of {total} are restarting.", n))  # fmt: skip
        else:
            head = (ngettext("{n} of {total} shuts down at {when}.",
                             "{n} of {total} shut down at {when}.", n) if self._sent_delay
                    else ngettext("{n} of {total} is shutting down.",
                                  "{n} of {total} are shutting down.", n))  # fmt: skip
        at = check_texts.clock_text(self._asked + timedelta(seconds=self._sent_delay))
        service = self._pin.display if self._pin is not None else ""
        text = head.format(n=n, total=total, when=at, service=service)
        tails = [tail.format(n=count) for count, tail in self._tails(results) if count]
        return f"{text} {'; '.join(tails)}." if tails else text

    def _tails(self, results: Sequence[Result]) -> list[tuple[int, str]]:
        unreached, other = self._left_out()
        silent = unreached + sum(1 for r in results if unanswered(r.error))
        failed = sum(1 for r in results if r.error is not None and not unanswered(r.error))
        skipped = len(self._late())
        not_run = sum(1 for r in results if r.skipped == "not-run")
        nothing = sum(1 for r in results if r.done and not r.value)
        tails = [
            (silent, ngettext("{n} didn't answer", "{n} didn't answer", silent)),
            (other, ngettext("{n} answered as another PC", "{n} answered as other PCs", other)),
            (failed, ngettext("{n} failed", "{n} failed", failed)),
            (skipped, ngettext("{n} skipped: not read in time", "{n} skipped: not read in time",
                               skipped)),
            (not_run, ngettext("{n} not run", "{n} not run", not_run)),
        ]  # fmt: skip
        if self.doing == "cancel-restart":
            tails.insert(0, (nothing, ngettext("{n} had nothing waiting",
                                               "{n} had nothing waiting", nothing)))  # fmt: skip
        if self.doing == "message":
            away = ngettext("{n} had no one at their screen", "{n} had no one at their screen",
                            nothing)  # fmt: skip
            tails.insert(0, (nothing, away))
        return tails

    def _sent_line(self) -> str:
        if self.doing not in POWER or not self._sent_delay:
            return ""
        sent = [k for k in self.run_keys if (r := self.results.get(k)) is not None and r.done]
        if not sent:
            return ""
        hosts = ngettext("{n} host", "{n} hosts", len(sent)).format(n=len(sent))
        minutes = self._sent_delay // 60
        text = (ngettext("Restart in {n} minute sent to {hosts}",
                         "Restart in {n} minutes sent to {hosts}", minutes)
                if self.doing == "restart"
                else ngettext("Shutdown in {n} minute sent to {hosts}",
                              "Shutdown in {n} minutes sent to {hosts}", minutes))  # fmt: skip
        return text.format(n=minutes, hosts=hosts)

    def _cancel_sent(self) -> None:
        if self._running is not None or not self._sent_line():
            return
        rows = [self._rows_by_key[k] for k in self.run_keys
                if (r := self.results.get(k)) is not None and r.done]  # fmt: skip
        for row in rows:
            self.results.pop(row.key, None)
        self.doing = "cancel-restart"
        self._start(rows, fresh=True)

    def _not_reached(self) -> list[Row]:
        rows = []
        for key in [*self.run_keys, *self._late()]:
            result, read = self.results.get(key), self.reads.get(self._rows_by_key[key].target.key)
            if result is None or result.done or read is None:
                continue
            if read.seen.verdict is not Verdict.OTHER and not unanswered(read.error):
                rows.append(self._rows_by_key[key])
        return rows

    def _refused_rows(self) -> list[Row]:
        return [row for row in self._not_reached()
                if isinstance(e := self.results[row.key].error, RemoteError)
                and e.reason in RETRY_REASONS]  # fmt: skip

    def _rerun(self, rows: Sequence[Row]) -> None:
        for row in rows:
            self.results.pop(row.key, None)
        self._start(rows)

    def _try_again(self) -> None:
        if self._running is not None:
            return
        rows = self._not_reached()
        for target in {r.target.key: r.target for r in rows}.values():
            go, account = self.tool.accounts.account_for(target, self)
            if not go:
                return
            self._accounts[target.key] = account
        self._rerun(rows)

    def _another_account(self) -> None:
        rows = self._refused_rows()
        targets = list({r.target.key: r.target for r in rows}.values())
        if self._running is not None or not targets:
            return
        accounts = self.tool.accounts
        text = _("Use an account that is an administrator of these PCs, such as a domain admin.")
        dialog = AccountDialog(self, text, uses=accounts.uses_for(targets))
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return
        link = dialog.link()
        assert link is not None
        accounts.use(link, dialog.account(), remember=dialog.remember.isChecked())
        for target in targets:
            _go, self._accounts[target.key] = accounts.account_for(target, None)
        self._rerun(rows)

    def _copy(self) -> None:
        lines = [f"{row.target.name}\t{self.results[row.key].text}"
                 for row in self._fill_rows if row.key in self.results]  # fmt: skip
        QGuiApplication.clipboard().setText("\n".join([self._summary(), *lines]))

    def done(self, result: int) -> None:
        for work in (self._reading, self._running):
            if work is not None:
                work.stop()
        self._keep_names()
        if self._ran:
            self.tool.keep_saying(self._summary())
        super().done(result)
