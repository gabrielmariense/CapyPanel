import html
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedLayout,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from capypanel.core.hosts import bulk, card
from capypanel.core.hosts.bulk import ImportRow, Parsed, Plan, Verdict, parse, plan, to_csv
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.core.i18n import N_, _, ngettext
from capypanel.core.remote.wake import parse_mac
from capypanel.core.ssh import bulk as ssh_bulk
from capypanel.ui import help_links, spacing
from capypanel.ui.dialogs import ok_cancel
from capypanel.ui.groups import TreeMenu, fill_group_menu
from capypanel.ui.hosts import group_choices, group_path
from capypanel.ui.icons import dot_icon
from capypanel.ui.menus import popup
from capypanel.ui.tables import fit_menu
from capypanel.ui.themes import engine as themes

DOT, NAME, ADDRESS, WARNING, GROUP, TAGS, NOTES = range(7)
EDITABLE = (NAME, ADDRESS, GROUP, TAGS, NOTES)
_FIXED = ("dot", "warning")
NOTES_WIDTH = 200
# Fits the longest warning in full; a WSD port's long name is cut, keeping the next columns in view.
WARNING_WIDTH = 400
COLORS = {Verdict.ADD: "online", Verdict.SKIP: "attention", Verdict.BAD: "stopped"}


