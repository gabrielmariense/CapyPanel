import json
import time
from collections import deque
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import shiboken6
from fake_console import FakeConsole
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QWidget
from test_printers_tool import FakeShell

from capypanel.core import settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.core.ssh import terminals
from capypanel.core.ssh.host import SshInfo, with_info
from capypanel.ui import menus
from capypanel.ui.hosts_tool.command_windows import WIDE, Question
from capypanel.ui.ssh_tool import left_open
from capypanel.ui.ssh_tool import tool as tool_module
from capypanel.ui.ssh_tool.settings import SshGeneralPage
from capypanel.ui.ssh_tool.terminal import keys
from capypanel.ui.ssh_tool.terminal import view as view_module
from capypanel.ui.ssh_tool.tool import POINTS, SCROLLBACK, SshTool
from capypanel.ui.ssh_tool.window import ConnectionWindow
from capypanel.ui.tab_strip import PINNED
from capypanel.ui.themes import engine as themes


@pytest.fixture
def shell(tmp_path: Path) -> FakeShell:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    return FakeShell(settings.resolve_paths(tmp_path))


@pytest.fixture
def servers(tmp_path: Path) -> Path:
    hl, racks = HostList().add_group("Racks")
    for name, address in (("core-sw-01", "192.0.2.40"), ("nas-01", "192.0.2.41")):
        hl, host = hl.add_host(name, racks.id, address=address)
        hl = hl.update_host(with_info(host, SshInfo(login="admin")))
    hl, _web = hl.add_host("web-01", NO_GROUP, address="198.51.100.42")
    path = tmp_path / "servers.json"
    listfile.save(path, hl, expected=None)
    return path


@pytest.fixture
def consoles(monkeypatch: pytest.MonkeyPatch) -> list[FakeConsole]:
    made: list[FakeConsole] = []

    def start(*args: Any, **kwargs: Any) -> FakeConsole:
        made.append(FakeConsole(*args, **kwargs))
        return made[-1]

    monkeypatch.setattr(view_module, "PseudoConsole", start)
    return made


class Answers:
    def __init__(self) -> None:
        self.asked: list[tuple[str, str, str]] = []
        self.queued: deque[bool] = deque()

    def __call__(self, dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, Question)
        self.asked.append((dialog.windowTitle(), dialog.heading.text(), dialog.action.text()))
        yes = self.queued.popleft() if self.queued else False
        return QDialog.DialogCode.Accepted if yes else QDialog.DialogCode.Rejected


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> Answers:
    answering = Answers()
    monkeypatch.setattr(tool_module, "run_modal", answering)
    return answering


def _closed_after(tool: SshTool) -> None:
    for tab in tool.connections():
        tab.close_connection()
    tool.close()
    tool.deleteLater()


@pytest.fixture
def ssh(
    qapp: QApplication, shell: FakeShell, servers: Path, consoles: list[FakeConsole]
) -> Iterator[SshTool]:
    tool = SshTool(shell)
    assert tool.open_list(servers)
    yield tool
    _closed_after(tool)


def _select(tool: SshTool, *names: str) -> None:
    tool.table.clearSelection()
    for i in range(tool.table.topLevelItemCount()):
        row = tool.table.topLevelItem(i)
        if row is not None and row.text(0) in names:
            row.setSelected(True)


def _connect(tool: SshTool, *names: str) -> None:
    _select(tool, *names)
    tool.commands.connect_host.trigger()


def _names(tool: SshTool) -> list[str]:
    return [tool.tabs.bar.tabText(i) for i in range(tool.tabs.bar.count())]


def _until(test: Callable[[], bool], seconds: float = 10.0) -> None:
    deadline = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < deadline, "timed out"
        QApplication.processEvents()
        time.sleep(0.005)


def _ended(tool: SshTool, console: FakeConsole, code: int) -> None:
    console.ends(code)
    tab = next(t for t in tool.connections() if t.view.session is console)
    _until(lambda: tab.ended)


