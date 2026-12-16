import json
from pathlib import Path
from typing import Any

import pytest

from capypanel.core import winsec
from capypanel.core.tools.catalog import PATHS_FILE, READS_FILE, ToolCatalog, reads_of


def _write(folder: Path, tool_id: str, name: str, **extra: Any) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "schema": 1, "id": tool_id, "name": name, "kind": "vnc",
        "arguments": [["{address}"]], **extra,
    }  # fmt: skip
    (folder / f"{tool_id}.json").write_text(json.dumps(data), encoding="utf-8")


def _tools(tmp_path: Path) -> ToolCatalog:
    return ToolCatalog(tmp_path / "company", tmp_path / "shipped")


def test_only_the_built_in_definitions_are_read_even_one_an_administrator_put_here(
    tmp_path: Path,
) -> None:
    _write(tmp_path / "shipped", "viewer", "Built-in viewer")
    _write(tmp_path / "shipped", "other", "Other")
    _write(tmp_path / "company", "viewer", "Company viewer")
    _write(tmp_path / "company", "extra", "Extra viewer")
    tools = _tools(tmp_path)
    entry = tools.find("viewer")
    assert entry is not None and entry.item.name == "Built-in viewer"
    assert [e.item.id for e in tools.all()] == ["other", "viewer"] and tools.problems == []


def test_a_broken_file_is_reported_and_the_rest_still_load(tmp_path: Path) -> None:
    _write(tmp_path / "shipped", "good", "Good")
    (tmp_path / "shipped" / "bad.json").write_text("{ nope", encoding="utf-8")
    tools = _tools(tmp_path)
    assert [e.item.id for e in tools.all()] == ["good"]
    assert [p.path.name for p in tools.problems] == ["bad.json"]


def test_a_path_is_set_once_for_everyone_and_definitions_keep_their_updates(
    tmp_path: Path,
) -> None:
    _write(tmp_path / "shipped", "viewer", "Viewer")
    tools = _tools(tmp_path)
    tools.set_paths({"viewer": r"D:\Apps\viewer.exe"})
    assert (tmp_path / "company" / PATHS_FILE).is_file()
    _write(tmp_path / "shipped", "viewer", "Viewer 2")
    again = _tools(tmp_path)
    entry = again.find("viewer")
    assert entry is not None and entry.item.name == "Viewer 2"
    assert entry.item.executable == r"D:\Apps\viewer.exe"
    again.set_paths({"viewer": ""})
    back = _tools(tmp_path).find("viewer")
    assert back is not None and not back.item.executable


def test_a_paths_file_another_user_made_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path / "shipped", "viewer", "Built-in viewer")
    paths = tmp_path / "company" / PATHS_FILE
    paths.parent.mkdir(parents=True)
    paths.write_text(json.dumps({"schema": 1, "paths": {"viewer": r"C:\evil.exe"}}), "utf-8")
    monkeypatch.setattr(winsec, "made_by_trusted", lambda path: path != paths)
    tools = _tools(tmp_path)
    entry = tools.find("viewer")
    assert entry is not None and not entry.item.executable
    assert {p.path for p in tools.problems} == {paths}


def test_how_pcs_are_read_is_set_for_everyone_on_this_pc_and_back_to_automatic(
    tmp_path: Path,
) -> None:
    tools = _tools(tmp_path)
    assert tools.reads() == "auto"
    tools.set_reads("direct")
    assert _tools(tmp_path).reads() == "direct" and reads_of(tmp_path / "company") == "direct"
    tools.set_reads("auto")
    assert not (tmp_path / "company" / READS_FILE).exists() and tools.reads() == "auto"
    with pytest.raises(ValueError):
        tools.set_reads("telnet")


def test_a_reads_file_another_user_made_or_a_broken_one_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "company"
    folder.mkdir()
    planted = folder / READS_FILE
    planted.write_text(json.dumps({"schema": 1, "reads": "powershell"}), "utf-8")
    monkeypatch.setattr(winsec, "made_by_trusted", lambda path: path != planted)
    assert reads_of(folder) == "auto"
    monkeypatch.setattr(winsec, "made_by_trusted", lambda path: True)
    assert reads_of(folder) == "powershell"
    planted.write_text(json.dumps({"schema": 1, "reads": "carrier pigeon"}), "utf-8")
    assert reads_of(folder) == "auto"
    planted.write_text("{not json", "utf-8")
    assert reads_of(folder) == "auto"
