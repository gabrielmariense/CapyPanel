import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from capypanel.core.hosts import history
from capypanel.core.hosts.history import Line, Places, Result

NOON = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def _places(tmp_path: Path, account: str = "ana@EXAMPLE") -> Places:
    return history.places(tmp_path / "lists" / "Clinic.json", tmp_path / "user", account)


def _line(at: datetime = NOON, command: str = "restart", **more: object) -> Line:
    fields: dict[str, object] = {
        "at": at, "by": "EXAMPLE\\ana", "host_id": "h1", "host": "DESK-01",
        "address": "192.0.2.11", "command": command, "result": Result.DONE,
    }  # fmt: skip
    return Line(**{**fields, **more})  # type: ignore[arg-type]


def test_each_admin_has_a_file_in_a_folder_beside_the_list_that_is_never_a_list(
    tmp_path: Path,
) -> None:
    where = _places(tmp_path)
    assert where.folder == tmp_path / "lists" / "Clinic.history"
    mine = tmp_path / "lists" / "Clinic.history" / "ana@EXAMPLE.history"
    assert where.mine == mine
    assert where.own.parent == tmp_path / "user" / "history" and where.own.suffix == ".history"
    assert history.write(where, [_line()]) == mine
    assert list((tmp_path / "lists").glob("*.json")) == []
    raw = mine.read_bytes()
    assert b"\r\n" not in raw and raw.endswith(b"\n")
    assert json.loads(raw.splitlines()[0]) == {"schema": 1}
    assert history.read(where) == [_line()]
    odd = history.places(tmp_path / "Clinic.json", tmp_path / "user", 'EX:AMPLE\\a"na')
    assert odd.mine is not None and odd.mine.name == "EX_AMPLE_a_na.history"


def test_two_admins_files_are_read_together_in_time_order(tmp_path: Path) -> None:
    ana, rui = _places(tmp_path), _places(tmp_path, "rui@EXAMPLE")
    history.write(ana, [_line(NOON)])
    later = _line(NOON + timedelta(minutes=5), "log-off", by="EXAMPLE\\rui", people=("bia",))
    history.write(rui, [later])
    history.write(ana, [_line(NOON + timedelta(minutes=9), "wake")])
    assert [line.command for line in history.read(ana)] == ["restart", "log-off", "wake"]
    assert history.read(rui) == history.read(ana)
    assert history.read(ana)[1].people == ("bia",)


def test_a_list_folder_that_cant_be_written_keeps_it_here_until_it_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    where = _places(tmp_path)
    real = history._append

    def refused(path: Path, lines: object, oldest: datetime) -> None:
        if path == where.mine:
            raise PermissionError(13, "Access is denied")
        real(path, lines, oldest)  # type: ignore[arg-type]

    monkeypatch.setattr(history, "_append", refused)
    assert history.write(where, [_line()]) == where.own
    assert history.read(where) == [_line()]
    monkeypatch.setattr(history, "_append", real)
    second = _line(NOON + timedelta(minutes=1), "wake")
    assert history.write(where, [second]) == where.mine
    assert not where.own.exists()
    assert history.read(where) == [_line(), second]


def test_lines_older_than_the_setting_leave_only_the_writers_own_file(tmp_path: Path) -> None:
    ana, rui = _places(tmp_path), _places(tmp_path, "rui@EXAMPLE")
    old = _line(NOON - timedelta(days=100))
    history.write(ana, [old])
    history.write(rui, [_line(NOON - timedelta(days=100), by="EXAMPLE\\rui")])
    history.write(ana, [_line(NOON)], keep_days=90, now=NOON)
    assert [line.by for line in history.read(ana)] == ["EXAMPLE\\rui", "EXAMPLE\\ana"]
    assert history.clamp_days(0) == 1 and history.clamp_days(99999) == 3650
    assert history.clamp_days("90") == 90 and history.clamp_days(True) == 90
    assert history.clamp_days(30) == 30


def test_a_line_holds_only_its_fields_and_damaged_lines_are_passed_over(tmp_path: Path) -> None:
    where = _places(tmp_path)
    full = _line(command="message", people=("ana", "bia"), as_account="EXAMPLE\\admin",
                 delay=5, reason="unreachable", text="The network path\r\nwas not found.",
                 run="r1", result=Result.FAILED, service="Print Spooler")  # fmt: skip
    history.write(where, [full])
    assert where.mine is not None
    assert b"\r" not in where.mine.read_bytes()
    data = json.loads(where.mine.read_bytes().splitlines()[1])
    assert set(data) == {"at", "by", "host_id", "host", "address", "command", "result", "people",
                         "as", "delay", "reason", "text", "run", "service"}  # fmt: skip
    with where.mine.open("a", encoding="utf-8") as f:
        f.write("not json\n[1, 2]\n" + json.dumps({"at": "never"}) + "\n")
    kept = history.read(where)
    assert len(kept) == 1 and kept[0].text == "The network path\r\nwas not found."
    assert kept[0].delay == 5 and kept[0].result is Result.FAILED
    assert kept[0].service == "Print Spooler"


def test_a_file_from_a_newer_capypanel_is_left_alone(tmp_path: Path) -> None:
    where = _places(tmp_path)
    assert where.mine is not None
    where.mine.parent.mkdir(parents=True)
    newer = json.dumps({"schema": 2}) + "\n" + json.dumps({"at": "2026-11-28T12:00:00+00:00"})
    where.mine.write_bytes((newer + "\n").encode())
    assert history.read(where) == []
    assert history.write(where, [_line()]) == where.own
    assert where.mine.read_bytes().decode() == newer + "\n"


def test_a_hosts_last_lines_come_newest_first_and_only_for_its_address(tmp_path: Path) -> None:
    lines = [_line(NOON + timedelta(minutes=n), f"c{n}") for n in range(8)]
    lines.append(_line(NOON + timedelta(hours=1), "moved", address="192.0.2.99"))
    lines.append(_line(NOON + timedelta(hours=2), "other", host_id="h2"))
    shown = history.for_host(lines, "h1", "192.0.2.11", 5)
    assert [line.command for line in shown] == ["c7", "c6", "c5", "c4", "c3"]
    assert history.for_host(lines, "h1", "192.0.2.11", 0) == []


def test_with_no_list_open_it_goes_to_this_pcs_own_file(tmp_path: Path) -> None:
    where = history.places(None, tmp_path / "user", "ana@EXAMPLE")
    assert where.folder is None and where.mine is None
    assert history.write(where, [_line()]) == where.own
    assert history.read(where) == [_line()]
    assert history.write(where, []) is None
