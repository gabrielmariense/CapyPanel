import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QMenu

from capypanel.core import settings
from capypanel.core.hosts import card, listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import access, checks, wake
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.inventory import PcFacts
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui.export_hosts import ExportDialog
from capypanel.ui.hosts_tool import tool as hosts_tool
from capypanel.ui.hosts_tool.host_state import Facts
from capypanel.ui.hosts_tool.runner import HostTarget, Outcome

PC = PcFacts("Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk 3000", "SAMPLE1", "1.0", 1)


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, lab = HostList().add_group("Lab A")
    for name, address in [("Desk 1", "192.0.2.1"), ("Desk 2", "192.0.2.2"),
                          ("Desk 3", "192.0.2.3")]:  # fmt: skip
        hl, _host = hl.add_host(name, lab.id, address=address)
    path = tmp_path / "lab.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []

    def send(mac: str, net: str = "") -> list[str]:
        found.append((mac, net))
        return ["255.255.255.255"]

    monkeypatch.setattr(wake, "send", send)
    monkeypatch.setattr(access, "check_reachable", lambda _a: pytest.fail("reached a PC"))
    return found


def _ids(win: CapyWindow) -> dict[str, str]:
    assert win.hosts.document is not None
    return {h.name: h.id for h in win.hosts.document.hosts.hosts}


def _card(win: CapyWindow, name: str, mac: str) -> None:
    host_id, now = _ids(win)[name], datetime.now(UTC)
    address = {"Desk 1": "192.0.2.1", "Desk 2": "192.0.2.2", "Desk 3": "192.0.2.3"}[name]
    pc = replace(PC, mac=mac, net="192.0.2.0/24")
    facts = Facts(now, address, False, False, pc=pc, pc_at=now)
    win.hosts._facts[host_id] = facts  # noqa: SLF001


def _target(win: CapyWindow, name: str) -> HostTarget:
    assert win.hosts.document is not None
    host = win.hosts.document.hosts.host(_ids(win)[name])
    assert host is not None
    return win.hosts._host_targets([host])[0]  # noqa: SLF001


def _wait(done: Callable[[], bool]) -> None:
    end = time.monotonic() + 5
    while not done() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert done()


def test_wake_sends_to_the_card_from_pc_facts_and_the_status_says_so(
    window: CapyWindow, sent: list[tuple[str, str]]
) -> None:
    tool, ids = window.hosts, _ids(window)
    _card(window, "Desk 1", "00:1A:2B:3C:4D:01")
    reports: list[Outcome] = []
    tool.runner.run("wake", _target(window, "Desk 1"), lambda _c, outcome: reports.append(outcome))
    assert sent == [("00:1A:2B:3C:4D:01", "192.0.2.0/24")]
    assert not reports[0].failed and reports[0].text.startswith("Wake sent to Desk 1 at ")
    when = check_texts.clock_text(tool._woken[ids["Desk 1"]].at)  # noqa: SLF001
    assert tool._cells(ids["Desk 1"]).status[0] == f"Wake sent {when}"  # noqa: SLF001
    assert tool._watch.isActive()  # noqa: SLF001


def test_a_pc_with_no_card_known_says_what_to_do(
    window: CapyWindow, sent: list[tuple[str, str]]
) -> None:
    tool = window.hosts
    reports: list[Outcome] = []
    tool.runner.run("wake", _target(window, "Desk 2"), lambda _c, outcome: reports.append(outcome))
    assert sent == [] and reports[0].failed
    assert reports[0].text == (
        "No MAC address is known for Desk 2: read its PC facts once while it's on."
    )


