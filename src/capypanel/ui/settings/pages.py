from collections.abc import Callable, Sequence
from pathlib import Path
from typing import ClassVar

from PySide6.QtCore import QEvent, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPalette
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from capypanel.core import i18n, settings
from capypanel.core.hosts import locations
from capypanel.core.hosts.document import OpenList
from capypanel.core.hosts.locations import ListKind
from capypanel.core.hosts.model import HostList
from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.ui import spacing
from capypanel.ui.dialogs import ok_cancel, run_modal
from capypanel.ui.groups import TreeMenu, fill_host_move_menu
from capypanel.ui.host_lists import ListsView
from capypanel.ui.hosts import group_path
from capypanel.ui.list_workspace.texts import ListTexts
from capypanel.ui.menus import MenuCombo
from capypanel.ui.notes import notes
from capypanel.ui.tables import add_action, fit_rows, grid_table, row_menu, with_buttons
from capypanel.ui.themes import engine as themes

FirstOf = Callable[[str], locations.FirstShown]


class Page(QWidget):
    HELP_PLACE: ClassVar[str] = ""
    changed = Signal()

    def __init__(self, title: str, *, place: str = "") -> None:
        super().__init__()
        self.title = title
        self.place = place or self.HELP_PLACE
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(spacing.WINDOW)


class _ScopeTag(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.icon = QLabel()
        self.words = QLabel(_("Everyone on this PC"))
        self.words.setObjectName("hint")
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(4)
        line.addWidget(self.icon)
        line.addWidget(self.words)
        self._paint()

    def _paint(self) -> None:
        from capypanel.ui.icons import tabler_icon

        color = self.palette().color(QPalette.ColorRole.PlaceholderText)
        self.icon.setPixmap(tabler_icon("device-desktop", color, 14).pixmap(14, 14))

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.PaletteChange:
            self._paint()
        super().changeEvent(event)


class Section(QWidget):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.heading = heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        self.scope_tag = _ScopeTag()
        self.scope_tag.hide()
        self.scope_line = notes("")
        self.scope_line.hide()
        title_line = QHBoxLayout()
        title_line.setSpacing(spacing.CONTROLS)
        title_line.addWidget(heading)
        title_line.addWidget(self.scope_tag, 0, Qt.AlignmentFlag.AlignVCenter)
        title_line.addStretch(1)
        self.inner = QWidget()
        self.inner.setObjectName("sectionCard")
        self.inner.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.content = QVBoxLayout(self.inner)
        self.content.setContentsMargins(
            spacing.PANEL, spacing.CONTROLS, spacing.PANEL, spacing.PANEL
        )
        self.content.setSpacing(spacing.ICON)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        column.addLayout(title_line)
        column.addWidget(self.scope_line)
        column.addWidget(self.inner, 1)

    def for_everyone(self, can_change: bool, change_line: str = "") -> None:
        self.scope_tag.show()
        self.scope_line.setText(
            (change_line or _("A change here reaches everyone on this PC."))
            if can_change
            else _("Read-only for you. An administrator of this PC can change it.")
        )
        self.scope_line.show()


class SettingRow(QWidget):
    CONTROL_WIDTH = 240

    def __init__(self, name: str, description: str, control: QWidget) -> None:
        super().__init__()
        self.name = QLabel(name)
        self.name.setObjectName("rowName")
        self.name.setBuddy(control)
        self.description = notes(description)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addWidget(self.name)
        words.addWidget(self.description)
        if not isinstance(control, QPushButton):
            control.setFixedWidth(self.CONTROL_WIDTH)
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 4, 0, 4)
        line.setSpacing(spacing.WINDOW)
        line.addLayout(words, 1)
        line.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


def add_rows(layout: QVBoxLayout, *rows: SettingRow) -> None:
    for index, row in enumerate(rows):
        if index:
            line = QFrame()
            line.setObjectName("rowLine")
            layout.addWidget(line)
        layout.addWidget(row)