def test_each_connection_opens_in_front_in_a_tab_named_after_its_server(
    ssh: SshTool, consoles: list[FakeConsole], no_ssh: list[tuple[str, object]]
) -> None:
    _connect(ssh, "nas-01")
    assert no_ssh == [("192.0.2.41", SshInfo(login="admin"))]
    assert _names(ssh) == ["nas-01"] and ssh.tabs.current() == "connection-1"
    assert ssh.pages.currentWidget() is ssh.connections()[0]
    assert len(consoles) == 1 and consoles[0].running
    _connect(ssh, "nas-01")
    assert _names(ssh) == ["nas-01", "nas-01 (2)"] and ssh.tabs.current() == "connection-2"


def test_several_selected_open_a_tab_each_with_the_first_in_front(ssh: SshTool) -> None:
    _connect(ssh, "core-sw-01", "nas-01", "web-01")
    assert sorted(_names(ssh)) == ["core-sw-01", "nas-01", "web-01"]
    assert ssh.tabs.current() == ssh.tabs.tab_keys()[0]


def test_a_number_a_closed_tab_freed_is_used_again(
    ssh: SshTool, consoles: list[FakeConsole], answers: Answers
) -> None:
    for _ in range(3):
        _connect(ssh, "nas-01")
    assert _names(ssh) == ["nas-01", "nas-01 (2)", "nas-01 (3)"]
    _ended(ssh, consoles[1], 0)
    assert ssh.close_tab("connection-2")
    assert answers.asked == []
    _connect(ssh, "nas-01")
    assert _names(ssh) == ["nas-01", "nas-01 (3)", "nas-01 (2)"]


def test_closing_an_open_connection_asks_and_cancel_keeps_it(
    ssh: SshTool, consoles: list[FakeConsole], answers: Answers
) -> None:
    _connect(ssh, "nas-01")
    assert not ssh.close_tab("connection-1")
    assert answers.asked == [("Close", "<b>Close the connection to nas-01?</b>", "&Close")]
    assert ssh.tabs.tab_keys() == ["connection-1"] and not consoles[0].closed
    answers.queued.append(True)
    assert ssh.close_tab("connection-1")
    assert ssh.tabs.tab_keys() == [] and consoles[0].closed
    assert ssh.tabs.current() == PINNED and ssh.pages.currentWidget() is ssh.inner
    assert not ssh.close_tab(PINNED)


def test_a_pick_on_the_left_brings_the_list_forward_over_a_connection(ssh: SshTool) -> None:
    _connect(ssh, "nas-01")
    doc = ssh.document
    assert doc is not None and ssh.tabs.current() == "connection-1"
    ssh.nav.select_group(doc.hosts.groups[0].id)
    assert ssh.tabs.current() == PINNED and ssh.pages.currentWidget() is ssh.inner
    picked = ssh.nav.groups.currentItem()
    assert picked is not None
    lists = ssh.list_picker.menu()
    lists.aboutToShow.emit()
    find = QKeySequence(QKeySequence.StandardKey.Find)
    for again in (
        lambda: ssh.nav.groups.itemClicked.emit(picked, 0),
        next(a for a in lists.actions() if a.isChecked()).trigger,
        next(s for s in ssh.findChildren(QShortcut) if s.key() == find).activated.emit,
    ):
        ssh.switch("connection-1")
        again()
        assert ssh.tabs.current() == PINNED and ssh.pages.currentWidget() is ssh.inner


@pytest.mark.parametrize(
    ("heading", "text"),
    [
        ("Close 2 open connections?", "Anything still running in them on the servers may stop."),
        (
            "Fechar 2 conexões abertas?",
            "O que ainda estiver rodando nelas nos servidores pode parar.",
        ),
        ("Close?", "Anything still running in them on the servers may stop."),
    ],
)
def test_a_question_is_as_tall_as_its_words_at_its_own_width(
    qapp: QApplication, heading: str, text: str
) -> None:
    themes.apply(themes.DEFAULT_THEME)
    question = Question(None, "Close", heading, text, "&Close")
    question.adjustSize()
    layout = question.layout()
    assert layout is not None and question.width() >= WIDE
    assert question.height() == layout.totalHeightForWidth(question.width())
    question.deleteLater()