def test_a_pc_that_answers_is_back_online_and_one_that_doesn_t_is_told_why(
    window: CapyWindow, sent: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    tool, ids = window.hosts, _ids(window)
    for name, mac in (("Desk 1", "00:1A:2B:3C:4D:01"), ("Desk 2", "00:1A:2B:3C:4D:02")):
        _card(window, name, mac)
    told: list[tuple[str, str]] = []
    tool.notify_requested.connect(lambda title, body: told.append((title, body)))
    said: list[str] = []
    monkeypatch.setattr(tool._shell, "show_message", lambda text, _ms=0: said.append(text))  # noqa: SLF001
    assert tool.document is not None
    tool.wake_hosts(tool.document.hosts.hosts)
    assert said[-1] == (
        "Wake sent to 2 hosts. 1 host has no known MAC address and was skipped: Desk 3."
    )
    old = tool._woken[ids["Desk 2"]]  # noqa: SLF001
    tool._woken[ids["Desk 2"]] = replace(old, at=old.at - timedelta(minutes=6))  # noqa: SLF001
    monkeypatch.setattr(access, "check_reachable", lambda address: None)
    tool._watch_power()  # noqa: SLF001
    assert said[-1].startswith("Desk 2 didn't answer 5 minutes after the wake signal.")
    _wait(lambda: ids["Desk 1"] not in tool._woken)  # noqa: SLF001
    assert tool._status_found[ids["Desk 1"]][0] is Status.ONLINE  # noqa: SLF001
    assert told[-1][0] == "Desk 1 is back online"
    assert not tool._woken  # noqa: SLF001


def test_a_refresh_hears_the_card_on_this_subnet_and_wake_uses_the_newest(
    window: CapyWindow, sent: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    tool, ids = window.hosts, _ids(window)
    asked: list[Checks] = []

    def run(address: str, wanted: Checks) -> Found:
        asked.append(wanted)
        card = ("00:1A:2B:3C:4D:0" + address[-1], "192.0.2.0/24")
        return Found(Status.ONLINE, card=card if address != "192.0.2.3" else None)

    monkeypatch.setattr(checks, "run", run)
    tool.check_hosts(tool.visible_items(), status=True, users=False)
    _wait(lambda: tool._run is None)  # noqa: SLF001
    assert asked and all(w.card for w in asked)
    assert tool.wake_card(ids["Desk 2"]) == ("00:1A:2B:3C:4D:02", "192.0.2.0/24")
    assert tool.wake_card(ids["Desk 3"]) is None
    _card(window, "Desk 2", "00:1A:2B:3C:4D:22")
    assert tool.wake_card(ids["Desk 2"]) == ("00:1A:2B:3C:4D:22", "192.0.2.0/24")
    tool.table.select_ids([ids["Desk 1"]])
    texts = [label.text() for label in tool.details.findChildren(QLabel)]
    assert "Not read yet" in texts and "MAC address" in texts
    assert any("00:1A:2B:3C:4D:01" in text for text in texts)
    tool.list_switched()
    assert tool.document is not None
    tool.list_opened(tool._doc)  # noqa: SLF001
    assert tool.wake_card(ids["Desk 1"]) == ("00:1A:2B:3C:4D:01", "192.0.2.0/24")


def test_an_imported_mac_wakes_until_a_newer_one_is_read_and_the_report_carries_it(
    window: CapyWindow, sent: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    tool, ids = window.hosts, _ids(window)
    assert tool.document is not None
    host = tool.document.hosts.host(ids["Desk 3"])
    assert host is not None
    tool._commit(tool.document.hosts.update_host(card.with_mac(host, "00:1A:2B:3C:4D:33")))  # noqa: SLF001
    assert tool.wake_card(ids["Desk 3"]) == ("00:1A:2B:3C:4D:33", "")
    _card(window, "Desk 3", "00:1A:2B:3C:4D:3F")
    assert tool.wake_card(ids["Desk 3"]) == ("00:1A:2B:3C:4D:3F", "192.0.2.0/24")
    opened: list[ExportDialog] = []
    monkeypatch.setattr(hosts_tool, "run_modal", lambda d: opened.append(d) or 0)
    tool.export_hosts()
    report = opened[0]
    by_name = {h.name: h for h in tool.document.hosts.hosts}
    assert report.fields(by_name["Desk 3"], ";")[card.KEY] == "00:1A:2B:3C:4D:3F"
    assert report.fields(by_name["Desk 1"], ";")[card.KEY] == ""
    report.reject()


def _strip_texts(win: CapyWindow) -> list[str]:
    strips = win.hosts.details.findChildren(QFrame, "attentionStrip")
    return [label.text() for strip in strips for label in strip.findChildren(QLabel)]


def test_one_host_s_details_say_the_wake_until_the_pc_answers(
    window: CapyWindow, sent: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    tool, ids = window.hosts, _ids(window)
    _card(window, "Desk 1", "00:1A:2B:3C:4D:01")
    tool.table.select_ids([ids["Desk 1"]])
    assert _strip_texts(window) == []
    tool.runner.run("wake", _target(window, "Desk 1"), lambda _c, _o: None)
    when = check_texts.clock_text(tool._woken[ids["Desk 1"]].at)  # noqa: SLF001
    assert [t for t in _strip_texts(window) if t] == [
        f"<b>Wake sent {when}</b>",
        "Sent doesn't mean it's on: CapyPanel says when the PC answers.",
    ]
    monkeypatch.setattr(access, "check_reachable", lambda address: None)
    tool._watch_power()  # noqa: SLF001
    _wait(lambda: ids["Desk 1"] not in tool._woken)  # noqa: SLF001
    assert _strip_texts(window) == []


def test_wake_is_first_in_the_power_menus_for_one_host_and_several(
    window: CapyWindow, sent: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    tool, ids = window.hosts, _ids(window)
    tool.table.select_ids([ids["Desk 1"]])
    tool.details.power_menu.aboutToShow.emit()
    assert [a.text() for a in tool.details.power_menu.actions()][:2] == ["Wake", "Restart…"]
    assert tool.document is not None
    hosts = tool.document.hosts.hosts
    menu = QMenu()
    tool.fill_item_menu(menu, hosts)
    groups = {a.text(): a.menu() for a in menu.actions() if a.menu() is not None}
    power = groups["Power"]
    assert isinstance(power, QMenu) and power.actions()[0].text() == "Wake 3 hosts"
    woke: list[Any] = []
    monkeypatch.setattr(tool, "wake_hosts", lambda found: woke.append(found))
    monkeypatch.setattr(tool, "selected_items", lambda: hosts)
    power.actions()[0].trigger()
    assert woke == [hosts]