def open_folder(folder: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))


class GeneralPage(Page):
    HELP_PLACE = "settings-capypanel-general"

    def __init__(
        self,
        *,
        tools: Sequence[tuple[str, str]],
        start: str,
        closing: str = settings.CLOSE_ASK,
        rows: str = settings.ROWS_NORMAL,
        updates: str = "start",
        updates_editable: bool = True,
        language: str = i18n.DEFAULT_LANGUAGE,
        registry: themes.Registry,
        theme_id: str,
    ) -> None:
        super().__init__(_("General"))
        self.theme = QComboBox()
        previous = None
        for theme in registry.all():
            if previous and theme.engine != previous:
                self.theme.insertSeparator(self.theme.count())
            previous = theme.engine
            self.theme.addItem(theme.title(), theme.id)
        self.theme.setCurrentIndex(max(self.theme.findData(theme_id), 0))
        self.language = QComboBox()
        for code, name in i18n.LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(self.language.findData(language), 0))
        self.rows = QComboBox()
        self.rows.addItem(pgettext("rows", "Normal"), settings.ROWS_NORMAL)
        self.rows.addItem(pgettext("rows", "Compact"), settings.ROWS_COMPACT)
        self.rows.setCurrentIndex(max(self.rows.findData(rows), 0))
        self.rows.currentIndexChanged.connect(lambda _i: self.changed.emit())
        appearance = Section(_("Appearance"))
        add_rows(
            appearance.content,
            SettingRow(
                _("&Theme"),
                _("Windows themes follow Windows' look and accent; CapyPanel themes look the "
                  "same everywhere."),
                self.theme,
            ),
            SettingRow(_("&Language"), _("The app's language. Changes at once."), self.language),
            SettingRow(
                _("&Rows"),
                _("Compact takes about a quarter off the height of table rows and brings the "
                  "Details panel's lines closer together, so more fit on the screen. Buttons and "
                  "fields keep their size."),
                self.rows,
            ),
        )  # fmt: skip
        self.body.addWidget(appearance)
        self.start = QComboBox()
        self.start.addItem(_("Home page"), settings.START_HOME)
        self.start.addItem(_("The last used tool"), settings.START_LAST)
        for tool_id, name in tools:
            self.start.addItem(name, tool_id)
        self.start.setCurrentIndex(max(self.start.findData(start), 0))
        self.start.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.closing = QComboBox()
        self.closing.addItem(_("Ask each time"), settings.CLOSE_ASK)
        self.closing.addItem(_("Keep running in the tray"), settings.CLOSE_TRAY)
        self.closing.addItem(_("Quit"), settings.CLOSE_QUIT)
        self.closing.setCurrentIndex(max(self.closing.findData(closing), 0))
        self.closing.currentIndexChanged.connect(lambda _i: self.changed.emit())
        startup = Section(_("Startup and closing"))
        add_rows(
            startup.content,
            SettingRow(
                _("&Open on startup"), _("What the window shows when CapyPanel starts."), self.start
            ),
            SettingRow(
                _("When &closing"),
                _("What the window's ✕ does. In the tray, Refresh on its own and warnings keep "
                  "working."),
                self.closing,
            ),
        )  # fmt: skip
        self.body.addWidget(startup)
        self.updates = QComboBox()
        for how, text in (("start", _("At every start")), ("daily", _("Once a day")),
                          ("weekly", _("Once a week")), ("off", _("Off"))):  # fmt: skip
            self.updates.addItem(text, how)
        self.updates.setCurrentIndex(max(self.updates.findData(updates), 0))
        self.updates.setEnabled(updates_editable)
        self.updates.currentIndexChanged.connect(lambda _i: self.changed.emit())
        section = Section(_("Updates"))
        section.for_everyone(
            updates_editable,
            _("A change here reaches everyone on this PC: an update replaces CapyPanel for all "
              "of them."),
        )  # fmt: skip
        add_rows(
            section.content,
            SettingRow(
                _("Check for &updates"),
                _("Asks GitHub (api.github.com) for CapyPanel's newest release. Nothing is "
                  "downloaded until you choose Install. Help › Check for updates works whatever "
                  "is set."),
                self.updates,
            ),
        )  # fmt: skip
        self.body.addWidget(section)
        self.body.addStretch(1)

    def updates_choice(self) -> str:
        return str(self.updates.currentData())

    def show_updates(self, how: str) -> None:
        self.updates.blockSignals(True)
        self.updates.setCurrentIndex(max(self.updates.findData(how), 0))
        self.updates.blockSignals(False)

    def start_choice(self) -> str:
        return str(self.start.currentData())

    def closing_choice(self) -> str:
        return str(self.closing.currentData())

    def rows_choice(self) -> str:
        return str(self.rows.currentData())

    def language_choice(self) -> str:
        return str(self.language.currentData() or i18n.DEFAULT_LANGUAGE)

    def theme_id(self) -> str:
        return str(self.theme.currentData() or themes.DEFAULT_THEME.id)