def test_closing_the_tab_in_front_brings_its_left_neighbour_forward(
    ssh: SshTool, consoles: list[FakeConsole], answers: Answers
) -> None:
    _connect(ssh, "core-sw-01")
    _connect(ssh, "nas-01")
    _connect(ssh, "web-01")
    ssh.switch("connection-2")
    _ended(ssh, consoles[1], 0)
    assert ssh.close_tab("connection-2")
    assert ssh.tabs.current() == "connection-1"


def test_ctrl_shift_w_closes_the_tab_in_front_and_ctrl_tab_goes_round(
    ssh: SshTool, answers: Answers
) -> None:
    _connect(ssh, "core-sw-01")
    _connect(ssh, "nas-01")
    shortcuts = {s.key().toString(): s for s in ssh.findChildren(QShortcut)}
    for keys_ in ("Ctrl+Tab", "Ctrl+Shift+Tab", "Ctrl+Shift+W"):
        assert shortcuts[keys_].context() == Qt.ShortcutContext.WidgetWithChildrenShortcut
    assert ssh.tabs.current() == "connection-2"
    shortcuts["Ctrl+Tab"].activated.emit()
    assert ssh.tabs.current() == PINNED
    shortcuts["Ctrl+Tab"].activated.emit()
    assert ssh.tabs.current() == "connection-1"
    shortcuts["Ctrl+Shift+Tab"].activated.emit()
    assert ssh.tabs.current() == PINNED
    shortcuts["Ctrl+Shift+Tab"].activated.emit()
    assert ssh.tabs.current() == "connection-2"
    answers.queued.append(True)
    shortcuts["Ctrl+Shift+W"].activated.emit()
    assert ssh.tabs.tab_keys() == ["connection-1"] and ssh.tabs.current() == "connection-1"
    assert QKeySequence("Ctrl+W") not in [s.key() for s in ssh.findChildren(QShortcut)]


def test_quitting_with_connections_open_asks_once_and_closes_them(
    ssh: SshTool, consoles: list[FakeConsole], answers: Answers
) -> None:
    _connect(ssh, "core-sw-01", "nas-01", "web-01")
    _ended(ssh, consoles[2], 0)
    window = QWidget()
    assert not ssh.quit_question(window)
    assert answers.asked == [
        ("Quit CapyPanel", "<b>Quit CapyPanel with 2 connections open?</b>", "&Quit")
    ]
    assert not consoles[0].closed and not consoles[1].closed
    answers.queued.append(True)
    assert ssh.quit_question(window)
    assert all(console.closed for console in consoles)
    assert ssh.quit_question(window) and len(answers.asked) == 2


def test_connections_left_open_at_quit_are_named_at_the_next_start_and_each_name_connects(
    ssh: SshTool,
    shell: FakeShell,
    consoles: list[FakeConsole],
    answers: Answers,
    no_ssh: list[tuple[str, object]],
) -> None:
    _connect(ssh, "core-sw-01", "nas-01", "web-01")
    _ended(ssh, consoles[2], 0)
    answers.queued.append(True)
    assert ssh.quit_question(QWidget())
    again = SshTool(shell)
    try:
        strip = again.left_open
        assert strip.isVisibleTo(again)
        assert strip.label.text() == (
            'You quit with 2 connections open: <a href="0">core-sw-01</a>, <a href="1">nas-01</a>.'
        )
        assert not again.connections()
        strip.label.linkActivated.emit("1")
        assert [t.host for t in again.connections()] == ["nas-01"]
        assert no_ssh[-1] == ("192.0.2.41", SshInfo(login="admin"))
        assert strip.label.text().endswith('<a href="0">core-sw-01</a>, nas-01.')
        strip.close_button.click()
        assert strip.isHidden() and left_open.KEY not in again.prefs
    finally:
        _closed_after(again)
    third = SshTool(shell)
    try:
        assert not third.left_open.isVisibleTo(third)
    finally:
        _closed_after(third)


