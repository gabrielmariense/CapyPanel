import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QMenu

from capypanel.core import settings
from capypanel.core.hosts import commands as host_commands
from capypanel.core.hosts import history, listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import access, services
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.services import Dependent, Service, StartType
from capypanel.ui.hosts_tool import runner, services_window
from capypanel.ui.hosts_tool import tool as tool_ui
from capypanel.ui.hosts_tool.command_windows import Question
from capypanel.ui.hosts_tool.history_part import what_text
from capypanel.ui.hosts_tool.runner import HostTarget
from capypanel.ui.hosts_tool.services_window import PinDialog, ServicesDialog

ACCEPT = QDialog.DialogCode.Accepted
SPOOLER = Service("Spooler", "Print Spooler", "running", StartType.AUTOMATIC)
FOUND = [
    Service("BITS", "Background Intelligent Transfer Service", "running", StartType.DELAYED),
    Service("Fax", "Fax", "stopped", StartType.DISABLED),
    SPOOLER,
    Service("uvnc_service", "uvnc_service", "running", StartType.AUTOMATIC),
    Service("wuauserv", "Windows Update", "stopped", StartType.MANUAL),
]


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    hl, _host = hl.add_host("PC-1", office.id, address="192.0.2.1")
    path = tmp_path / "office.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