class FoldersSection(Section):
    def __init__(self, paths: settings.Paths) -> None:
        super().__init__(_("Folders"))
        folders = (
            (_("Shared"), paths.root,
             _("For everyone on this PC: connection profiles, remote tools, and the shared lists "
               "in “lists”, a folder for each kind of list.")),
            (_("Personal"), paths.user_dir,
             _("Only for you and administrators: your settings, and your lists in “lists”, a "
               "folder for each kind of list.")),
            (_("Logs"), paths.log_dir, _("One per user, named after the account.")),
        )  # fmt: skip
        self.folders = grid_table([_("Folder"), _("Where")])
        self.folders.setColumnWidth(0, 170)
        self.folders.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        for label, folder, holds in folders:
            item = QTreeWidgetItem([label, str(folder)])
            item.setToolTip(0, holds)
            item.setToolTip(1, str(folder))
            item.setData(0, Qt.ItemDataRole.UserRole, str(folder))
            self.folders.addTopLevelItem(item)
        first = self.folders.topLevelItem(0)
        if first is not None:
            self.folders.setCurrentItem(first)
        fit_rows(self.folders)
        self.open_button = QPushButton(_("Open folder"))
        self.open_button.clicked.connect(self._open_picked)
        self.folders.itemDoubleClicked.connect(lambda *_a: self._open_picked())
        row_menu(self.folders, lambda menu: add_action(menu, _("Open &folder"), self._open_picked))
        layout = self.content
        layout.addWidget(with_buttons(self.folders, [self.open_button]))
        lines = [_("Hover a folder to see what it holds.")]
        if paths.portable:
            lines.append(_("Portable mode: everything stays in the app's own folder."))
        layout.addWidget(notes(*lines))

    def _open_picked(self) -> None:
        item = self.folders.currentItem()
        if item is not None:
            open_folder(Path(item.data(0, Qt.ItemDataRole.UserRole)))