class CellEditor(QStyledItemDelegate):
    def updateEditorGeometry(
        self,
        editor: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        rect = option.rect  # type: ignore[attr-defined]
        editor.setGeometry(rect.adjusted(0, 0, -2, -2))


class PreviewTable(QTreeWidget):
    def __init__(self, dialog: "ImportDialog") -> None:
        super().__init__()
        self._dialog = dialog
        self.unlocked = False
        self.asked = False
        self.setObjectName("grid")
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        fit_menu(self)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setItemDelegate(CellEditor(self))

    def edit(self, *args: object) -> bool:  # type: ignore[override]
        if len(args) == 3:
            index, trigger = args[0], args[1]
            # Qt calls it on hover and selection too: only an edit that would really start counts.
            starts = trigger == self.EditTrigger.AllEditTriggers or bool(
                trigger & self.editTriggers()  # type: ignore[operator]
            )
            if starts and (
                index.column() not in self._dialog.editable  # type: ignore[attr-defined]
                or not self._may_edit()
            ):
                return False
        return super().edit(*args)  # type: ignore[arg-type]

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self.asked:
            self._may_edit()
        super().mousePressEvent(event)

    def _may_edit(self) -> bool:
        if not self.unlocked:
            self.asked = True
            answer = QMessageBox.question(
                self, _("Edit the list here"), _(self._dialog.EDIT_QUESTION)
            )
            self.unlocked = answer == QMessageBox.StandardButton.Yes
        return self.unlocked


class ImportDialog(QDialog):
    TITLE = N_("Import hosts")
    HELP_PLACE = "host-lists-add-hosts-from-a-spreadsheet"
    GROUP_LABEL = N_("Hosts with no group &go to:")
    PLACEHOLDER = N_("For example:\nname,address\nPC-0142,10.0.0.42")
    EDIT_QUESTION = N_(
        "Editing in the table rewrites the list above as CSV with a header row "
        "(name, address, group, tags, notes), so the two always match. Continue?"
    )
    MORE: tuple[tuple[str, str], ...] = ()
    MORE_AFTER = "notes"
    WIDTH = 1100

    def __init__(self, parent: QWidget | None, host_list: HostList, group_id: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(_(self.TITLE))
        own = ["group", "tags", "notes"]
        at = own.index(self.MORE_AFTER) + 1
        own[at:at] = [key for key, _title in self.MORE]
        self.keys = ["dot", "name", "address", "warning", *own]
        self.col = {key: index for index, key in enumerate(self.keys)}
        self.editable = tuple(i for i, key in enumerate(self.keys) if key not in _FIXED)
        self._hosts = host_list
        self._rows: list[ImportRow] = []
        self._from_file = False
        self._plan: Plan | None = None
        self._ignored: tuple[str, ...] = ()

        top = QHBoxLayout()
        top.addWidget(QLabel(_("Paste a list below, or")))
        open_file = QPushButton(_("&Open a CSV file…"))
        open_file.setAutoDefault(False)
        open_file.clicked.connect(self._open_file)
        top.addWidget(open_file)
        top.addStretch(1)
        formats = QPushButton(_("&Formats…"))
        formats.setAutoDefault(False)
        formats.clicked.connect(lambda: self.formats().exec())
        top.addWidget(formats)

        self.text = QPlainTextEdit()
        self.text.setTabChangesFocus(True)
        self.text.setPlaceholderText(_(self.PLACEHOLDER))
        self.text.setFixedHeight(self.fontMetrics().lineSpacing() * 7 + 12)
        self.text.textChanged.connect(self._typed)
        self._parse_timer = QTimer(self)
        self._parse_timer.setSingleShot(True)
        self._parse_timer.setInterval(250)
        self._parse_timer.timeout.connect(self._parse)

        self.group = QComboBox()
        for choice_id, label in group_choices(host_list):
            self.group.addItem(label, choice_id)
        self.group.setCurrentIndex(max(self.group.findData(group_id), 0))
        self.group.currentIndexChanged.connect(self._replan)
        form = QFormLayout()
        form.addRow(_(self.GROUP_LABEL), self.group)

        self.hint = QLabel(
            _("Double-click a cell, or press F2, to change it; the list above follows. "
              "Right-click for more.")
        )  # fmt: skip
        self.hint.setObjectName("hint")
        self.table = PreviewTable(self)
        titles = {
            **{key: _(title) for key, title in self.MORE},
            "dot": "",
            "name": _("Name"),
            "address": _("Address"),
            "warning": _("Warning"),
            "group": _("Group"),
            "tags": _("Tags"),
            "notes": _("Notes"),
        }
        self.table.setHeaderLabels([titles[key] for key in self.keys])
        self.table.itemChanged.connect(self._edited)
        self.table.customContextMenuRequested.connect(self._row_menu)
        self.problem = QLabel()
        self.problem.setWordWrap(True)
        self.problem.setTextFormat(Qt.TextFormat.RichText)
        self.problem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.problem.linkActivated.connect(lambda _link: self.formats().exec())
        holder = QWidget()
        self._views = QStackedLayout(holder)
        self._views.addWidget(self.table)
        self._views.addWidget(self.problem)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        self.box = ok_cancel(self)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.text)
        layout.addLayout(form)
        layout.addWidget(self.hint)
        layout.addWidget(holder, 1)
        layout.addWidget(self.summary)
        self.help_button = help_links.HelpButton(self.HELP_PLACE)
        layout.addLayout(help_links.row(self.help_button, self.box))
        self._parse()
        self.resize(self.WIDTH, 640)

    def add_text(self, n: int) -> str:
        if not n:
            return _("&Add hosts")
        return ngettext("&Add {n} host", "&Add {n} hosts", n).format(n=n)

    def adding_text(self, n: int) -> str:
        return ngettext("{n} host will be added.", "{n} hosts will be added.", n).format(n=n)

    def skipped_text(self, n: int) -> str:
        return ngettext("{n} skipped.", "{n} skipped.", n).format(n=n)

    def bad_text(self, n: int) -> str:
        return ngettext("{n} can't be added.", "{n} can't be added.", n).format(n=n)

    def needs_header(self) -> str:
        return needs_header_text()

    def formats(self) -> QDialog:
        return FormatsDialog(self)

    def read_rows(self, text: str, *, file: bool) -> Parsed:
        return parse(text, file=file)

    def kept_row(self, row: ImportRow) -> ImportRow:
        return row

    def plan_rows(self, rows: list[ImportRow], group_id: str) -> Plan:
        return plan(self._hosts, rows, group_id)

    def imported_list(self) -> HostList | None:
        return self._plan.result if self._plan and self._plan.adding else None

    def added(self) -> int:
        return self._plan.adding if self._plan else 0

    def set_text(self, text: str, *, from_file: bool = False) -> None:
        self._from_file = from_file
        self.text.blockSignals(True)
        self.text.setPlainText(text)
        self.text.blockSignals(False)
        self._parse()

    def _typed(self) -> None:
        self._from_file = False
        self._parse_timer.start()

    def _open_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, _("Open a CSV file"), "", _("CSV files (*.csv *.txt);;All files (*)")
        )
        if path:
            self.set_text(read_text(Path(path)), from_file=True)

    def _parse(self) -> None:
        self._parse_timer.stop()
        parsed = self.read_rows(self.text.toPlainText(), file=self._from_file)
        self._rows = [self.kept_row(row) for row in parsed.rows]
        self._ignored = parsed.ignored
        if parsed.needs_header:
            self.problem.setText(self.needs_header())
            self._views.setCurrentIndex(1)
        else:
            self._views.setCurrentIndex(0)
        self.hint.setVisible(not parsed.needs_header)
        self._replan()

    def _replan(self) -> None:
        self._plan = self.plan_rows(self._rows, self.group.currentData() or NO_GROUP)
        self._fill()
        self._summarize()

    def _fill(self) -> None:
        current = self.table.currentIndex()
        row, column = current.row(), current.column()
        self.table.blockSignals(True)
        self.table.clear()
        items = self._plan.items if self._plan else ()
        new_groups = set(self._plan.new_groups) if self._plan else set()
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        col = self.col
        for number, planned in enumerate(items, 1):
            r = planned.row
            cells = {
                **dict(r.more),
                "dot": str(number),
                "name": r.name,
                "address": r.address,
                "group": " › ".join(planned.group) or _("No group"),
                "tags": "; ".join(r.tags),
                "notes": " ".join(r.notes.split()),
                "warning": planned.reason,
            }
            item = QTreeWidgetItem([cells.get(key, "") for key in self.keys])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            item.setIcon(col["dot"], dot_icon(themes.status_color(COLORS[planned.verdict])))
            item.setToolTip(col["notes"], r.notes)
            item.setToolTip(col["warning"], planned.reason)
            if planned.group in new_groups:
                item.setToolTip(col["group"], _("A new group: the import creates it"))
            if planned.verdict is not Verdict.ADD:
                for column_ in self.editable:
                    item.setForeground(column_, muted)
                item.setForeground(col["warning"], self._warning_color(planned.verdict))
            self.table.addTopLevelItem(item)
        for column_ in range(self.table.columnCount()):
            self.table.resizeColumnToContents(column_)
        for key, cap in (("notes", NOTES_WIDTH), ("warning", WARNING_WIDTH)):
            self.table.setColumnWidth(col[key], min(self.table.columnWidth(col[key]), cap))
        self.table.blockSignals(False)
        if 0 <= row < self.table.topLevelItemCount():
            self.table.setCurrentIndex(self.table.model().index(row, max(column, 0)))

    def _warning_color(self, verdict: Verdict) -> QColor:
        palette = self.palette()
        return QColor(
            themes.readable_on(
                QColor(themes.status_color(COLORS[verdict])),
                palette.color(QPalette.ColorRole.Base).name(),
                palette.color(QPalette.ColorRole.Text).name(),
            )
        )

    def _summarize(self) -> None:
        ok = self.box.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        adding = self.added()
        ok.setText(self.add_text(adding))
        ok.setEnabled(adding > 0)
        if self._plan is None or not self._plan.items:
            self.summary.setText(_("Nothing changes until you click Add."))
            return
        items = self._plan.items
        parts = ["<b>" + self.adding_text(adding) + "</b>"]
        skipped = sum(1 for i in items if i.verdict is Verdict.SKIP)
        bad = sum(1 for i in items if i.verdict is Verdict.BAD)
        if skipped:
            parts.append(self.skipped_text(skipped))
        if bad:
            parts.append(self.bad_text(bad))
        if self._plan.new_groups:
            names = ", ".join(" › ".join(p) for p in self._plan.new_groups)
            parts.append(
                ngettext("New group: {names}.", "New groups: {names}.", len(self._plan.new_groups))
                .format(names=names)
            )  # fmt: skip
        if self._ignored:
            parts.append(_("Ignored columns: {names}.").format(names=", ".join(self._ignored)))
        parts.append(_("Nothing changes until you click Add."))
        self.summary.setText(" ".join(parts))

    def _edited(self, item: QTreeWidgetItem, column: int) -> None:
        index = self.table.indexOfTopLevelItem(item)
        if not 0 <= index < len(self._rows):
            return
        text = item.text(column).strip()
        row = self._rows[index]
        key = self.keys[column]
        if key == "name":
            row = replace(row, name=text)
        elif key == "address":
            row = replace(row, address=text)
        elif key == "group":
            row = replace(row, group="/".join(p.strip() for p in text.replace("›", "/").split("/")))
        elif key == "tags":
            row = replace(row, tags=tuple(t.strip() for t in text.replace(",", ";").split(";")
                                          if t.strip()))  # fmt: skip
        elif key == "notes":
            row = replace(row, notes=text)
        elif key in dict(self.MORE):
            cells = {**dict(row.more), key: text}
            row = replace(row, more=tuple((k, cells[k]) for k, _t in self.MORE if cells.get(k)))
        self._rows[index] = self.kept_row(row)
        self._write_back()

    def _write_back(self) -> None:
        self.text.blockSignals(True)
        more = [key for key, _t in self.MORE]
        self.text.setPlainText(to_csv(self._rows, more=more, after=self.MORE_AFTER))
        self.text.blockSignals(False)
        self._from_file = False
        # After the editor has closed: rebuilding the table under it would end the edit badly.
        QTimer.singleShot(0, self, self._replan)

    def _selected_rows(self) -> list[int]:
        return sorted(self.table.indexOfTopLevelItem(i) for i in self.table.selectedItems())

    def _row_menu(self, position: QPoint) -> None:
        clicked = self.table.itemAt(position)
        menu = QMenu(self)
        if clicked is not None:
            edit = menu.addAction(_("&Edit cell") + "\tF2")
            column = self.table.columnAt(position.x())
            edit.setEnabled(column in self.editable)
            edit.triggered.connect(lambda: self.table.editItem(clicked, column))
            if not clicked.isSelected():
                self.table.setCurrentItem(clicked)
            rows = self._selected_rows()
            menu.addSeparator()
            groups = TreeMenu(_("Put in &group"), menu)
            menu.addMenu(groups)
            fill_group_menu(groups, self._hosts, lambda g: self._put_in(rows, g))
            menu.addAction(_("Set &tags…"), lambda: self._set_tags(rows))
            menu.addSeparator()
            menu.addAction(_("&Leave out of the import") + "\tDel", lambda: self._leave_out(rows))
        below = self.table.indexOfTopLevelItem(clicked) if clicked is not None else -1
        menu.addAction(_("Add a &row below"), lambda: self._add_row(below))
        popup(menu, self.table.viewport().mapToGlobal(position))

    def _change(self, rows: list[int], **changes: object) -> None:
        if not self.table.unlocked and not self.table._may_edit():
            return
        for index in rows:
            self._rows[index] = replace(self._rows[index], **changes)  # type: ignore[arg-type]
        self._write_back()

    def _put_in(self, rows: list[int], group_id: str) -> None:
        self._change(rows, group="/".join(group_path(self._hosts, group_id).split(" › ")))

    def _set_tags(self, rows: list[int]) -> None:
        text, ok = QInputDialog.getText(
            self, _("Set tags"), _("Tags for the selected rows, separated by ;")
        )
        if ok:
            tags = tuple(t.strip() for t in text.replace(",", ";").split(";") if t.strip())
            self._change(rows, tags=tags)

    def _leave_out(self, rows: list[int]) -> None:
        if not self.table.unlocked and not self.table._may_edit():
            return
        for index in reversed(rows):
            del self._rows[index]
        self._write_back()

    def _add_row(self, below: int) -> None:
        if not self.table.unlocked and not self.table._may_edit():
            return
        at = below + 1 if below >= 0 else len(self._rows)
        self._rows.insert(at, ImportRow(""))
        self._write_back()
        QTimer.singleShot(0, self, lambda: self._start_typing(at))

    def _start_typing(self, at: int) -> None:
        item = self.table.topLevelItem(at)
        if item is not None:
            self.table.setCurrentItem(item, self.col["name"])
            self.table.editItem(item, self.col["name"])

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Delete and self.table.hasFocus():
            rows = self._selected_rows()
            if rows:
                self._leave_out(rows)
                return
        super().keyPressEvent(event)


