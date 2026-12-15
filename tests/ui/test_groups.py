from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QDragLeaveEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QMenu,
    QMessageBox,
    QTreeWidget,
    QTreeWidgetItem,
)

from capypanel.core import settings
from capypanel.core.hosts import listfile, locations
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.ui.groups import (
    HOSTS_MIME,
    ROLE_ID,
    TREE_INDENT,
    ManageGroupsDialog,
    TreeMenu,
    fill_move_menu,
)
from capypanel.ui.hosts_tool.settings import HostsSettings
from capypanel.ui.list_workspace import workspace as workspace_module
from capypanel.ui.menus import label


@pytest.fixture
def office(tmp_path: Path) -> Path:
    hl, zebra = HostList().add_group("Zebra wing")
    hl, alpha = hl.add_group("alpha wing")
    hl, lab = hl.add_group("Lab", parent=alpha.id)
    hl, _ = hl.add_host("Z-01", zebra.id)
    hl, _ = hl.add_host("L-01", lab.id)
    path = tmp_path / "office.json"
    listfile.save(path, hl, expected=None)
    return path


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path, office: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    win = CapyWindow(
        settings.resolve_paths(tmp_path),
        {"schema": 1, "tools": {"hosts": {"recent_lists": [str(office)]}}},
    )
    yield win
    win.close()


def _names(item: QTreeWidgetItem) -> list[str]:
    return [item.child(i).text(0) for i in range(item.childCount())]  # type: ignore[union-attr]


def _id(window: CapyWindow, name: str) -> str:
    doc = window.hosts.document
    assert doc is not None
    return next(g.id for g in doc.hosts.groups if g.name == name)


def test_groups_keep_the_list_s_order_and_all_computers_is_pinned_above(
    window: CapyWindow,
) -> None:
    root = window.hosts.nav.groups.invisibleRootItem()
    assert _names(root) == ["Zebra wing (1)", "alpha wing (1)"]
    everything = window.hosts.nav.everything.topLevelItem(0)
    assert everything is not None and everything.text(0) == "All hosts (2)"
    assert window.hosts.nav.current_filter().kind == "all"
    window.hosts.nav.select_group(_id(window, "Lab"))
    assert not everything.isSelected()


def test_dragging_a_group_saves_the_new_place(window: CapyWindow) -> None:
    tree = window.hosts.nav.groups
    root = tree.invisibleRootItem()
    alpha = root.takeChild(1)
    assert alpha is not None
    root.insertChild(0, alpha)
    tree.rearranged.emit([alpha.data(0, ROLE_ID)])
    doc = window.hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.children(None)] == ["alpha wing", "Zebra wing"]
    assert listfile.load(doc.path).hosts == doc.hosts


def test_sort_groups_a_to_z_asks_once_then_sorts_every_level(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    answer = {"yes": False}

    def fake_confirm(_parent: Any, title: str, *_more: Any) -> bool:
        asked.append(title)
        return answer["yes"]

    monkeypatch.setattr(workspace_module, "confirm", fake_confirm)
    hosts = window.hosts
    assert hosts.sort_groups_action.text() == "&Sort groups A–Z"
    assert hosts.sort_groups_action in hosts.toolbar.inventory_menu.actions()
    hosts.sort_groups_action.trigger()
    doc = hosts.document
    assert doc is not None and asked == ["Sort groups A–Z"]
    assert [g.name for g in doc.hosts.children(None)] == ["Zebra wing", "alpha wing"]
    answer["yes"] = True
    hosts.sort_groups_action.trigger()
    doc = hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.children(None)] == ["alpha wing", "Zebra wing"]
    assert listfile.load(doc.path).hosts == doc.hosts
    hosts.sort_groups_action.trigger()
    assert len(asked) == 2


def test_the_arrow_keys_go_on_from_the_row_edited_after_the_table_refills(
    window: CapyWindow,
) -> None:
    table = window.hosts.table
    rows = [table.topLevelItem(i) for i in range(table.topLevelItemCount())]
    last = rows[-1]
    assert last is not None and len(rows) == 2
    table.setCurrentItem(last)
    picked = last.data(0, ROLE_ID)
    window.hosts.refresh()
    current = table.currentItem()
    assert current is not None and current.data(0, ROLE_ID) == picked
    assert table.selected_ids() == [picked]


