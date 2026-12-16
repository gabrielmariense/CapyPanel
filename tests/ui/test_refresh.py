import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QWidgetAction

from capypanel.core import settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.accounts import Link, Scope
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import checks
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_ui
from capypanel.ui.hosts_tool import tool as hosts_module
from capypanel.ui.hosts_tool.runner import HostTarget
from capypanel.ui.hosts_tool.settings import HostsSettings
from capypanel.ui.list_workspace import workspace as workspace_module
from capypanel.ui.menus import label
from capypanel.ui.themes import engine as themes

DESK = Session("ana", "CORP", "console", "active", None)


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    hl, inner = hl.add_group("Desks", parent=office.id)
    for name, group, address in [
        ("PC-1", office.id, "10.0.0.1"), ("PC-2", inner.id, "10.0.0.2"),
        ("PC-3", inner.id, "10.0.0.3"), ("Desk 4", office.id, ""),
    ]:  # fmt: skip
        hl, _host = hl.add_host(name, group, address=address)
    path = tmp_path / "office.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


def _ids(win: CapyWindow, *names: str) -> list[str]:
    assert win.hosts.document is not None
    return [h.id for h in win.hosts.document.hosts.hosts if h.name in names]


def _wait(win: CapyWindow) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if win.hosts._run is None:
            return
    pytest.fail("Refresh never finished")


def _cells(win: CapyWindow, name: str) -> tuple[str, str]:
    table = win.hosts.table
    for index in range(table.topLevelItemCount()):
        item = table.topLevelItem(index)
        if item is not None and item.text(0) == name:
            return item.text(table.STATUS), item.text(table.USER)
    raise AssertionError(name)


def _user_tip(win: CapyWindow, name: str) -> str:
    table = win.hosts.table
    for index in range(table.topLevelItemCount()):
        item = table.topLevelItem(index)
        if item is not None and item.text(0) == name:
            return item.toolTip(table.USER)
    raise AssertionError(name)


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    plan: dict[str, Any] = {"seen": []}

    def run(address: str, wanted: Checks) -> Found:
        plan["seen"].append((address, wanted.status, wanted.users, wanted.account))
        answer: Any = plan.get(address, Found(Status.ONLINE, (DESK,)))
        return answer if isinstance(answer, Found) else answer(wanted)

    monkeypatch.setattr(checks, "run", run)
    return plan


def test_checking_selected_hosts_fills_the_status_and_user_columns(
    window: CapyWindow, answers: dict[str, Any]
) -> None:
    answers["10.0.0.2"] = Found(Status.OFFLINE, users_error=RemoteError(Reason.UNREACHABLE))
    answers["10.0.0.1"] = Found(Status.ONLINE, (DESK,), answered=("10.0.0.1", 445))
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-2", "Desk 4"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert _cells(window, "PC-1") == ("Online", "CORP\\ana")
    assert _cells(window, "PC-2") == ("Offline", "Unreachable")
    first = window.hosts.table._rows[_ids(window, "PC-1")[0]]
    assert "Answered at 10.0.0.1, port 445." in first.toolTip(window.hosts.table.STATUS)
    assert _cells(window, "PC-3") == ("Not checked", "")
    assert {a for a, *_ in answers["seen"]} == {"10.0.0.1", "10.0.0.2"}
    window.hosts.table.select_ids(_ids(window, "PC-1"))
    assert window.hosts.details.shown_value("users") == "CORP\\ana"