class HostsImportDialog(ImportDialog):
    EDIT_QUESTION = N_(
        "Editing in the table rewrites the list above as CSV with a header row (name, address, "
        "group, mac, ssh port, ssh login, tags and notes), so the two always match. Continue?"
    )
    MORE = (
        (card.KEY, N_("MAC address")),
        (ssh_bulk.PORT, N_("SSH port")),
        (ssh_bulk.LOGIN, N_("SSH login")),
    )
    MORE_AFTER = "group"

    def needs_header(self) -> str:
        return needs_header_text(
            _("name, address, group, MAC address, SSH port, SSH login, tags, notes")
        )

    def formats(self) -> QDialog:
        return HostsFormats(self)

    def read_rows(self, text: str, *, file: bool) -> Parsed:
        return bulk.parse(text, file=file, more={**card.MORE, **ssh_bulk.MORE})

    def kept_row(self, row: ImportRow) -> ImportRow:
        return card.kept_form(row)

    def plan_rows(self, rows: list[ImportRow], group_id: str) -> Plan:
        planned = bulk.plan(
            self._hosts, rows, group_id, problem=lambda r: ssh_bulk.problem(r) or card.problem(r)
        )
        return bulk.fill(
            self._hosts, planned, lambda h, r: card.with_row(ssh_bulk.with_row(h, r), r)
        )