def test_the_strip_forgets_the_connections_once_every_name_was_clicked(
    shell: FakeShell, consoles: list[FakeConsole], no_ssh: list[tuple[str, object]]
) -> None:
    shell.tool_prefs("ssh")[left_open.KEY] = [
        {"name": "srv-1", "destination": "192.0.2.1", "port": 22, "login": ""},
        {"name": "srv-2", "destination": "192.0.2.2", "port": 2222, "login": "admin"},
    ]
    tool = SshTool(shell)
    try:
        strip = tool.left_open
        strip.label.linkActivated.emit("0")
        assert not strip.isHidden() and left_open.KEY in tool.prefs
        strip.label.linkActivated.emit("1")
        assert strip.isHidden() and left_open.KEY not in tool.prefs
        assert no_ssh == [("192.0.2.1", SshInfo()), ("192.0.2.2", SshInfo(2222, "admin"))]
    finally:
        _closed_after(tool)


def test_quitting_with_nothing_open_forgets_the_connections_named_at_start(
    shell: FakeShell, consoles: list[FakeConsole]
) -> None:
    left = [{"name": f"srv-{i}", "destination": f"192.0.2.{i}", "port": 22, "login": ""}
            for i in range(1, 9)]  # fmt: skip
    shell.tool_prefs("ssh")[left_open.KEY] = [*left, {"name": "broken", "port": 0}]
    tool = SshTool(shell)
    try:
        text = tool.left_open.label.text()
        assert text.startswith("You quit with 8 connections open: ")
        assert text.endswith('<a href="4">srv-5</a> and 3 more.')
        assert tool.quit_question(QWidget())
        assert left_open.KEY not in tool.prefs
    finally:
        _closed_after(tool)


def test_the_text_size_is_kept_for_every_tab_and_after_a_restart(
    ssh: SshTool, shell: FakeShell, servers: Path, consoles: list[FakeConsole]
) -> None:
    _connect(ssh, "core-sw-01", "nas-01")
    first, second = ssh.connections()
    size = first.view.point_size
    bigger = QKeyEvent(
        QEvent.Type.KeyPress,
        Qt.Key.Key_Equal,
        Qt.KeyboardModifier.ControlModifier,
        0x0D,
        0xBB,
        keys.Q_CTRL_L,
    )
    QApplication.sendEvent(first.view, bigger)
    assert first.view.point_size == second.view.point_size == size + 1
    assert ssh.prefs[POINTS] == size + 1
    again = SshTool(shell)
    try:
        assert again.open_list(servers)
        assert again.terminal_points() == size + 1
        _connect(again, "web-01")
        assert again.connections()[0].view.point_size == size + 1
    finally:
        _closed_after(again)


def test_nothing_of_a_connection_outlives_capypanel(
    ssh: SshTool, shell: FakeShell, servers: Path
) -> None:
    _connect(ssh, "nas-01", "web-01")
    ssh.save_state()
    saved = json.dumps(shell.prefs)
    assert "192.0.2.41" not in saved and "nas-01" not in saved and "connection-" not in saved
    again = SshTool(shell)
    try:
        assert again.open_list(servers)
        assert again.connections() == [] and again.tabs.tab_keys() == []
        assert again.tabs.current() == PINNED
    finally:
        _closed_after(again)