class ListsGeneralPage(Page):
    def __init__(
        self,
        *,
        texts: ListTexts,
        start_list: object,
        default_list: Path,
        personal_list: Path,
        added: list[Path],
        document: OpenList | None = None,
        found: list[Path] | None = None,
        hidden: list[Path] | None = None,
        start_view: FirstOf | None = None,
        host_list: HostList | None = None,
    ) -> None:
        super().__init__(_("General"))
        self.texts = texts
        self._default_list, self._personal_list = default_list, personal_list
        self.view = ListsView(
            default_list=default_list,
            personal_list=personal_list,
            added=added,
            document=document,
            found=found,
            hidden=hidden,
            texts=texts,
        )
        self.view.changed.connect(self._lists_changed)
        start = Section(texts.lists)
        start.content.addWidget(self.view)
        self.start_list = QComboBox()
        self.start_list.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.start_list.setMinimumContentsLength(24)
        self._fill_start(start_list)
        self.start_list.currentIndexChanged.connect(self._start_picked)
        self._first_of = start_view
        self._host_list: HostList | None = None
        self._first = (locations.SHOW_ALL, "")
        self.show_first = MenuCombo()
        self.show_first.menu().aboutToShow.connect(self._fill_first_menu)
        self._first_row = SettingRow(_("Show &first"), "", self.show_first)
        self._load_first()
        add_rows(
            start.content,
            SettingRow(
                _("&List on startup"),
                _("If that list can't be opened: the default list, then your personal list."),
                self.start_list,
            ),
            self._first_row,
        )

        self.body.addWidget(start)
        self.body.addStretch(1)

    def add_section(self, section: Section) -> None:
        self.body.insertWidget(self.body.count() - 1, section)

    def start_choice(self) -> str:
        return str(self.start_list.currentData())

    def _fill_start(self, wanted: object) -> None:
        default, personal = self._default_list, self._personal_list
        wanted_path = locations.start_path(wanted, default=default, personal=personal)
        values = {
            ListKind.DEFAULT: locations.START_DEFAULT,
            ListKind.PERSONAL: locations.START_PERSONAL,
        }
        combo = self.start_list
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(_("The last used list"), locations.START_LAST)
        for path, name in self.view.lists():
            kind = locations.list_kind(path, default=default, personal=personal)
            combo.addItem(name, values.get(kind, str(path)))
            combo.setItemData(combo.count() - 1, str(path), Qt.ItemDataRole.ToolTipRole)
            if wanted_path is not None and locations.same_path(path, wanted_path):
                combo.setCurrentIndex(combo.count() - 1)
        combo.blockSignals(False)

    def _lists_changed(self) -> None:
        self._fill_start(self.start_choice())
        self._load_first()
        self.changed.emit()

    def _start_picked(self) -> None:
        self._load_first()
        self.changed.emit()

    def _load_first(self) -> None:
        on = self.start_choice() != locations.START_LAST
        shown = locations.FirstShown()
        if on and self._first_of is not None:
            shown = self._first_of(self.start_choice())
        self._first, self._host_list = (shown.show, shown.group), shown.hosts
        self._first_row.setEnabled(on)
        self._first_row.description.setText(
            _("What that list shows each time it opens.")
            if on
            else _(
                "Each list opens on its own choice. To open on a group, right-click it › "
                "Show this group first."
            )
        )
        self._show_first_text()

    def chosen(self) -> Path | None:
        return self.view.selected()

    def added(self) -> list[Path]:
        return list(self.view.added)

    def hidden(self) -> list[Path]:
        return list(self.view.hidden)

    def _fill_first_menu(self) -> None:
        menu = self.show_first.menu()
        menu.clear()
        show, group = self._first
        for text, value in (
            (self.texts.everything, locations.SHOW_ALL),
            (_("Where I left off"), locations.SHOW_LAST),
        ):
            item = menu.addAction(text)
            item.setCheckable(True)
            item.setChecked(show == value)
            item.triggered.connect(lambda _c=False, v=value: self.pick_first(v))
        chosen = TreeMenu(_("A chosen &group"), menu)
        menu.addMenu(chosen)
        chosen.setEnabled(self._host_list is not None)
        if self._host_list is not None:
            current = group if show == locations.SHOW_GROUP else None
            fill_host_move_menu(
                chosen,
                self._host_list,
                lambda g: self.pick_first(locations.SHOW_GROUP, g),
                current=current,
            )

    def pick_first(self, show: str, group: str = "") -> None:
        self._first = (show, group)
        self._show_first_text()
        self.changed.emit()

    def list_opened(self, start_view: FirstOf | None, host_list: HostList | None = None) -> None:
        self._first_of = start_view
        self._load_first()

    def _show_first_text(self) -> None:
        show, group = self._first
        if self.start_choice() == locations.START_LAST:
            self.show_first.setText(_("Each list's choice"))
        elif show == locations.SHOW_GROUP:
            name = group_path(self._host_list, group) if self._host_list is not None else group
            self.show_first.setText(_("Group: {name}").format(name=name))
        else:
            labels = {locations.SHOW_LAST: _("Where I left off")}
            self.show_first.setText(labels.get(show, self.texts.everything))

    def show_first_choice(self) -> tuple[str, str] | None:
        return None if self.start_choice() == locations.START_LAST else self._first