def needs_header_text(columns: str = "") -> str:
    header = "<b>" + html.escape(columns or _("name, address, group, tags, notes")) + "</b>"
    lines = [
        "<b>" + html.escape(_("This list needs a header row.")) + "</b>",
        html.escape(_("Start it with {header}, in any order.")).replace("{header}", header),
        html.escape(_("Or give just a name and an address on each line.")),
        '<a href="formats">' + html.escape(_("See examples in Formats…")) + "</a>",
    ]
    return "<br><br>".join(lines)


def read_text(path: Path) -> str:
    """UTF-8, or Windows' own code page, which Excel still writes CSV in for many languages."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


class FormatsDialog(QDialog):
    HELP_PLACE = "host-lists-add-hosts-from-a-spreadsheet"

    def __init__(self, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Formats CapyPanel can import"))
        self._pages = QStackedLayout()
        picker = QHBoxLayout()
        self.buttons = QButtonGroup(self)
        for index, (title, page) in enumerate(self._formats()):
            button = QPushButton(title)
            button.setCheckable(True)
            button.setAutoDefault(False)
            self.buttons.addButton(button, index)
            picker.addWidget(button)
            self._pages.addWidget(page)
        picker.addStretch(1)
        self.buttons.idClicked.connect(self._pages.setCurrentIndex)
        first = self.buttons.button(0)
        if first is not None:
            first.setChecked(True)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(picker)
        layout.addLayout(self._pages)
        self.help_button = help_links.HelpButton(self.HELP_PLACE)
        layout.addLayout(help_links.row(self.help_button, box))
        hint = self.sizeHint()
        self.resize(max(640, hint.width()), hint.height())

    def _formats(self) -> list[tuple[str, QWidget]]:
        csv_example = (
            "name,address,group,tags,notes\n"
            "Reception 01,PC-0142,Headquarters/Front desk,kiosk;2nd floor,USB printer\n"
            "Lab 07,10.20.30.47,Branch office,,"
        )
        csv_rows = [
            ["Reception 01", "PC-0142", "Headquarters/Front desk", "kiosk;2nd floor"]
            + ["USB printer"],
            ["Lab 07", "10.20.30.47", "Branch office", "", ""],
        ]
        return [
            (
                _("Hostnames"),
                self._page(
                    _(
                        "One computer per line, by its name on the network. To show another "
                        "name, use Name and address."
                    ),
                    "PC-0142\nPC-0143\nLAB-07",
                    [_("Name")],
                    [["PC-0142"], ["PC-0143"], ["LAB-07"]],
                ),
            ),
            (
                _("Name and address"),
                self._page(
                    _(
                        "Any name you like, then the computer's network name or IP address. "
                        "Separate them with a comma, or copy two columns from Excel."
                    ),
                    "Reception 01,PC-0142.corp.example.net\nLab 07,10.20.30.47\nPrint room,PR-03",
                    [_("Name"), _("Address")],
                    [
                        ["Reception 01", "PC-0142.corp.example.net"],
                        ["Lab 07", "10.20.30.47"],
                        ["Print room", "PR-03"],
                    ],
                ),
            ),
            (
                _("CSV with headers"),
                self._page(
                    _(
                        "The first line names the columns, in any order. Subgroups are "
                        "separated by /, tags by ;. Exported lists use this format."
                    ),
                    csv_example,
                    ["name", "address", "group", "tags", "notes"],
                    csv_rows,
                ),
            ),
        ]

    def _page(
        self,
        about: str,
        typed: str,
        header: list[str] | None = None,
        rows: list[list[str]] | None = None,
        *,
        typed_title: str = "",
    ) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, spacing.ICON, 0, 0)
        text = QLabel(about)
        text.setWordWrap(True)
        layout.addWidget(text)
        layout.addWidget(self._heading(typed_title or _("List")))
        listed = QPlainTextEdit(typed)
        listed.setReadOnly(True)
        listed.setFont(QFont("Consolas"))
        listed.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        listed.setFixedHeight(listed.fontMetrics().lineSpacing() * (typed.count("\n") + 1) + 26)
        layout.addWidget(listed)
        if header and rows:
            layout.addWidget(self._heading(_("Table")))
            table = QTreeWidget()
            table.setObjectName("grid")
            table.setRootIsDecorated(False)
            table.setHeaderLabels(header)
            fit_menu(table)
            for row in rows:
                table.addTopLevelItem(QTreeWidgetItem(row))
            for column in range(len(header)):
                table.resizeColumnToContents(column)
            table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            table.setFixedHeight(
                table.header().sizeHint().height()
                + sum(table.sizeHintForRow(i) for i in range(len(rows)))
                + 8
            )
            layout.addWidget(table)
        layout.addStretch(1)
        return page

    @staticmethod
    def _heading(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("detailsSection")
        return label


class HostsFormats(FormatsDialog):
    def _formats(self) -> list[tuple[str, QWidget]]:
        header = ["name", "address", "ssh port", "ssh login"]
        rows = [["web-01", "198.51.100.42", "", "deploy"], ["nas-01", "192.0.2.41", "2222", "root"]]
        about = _(
            "Two more columns for the servers you reach over SSH: the port and the name to log "
            "in as. An empty cell uses the default: for the name, the group's Log in as if it has "
            "one; otherwise ssh.exe's own settings."
        )
        typed = "\n".join(",".join(row) for row in [header, *rows])
        mac_header = ["name", "address", "mac"]
        mac_rows = [["Desk 01", "192.0.2.21", "00:1A:2B:3C:4D:5E"],
                    ["Desk 02", "192.0.2.22", "00-1A-2B-3C-4D-5F"]]  # fmt: skip
        mac_about = _(
            "A mac column gives each PC's MAC address, for Wake. Wake uses it until CapyPanel "
            "reads the PC's own. Colons or dashes both work."
        )
        mac_typed = "\n".join(",".join(row) for row in [mac_header, *mac_rows])
        mac_kept = [[*row[:2], parse_mac(row[2])] for row in mac_rows]
        return [
            *super()._formats(),
            (_("MAC addresses"), self._page(mac_about, mac_typed, mac_header, mac_kept)),
            (_("SSH servers"), self._page(about, typed, header, rows)),
        ]