def test_the_tab_menu_reconnects_an_ended_one_and_closes_others_with_one_question(
    ssh: SshTool,
    consoles: list[FakeConsole],
    answers: Answers,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connect(ssh, "core-sw-01")
    _connect(ssh, "nas-01")
    _connect(ssh, "web-01")
    _ended(ssh, consoles[1], 255)
    shown: list[QMenu] = []
    monkeypatch.setattr(tool_module, "popup", lambda menu, _where: shown.append(menu))

    def menu_of(key: str) -> list[tuple[str, bool]]:
        ssh.tab_menu(key, QPoint())
        return [(menus.label(a), a.isEnabled()) for a in shown[-1].actions() if not a.isSeparator()]

    assert menu_of("connection-1") == [
        ("Reconnect", False),
        ("Move to a new window", True),
        ("Close", True),
        ("Close the others", True),
        ("Close the ended ones", True),
    ]
    assert menu_of("connection-2")[0] == ("Reconnect", True)
    shown[-1].actions()[0].trigger()
    assert len(consoles) == 4 and ssh.connections()[1].running
    assert ("Close the ended ones", False) in menu_of("connection-2")
    answers.queued.append(True)
    others = next(a for a in shown[-1].actions() if menus.label(a) == "Close the others")
    others.trigger()
    assert answers.asked == [("Close", "<b>Close 2 open connections?</b>", "&Close")]
    assert _names(ssh) == ["nas-01"]


def _window(tool: SshTool, key: str) -> ConnectionWindow:
    window = tool.window_of(key)
    assert window is not None
    return window


def test_a_connection_moves_out_to_a_window_of_its_own_and_back(
    ssh: SshTool, consoles: list[FakeConsole]
) -> None:
    _connect(ssh, "core-sw-01")
    _connect(ssh, "nas-01")
    first, second = ssh.connections()
    fronts: list[bool] = []
    ssh.front_requested.connect(lambda: fronts.append(True))
    ssh.move_out("connection-1")
    window = _window(ssh, "connection-1")
    assert window.isVisible() and first.window() is window and first.isVisible()
    assert window.windowTitle() == "core-sw-01 · SSH"
    assert _names(ssh) == ["nas-01"] and ssh.tabs.current() == "connection-2"
    assert first.running and first.view.session is consoles[0] and len(consoles) == 2
    assert ssh.connections() == [second, first]
    ssh.move_back("connection-1")
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not shiboken6.isValid(window) and ssh.window_of("connection-1") is None
    assert _names(ssh) == ["nas-01", "core-sw-01"] and ssh.tabs.current() == "connection-1"
    assert ssh.pages.currentWidget() is first and first.running and fronts == [True]


def test_the_terminal_s_menu_moves_it_out_and_back_and_its_end_closes_the_window(
    ssh: SshTool, consoles: list[FakeConsole], answers: Answers
) -> None:
    _connect(ssh, "core-sw-01")
    [tab] = ssh.connections()

    def last(menu: QMenu) -> str:
        return menus.label(menu.actions()[-1])

    assert last(tab.view.menu()) == "Move to a &new window"
    tab.view.menu().actions()[-1].trigger()
    window = _window(ssh, "connection-1")
    assert last(tab.view.menu()) == "Move &back to a tab"
    assert tab.bar.close_button.text() == "Close &window"
    _ended(ssh, consoles[0], 0)
    tab.bar.close_button.click()
    assert answers.asked == [] and ssh.connections() == [] and not window.isVisible()


def test_closing_a_connection_s_window_asks_first_as_closing_its_tab_does(
    ssh: SshTool, consoles: list[FakeConsole], answers: Answers
) -> None:
    _connect(ssh, "core-sw-01", "nas-01")
    ssh.move_out("connection-1")
    window = _window(ssh, "connection-1")
    ctrl_shift = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    assert window.tab.view.leaves(QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_W, ctrl_shift))
    [close] = [s for s in window.findChildren(QShortcut) if s.key() == QKeySequence("Ctrl+Shift+W")]
    close.activated.emit()
    assert answers.asked == [("Close", "<b>Close the connection to core-sw-01?</b>", "&Close")]
    assert window.isVisible() and not consoles[0].closed
    answers.queued.append(True)
    assert ssh.quit_question(QWidget())
    assert answers.asked[-1][1] == "<b>Quit CapyPanel with 2 connections open?</b>"
    assert all(console.closed for console in consoles)
    assert window.close() and len(answers.asked) == 2 and ssh.window_of("connection-1") is None


