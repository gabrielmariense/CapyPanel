import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtWidgets import QApplication

from capypanel.core import settings
from capypanel.core.hosts import facts_store, listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import inventory
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.ui.hosts_tool.runner import HostTarget

GB = 1024**3
PC = PcFacts(
    "Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk 3000", "SAMPLE7Q2X", "1.2.3", 16 * GB
)
GONE = "Not reached: the PC didn't answer"


def _open(folder: Path) -> CapyWindow:
    (folder / settings.PORTABLE_MARKER).touch()
    path = folder / "office.json"
    if not path.exists():
        hl, office = HostList().add_group("Office")
        for name, address in [("PC-1", "192.0.2.1"), ("PC-2", "192.0.2.2")]:
            hl, _host = hl.add_host(name, office.id, address=address)
        listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(folder), {"schema": 1})
    win.hosts.open_list(path)
    return win


def _hosts(win: CapyWindow) -> HostList:
    assert win.hosts.document is not None
    return win.hosts.document.hosts


def _answering(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inventory, "disk_space", lambda *_a: DiskSpace(40 * GB, 222 * GB))
    monkeypatch.setattr(inventory, "last_restart", lambda *_a: datetime.now(UTC))
    monkeypatch.setattr(inventory, "pc_facts", lambda *_a: PC)


def _silent(monkeypatch: pytest.MonkeyPatch) -> None:
    def gone(*_a: Any) -> None:
        raise RemoteError(Reason.UNREACHABLE)

    for read in ("disk_space", "last_restart", "pc_facts"):
        monkeypatch.setattr(inventory, read, gone)


def _read(win: CapyWindow, name: str) -> HostTarget:
    host = next(h for h in _hosts(win).hosts if h.name == name)
    win.hosts.table.select_ids([host.id])
    target = win.hosts.selected_target()
    assert target is not None
    win.hosts.runner.read_facts(target)
    deadline = time.monotonic() + 10
    while win.hosts.runner.busy():
        QApplication.processEvents()
        assert time.monotonic() < deadline, "the facts read never finished"
    QApplication.processEvents()
    return target


def _kept(folder: Path) -> dict[str, facts_store.KeptFacts]:
    where = facts_store.places(folder / "office.json", settings.resolve_paths(folder).user_dir)
    return facts_store.load(where)


def test_facts_read_once_are_there_the_next_time_capypanel_opens(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answering(monkeypatch)
    first = _open(tmp_path)
    target = _read(first, "PC-1")
    first.close()
    assert (tmp_path / "office.facts").exists()
    _silent(monkeypatch)
    again = _open(tmp_path)
    facts = again.hosts.facts_of(target.key)
    assert facts is not None and not facts.reading and facts.pc == PC
    assert facts.space == DiskSpace(40 * GB, 222 * GB) and facts.pc_at is not None
    again.hosts.table.select_ids([target.key])
    qapp.processEvents()
    assert again.hosts.details.shown_value("serial") == "SAMPLE7Q2X"
    assert not again.hosts._unread(target.key)
    other = next(h.id for h in _hosts(again).hosts if h.name == "PC-2")
    assert again.hosts.facts_of(other) is None and again.hosts._unread(other)
    again.close()


def test_a_read_that_fails_keeps_the_facts_it_had_and_says_why(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answering(monkeypatch)
    win = _open(tmp_path)
    target = _read(win, "PC-1")
    first, before = win.hosts.facts_of(target.key), _kept(tmp_path)
    assert first is not None
    _silent(monkeypatch)
    _read(win, "PC-1")
    facts = win.hosts.facts_of(target.key)
    assert facts is not None and not facts.reading
    assert facts.pc == PC and isinstance(facts.pc_error, RemoteError)
    assert facts.read == first.read
    details = win.hosts.details
    assert details.shown_value("serial") == "SAMPLE7Q2X"
    assert details.shown_value("space") == "40.0 GB of 222 GB"
    assert details.shown_value("facts_error") == GONE
    assert _kept(tmp_path) == before
    _answering(monkeypatch)
    _read(win, "PC-1")
    assert win.hosts.details.shown_value("facts_error") == ""
    fresh = win.hosts.facts_of(target.key)
    assert fresh is not None and fresh.pc_error is None and fresh.read > first.read
    win.close()


def test_a_removed_host_and_a_new_address_drop_what_was_kept(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answering(monkeypatch)
    win = _open(tmp_path)
    one, two = _read(win, "PC-1"), _read(win, "PC-2")
    assert set(_kept(tmp_path)) == {one.key, two.key}
    assert win.hosts._commit(_hosts(win).remove_hosts([one.key]))
    assert set(_kept(tmp_path)) == {two.key} and win.hosts.facts_of(one.key) is None
    host = _hosts(win).host(two.key)
    assert host is not None
    assert win.hosts._commit(_hosts(win).update_host(replace(host, address="192.0.2.99")))
    assert win.hosts.facts_of(two.key) is None and win.hosts._unread(two.key)
    win.close()
    again = _open(tmp_path)
    assert again.hosts.facts_of(two.key) is None
    again.close()


def test_an_answer_from_the_address_a_host_had_before_is_dropped(
    qapp: QApplication, tmp_path: Path
) -> None:
    win = _open(tmp_path)
    host = _hosts(win).hosts[0]
    now = HostTarget(host.id, host.name, host.connect_address)
    win.hosts.facts_reading(now)
    win.hosts.keep_facts(HostTarget(host.id, host.name, "192.0.2.50"), slow=PC)
    facts = win.hosts.facts_of(host.id)
    assert facts is not None and facts.pc is None and facts.reading
    win.hosts.list_switched()
    win.hosts.keep_facts(now, slow=PC)
    assert win.hosts.facts_of(host.id) is None and _kept(tmp_path) == {}
    win.close()


def test_the_example_hosts_are_never_kept(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answering(monkeypatch)
    win = _open(tmp_path)
    win.hosts.show_sample()
    assert win.hosts.sample_shown()
    target = _read(win, "PC-1")
    assert set(_kept(tmp_path)) == {target.key}
    win.close()