class AutoStatusSection(Section):
    changed = Signal()
    EVERY = (1, 5, 15, 30)  # minutes
    CUSTOM = -1

    def __init__(self, auto_line: str, auto_status: tuple[bool, int]) -> None:
        super().__init__(_("Refresh"))
        self.auto_every = QComboBox()
        self._auto_minutes = auto_status[1]
        self._shown_minutes = auto_status[1] if auto_status[0] else 0
        self._fill_every(self._shown_minutes)
        self.auto_every.activated.connect(self._every_picked)
        add_rows(
            self.content,
            SettingRow(_("Refresh status &by itself"), auto_line, self.auto_every),
        )

    def auto_status_choice(self) -> tuple[bool, int]:
        minutes = self.auto_every.currentData()
        return (minutes > 0, minutes) if minutes else (False, self._auto_minutes)

    def _fill_every(self, minutes: int) -> None:
        self.auto_every.clear()
        self.auto_every.addItem(_("Off"), 0)
        offered: set[int] = {*self.EVERY, minutes} if minutes > 0 else set(self.EVERY)
        for every in sorted(offered):
            self.auto_every.addItem(every_text(every), every)
        self.auto_every.addItem(_("Custom…"), self.CUSTOM)
        self.auto_every.setCurrentIndex(max(self.auto_every.findData(minutes), 0))

    def _every_picked(self, index: int) -> None:
        minutes = self.auto_every.itemData(index)
        if minutes == self.CUSTOM:
            chosen = self._ask_minutes()
            if chosen is None:
                self._fill_every(self._shown_minutes)
                return
            minutes = chosen
        self.pick_every(minutes)

    def pick_every(self, minutes: int) -> None:
        if minutes > 0:
            self._auto_minutes = minutes
        self._fill_every(minutes)
        self._shown_minutes = minutes
        self.changed.emit()

    def _ask_minutes(self) -> int | None:
        return ask_minutes(self, self._auto_minutes)


class AutoStatusOnlyPage(Page):
    def __init__(
        self, *, auto_line: str, auto_status: tuple[bool, int] = (False, 5), place: str = ""
    ) -> None:
        super().__init__(_("General"), place=place)
        self.refresh_section = AutoStatusSection(auto_line, auto_status)
        self.refresh_section.changed.connect(self.changed)
        self.auto_every = self.refresh_section.auto_every
        self.body.addWidget(self.refresh_section)
        self.body.addStretch(1)

    def auto_status_choice(self) -> tuple[bool, int]:
        return self.refresh_section.auto_status_choice()

    def pick_every(self, minutes: int) -> None:
        self.refresh_section.pick_every(minutes)


class AutoStatusPage(ListsGeneralPage):
    def __init__(
        self,
        *,
        texts: ListTexts,
        start_list: object,
        default_list: Path,
        personal_list: Path,
        added: list[Path],
        auto_line: str,
        document: OpenList | None = None,
        found: list[Path] | None = None,
        hidden: list[Path] | None = None,
        auto_status: tuple[bool, int] = (False, 5),
        start_view: FirstOf | None = None,
    ) -> None:
        super().__init__(
            texts=texts,
            start_list=start_list,
            default_list=default_list,
            personal_list=personal_list,
            added=added,
            document=document,
            found=found,
            hidden=hidden,
            start_view=start_view,
        )
        self.refresh_section = AutoStatusSection(auto_line, auto_status)
        self.refresh_section.changed.connect(self.changed)
        self.auto_every = self.refresh_section.auto_every
        self.add_section(self.refresh_section)

    def auto_status_choice(self) -> tuple[bool, int]:
        return self.refresh_section.auto_status_choice()

    def pick_every(self, minutes: int) -> None:
        self.refresh_section.pick_every(minutes)


