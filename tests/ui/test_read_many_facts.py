import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMenu

from capypanel.core import settings
from capypanel.core.hosts import facts_store, listfile
from capypanel.core.hosts.accounts import Link, Scope
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import checks, inventory, status
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_ui
from capypanel.ui.hosts_tool import tool as hosts_module
from capypanel.ui.hosts_tool.host_state import PendingPower
from capypanel.ui.hosts_tool.runner import HostTarget
from capypanel.ui.menus import label

GB = 1024**3
BOOT = datetime(2026, 11, 20, 8, 0, tzinfo=UTC)
PC = PcFacts("Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk 3000", "SAMPLE7Q2X", "1.2.3", GB)
READ = Found(space=DiskSpace(40 * GB, 256 * GB), restarted=BOOT, pc=PC)
GONE = RemoteError(Reason.UNREACHABLE)


def _open(folder: Path, hosts: int = 3) -> CapyWindow:
    (folder / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    for number in range(1, hosts + 1):
        hl, _host = hl.add_host(f"PC-{number}", office.id, address=f"192.0.2.{number}")
    hl, _host = hl.add_host("Desk 4", office.id)
    listfile.save(folder / "office.json", hl, expected=None)
    win = CapyWindow(settings.resolve_paths(folder), {"schema": 1})
    win.hosts.open_list(folder / "office.json")
    return win


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    win = _open(tmp_path)
    yield win
    win.close()


def _id(win: CapyWindow, name: str) -> str:
    assert win.hosts.document is not None
    return next(h.id for h in win.hosts.document.hosts.hosts if h.name == name)


def _wait(win: CapyWindow) -> None:
    deadline = time.monotonic() + 10
    while win.hosts._run is not None or win.hosts.runner.busy():
        QApplication.processEvents()
        assert time.monotonic() < deadline, "the read never finished"
    QApplication.processEvents()


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    plan: dict[str, Any] = {"seen": []}

    def run(address: str, wanted: Checks) -> Found:
        plan["seen"].append((address, wanted))
        return plan.get(address, READ)

    monkeypatch.setattr(checks, "run", run)
    return plan


def test_the_command_sits_beside_refresh_on_the_toolbar_a_selection_and_a_group(
    window: CapyWindow,
) -> None:
    hosts = window.hosts
    bar = hosts.toolbar
    assert bar.facts_button.text().strip() == "Read PC facts"
    assert bar.facts_button.toolTip() == "Read the PC facts of every host shown"
    assert bar.facts_button.isEnabled()
    assert hosts.document is not None
    menu = QMenu()
    hosts.fill_group_menu(menu, hosts.document.hosts.groups[0])
    assert [label(a) for a in menu.actions() if a.text()][-2:] == [
        "Re&fresh group", "Re&ad PC facts of the group",
    ]  # fmt: skip
    hosts.table.select_ids([_id(window, "PC-1"), _id(window, "PC-2")])
    menu = QMenu()
    hosts.fill_item_menu(menu, hosts.selected_items())
    texts = [label(a) for a in menu.actions() if a.text()]
    at = texts.index("Re&fresh 2 hosts")
    assert texts[at + 1] == "Re&ad PC facts of 2 hosts"


def test_reading_many_fills_the_facts_names_each_failure_and_saves_once(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    answers["192.0.2.2"] = Found(facts_error=GONE, pc_error=GONE)
    saves: list[int] = []
    save = facts_store.save
    monkeypatch.setattr(
        facts_store, "save", lambda where, ours: saves.append(len(ours)) or save(where, ours)
    )
    hosts = window.hosts
    hosts.commands.read_facts_shown.trigger()
    assert hosts._progress.text().startswith("Reading PC facts: ")
    assert not hosts.toolbar.facts_button.isEnabled()
    _wait(window)
    wanted = {w for _address, w in answers["seen"]}
    assert len(answers["seen"]) == 3 and len(wanted) == 1
    [one] = wanted
    assert (one.status, one.users, one.facts, one.pc, one.card) == (True, False, True, True, True)
    first = hosts.facts_of(_id(window, "PC-1"))
    assert first is not None and first.pc == PC and first.restarted == BOOT and not first.reading
    failed = hosts.facts_of(_id(window, "PC-2"))
    assert failed is not None and failed.pc is None and failed.pc_error is GONE
    assert not hosts._unread(_id(window, "PC-2"))
    said = window.statusBar().currentMessage()
    assert said == "PC facts read on 2 hosts. 1 host couldn't be read: PC-2."
    assert saves == [2]
    where = facts_store.places(tmp_path / "office.json", window.paths.user_dir)
    assert set(facts_store.load(where)) == {_id(window, "PC-1"), _id(window, "PC-3")}
    assert hosts.toolbar.facts_button.isEnabled()


def test_a_failed_read_for_many_keeps_what_was_known(
    window: CapyWindow, answers: dict[str, Any]
) -> None:
    window.hosts.read_many_facts(window.hosts.visible_items())
    _wait(window)
    answers["192.0.2.1"] = Found(facts_error=GONE, pc_error=GONE)
    window.hosts.read_many_facts(window.hosts.visible_items())
    _wait(window)
    facts = window.hosts.facts_of(_id(window, "PC-1"))
    assert facts is not None and facts.pc == PC and facts.pc_error is GONE
    assert facts.space == DiskSpace(40 * GB, 256 * GB)


def test_more_than_fifty_hosts_are_asked_about_first(
    qapp: QApplication, tmp_path: Path, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    win = _open(tmp_path, hosts=51)
    asked: list[tuple[str, str, str]] = []

    def no(_parent: object, title: str, text: str, button: str) -> bool:
        asked.append((title, text, button))
        return False

    monkeypatch.setattr(hosts_module, "confirm", no)
    win.hosts.read_many_facts(win.hosts.visible_items())
    assert asked == [("Read PC facts", "Read the PC facts of 51 hosts?", "Read")]
    assert win.hosts._run is None and answers["seen"] == []
    monkeypatch.setattr(hosts_module, "confirm", lambda *_a: True)
    win.hosts.read_many_facts(win.hosts.visible_items())
    _wait(win)
    assert len(answers["seen"]) == 51
    assert win.statusBar().currentMessage() == "PC facts read on 51 hosts."
    win.close()


def test_a_typed_account_a_pc_turns_away_is_tried_once_and_asked_about(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    typo = Account("EXAMPLE\\admin", "typo")
    window.hosts.accounts.use(Link(typo.user, Scope.ALL), typo, remember=False)
    refused = RemoteError(Reason.REJECTED, 1326)
    for number in (1, 2, 3):
        answers[f"192.0.2.{number}"] = Found(facts_error=refused, pc_error=refused)
    asked: list[str] = []

    def cancel(dialog: check_ui.AccountDialog) -> int:
        asked.append(dialog.findChildren(QLabel)[0].text())
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(check_ui.AccountDialog, "exec", cancel)
    window.hosts.read_many_facts(window.hosts.visible_items())
    _wait(window)
    assert len(answers["seen"]) == 1 and answers["seen"][0][1].account == typo
    [text] = asked
    assert "rejected the account “EXAMPLE\\admin”" in text and text.startswith("“PC-")


def test_a_pc_restarted_from_capypanel_gets_its_last_restart_read_when_it_answers(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    hosts = window.hosts
    key = _id(window, "PC-1")
    monkeypatch.setattr(checks, "run", lambda _address, _wanted: READ)
    hosts.read_many_facts([h for h in hosts.visible_items() if h.id == key])
    _wait(window)
    old = hosts.facts_of(key)
    assert old is not None and old.pc == PC and old.restarted == BOOT
    back = datetime.now(UTC).replace(microsecond=0)
    monkeypatch.setattr(inventory, "disk_space", lambda *_a: DiskSpace(39 * GB, 256 * GB))
    monkeypatch.setattr(inventory, "last_restart", lambda *_a: back)
    pending = PendingPower(
        True, back - timedelta(minutes=2), back, name="PC-1", address="192.0.2.1"
    )
    hosts._back(key, replace(pending, went_down=True))
    _wait(window)
    facts = hosts.facts_of(key)
    assert (
        facts is not None
        and facts.restarted == back
        and facts.space == DiskSpace(39 * GB, 256 * GB)
    )
    assert facts.pc == old.pc and facts.pc_at == old.pc_at


@pytest.fixture
def pinged(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    plan: dict[str, Any] = {"off": set(), "read": []}

    def probe(address: str, _ports: object) -> tuple[Status, None]:
        return (Status.OFFLINE if address in plan["off"] else Status.ONLINE), None

    def reads(answer: object) -> Any:
        return lambda address, _account: plan["read"].append(address) or answer

    monkeypatch.setattr(status, "probe", probe)
    monkeypatch.setattr(inventory, "disk_space", reads(DiskSpace(40 * GB, 256 * GB)))
    monkeypatch.setattr(inventory, "last_restart", reads(BOOT))
    monkeypatch.setattr(inventory, "pc_facts", reads(PC))
    return plan


def _status(win: CapyWindow, name: str) -> str:
    table = win.hosts.table
    return table._rows[_id(win, name)].text(table.STATUS)


def test_reading_many_asks_status_first_and_a_pc_that_doesn_t_answer_is_offline_unread(
    window: CapyWindow, pinged: dict[str, Any]
) -> None:
    pinged["off"].add("192.0.2.2")
    window.hosts.commands.read_facts_shown.trigger()
    _wait(window)
    assert (_status(window, "PC-1"), _status(window, "PC-2")) == ("Online", "Offline")
    assert "192.0.2.2" not in pinged["read"] and "192.0.2.1" in pinged["read"]
    off = window.hosts.facts_of(_id(window, "PC-2"))
    assert off is not None and isinstance(off.pc_error, RemoteError)
    assert off.pc_error.reason is Reason.UNREACHABLE


def test_a_host_s_facts_read_on_its_own_ask_its_status_first(
    window: CapyWindow, pinged: dict[str, Any]
) -> None:
    pinged["off"].add("192.0.2.2")
    runner = window.hosts.runner
    for name, address in (("PC-1", "192.0.2.1"), ("PC-2", "192.0.2.2")):
        runner.read_facts(HostTarget(_id(window, name), name, address))
        _wait(window)
    assert (_status(window, "PC-1"), _status(window, "PC-2")) == ("Online", "Offline")
    assert pinged["read"] == ["192.0.2.1", "192.0.2.1", "192.0.2.1"]
    on, off = window.hosts.facts_of(_id(window, "PC-1")), window.hosts.facts_of(_id(window, "PC-2"))
    assert on is not None and on.pc == PC and not on.reading
    assert off is not None and off.pc is None and not off.reading
    assert isinstance(off.pc_error, RemoteError) and off.pc_error.reason is Reason.UNREACHABLE