def test_hosts_dropped_on_a_group_move_there(window: CapyWindow) -> None:
    doc = window.hosts.document
    assert doc is not None
    z01 = next(h.id for h in doc.hosts.hosts if h.name == "Z-01")
    window.hosts.nav.groups.hosts_dropped.emit([z01], _id(window, "Lab"))
    doc = window.hosts.document
    assert doc is not None
    assert doc.hosts.host(z01).group == _id(window, "Lab")  # type: ignore[union-attr]


def test_read_only_lists_cant_be_rearranged(window: CapyWindow, office: Path) -> None:
    office.chmod(0o444)
    try:
        window.hosts.open_list(office)
        assert window.hosts.nav.groups.dragDropMode() == QAbstractItemView.DragDropMode.NoDragDrop
        assert not window.hosts.table.dragEnabled()
    finally:
        office.chmod(0o666)


def test_manage_groups_moves_sorts_and_applies_on_ok(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = window.hosts.document
    assert doc is not None
    dialog = ManageGroupsDialog(None, doc.hosts)
    tops = dialog.tree.invisibleRootItem()
    assert _names(tops) == ["Groups"]
    root = dialog.tree.top()
    assert _names(root) == ["Zebra wing", "alpha wing"]
    dialog.sort_button.click()
    assert _names(root) == ["alpha wing", "Zebra wing"]
    alpha = root.child(0)
    assert alpha is not None and alpha.isExpanded()
    zebra = root.child(1)
    assert zebra is not None
    dialog.tree.setCurrentItem(zebra)
    assert dialog.up_button.isEnabled() and not dialog.down_button.isEnabled()
    dialog.up_button.click()
    assert _names(root) == ["Zebra wing", "alpha wing"]

    def use(d: ManageGroupsDialog) -> int:
        alpha = d.tree.top().child(1)
        assert alpha is not None
        d.tree.setCurrentItem(alpha)
        d.up_button.click()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ManageGroupsDialog, "exec", use)
    window.hosts.commands.manage_groups.trigger()
    doc = window.hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.children(None)] == ["alpha wing", "Zebra wing"]
    lab = doc.hosts.group(_id(window, "Lab"))
    assert lab is not None and lab.parent == _id(window, "alpha wing")
    item = window.hosts.nav.groups.invisibleRootItem().child(0)
    assert item is not None and item.data(0, ROLE_ID) == _id(window, "alpha wing")
    assert item.child(0) is not None and item.isExpanded()