@pytest.fixture
def pc(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    seen: list[tuple[Any, ...]] = []
    monkeypatch.setattr(access, "check_reachable", lambda *_a: None)
    monkeypatch.setattr(services, "read_services", lambda *_a: list(FOUND))
    monkeypatch.setattr(services, "running_dependents", lambda *_a: ())
    monkeypatch.setattr(tool_ui, "windows_account", lambda: "EXAMPLE\\zed")

    def restart(host: str, name: str, account: Any = None, **more: Any) -> tuple[Dependent, ...]:
        seen.append(("restart", host, name, more))
        return ()

    monkeypatch.setattr(services, "restart_service", restart)
    monkeypatch.setattr(services, "start_service", lambda *a: seen.append(("start", *a[:2])))
    return seen


def _target(win: CapyWindow) -> HostTarget:
    assert win.hosts.document is not None
    host = win.hosts.document.hosts.hosts[0]
    win.hosts.table.select_ids([host.id])
    target = win.hosts.selected_target()
    assert target is not None
    return target


def _settle(win: CapyWindow) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if not win.hosts.runner.busy():
            QApplication.processEvents()
            return
    pytest.fail("a host command never finished")


def _asked(monkeypatch: pytest.MonkeyPatch, answer: int = ACCEPT) -> list[Question]:
    asked: list[Question] = []

    def run(dialog: QDialog) -> int:
        assert isinstance(dialog, Question)
        asked.append(dialog)
        return answer

    monkeypatch.setattr(services_window, "run_modal", run)
    return asked


def _open(win: CapyWindow, *, vnc: bool) -> ServicesDialog:
    dialog = ServicesDialog(None, win.hosts.runner, _target(win), win.hosts.show_outcome, vnc=vnc)
    _settle(win)
    return dialog


def _rows(dialog: ServicesDialog) -> list[str]:
    items = (dialog.table.topLevelItem(i) for i in range(dialog.table.topLevelItemCount()))
    return [item.text(0) for item in items if item is not None and not item.isHidden()]


def _pick(dialog: ServicesDialog, name: str) -> None:
    for index in range(dialog.table.topLevelItemCount()):
        item = dialog.table.topLevelItem(index)
        if item is not None and item.text(3) == name:
            dialog.table.setCurrentItem(item)
            return
    pytest.fail(f"no row for {name}")


def test_the_command_sits_after_services_in_admin_tools_and_is_never_quick() -> None:
    admin = [c.id for c in host_commands.in_group(host_commands.Group.ADMIN)]
    assert admin[admin.index("services") + 1] == "restart-service"
    assert host_commands.command("restart-service").risky
    assert "restart-service" not in host_commands.CAN_BE_QUICK


def test_a_vnc_host_shows_its_vnc_server_first_and_searching_counts(
    window: CapyWindow, pc: list[Any]
) -> None:
    dialog = _open(window, vnc=True)
    assert dialog.windowTitle() == "Restart a service on PC-1"
    assert _rows(dialog) == [
        "VNC SERVER, FOR CONNECTING TO PC-1", "uvnc_service", "ALL SERVICES",
        "Background Intelligent Transfer Service", "Fax", "Print Spooler", "Windows Update",
    ]  # fmt: skip
    assert dialog.summary.text().startswith("5 services on PC-1 · read at ")
    heading = dialog.table.topLevelItem(0)
    assert heading is not None and heading.flags() == Qt.ItemFlag.NoItemFlags
    row = dialog.table.topLevelItem(3)
    assert row is not None and (row.text(1), row.text(2)) == ("Running", "Automatic (delayed)")
    dialog.search.setText("wua")
    assert _rows(dialog) == ["Windows Update"]
    assert dialog.summary.text().startswith("1 of 5 services on PC-1")
    dialog.search.setText("nothing like it")
    assert _rows(dialog) == ["No service matches “nothing like it”."]


def test_another_host_has_no_parts_and_a_missing_vnc_server_is_said(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _rows(_open(window, vnc=False))[0] == "Background Intelligent Transfer Service"
    monkeypatch.setattr(services, "read_services", lambda *_a: [SPOOLER])
    assert _rows(_open(window, vnc=True)) == [
        "VNC SERVER, FOR CONNECTING TO PC-1",
        "No UltraVNC, TightVNC, TigerVNC or RealVNC service on PC-1.",
        "ALL SERVICES", "Print Spooler",
    ]  # fmt: skip


def test_restart_is_for_running_and_start_for_stopped_ones_never_a_disabled_one(
    window: CapyWindow, pc: list[Any]
) -> None:
    dialog = _open(window, vnc=False)
    assert not dialog.restart_button.isEnabled() and not dialog.start_button.isEnabled()
    _pick(dialog, "Spooler")
    assert dialog.restart_button.isEnabled() and not dialog.start_button.isEnabled()
    _pick(dialog, "wuauserv")
    assert dialog.start_button.isEnabled() and not dialog.restart_button.isEnabled()
    _pick(dialog, "Fax")
    assert not dialog.start_button.isEnabled()
    assert dialog.start_button.toolTip().startswith("Disabled services can't be started here")


def test_a_restart_names_its_dependents_restarts_them_too_and_leaves_a_line(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    deps = (Dependent("ScanAgent", "Scan agent"), Dependent("PrintNotify", "Printer extensions"))
    monkeypatch.setattr(services, "running_dependents", lambda *_a: deps)
    asked = _asked(monkeypatch)
    dialog = _open(window, vnc=False)
    _pick(dialog, "Spooler")
    dialog.restart_button.click()
    _settle(window)
    assert asked[0].heading.text() == "<b>Restart Print Spooler on PC-1?</b>"
    assert ("2 services depend on it and restart with it: Scan agent, Printer extensions."
            in asked[0].text.text())  # fmt: skip
    assert "loses the connection" not in asked[0].text.text()
    assert pc == [("restart", "192.0.2.1", "Spooler", {"dependents": True})]
    assert window.hosts.result_strip.text().startswith("<b>Print Spooler</b> restarted on PC-1.")
    line = window.hosts._history[-1]  # noqa: SLF001
    assert (line.command, line.service, line.result) == (
        "service-restart", "Print Spooler", history.Result.DONE,
    )  # fmt: skip
    assert what_text(line) == "Print Spooler restarted"
    assert dialog.picked() == SPOOLER and dialog.restart_button.isEnabled()


def test_the_vnc_servers_own_service_warns_and_a_no_does_nothing(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _asked(monkeypatch, QDialog.DialogCode.Rejected)
    dialog = _open(window, vnc=True)
    _pick(dialog, "uvnc_service")
    dialog.restart_button.click()
    _settle(window)
    assert "Anyone connected to PC-1 through it loses the connection" in asked[0].text.text()
    assert pc == [] and dialog.restart_button.isEnabled()


def test_a_dependent_that_doesnt_start_again_is_named_in_the_result(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def partly(*_a: Any, **_k: Any) -> None:
        error = RemoteError(Reason.NOT_ADMIN, 5)
        raise services.NotStartedAgain((Dependent("Fax", "Fax"),), error, restarted=True)

    monkeypatch.setattr(services, "restart_service", partly)
    _asked(monkeypatch)
    dialog = _open(window, vnc=False)
    _pick(dialog, "Spooler")
    dialog.restart_button.click()
    _settle(window)
    assert window.hosts.result_strip.text().startswith(
        "<b>Print Spooler</b> restarted on PC-1, but Fax didn't start again: access denied."
    )
    line = window.hosts._history[-1]  # noqa: SLF001
    assert line.result is history.Result.FAILED
    assert what_text(line) == "Couldn't restart Print Spooler"


def test_a_disabled_service_can_t_be_restarted_and_one_left_stopped_says_so(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    held = Service("SysMain", "SysMain", "running", StartType.DISABLED)
    monkeypatch.setattr(services, "read_services", lambda *_a: [*FOUND, held])
    _asked(monkeypatch)
    dialog = _open(window, vnc=False)
    _pick(dialog, "SysMain")
    assert not dialog.restart_button.isEnabled()
    assert dialog.restart_button.toolTip().startswith("Disabled services can't be restarted here")

    def stopped(*_a: Any, **_k: Any) -> None:
        error = RemoteError(Reason.NOT_ADMIN, 5)
        raise services.NotStartedAgain((Dependent("Fax", "Fax"),), error)

    def disabled(*_a: Any, **_k: Any) -> None:
        raise RemoteError(Reason.OTHER, services.DISABLED)

    for fails, said in [
        (stopped, "<b>Print Spooler</b> stopped on PC-1 and didn't start again, so Fax stays "
                  "stopped too: access denied."),
        (disabled, "<b>Print Spooler</b> on PC-1 is disabled, so it was left as it is: Windows "
                   "wouldn't start it again."),
    ]:  # fmt: skip
        monkeypatch.setattr(services, "restart_service", fails)
        _pick(dialog, "Spooler")
        dialog.restart_button.click()
        _settle(window)
        assert window.hosts.result_strip.text().startswith(said)


def test_start_asks_then_starts_and_a_service_disabled_since_says_so(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _asked(monkeypatch)
    dialog = _open(window, vnc=False)
    _pick(dialog, "wuauserv")
    dialog.start_button.click()
    _settle(window)
    assert asked[0].heading.text() == "<b>Start Windows Update on PC-1?</b>"
    assert pc == [("start", "192.0.2.1", "wuauserv")]
    assert window.hosts.result_strip.text().startswith("<b>Windows Update</b> started on PC-1.")
    assert what_text(window.hosts._history[-1]) == "Windows Update started"  # noqa: SLF001

    def disabled(*_a: Any) -> None:
        raise RemoteError(Reason.OTHER, services.DISABLED)

    monkeypatch.setattr(services, "start_service", disabled)
    _pick(dialog, "wuauserv")
    dialog.start_button.click()
    _settle(window)
    assert "<b>Windows Update</b> on PC-1 is disabled, so it wasn't started." in (
        window.hosts.result_strip.text()
    )


def test_a_failed_read_says_what_it_couldnt_do(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(*_a: Any) -> None:
        raise RemoteError(Reason.NOT_ADMIN, 5)

    monkeypatch.setattr(services, "read_services", refused)
    dialog = _open(window, vnc=False)
    assert dialog.summary.text().startswith("Couldn't read the services on PC-1: access denied.")
    assert dialog.read_button.isEnabled()


def test_the_window_opens_from_the_command_on_the_hosts_own_connection_kind(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[bool] = []

    def run(dialog: QDialog) -> int:
        assert isinstance(dialog, ServicesDialog)
        assert dialog.help_button.place() == "commands-restart-a-service"
        opened.append(dialog._vnc)  # noqa: SLF001
        return 0

    monkeypatch.setattr(runner, "run_modal", run)
    monkeypatch.setattr(window.hosts, "connects_by_vnc", lambda _t: True)
    window.hosts.runner.run("restart-service", _target(window), window.hosts.show_outcome)
    _settle(window)
    assert opened == [True]


def _pinning(win: CapyWindow) -> ServicesDialog:
    return ServicesDialog(None, win.hosts.runner, _target(win), win.hosts.show_outcome,
                          vnc=False, pinning=win.hosts)  # fmt: skip


def _host_menu(win: CapyWindow) -> list[str]:
    menu = QMenu()
    win.hosts.fill_item_menu(menu, win.hosts.selected_items())
    return [a.text() for a in menu.actions() if a.text()]


def test_a_pin_asks_for_its_word_and_becomes_a_quick_command(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    words: list[str] = []

    def answer(dialog: QDialog) -> int:
        if isinstance(dialog, PinDialog):
            words.append(dialog.word.text())
            ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
            dialog.word.setText("Folder")
            assert not ok.isEnabled() and not dialog.clash.isHidden()
            dialog.word.setText("Updates")
            assert ok.isEnabled() and dialog.clash.isHidden()
        return ACCEPT

    monkeypatch.setattr(services_window, "run_modal", answer)
    window.hosts.set_quick_commands(["user-folder"])
    dialog = _pinning(window)
    _settle(window)
    _pick(dialog, "wuauserv")
    assert dialog.pin_button.text() == "&Pin…"
    dialog.pin_button.click()
    assert words == ["wuauserv"]
    pin_id = "service:wuauserv"
    assert window.hosts.prefs["pinned_services"] == [
        {"name": "wuauserv", "display": "Windows Update", "word": "Updates"}
    ]
    assert window.hosts.quick_commands() == ("user-folder", pin_id)
    assert dialog.pin_button.text() == "&Unpin" and dialog.picked() == FOUND[4]
    row = next(i for i in dialog._items() if i.text(3) == "wuauserv")  # noqa: SLF001
    assert row.data(0, services_window.PINNED) is True
    assert row.toolTip(0) == "Windows Update\nPinned to your quick commands"
    button = window.hosts.details.buttons[f"quick:{pin_id}"]
    assert button.text() == "Updates" and button.toolTip() == "Restart Windows Update"
    assert "Restart Windows Update…" in _host_menu(window)
    admin = [c.id for c in host_commands.in_group(host_commands.Group.ADMIN)]
    assert admin[-2:] == ["restart-service", pin_id]
    window.hosts.set_quick_commands(["user-folder"])
    assert window.hosts.quick_word_taken("updates") and window.hosts.quick_word_taken("Events")
    window.hosts.set_quick_commands(["user-folder", pin_id])
    dialog.pin_button.click()
    assert window.hosts.prefs["pinned_services"] == []
    assert window.hosts.quick_commands() == ("user-folder",)
    assert not window.hosts.quick_word_taken("Updates")
    assert pin_id not in window.hosts.host_actions


def test_a_long_short_name_leaves_the_word_empty_and_pin_off(
    window: CapyWindow, qapp: QApplication
) -> None:
    box = PinDialog(None, FOUND[0], lambda _word: False)
    assert box.word.text() == "BITS"
    box = PinDialog(None, FOUND[3], lambda _word: False)
    ok = box.buttons.button(QDialogButtonBox.StandardButton.Ok)
    assert box.word.text() == "" and not ok.isEnabled()
    QTest.keyClicks(box.word, "two words")
    assert box.word.text() == "twowords"


def test_the_print_spooler_pins_as_the_built_in_command(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(services_window, "run_modal", lambda _d: pytest.fail("no word window"))
    window.hosts.set_quick_commands([])
    dialog = _pinning(window)
    _settle(window)
    _pick(dialog, "Spooler")
    dialog.pin_button.click()
    assert window.hosts.quick_commands() == ("spooler",)
    assert window.hosts.prefs.get("pinned_services", []) == []
    dialog.pin_button.click()
    assert window.hosts.quick_commands() == ()


def test_a_pinned_service_asks_then_restarts_and_its_pins_load_at_start(
    window: CapyWindow, pc: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.pin_service("tvnserver", "TightVNC Server", "TightVNC")
    asked = _asked(monkeypatch)
    window.hosts.runner.run("service:tvnserver", _target(window), window.hosts.show_outcome)
    _settle(window)
    assert asked[0].heading.text() == "<b>Restart TightVNC Server on PC-1?</b>"
    assert "loses the connection" in asked[0].text.text()
    assert pc == [("restart", "192.0.2.1", "tvnserver", {"dependents": True})]
    assert window.hosts._history[-1].service == "TightVNC Server"  # noqa: SLF001
    kept = window.hosts.prefs["pinned_services"]
    host_commands.set_pins(())
    assert host_commands.pins_from(kept) == (
        host_commands.Pin("tvnserver", "TightVNC Server", "TightVNC"),
    )


def test_the_chooser_lists_pins_under_admin_tools_and_an_untick_keeps_them_listed(
    window: CapyWindow,
) -> None:
    from capypanel.ui.hosts_tool.quick_chooser import ID, QuickChooser

    window.hosts.pin_service("wuauserv", "Windows Update", "Updates")
    chooser = QuickChooser(window.hosts.quick_commands(), {})
    chooser.changed.connect(window.hosts.set_quick_commands)
    rows = [chooser.table.topLevelItem(i) for i in range(chooser.table.topLevelItemCount())]
    pinned = next(r for r in rows if r is not None and r.data(0, ID) == "service:wuauserv")
    assert (pinned.text(0), pinned.text(1)) == ("Restart Windows Update…", "Updates")
    assert chooser.count.text().startswith("5 of 16 ticked")
    pinned.setCheckState(0, Qt.CheckState.Unchecked)
    assert "service:wuauserv" not in window.hosts.quick_commands()
    assert window.hosts.pinned_service("wuauserv")
    pinned.setCheckState(0, Qt.CheckState.Checked)
    assert "service:wuauserv" in window.hosts.quick_commands()


def test_kept_pins_skip_damaged_entries_and_sit_after_services() -> None:
    kept = [
        {"name": "wuauserv", "display": "Windows Update", "word": "Updates and more"},
        {"name": "WUAUSERV", "display": "Twice", "word": "Again"},
        {"name": "", "display": "No name", "word": "Empty"}, "junk", {"name": 3},
    ]  # fmt: skip
    pins = host_commands.pins_from(kept)
    assert pins == (host_commands.Pin("wuauserv", "Windows Update", "Updates a"),)
    host_commands.set_pins(pins)
    assert host_commands.quick_from(["printers", "service:wuauserv", "services", "status"]) == (
        "status", "services", "service:wuauserv", "printers",
    )  # fmt: skip
    assert host_commands.command("service:wuauserv").service == "Windows Update"
    with pytest.raises(KeyError):
        host_commands.command("service:gone")
