import getpass
import platform
import re
from collections.abc import Iterator
from importlib import metadata
from pathlib import Path
from urllib.parse import unquote

import pytest
from capywindow import CapyWindow
from packaging.requirements import Requirement
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton

from capypanel import BUILD, __version__, vendor
from capypanel.core import i18n, settings
from capypanel.ui import about, branding, language
from capypanel.ui.about import COMPONENTS, LICENSES_DIR, AboutPage
from capypanel.ui.main_window import window as window_module
from capypanel.ui.menus import label

VENDOR_DIR = Path(vendor.__file__).parent


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    yield win
    win.close()
    language.apply(i18n.DEFAULT_LANGUAGE)


def test_the_help_menu_has_the_website_a_problem_report_and_about(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    menus = [m for a in window.menuBar().actions() if isinstance(m := a.menu(), QMenu)]
    help_menu = menus[-1]
    assert help_menu.title() == "&Help"
    texts = [label(a) for a in help_menu.actions() if a.text()]
    assert texts == [
        "&Guide to this screen", "&Show all the guides again", "&Help for this screen",
        "&Documentation", "&Report a problem", "Check for &updates…", "&About CapyPanel",
    ]  # fmt: skip
    opened: list[str] = []
    monkeypatch.setattr(about, "open_url", opened.append)
    window.commands.documentation.trigger()
    window.commands.report_problem.trigger()
    assert opened[0] == "https://gabrielmariense.github.io/CapyPanel/"
    assert opened[1].startswith("https://github.com/gabrielmariense/CapyPanel/issues/new?body=")
    assert f"CapyPanel {BUILD}" in unquote(opened[1])


def test_the_website_opens_in_the_app_s_language(qapp: QApplication) -> None:
    language.apply("pt_BR")
    try:
        assert about.docs_url().endswith("/CapyPanel/pt-BR/")
        assert about.source_url().endswith("/README.pt-BR.md")
        assert about.security_url().endswith("/CapyPanel/pt-BR/security/")
    finally:
        language.apply(i18n.DEFAULT_LANGUAGE)


def test_about_names_the_creator_the_version_and_the_license(qapp: QApplication) -> None:
    page = AboutPage(Path("."), portable=True)
    titles = [w.text() for w in page.findChildren(QLabel) if w.objectName() == "sectionTitle"]
    assert titles == ["CapyPanel", "Credits", "Licenses"]
    texts = [label.text() for label in page.findChildren(QLabel)]
    assert page.version.text() == __version__ and page.version.copy_text() == BUILD
    assert '© 2026 Gabriel "GMErebos" Mariense' in texts
    assert COMPONENTS[0].notice == '© 2026 Gabriel "GMErebos" Mariense'
    notice = next(t for t in texts if "with no warranty" in t)
    assert "GPL-3.0" in notice and 'href="#licenses"' in notice
    assert any(t.endswith("portable mode") for t in texts)
    security = "https://gabrielmariense.github.io/CapyPanel/security/"
    assert "Security:" in texts and any(f'href="{security}"' in t for t in texts)
    assert not any(b.isDefault() or b.autoDefault() for b in page.findChildren(QPushButton))


def test_licenses_list_each_part_with_a_link_to_its_shipped_text(qapp: QApplication) -> None:
    page = AboutPage(Path("."), portable=False)
    rows = [page.licenses.topLevelItem(i) for i in range(page.licenses.topLevelItemCount())]
    assert [r.text(0) for r in rows if r] == [c.name for c in COMPONENTS]
    for part in COMPONENTS:
        assert (LICENSES_DIR / part.file).is_file(), part.file
    assert any("The Qt Company" in r.text(3) for r in rows if r)
    qt = rows[1]
    assert qt is not None
    page.licenses.setCurrentItem(qt)
    page.read_button.click()
    assert page.reader.isVisible() and page.reader.windowTitle() == "Qt · LGPL-3.0"
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in page.reader.text.toPlainText()
    page.reader.close()


def test_every_library_cryptography_brings_has_a_license_row() -> None:
    names, todo = set(), ["cryptography", "pywin32", "truststore"]
    while todo:
        dist = metadata.distribution(todo.pop())
        names.add(dist.metadata["Name"].casefold())
        for line in dist.requires or []:
            if "extra ==" in line:
                continue
            requirement = Requirement(line)
            if requirement.marker is None or requirement.marker.evaluate():
                todo.append(requirement.name)
    assert names <= {c.name.casefold() for c in COMPONENTS}, names


def test_every_library_carried_in_vendor_has_a_license_row_with_its_version() -> None:
    rows = {(c.name.casefold(), c.version) for c in COMPONENTS}
    carried = [p for p in VENDOR_DIR.iterdir() if p.is_dir() and p.name != "__pycache__"]
    assert {p.name for p in carried} >= {"pyte", "conpty"}
    for folder in carried:
        changes = (folder / "CHANGES-CAPYPANEL.txt").read_text(encoding="utf-8")
        release = re.search(rf"^{re.escape(folder.name)} (\S+) \(", changes, re.MULTILINE)
        assert release, folder.name
        assert (folder.name, release[1]) in rows, folder.name
        assert (folder / "LICENSE").is_file(), folder.name


def test_a_problem_report_carries_no_user_or_computer_name(qapp: QApplication) -> None:
    body = unquote(about.report_url(portable=False).split("?body=", 1)[1])
    assert "Theme: " in body and "Language: en" in body and "· source" in body
    assert getpass.getuser() not in body and platform.node() not in body


def test_the_app_icon_and_mascot_load(qapp: QApplication) -> None:
    icon = branding.app_icon()
    assert {s.width() for s in icon.availableSizes()} == set(branding.ICON_SIZES)
    picture = branding.mascot(120, 2.0)
    assert picture.height() == 240 and picture.devicePixelRatio() == 2.0


def test_help_about_opens_settings_on_the_about_page(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[str] = []
    monkeypatch.setattr(
        window_module, "run_modal", lambda dialog: shown.append(dialog.current_page()) or 0
    )
    window.commands.about.trigger()
    assert shown == ["about"]


def test_a_test_build_says_so_in_about_and_in_a_problem_report(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert AboutPage(Path("."), portable=False).test_build.isHidden()
    assert "test build" not in unquote(about.report_url(False))
    monkeypatch.setattr(about, "TEST_BUILD", True)
    page = AboutPage(Path("."), portable=False)
    assert not page.test_build.isHidden() and page.test_build.text() == "test build"
    assert f"{BUILD} · test build" in unquote(about.report_url(False))
