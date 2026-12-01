import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog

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
from capypanel.ui.hosts_tool.services_window import ServicesDialog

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
        "VNC SERVER, FOR CONNECTING TO PC-1", "No VNC server is installed as a service on PC-1.",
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
        opened.append(dialog._vnc)  # noqa: SLF001
        return 0

    monkeypatch.setattr(runner, "run_modal", run)
    monkeypatch.setattr(window.hosts, "connects_by_vnc", lambda _t: True)
    window.hosts.runner.run("restart-service", _target(window), window.hosts.show_outcome)
    _settle(window)
    assert opened == [True]