class HostsPage(AutoStatusPage):
    HELP_PLACE = "settings-hosts-general"
    customize_requested = Signal()

    def __init__(
        self,
        *,
        texts: ListTexts,
        start_list: object,
        default_list: Path,
        personal_list: Path,
        added: list[Path],
        document: OpenList | None = None,
        found: list[Path] | None = None,
        hidden: list[Path] | None = None,
        auto_status: tuple[bool, int] = (False, 5),
        start_view: FirstOf | None = None,
        history_days: int = 90,
    ) -> None:
        line = _("Only ping and ports, so no account is needed. "
                 "Refresh in the toolbar always works.")  # fmt: skip
        super().__init__(
            texts=texts,
            start_list=start_list,
            default_list=default_list,
            personal_list=personal_list,
            added=added,
            auto_line=line,
            document=document,
            found=found,
            hidden=hidden,
            auto_status=auto_status,
            start_view=start_view,
        )
        panel = Section(_("Details panel"))
        self.quick_button = QPushButton(_("C&hoose…"))
        self.quick_button.setAutoDefault(False)
        self.quick_button.clicked.connect(self.customize_requested)
        add_rows(
            panel.content,
            SettingRow(
                _("&Quick commands"),
                _("The buttons on top of a host's Details panel; the first four are also in "
                  "its right-click menu. Yours, on this PC."),
                self.quick_button,
            ),
        )  # fmt: skip
        self.add_section(panel)
        kept = Section(_("History"))
        self.history_days = QSpinBox()
        self.history_days.setRange(1, 3650)
        self.history_days.setValue(history_days)
        self._days_suffix(history_days)
        self.history_days.valueChanged.connect(self._days_suffix)
        self.history_days.valueChanged.connect(lambda _n: self.changed.emit())
        add_rows(
            kept.content,
            SettingRow(
                _("&Keep the history for"),
                _("Each person's history drops lines older than this. Everyone who can read the "
                  "list's folder can read it, with the names of the people a command reached."),
                self.history_days,
            ),
        )  # fmt: skip
        self.history_days.setFixedWidth(self._days_width())
        self.add_section(kept)

    def _days_suffix(self, n: int) -> None:
        self.history_days.setSuffix(ngettext(" day", " days", n))

    def _days_width(self) -> int:
        box, shown = self.history_days, self.history_days.value()
        box.setSuffix(ngettext(" day", " days", 2))
        box.setValue(box.maximum())
        width = box.sizeHint().width()
        box.setValue(shown)
        self._days_suffix(shown)
        return width


def every_text(minutes: int) -> str:
    return ngettext("Every minute", "Every {n} minutes", minutes).format(n=minutes)


def ask_minutes(parent: QWidget, start: int) -> int | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle(_("Refresh status by itself"))
    minutes = QSpinBox()
    minutes.setRange(1, 120)
    minutes.setValue(start)
    minutes.setSuffix(_(" min"))
    buttons = ok_cancel(dialog, _("Save"))
    for button in buttons.buttons():
        if isinstance(button, QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)
    row = QHBoxLayout()
    row.addWidget(QLabel(_("Every")))
    row.addWidget(minutes, 1)
    layout = QVBoxLayout(dialog)
    layout.addLayout(row)
    layout.addWidget(buttons)
    accepted = run_modal(dialog) == QDialog.DialogCode.Accepted
    return minutes.value() if accepted else None