def test_status_never_connects_to_a_vnc_port(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[tuple[int, ...]] = []
    monkeypatch.setattr(
        checks, "run", lambda _address, wanted: asked.append(wanted.ports) or Found(Status.ONLINE)
    )
    window.hosts.table.select_ids(_ids(window, "PC-1"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=True, users=False)
    _wait(window)
    tools = [entry.item for entry in window.hosts.connector.catalogs.tools.all()]
    vnc = {tool.port for tool in tools if tool.kind == "vnc"}
    assert 5900 in vnc and len(asked) == 1
    assert not vnc & set(asked[0]) and {445, 3389} <= set(asked[0])


def test_status_only_doesnt_read_users(window: CapyWindow, answers: dict[str, Any]) -> None:
    answers["10.0.0.1"] = Found(Status.ONLINE)
    window.hosts.table.select_ids(_ids(window, "PC-1"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=True, users=False)
    _wait(window)
    assert answers["seen"] == [("10.0.0.1", True, False, None)]
    assert _cells(window, "PC-1") == ("Online", "")


def test_a_removed_host_no_longer_counts_as_online(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-2"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=True, users=False)
    _wait(window)
    assert "2 online" in window.hosts.status_label.text()
    monkeypatch.setattr(workspace_module, "confirm", lambda *_args: True)
    assert window.hosts.document is not None
    window.hosts.remove_items([h for h in window.hosts.document.hosts.hosts if h.name == "PC-1"])
    assert "1 online" in window.hosts.status_label.text()


def _pick_group(window: CapyWindow, name: str) -> None:
    assert window.hosts.document is not None
    group = next(g for g in window.hosts.document.hosts.groups if g.name == name)
    window.hosts.nav.select_group(group.id)
    window.hosts._show_items()


def test_refresh_checks_every_host_shown_even_with_nothing_selected(
    window: CapyWindow, answers: dict[str, Any]
) -> None:
    _pick_group(window, "Desks")
    assert window.hosts.table.selected_ids() == []
    window.hosts.toolbar.refresh_button.click()
    _wait(window)
    assert sorted(a for a, *_ in answers["seen"]) == ["10.0.0.2", "10.0.0.3"]


def test_refresh_all_has_no_panel_and_a_choice_kept_from_it_is_ignored(
    qapp: QApplication, tmp_path: Path, answers: dict[str, Any]
) -> None:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    hl, _host = hl.add_host("PC-1", office.id, address="10.0.0.1")
    listfile.save(tmp_path / "office.json", hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.prefs["refresh"] = {"status": False, "users": False}
    win.hosts.open_list(tmp_path / "office.json")
    button = win.hosts.toolbar.refresh_button
    assert button.contextMenuPolicy() is not Qt.ContextMenuPolicy.CustomContextMenu
    assert not hasattr(win.hosts, "refresh_panel")
    button.click()
    _wait(win)
    assert [(a, s, u) for a, s, u, _account in answers["seen"]] == [("10.0.0.1", True, True)]
    win.close()


def test_f5_checks_status_and_users(window: CapyWindow, answers: dict[str, Any]) -> None:
    _pick_group(window, "Desks")
    f5 = window.hosts.commands.refresh_shown
    assert f5.shortcut().toString() == "F5" and f5 in window.hosts.actions()
    f5.trigger()
    _wait(window)
    assert sorted(a for a, *_ in answers["seen"]) == ["10.0.0.2", "10.0.0.3"]
    assert {(status, users) for _a, status, users, _acc in answers["seen"]} == {(True, True)}


def test_a_refusal_asks_for_an_account_and_retries_only_those_hosts(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def admins_only(wanted: Checks) -> Found:
        if wanted.account is None:
            return Found(Status.ONLINE, users_error=RemoteError(Reason.NOT_ADMIN, 259))
        return Found(Status.ONLINE, (DESK,))

    answers["10.0.0.3"] = admins_only
    asked: list[str] = []

    def type_account(dialog: check_ui.AccountDialog) -> int:
        asked.append(dialog.windowTitle())
        uses.extend(dialog.use_for.itemText(i) for i in range(dialog.use_for.count()))
        dialog.user.setText("CORP\\admin")
        dialog.password.setText("pw")
        return QDialog.DialogCode.Accepted

    uses: list[str] = []
    monkeypatch.setattr(check_ui.AccountDialog, "exec", type_account)
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-3"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    _wait(window)
    assert asked == ["Account for other PCs"]
    assert uses == ["This PC (PC-3)", "Every PC in group Office › Desks",
                    "Every PC in group Office", "Every PC"]  # fmt: skip
    retried = [(a, acc) for a, _s, _u, acc in answers["seen"] if acc is not None]
    assert retried == [("10.0.0.3", Account("CORP\\admin", "pw"))]
    assert _cells(window, "PC-3")[1] == "CORP\\ana"
    [kept] = window.hosts.kept_logins()
    assert (kept.used_for, kept.user, kept.saved) == ("PC-3 (10.0.0.3)", "CORP\\admin", False)

    answers["seen"].clear()
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    used = {a: acc for a, _s, _u, acc in answers["seen"]}
    assert used == {"10.0.0.1": None, "10.0.0.3": Account("CORP\\admin", "pw")}
    kept.forget()
    assert window.hosts.accounts.known("CORP\\admin") is None


def test_a_rejected_typed_account_is_never_tried_on_the_other_hosts(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.accounts.use(Link("CORP\\admin", Scope.ALL), Account("CORP\\admin", "typo"),
                              remember=False)  # fmt: skip
    rejected = Found(Status.ONLINE, users_error=RemoteError(Reason.REJECTED, 1326))
    for address in ("10.0.0.1", "10.0.0.2", "10.0.0.3"):
        answers[address] = rejected
    monkeypatch.setattr(check_ui.AccountDialog, "exec", lambda _self: QDialog.DialogCode.Rejected)
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-2", "PC-3"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert len(answers["seen"]) == 1


def _question(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    asked: list[str] = []

    def cancel(dialog: check_ui.AccountDialog) -> int:
        asked.append(dialog.findChildren(QLabel)[0].text())
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(check_ui.AccountDialog, "exec", cancel)
    return asked


def test_a_host_refusing_a_proven_account_never_stops_the_others(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = Account("CORP\\admin", "right")
    window.hosts.accounts.use(Link(admin.user, Scope.ALL), admin, remember=False)
    answers["10.0.0.2"] = Found(Status.ONLINE, users_error=RemoteError(Reason.REJECTED, 5))
    asked = _question(monkeypatch)
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-2", "PC-3"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert sorted(a for a, *_ in answers["seen"]) == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    assert _cells(window, "PC-3")[1] == "CORP\\ana"
    [text] = asked
    assert "1 computer didn't let “CORP\\admin” see who is logged on" in text
    assert text.endswith("PC-2")


def test_a_pc_marked_don_t_ask_is_still_read_but_never_named_in_the_account_question(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    hosts = window.hosts
    no_admin = Found(Status.ONLINE, users_error=RemoteError(Reason.NOT_ADMIN, 5))
    answers["10.0.0.2"] = answers["10.0.0.3"] = no_admin
    asked = _question(monkeypatch)
    pc2, pc3 = _ids(window, "PC-2"), _ids(window, "PC-3")
    hosts.table.select_ids(pc3)
    hosts._update_host_actions()
    toggle = hosts.host_actions["no-account-ask"]
    assert toggle.isCheckable() and not toggle.isChecked()
    toggle.trigger()
    hosts._update_host_actions()
    assert toggle.isChecked() and hosts.prefs[hosts_module.NO_ASK_KEY] == pc3
    hosts.table.select_ids(pc2 + pc3)
    hosts.check_hosts(hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert sorted(a for a, *_ in answers["seen"]) == ["10.0.0.2", "10.0.0.3"]
    [text] = asked
    assert text.startswith("1 computer didn't let") and text.endswith("PC-2")
    assert _cells(window, "PC-3")[1] == "No admin rights"
    never = "\nCapyPanel doesn't ask for another account for this PC."
    assert _user_tip(window, "PC-3").endswith(never)

    hosts.run_on_several("no-account-ask")
    assert hosts.prefs[hosts_module.NO_ASK_KEY] == pc3 + pc2
    hosts.check_hosts(hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert len(asked) == 1
    answers["10.0.0.3"] = Found(Status.ONLINE, users_error=RemoteError(Reason.REJECTED, 1326))
    hosts.check_hosts(hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert len(asked) == 2 and asked[-1].endswith("PC-3")
    hosts.run_on_several("no-account-ask")
    assert hosts_module.NO_ASK_KEY not in hosts.prefs
    assert not _user_tip(window, "PC-3").endswith(never)


def test_a_host_that_refused_goes_last_next_time(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = Account("CORP\\admin", "right")
    window.hosts.accounts.use(Link(admin.user, Scope.ALL), admin, remember=False)
    answers["10.0.0.1"] = Found(Status.ONLINE, users_error=RemoteError(Reason.REJECTED, 5))
    asked = _question(monkeypatch)
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-2", "PC-3"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    assert [a for a, *_ in answers["seen"]] == ["10.0.0.1"]
    assert "rejected the account “CORP\\admin”" in asked[0]
    answers["seen"].clear()
    window.hosts.check_hosts(window.hosts.selected_items(), status=False, users=True)
    _wait(window)
    tried = [a for a, *_ in answers["seen"]]
    assert sorted(tried) == ["10.0.0.1", "10.0.0.2", "10.0.0.3"] and tried[-1] == "10.0.0.1"
    assert asked[1].endswith("PC-1")


def test_the_account_question_names_a_few_hosts_and_counts_the_rest(window: CapyWindow) -> None:
    ids = _ids(window, "PC-1", "PC-2", "PC-3")
    assert window.hosts._names_line(ids) == "PC-1, PC-2, PC-3"
    assert window.hosts._names_line(ids * 3) == "PC-1, PC-2, PC-3"
    many = [*ids, *(f"gone-{n}" for n in range(5))]
    assert window.hosts._names_line(many).endswith(" and 3 more")


def test_host_menu_items_read_on_their_own_with_no_headings(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    class Recorded(workspace_module.QMenu):  # type: ignore[misc]
        def exec(self, *_args: Any) -> None:  # type: ignore[override]
            seen.extend(label(a) for a in self.actions() if a.text())
            assert not any(isinstance(a, QWidgetAction) for a in self.actions())

    monkeypatch.setattr(workspace_module, "QMenu", Recorded)
    window.show()
    QApplication.processEvents()
    window.hosts.table.select_ids(_ids(window, "PC-1"))
    first = window.hosts.table.topLevelItem(0)
    assert first is not None
    row = window.hosts.table.visualItemRect(first)
    window.hosts._item_menu(QPoint(row.left() + 10, row.center().y()))
    assert seen == [
        "&Connect", "Re&fresh host",
        "C$ share", "User's folder", "Computer Management", "Send a message…",
        "&All commands…", "&Open in Profile cleanup", "Open in SS&H",
        "Co&py",
        "&Edit…", "&Move to", "&Tags", "&Remove",
    ]  # fmt: skip
    seen.clear()
    window.hosts.table.select_ids(_ids(window, "PC-1", "PC-2"))
    window.hosts._item_menu(QPoint(row.left() + 10, row.center().y()))
    assert seen == [
        "&Connect", "Re&fresh 2 hosts", "Re&ad PC facts of 2 hosts",
        "Check", "Folders", "Admin tools", "Users", "Printers", "Power",
        "&Open 2 hosts in Profile cleanup", "Open 2 hosts in SS&H", "Commands run a&s",
        "Co&py", "&Move to", "&Tags", "&Remove",
    ]  # fmt: skip


def test_the_toolbar_lines_up_with_the_panes(window: CapyWindow) -> None:
    window.resize(1200, 600)
    window.show()
    for _ in range(5):
        QApplication.processEvents()
    window.hosts._align_toolbar()
    QApplication.processEvents()
    bar = window.hosts.toolbar
    order = [bar.connect_button, bar.refresh_button, bar.inventory_button, bar.report_button]
    lefts = [b.mapTo(window, QPoint(0, 0)).x() for b in order]
    assert (
        lefts == sorted(lefts)
        and bar.refresh_button.parentWidget() is bar.connect_button.parentWidget()
    )
    search, nav = window.hosts.search, window.hosts.nav
    assert search.mapTo(window, QPoint(0, 0)).y() == nav.mapTo(window, QPoint(0, 0)).y()
    connect = window.hosts.toolbar.connect_button
    assert abs(connect.mapTo(window, QPoint(0, 0)).x() - nav.mapTo(window, QPoint(0, 0)).x()) <= 1


def test_the_toolbar_stays_lined_up_after_a_theme_switch(window: CapyWindow) -> None:
    # Each theme pads the toolbar its own way; the Windows style ignores padding.
    window.resize(1200, 600)
    window.show()
    for theme in ("capypanel-dark", "windows-dark", "paper"):
        window.set_theme(theme)
        for _ in range(10):
            QApplication.processEvents()
        connect, nav = window.hosts.toolbar.connect_button, window.hosts.nav
        assert (
            abs(connect.mapTo(window, QPoint(0, 0)).x() - nav.mapTo(window, QPoint(0, 0)).x()) <= 1
        )
        above = connect.mapTo(window.hosts.toolbar, QPoint(0, 0)).y()
        assert above == 6 and window.hosts.toolbar.height() - above - connect.height() == 6
    window.set_theme(themes.DEFAULT_THEME.id)


def test_a_large_users_check_asks_first(
    window: CapyWindow, answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hosts_module, "MANY_USER_CHECKS", 1)
    asked: list[str] = []
    monkeypatch.setattr(
        hosts_module, "confirm", lambda _p, _t, text, _a: asked.append(text) or False
    )
    _pick_group(window, "Office")
    window.hosts.toolbar.refresh_button.click()
    _wait(window)
    assert asked == ["Check who is logged on to 3 hosts?"] and answers["seen"] == []


def test_automatic_status_is_off_by_default_and_checks_only_status(
    window: CapyWindow, answers: dict[str, Any]
) -> None:
    assert not window.hosts._auto_timer.isActive()
    dialog = window.settings_dialog()
    dialog.group(HostsSettings).general.pick_every(3)  # Custom…: every 3 minutes
    assert window.hosts._auto_timer.isActive() and window.hosts._auto_timer.interval() == 3 * 60_000
    assert window.hosts.prefs["auto_status"] == {"on": True, "minutes": 3}
    window.hosts._auto_status_check()
    _wait(window)
    assert answers["seen"] and all(s and not u for _a, s, u, _acc in answers["seen"])


def test_a_host_never_checked_says_so_and_sorts_last_either_way(
    window: CapyWindow, answers: dict[str, Any]
) -> None:
    table = window.hosts.table

    def names() -> list[str]:
        rows = (table.topLevelItem(i) for i in range(table.topLevelItemCount()))
        return [row.text(0) for row in rows if row is not None]

    assert _cells(window, "PC-1") == ("Not checked", "")
    first = table._rows[_ids(window, "PC-1")[0]]
    assert first.toolTip(table.STATUS) == "Not checked: use Refresh"
    answers["10.0.0.2"] = Found(Status.OFFLINE)
    table.select_ids(_ids(window, "PC-1", "PC-2"))
    window.hosts.check_hosts(window.hosts.selected_items(), status=True, users=False)
    _wait(window)
    table.sortByColumn(table.STATUS, Qt.SortOrder.AscendingOrder)
    assert names() == ["PC-2", "PC-1", "Desk 4", "PC-3"]
    assert [h.name for h in table.in_shown_order(window.hosts.visible_items())] == names()
    table.sortByColumn(table.STATUS, Qt.SortOrder.DescendingOrder)
    assert names() == ["PC-1", "PC-2", "Desk 4", "PC-3"]
    assert [h.name for h in table.in_shown_order(window.hosts.visible_items())] == names()


def test_reading_who_is_logged_on_asks_status_first(
    window: CapyWindow, answers: dict[str, Any]
) -> None:
    hosts = window.hosts
    hosts.table.select_ids(_ids(window, "PC-1"))
    hosts.check_hosts(hosts.selected_items(), status=False, users=True)
    _wait(window)
    [key] = _ids(window, "PC-2")
    hosts.runner.run("users", HostTarget(key, "PC-2", "10.0.0.2"), lambda *_a: None)
    _wait(window)
    assert [(a, s, u) for a, s, u, _account in answers["seen"]] == [
        ("10.0.0.1", True, True), ("10.0.0.2", True, True)
    ]  # fmt: skip