def test_a_tab_s_mark_says_whether_it_is_open_or_how_it_ended(
    ssh: SshTool, consoles: list[FakeConsole]
) -> None:
    _connect(ssh, "core-sw-01")
    _connect(ssh, "nas-01")
    bar = ssh.tabs.bar
    assert [bar.tabToolTip(i) for i in range(2)] == ["Connection open", "Connection open"]
    assert not bar.tabIcon(0).isNull()
    _ended(ssh, consoles[0], 255)
    _ended(ssh, consoles[1], 0)
    assert [bar.tabToolTip(i) for i in range(2)] == ["Ended with an error", "Ended"]
    assert ssh.tabs.pinned.tabText(0) == "Hosts (3)"
    more = ssh.tabs.more.menu()
    more.aboutToShow.emit()
    assert [a.text() for a in more.actions()] == ["Hosts (3)", "core-sw-01", "nas-01"]
    assert [a.isChecked() for a in more.actions()] == [False, False, True]


def test_connect_runs_the_program_in_its_tab_and_closing_the_tab_ends_it(
    qapp: QApplication, shell: FakeShell, servers: Path, answers: Answers
) -> None:
    tool = SshTool(shell)
    try:
        assert tool.open_list(servers)
        _connect(tool, "web-01")
        tab = tool.connections()[0]
        _until(lambda: any(row.endswith(">") for row in tab.view.term.screen_text()))
        session = tab.view.session
        assert session is not None and session.running
        answers.queued.append(True)
        assert tool.close_tab("connection-1")
        assert len(answers.asked) == 1 and not session.running
    finally:
        _closed_after(tool)


def test_a_ring_in_a_tab_not_in_front_marks_it_until_it_is_shown(
    ssh: SshTool, consoles: list[FakeConsole], monkeypatch: pytest.MonkeyPatch
) -> None:
    alerted: list[QWidget] = []
    monkeypatch.setattr(tool_module, "alert", alerted.append)
    _connect(ssh, "core-sw-01")
    _connect(ssh, "nas-01")

    def tip(key: str) -> str:
        return ssh.tabs.bar.tabToolTip(ssh.tabs.index_of(key))

    consoles[0].prints(b"backup done\x07")
    _until(lambda: tip("connection-1") == "Rang its bell")
    consoles[1].prints(b"\x07\x07")
    _until(lambda: len(alerted) == 2)
    assert tip("connection-2") == "Connection open"
    assert alerted == [ssh.window(), ssh.window()]  # not the active window: the taskbar flashes
    ssh.switch("connection-1")
    assert tip("connection-1") == "Connection open"


def test_a_ring_in_a_connection_s_own_window_flashes_that_window(
    ssh: SshTool, consoles: list[FakeConsole], monkeypatch: pytest.MonkeyPatch
) -> None:
    alerted: list[QWidget] = []
    monkeypatch.setattr(tool_module, "alert", alerted.append)
    _connect(ssh, "core-sw-01", "nas-01")
    ssh.move_out("connection-1")
    window = _window(ssh, "connection-1")
    consoles[0].prints(b"\x07")
    _until(lambda: alerted == [window])
    assert _names(ssh) == ["nas-01"]


def test_settings_text_size_and_scrollback_reach_every_tab_and_the_next(
    ssh: SshTool, consoles: list[FakeConsole], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(terminals, "ready_here", lambda env=None: [])
    _connect(ssh, "core-sw-01", "nas-01")
    first, second = ssh.connections()
    [(_page_id, page)] = ssh.settings_group().build()
    assert isinstance(page, SshGeneralPage)
    assert page.points_choice() == first.view.point_size
    assert page.scrollback_choice() == 10_000
    page.text_section.points.setValue(14)
    page.text_section.scrollback.setValue(2_000)
    assert first.view.point_size == second.view.point_size == 14
    assert first.view.term.scrollback.maxlen == second.view.term.scrollback.maxlen == 2_000
    assert ssh.prefs[POINTS] == 14 and ssh.prefs[SCROLLBACK] == 2_000
    _connect(ssh, "web-01")
    third = ssh.connections()[2]
    assert third.view.point_size == 14 and third.view.term.scrollback.maxlen == 2_000
