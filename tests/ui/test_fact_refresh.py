import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtWidgets import QApplication

from capypanel.core import settings
from capypanel.core.hosts import facts_store, listfile
from capypanel.core.hosts.accounts import Link, Scope
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import checks, inventory, status
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.core.remote.status import Status
from capypanel.ui.hosts_tool.runner import HostTarget

GB = 1024**3
BOOT = datetime(2026, 11, 20, 8, 0, tzinfo=UTC)
PC = PcFacts("Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk 3000", "SAMPLE7Q2X", "1.2.3", GB)
NAMES = ("PC-1", "PC-2", "PC-3")


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    for number, name in enumerate(NAMES, start=1):
        hl, _host = hl.add_host(name, office.id, address=f"192.0.2.{number}")
    listfile.save(tmp_path / "office.json", hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(tmp_path / "office.json")
    yield win
    win.close()


def _id(win: CapyWindow, name: str) -> str:
    assert win.hosts.document is not None
    return next(h.id for h in win.hosts.document.hosts.hosts if h.name == name)


def _refresh(win: CapyWindow, *, users: bool = False) -> None:
    win.hosts.check_hosts(win.hosts.visible_items(), status=True, users=users)
    deadline = time.monotonic() + 10
    while win.hosts._run is not None:
        QApplication.processEvents()
        assert time.monotonic() < deadline, "Refresh never finished"


@pytest.fixture
def seen(monkeypatch: pytest.MonkeyPatch) -> list[Checks]:
    asked: list[Checks] = []

    def run(_address: str, wanted: Checks) -> Found:
        asked.append(wanted)
        if not wanted.facts:
            return Found(Status.ONLINE)
        return Found(Status.ONLINE, space=DiskSpace(40 * GB, 256 * GB), restarted=BOOT)

    monkeypatch.setattr(checks, "run", run)
    return asked


def test_a_refresh_also_reads_last_restart_and_free_space_and_keeps_them_once(
    window: CapyWindow, seen: list[Checks], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    saves: list[int] = []
    save = facts_store.save
    monkeypatch.setattr(
        facts_store, "save", lambda where, ours: saves.append(len(ours)) or save(where, ours)
    )
    _refresh(window)
    assert [w.facts for w in seen] == [True, True, True] and not any(w.pc for w in seen)
    for name in NAMES:
        facts = window.hosts.facts_of(_id(window, name))
        assert facts is not None and not facts.reading
        assert facts.space == DiskSpace(40 * GB, 256 * GB) and facts.restarted == BOOT
        assert facts.pc is None and window.hosts._unread(_id(window, name))
    assert saves == [3]
    where = facts_store.places(tmp_path / "office.json", window.paths.user_dir)
    assert set(facts_store.load(where)) == {_id(window, name) for name in NAMES}


def test_the_status_check_that_runs_by_itself_reads_no_facts(
    window: CapyWindow, seen: list[Checks]
) -> None:
    window.hosts._auto_status_check()
    deadline = time.monotonic() + 10
    while window.hosts._run is not None:
        QApplication.processEvents()
        assert time.monotonic() < deadline
    assert len(seen) == 3 and not any(w.facts or w.pc for w in seen)
    assert window.hosts.facts_of(_id(window, "PC-1")) is None


def test_a_refresh_that_cant_read_them_leaves_the_kept_facts_as_they_were(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    hosts = window.hosts
    target = HostTarget(_id(window, "PC-1"), "PC-1", "192.0.2.1")
    hosts.facts_reading(target)
    hosts.keep_facts(target, quick=(DiskSpace(9 * GB, 256 * GB), BOOT - timedelta(days=30)))
    hosts.keep_facts(target, slow=PC)
    before = hosts.facts_of(target.key)
    refused = Found(Status.ONLINE, facts_error=RemoteError(Reason.NOT_ADMIN))
    monkeypatch.setattr(checks, "run", lambda _address, _wanted: refused)
    _refresh(window)
    assert hosts.facts_of(target.key) == before
    assert hosts.facts_of(_id(window, "PC-2")) is None
    fresh = Found(Status.ONLINE, space=DiskSpace(40 * GB, 256 * GB), restarted=BOOT)
    monkeypatch.setattr(checks, "run", lambda _address, _wanted: fresh)
    _refresh(window)
    after = hosts.facts_of(target.key)
    assert after is not None and after.restarted == BOOT and after.pc == PC
    assert before is not None and after.quick_at != before.quick_at and after.pc_at == before.pc_at


def test_a_saved_account_a_pc_turns_away_is_tried_once_and_every_status_is_still_checked(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    typo = Account("EXAMPLE\\admin", "typo")
    window.hosts.accounts.use(Link(typo.user, Scope.ALL), typo, remember=False)
    tried: list[tuple[str, Account | None]] = []

    def refused(address: str, account: Account | None = None) -> Any:
        tried.append((address, account))
        raise RemoteError(Reason.REJECTED, 1326)

    monkeypatch.setattr(status, "probe", lambda _address, _ports: (Status.ONLINE, None))
    monkeypatch.setattr(inventory, "disk_space", refused)
    monkeypatch.setattr(inventory, "last_restart", refused)
    _refresh(window)
    assert len(tried) == 1 and tried[0][1] == typo
    table = window.hosts.table
    shown = [table._rows[_id(window, name)].text(table.STATUS) for name in NAMES]
    assert shown == ["Online", "Online", "Online"]
    assert all(window.hosts.facts_of(_id(window, name)) is None for name in NAMES)


def test_a_host_whose_password_isnt_known_is_never_asked_for_by_a_status_refresh(
    window: CapyWindow, seen: list[Checks], help_boxes: list[tuple[str, str]]
) -> None:
    link = Link("EXAMPLE\\admin", Scope.PC, "192.0.2.2", name="PC-2")
    window.hosts.accounts.use(link, None, remember=False)
    _refresh(window)
    assert help_boxes == []
    assert sorted(w.facts for w in seen) == [False, True, True]
    assert window.hosts.facts_of(_id(window, "PC-2")) is None
    assert window.hosts.facts_of(_id(window, "PC-1")) is not None