def test_removing_a_group_can_keep_what_is_inside(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[tuple[int, int]] = []

    def keep(_group_id: str, groups: int, hosts: int) -> tuple[str, str | None]:
        asked.append((groups, hosts))
        return ("move", None)

    monkeypatch.setattr(window.hosts, "_ask_how_to_remove", keep)
    window.hosts.remove_group(_id(window, "alpha wing"))
    doc = window.hosts.document
    assert doc is not None
    assert asked == [(1, 1)]
    assert {g.name: g.parent for g in doc.hosts.groups} == {"Zebra wing": None, "Lab": None}
    assert {h.name for h in doc.hosts.hosts} == {"Z-01", "L-01"}


def test_removing_a_group_can_remove_everything(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(window.hosts, "_ask_how_to_remove", lambda *_args: ("all", None))
    window.hosts.remove_group(_id(window, "alpha wing"))
    doc = window.hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.groups] == ["Zebra wing"]
    assert [h.name for h in doc.hosts.hosts] == ["Z-01"]


def _texts(menu: QMenu) -> list[str]:
    return [label(a) for a in menu.actions() if a.text()]


def _choose(menu: QMenu, text: str) -> None:
    next(a for a in menu.actions() if a.text().strip() == text).trigger()


def test_move_to_offers_groups_itself_first_and_never_the_group_itself(
    window: CapyWindow,
) -> None:
    doc = window.hosts.document
    assert doc is not None
    chosen: list[str | None] = []
    menu = TreeMenu()
    fill_move_menu(menu, doc.hosts, _id(window, "alpha wing"), chosen.append)
    assert _texts(menu) == ["Groups", TREE_INDENT + "Zebra wing"]
    assert menu.actions()[0].isChecked()
    assert menu.marked is menu.actions()[0]
    _choose(menu, "Groups")
    assert chosen == []
    _choose(menu, "Zebra wing")
    assert chosen == [_id(window, "Zebra wing")]
    menu = TreeMenu()
    fill_move_menu(menu, doc.hosts, _id(window, "Zebra wing"), chosen.append)
    assert _texts(menu) == ["Groups", TREE_INDENT + "alpha wing", TREE_INDENT * 2 + "Lab"]


def test_move_to_draws_the_tree_s_lines(qapp: QApplication) -> None:
    hl, hq = HostList().add_group("Headquarters")
    hl, finance = hl.add_group("Finance", parent=hq.id)
    hl, _ = hl.add_group("Payroll", parent=finance.id)
    hl, _ = hl.add_group("Reports", parent=hq.id)
    hl, annex = hl.add_group("Annex")
    menu = TreeMenu()
    fill_move_menu(menu, hl, annex.id, lambda _p: None)
    rows = {a.text().strip(): menu.branches(a) for a in menu.actions() if a.text()}
    assert rows == {
        "Groups": (),
        "Headquarters": (True,),
        "Finance": (True, False),
        "Payroll": (True, False, True),
        "Reports": (True, True),
    }
    menu.adjustSize()
    assert not menu.grab().isNull()


def test_right_click_move_to_puts_the_group_inside_another(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Choosing(QMenu):
        def exec(self, *_args: Any) -> None:  # type: ignore[override]
            move = next(a for a in self.actions() if a.text() == "&Move to").menu()
            assert isinstance(move, QMenu)
            _choose(move, "Zebra wing")

    window.show()
    QApplication.processEvents()
    tree = window.hosts.nav.groups
    alpha = tree.invisibleRootItem().child(1)
    lab = alpha.child(0) if alpha is not None else None
    assert lab is not None
    monkeypatch.setattr(workspace_module, "QMenu", Choosing)
    window.hosts._group_menu(tree.visualItemRect(lab).center())
    doc = window.hosts.document
    assert doc is not None
    assert doc.hosts.group(_id(window, "Lab")).parent == _id(window, "Zebra wing")  # type: ignore[union-attr]
    assert listfile.load(doc.path).hosts == doc.hosts
    picked = window.hosts.nav.selected_group_id()
    assert picked == _id(window, "Lab")
    window.close()


def test_right_clicking_the_groups_heading_offers_new_and_manage(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    class Recorded(QMenu):
        def exec(self, *_args: Any) -> None:  # type: ignore[override]
            seen.extend(_texts(self))

    monkeypatch.setattr(workspace_module, "QMenu", Recorded)
    window.hosts.nav.groups_heading.customContextMenuRequested.emit(QPoint(5, 5))
    assert seen == ["Add &group…", "&Manage groups…", "&Sort groups A–Z"]


def test_add_group_from_the_heading_goes_to_the_top_level_even_with_a_group_picked(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Adding(QMenu):
        def exec(self, *_args: Any) -> None:  # type: ignore[override]
            _choose(self, "Add &group…")

    monkeypatch.setattr(workspace_module, "QMenu", Adding)
    monkeypatch.setattr(workspace_module.QInputDialog, "getText", lambda *_a, **_k: ("Annex", True))
    window.hosts.nav.select_group(_id(window, "Lab"))
    window.hosts.nav.groups_heading.customContextMenuRequested.emit(QPoint(5, 5))
    doc = window.hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.children(None)] == ["Zebra wing", "alpha wing", "Annex"]


def test_a_group_dropped_on_the_groups_heading_goes_to_the_top_level(window: CapyWindow) -> None:
    window.hosts.nav.groups_heading.group_dropped.emit(_id(window, "Lab"))
    doc = window.hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.children(None)] == ["Zebra wing", "alpha wing", "Lab"]


def test_manage_groups_move_to_changes_only_its_working_copy(window: CapyWindow) -> None:
    doc = window.hosts.document
    assert doc is not None
    dialog = ManageGroupsDialog(None, doc.hosts)
    root = dialog.tree.top()
    alpha = root.child(1)
    assert alpha is not None
    lab = alpha.child(0)
    assert lab is not None
    dialog.tree.setCurrentItem(lab)

    _choose(dialog.move_menu(), "Groups")
    assert _names(root) == ["Zebra wing", "alpha wing", "Lab"]
    assert dict(dialog.order())[_id(window, "Lab")] is None
    saved = doc.hosts.group(_id(window, "Lab"))
    assert saved is not None and saved.parent is not None


def test_the_tree_s_drag_data_drops_on_the_heading(window: CapyWindow) -> None:
    tree = window.hosts.nav.groups
    alpha = tree.invisibleRootItem().child(1)
    lab = alpha.child(0) if alpha is not None else None
    assert lab is not None
    data = tree.mimeData([lab])
    drop = QDropEvent(
        QPointF(5, 5),
        Qt.DropAction.MoveAction | Qt.DropAction.CopyAction,
        data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.hosts.nav.groups_heading.dropEvent(drop)
    doc = window.hosts.document
    assert doc is not None
    assert doc.hosts.group(_id(window, "Lab")).parent is None  # type: ignore[union-attr]
    assert drop.dropAction() == Qt.DropAction.CopyAction


def test_the_plus_by_the_heading_adds_at_the_top_level(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(workspace_module.QInputDialog, "getText", lambda *_a, **_k: ("Annex", True))
    window.hosts.nav.select_group(_id(window, "Lab"))
    window.hosts.nav.add_group_button.click()
    doc = window.hosts.document
    assert doc is not None
    assert [g.name for g in doc.hosts.children(None)] == ["Zebra wing", "alpha wing", "Annex"]


def test_a_group_closed_by_hand_stays_closed_after_a_change(window: CapyWindow) -> None:
    alpha = window.hosts.nav.groups.invisibleRootItem().child(1)
    assert alpha is not None
    alpha.setExpanded(False)
    doc = window.hosts.document
    assert doc is not None
    z01 = next(h.id for h in doc.hosts.hosts if h.name == "Z-01")
    window.hosts.move_items([z01], _id(window, "Lab"))
    alpha = window.hosts.nav.groups.invisibleRootItem().child(1)
    assert alpha is not None and alpha.childCount() and not alpha.isExpanded()


def test_hosts_with_no_group_show_under_no_group(window: CapyWindow) -> None:
    nav = window.hosts.nav
    assert not nav._no_group_item.isHidden() and nav._no_group_item.text(0) == "No group (0)"
    doc = window.hosts.document
    assert doc is not None
    z01 = next(h.id for h in doc.hosts.hosts if h.name == "Z-01")
    window.hosts.nav.everything.hosts_dropped.emit([z01], NO_GROUP)
    doc = window.hosts.document
    assert doc is not None and doc.hosts.host(z01).group == NO_GROUP  # type: ignore[union-attr]
    assert nav._no_group_item.text(0) == "No group (1)"
    window.hosts.nav.select_group(NO_GROUP)
    window.hosts.table.select_ids([z01])
    assert nav.current_filter().kind == "nogroup"
    assert [window.hosts.table.topLevelItem(0).text(0)] == ["Z-01"]  # type: ignore[union-attr]
    assert window.hosts.details.shown_value("group") == "No group"


def test_hosts_right_click_move_to_any_group_or_none(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Choosing(QMenu):
        def exec(self, *_args: Any) -> None:  # type: ignore[override]
            move = next(a for a in self.actions() if a.text() == "&Move to").menu()
            assert isinstance(move, QMenu)
            texts = [a.text().strip() for a in move.actions() if a.text()]
            assert texts == ["No group", "Zebra wing", "alpha wing", "Lab"]
            _choose(move, "No group")

    window.show()
    QApplication.processEvents()
    doc = window.hosts.document
    assert doc is not None
    l01 = next(h.id for h in doc.hosts.hosts if h.name == "L-01")
    window.hosts.nav.select_group(doc.hosts.host(l01).group)  # type: ignore[union-attr]
    window.hosts.table.select_ids([l01])
    item = window.hosts.table.topLevelItem(0)
    assert item is not None
    monkeypatch.setattr(workspace_module, "QMenu", Choosing)
    window.hosts._item_menu(window.hosts.table.visualItemRect(item).center())
    doc = window.hosts.document
    assert doc is not None and doc.hosts.host(l01).group == NO_GROUP  # type: ignore[union-attr]
    window.close()


def test_removing_a_group_offers_where_its_contents_go(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    def pick_zebra(box: QMessageBox) -> int:
        move = next(b for b in box.buttons() if b.text() == "&Move them to")
        menu = move.menu()  # type: ignore[attr-defined]
        assert isinstance(menu, QMenu)
        texts = [a.text().strip() for a in menu.actions() if a.text()]
        assert texts == ["No group", "Zebra wing"]
        assert menu.actions()[0].isChecked()
        _choose(menu, "Zebra wing")
        return 0

    monkeypatch.setattr(workspace_module.QMessageBox, "exec", pick_zebra)
    window.hosts.remove_group(_id(window, "alpha wing"))
    doc = window.hosts.document
    assert doc is not None
    lab = doc.hosts.group(_id(window, "Lab"))
    assert lab is not None and lab.parent == _id(window, "Zebra wing")


def test_hosts_dragged_over_a_group_light_it_without_leaving_where_they_are(
    window: CapyWindow,
) -> None:
    window.show()
    QApplication.processEvents()
    tree = window.hosts.nav.groups
    zebra = next(i for i in _walk_items(tree) if i.data(0, ROLE_ID) == _id(window, "Zebra wing"))
    data = QMimeData()
    data.setData(HOSTS_MIME, b"some-host")
    point = QPointF(tree.visualItemRect(zebra).center())
    actions = Qt.DropAction.MoveAction
    tree.dragMoveEvent(
        QDragMoveEvent(point.toPoint(), actions, data, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier)
    )  # fmt: skip
    assert zebra.isSelected()
    assert window.hosts.nav.current_filter().kind == "all"
    tree.dragLeaveEvent(QDragLeaveEvent())
    assert not zebra.isSelected() and window.hosts.nav.current_filter().kind == "all"
    window.close()


def _walk_items(tree: QTreeWidget) -> list[QTreeWidgetItem]:
    found: list[QTreeWidgetItem] = []

    def walk(item: QTreeWidgetItem) -> None:
        for index in range(item.childCount()):
            child = item.child(index)
            if child is not None:
                found.append(child)
                walk(child)

    walk(tree.invisibleRootItem())
    return found


def test_a_group_dropped_below_the_last_row_goes_under_groups(window: CapyWindow) -> None:
    doc = window.hosts.document
    assert doc is not None
    dialog = ManageGroupsDialog(None, doc.hosts)
    dialog.resize(460, 480)
    dialog.show()
    QApplication.processEvents()
    tree = dialog.tree
    lab = next(i for i in _walk_items(tree) if i.data(0, ROLE_ID) == _id(window, "Lab"))
    below = QPointF(20, tree.viewport().height() - 5)
    drop = QDropEvent(below, Qt.DropAction.MoveAction, tree.mimeData([lab]),
                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)  # fmt: skip
    # A real drag needs a real mouse: Qt's own drop onto "Groups" instead.
    onto = tree.onto_root(drop)
    assert tree.itemAt(onto.position().toPoint()) is tree.top()
    assert onto.mimeData() is drop.mimeData()
    dialog.close()


def test_manage_groups_draws_tree_lines(window: CapyWindow) -> None:
    doc = window.hosts.document
    assert doc is not None
    dialog = ManageGroupsDialog(None, doc.hosts)
    assert dialog.tree.tree_lines and not window.hosts.nav.groups.tree_lines
    dialog.show()
    QApplication.processEvents()
    assert not dialog.tree.viewport().grab().isNull()
    dialog.close()


def _reopened(window: CapyWindow, tmp_path: Path) -> CapyWindow:
    window.close()
    again = CapyWindow(settings.resolve_paths(tmp_path), window.prefs)
    return again


def test_a_closed_group_stays_closed_after_a_restart_and_an_opened_one_open(
    window: CapyWindow, tmp_path: Path
) -> None:
    alpha = window.hosts.nav.groups.invisibleRootItem().child(1)
    assert alpha is not None and alpha.childCount() and alpha.isExpanded()
    alpha_id = alpha.data(0, ROLE_ID)
    alpha.setExpanded(False)
    again = _reopened(window, tmp_path)
    shut = next(i for i in _walk_items(again.hosts.nav.groups) if i.data(0, ROLE_ID) == alpha_id)
    assert shut.childCount() and not shut.isExpanded()
    shut.setExpanded(True)
    third = _reopened(again, tmp_path)
    opened = next(i for i in _walk_items(third.hosts.nav.groups) if i.data(0, ROLE_ID) == alpha_id)
    assert opened.isExpanded()
    third.close()


def test_a_closed_group_stays_closed_when_the_picked_group_is_inside_it(
    window: CapyWindow, tmp_path: Path, office: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.show()
    QApplication.processEvents()
    hosts = window.hosts
    alpha, lab = _id(window, "alpha wing"), _id(window, "Lab")

    def alpha_open() -> bool:
        return next(
            i for i in _walk_items(hosts.nav.groups) if i.data(0, ROLE_ID) == alpha
        ).isExpanded()

    hosts.nav.select_group(lab)
    next(i for i in _walk_items(hosts.nav.groups) if i.data(0, ROLE_ID) == alpha).setExpanded(False)
    hosts.refresh()
    assert not alpha_open()
    monkeypatch.setattr(workspace_module, "confirm", lambda *_a, **_k: True)
    hosts.sort_groups()
    assert not alpha_open() and hosts.nav.selected_group_id() == lab
    hosts.set_first_group(lab, True)
    other = tmp_path / "other.json"
    listfile.save(other, HostList(), expected=None)
    hosts.open_list(other)
    hosts.open_list(office)
    assert not alpha_open() and hosts.nav.selected_group_id() == lab
    assert locations.list_view(hosts.prefs, office).closed == (alpha,)


def test_a_group_moved_or_dragged_into_a_closed_group_opens_the_way_to_it(
    window: CapyWindow,
) -> None:
    window.show()
    QApplication.processEvents()
    hosts, tree = window.hosts, window.hosts.nav.groups
    alpha, zebra, lab = _id(window, "alpha wing"), _id(window, "Zebra wing"), _id(window, "Lab")

    def item(group_id: str) -> QTreeWidgetItem:
        return next(i for i in _walk_items(tree) if i.data(0, ROLE_ID) == group_id)

    item(alpha).setExpanded(False)
    hosts.nav.select_group(zebra)
    hosts.move_group(zebra, alpha)
    assert item(alpha).isExpanded() and hosts.nav.selected_group_id() == zebra
    assert tree.visualItemRect(item(zebra)).isValid()
    hosts.move_group(zebra, None)
    item(alpha).setExpanded(False)
    hosts.nav.select_group(lab, reveal=False)
    dragged = tree.invisibleRootItem().takeChild(tree.indexOfTopLevelItem(item(zebra)))
    assert dragged is not None
    item(alpha).addChild(dragged)
    tree.rearranged.emit([zebra])
    assert hosts.document is not None and hosts.document.hosts.group(zebra).parent == alpha  # type: ignore[union-attr]
    assert item(alpha).isExpanded() and hosts.nav.selected_group_id() == zebra
    assert tree.visualItemRect(item(zebra)).isValid()


def test_a_list_opens_on_all_hosts_where_it_was_left_or_its_chosen_group(
    window: CapyWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lab = _id(window, "Lab")
    window.hosts.nav.select_group(lab)
    again = _reopened(window, tmp_path)
    assert again.hosts.nav.current_filter().kind == "all"
    path = again.hosts.document.path  # type: ignore[union-attr]
    locations.set_list_view(again.hosts.prefs, path, locations.ListView(show=locations.SHOW_LAST))
    again.hosts.nav.select_group(lab)
    third = _reopened(again, tmp_path)
    assert third.hosts.nav.selected_group_id() == lab
    assert [third.hosts.table.topLevelItem(0).text(0)] == ["L-01"]  # type: ignore[union-attr]

    class Ticking(QMenu):
        def exec(self, *_args: Any) -> None:  # type: ignore[override]
            _choose(self, "Sho&w this group first")

    monkeypatch.setattr(workspace_module, "QMenu", Ticking)
    zebra = _id(third, "Zebra wing")
    third.show()
    QApplication.processEvents()
    item = next(i for i in _walk_items(third.hosts.nav.groups) if i.data(0, ROLE_ID) == zebra)
    third.hosts._group_menu(third.hosts.nav.groups.visualItemRect(item).center())
    third.hosts.nav.select_group(lab)
    fourth = _reopened(third, tmp_path)
    assert fourth.hosts.nav.selected_group_id() == zebra
    fourth.close()


def test_show_first_is_for_the_list_on_startup_even_when_another_list_is_open(
    window: CapyWindow, tmp_path: Path, office: Path
) -> None:
    lab = _id(window, "Lab")
    window.hosts.open_list(window.hosts.default_list)
    page = window.settings_dialog().group(HostsSettings).general
    assert not page.show_first.isEnabled() and page.show_first.text() == "Each list's choice"
    assert page.show_first_choice() is None
    page.start_list.setCurrentIndex(page.start_list.findData(str(office)))
    assert page.show_first.isEnabled() and page.show_first.text() == "All hosts"
    menu = page.show_first.menu()
    assert menu is not None
    menu.aboutToShow.emit()
    texts = [label(a) for a in menu.actions() if a.text()]
    assert texts == ["All hosts", "Where I left off", "A chosen &group"]
    chosen = menu.actions()[2].menu()
    assert isinstance(chosen, QMenu)
    assert [a.text().strip() for a in chosen.actions() if a.text()] == [
        "No group", "Zebra wing", "alpha wing", "Lab"
    ]  # fmt: skip
    _choose(chosen, "Lab")
    assert page.show_first.text() == "Group: alpha wing › Lab"
    view = locations.list_view(window.hosts.prefs, office)
    assert (view.show, view.group) == (locations.SHOW_GROUP, lab)
    default_view = locations.list_view(window.hosts.prefs, window.hosts.default_list)
    assert default_view.show == locations.SHOW_ALL
    page.start_list.setCurrentIndex(page.start_list.findData(locations.START_LAST))
    assert not page.show_first.isEnabled()
    page.start_list.setCurrentIndex(page.start_list.findData(str(office)))
    assert page.show_first.text() == "Group: alpha wing › Lab"
    again = _reopened(window, tmp_path)
    assert again.hosts.document is not None and again.hosts.document.path == office
    assert again.hosts.nav.selected_group_id() == lab
    again.close()


def test_show_first_says_all_hosts_when_its_group_is_gone_or_its_list_unreadable(
    window: CapyWindow, office: Path
) -> None:
    prefs = window.hosts.prefs
    gone = locations.ListView(show=locations.SHOW_GROUP, group="g-gone")
    locations.set_list_view(prefs, office, gone)
    page = window.settings_dialog().group(HostsSettings).general
    page.start_list.setCurrentIndex(page.start_list.findData(str(office)))
    assert page.show_first.text() == "All hosts"
    locations.set_list_view(prefs, office, replace(gone, group=_id(window, "Lab")))
    window.hosts.open_list(window.hosts.default_list)
    office.write_text("{ not a list", encoding="utf-8")
    page.start_list.setCurrentIndex(page.start_list.findData(locations.START_LAST))
    page.start_list.setCurrentIndex(page.start_list.findData(str(office)))
    assert page.show_first.text() == "All hosts"
