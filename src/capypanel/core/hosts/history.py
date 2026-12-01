import hashlib
import json
import logging
import os
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any

from capypanel.core import files

log = logging.getLogger(__name__)
SCHEMA = 1
# Never .json: the lists folders show every .json file as a list.
SUFFIX = ".history"
KEEP_DAYS = 90
LEAST_DAYS, MOST_DAYS = 1, 3650


class Result(StrEnum):
    DONE = "done"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class Line:
    at: datetime
    by: str
    host_id: str
    host: str
    address: str
    command: str
    result: Result
    people: tuple[str, ...] = ()
    as_account: str = ""
    delay: int = 0
    reason: str = ""
    text: str = ""
    run: str = ""
    service: str = ""


@dataclass(frozen=True)
class Places:
    folder: Path | None
    mine: Path | None
    own: Path


def places(list_path: Path | None, user_dir: Path, account: str) -> Places:
    if list_path is None:
        return Places(None, None, user_dir / "history" / f"no list{SUFFIX}")
    whole = os.path.normcase(os.path.abspath(list_path))
    digest = hashlib.sha256(whole.encode("utf-8")).hexdigest()[:12]
    folder = list_path.with_suffix(SUFFIX)
    own = user_dir / "history" / f"{list_path.stem}-{digest}{SUFFIX}"
    return Places(folder, folder / f"{_safe(account)}{SUFFIX}", own)


def write(
    where: Places, lines: Sequence[Line], *, keep_days: int = KEEP_DAYS, now: datetime | None = None
) -> Path | None:
    if not lines:
        return None
    oldest = (now or datetime.now(UTC)) - timedelta(days=keep_days)
    if where.mine is not None:
        waiting = _read(where.own)[1] if where.own.exists() else []
        try:
            _append(where.mine, [*waiting, *lines], oldest)
        except OSError as e:
            log.info("History can't be kept beside the list (%s): kept in %s", e, where.own)
        else:
            if waiting:
                try:
                    where.own.unlink(missing_ok=True)
                except OSError as e:
                    log.info("History moved beside the list, but %s stays: %s", where.own, e)
            return where.mine
    try:
        _append(where.own, lines, oldest)
    except OSError as e:
        log.warning("History couldn't be kept in %s: %s", where.own, e)
        return None
    return where.own


def read(where: Places) -> list[Line]:
    paths = [where.own]
    if where.folder is not None:
        try:
            paths += sorted(where.folder.glob(f"*{SUFFIX}"))
        except OSError as e:
            log.info("History beside the list can't be read: %s", e)
    seen: set[str] = set()
    lines: list[Line] = []
    for path in paths:
        key = os.path.normcase(os.path.abspath(path))
        if key in seen:
            continue
        seen.add(key)
        lines += _read(path)[1]
    lines.sort(key=lambda line: line.at)
    return lines


def for_host(lines: Iterable[Line], host_id: str, address: str, last: int) -> list[Line]:
    found = [line for line in lines if line.host_id == host_id and line.address == address]
    return found[-last:][::-1] if last > 0 else []


def run_id() -> str:
    return uuid.uuid4().hex[:12]


def clamp_days(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return KEEP_DAYS
    return min(max(value, LEAST_DAYS), MOST_DAYS)


def _safe(account: str) -> str:
    return "".join("_" if c in '<>:"/\\|?*' or ord(c) < 32 else c for c in account) or "_"


def _append(path: Path, lines: Sequence[Line], oldest: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        schema, kept = _read(path)
        if schema > SCHEMA:
            raise OSError(f"{path} was written by a newer CapyPanel")
        if kept and kept[0].at < oldest:
            fresh = [line for line in kept if line.at >= oldest]
            body = "".join(_text(line) for line in [*fresh, *lines])
            files.write_atomic(path, (_header() + body).encode("utf-8"))
            return
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write("".join(_text(line) for line in lines))
        return
    files.write_atomic(path, (_header() + "".join(_text(ln) for ln in lines)).encode("utf-8"))


def _header() -> str:
    return json.dumps({"schema": SCHEMA}) + "\n"


def _text(line: Line) -> str:
    data: dict[str, Any] = {
        "at": line.at.astimezone(UTC).isoformat(timespec="seconds"),
        "by": line.by,
        "host_id": line.host_id,
        "host": line.host,
        "address": line.address,
        "command": line.command,
        "result": line.result.value,
    }
    more = (("people", list(line.people)), ("as", line.as_account), ("delay", line.delay),
            ("reason", line.reason), ("text", line.text), ("run", line.run),
            ("service", line.service))  # fmt: skip
    data.update({key: value for key, value in more if value})
    return json.dumps(data, ensure_ascii=False) + "\n"


def _read(path: Path) -> tuple[int, list[Line]]:
    try:
        raw = path.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        return 0, []
    except (OSError, UnicodeDecodeError) as e:
        log.warning("History in %s can't be read: %s", path, e)
        return 0, []
    schema, lines = 0, []
    for text in raw.splitlines():
        try:
            data = json.loads(text)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        if "schema" in data and "at" not in data:
            schema = data["schema"] if isinstance(data["schema"], int) else 0
            if schema > SCHEMA:
                return schema, []
            continue
        line = _from_data(data)
        if line is not None:
            lines.append(line)
    return schema, lines


def _from_data(data: dict[str, Any]) -> Line | None:
    try:
        at = datetime.fromisoformat(data["at"])
        by, host_id, host, address, command = (
            data[key] for key in ("by", "host_id", "host", "address", "command")
        )
        texts = (by, host_id, host, address, command)
        people = data.get("people", [])
        delay = data.get("delay", 0)
        if not all(isinstance(t, str) for t in texts) or not isinstance(people, list):
            return None
        return Line(
            at=at if at.tzinfo else at.replace(tzinfo=UTC),
            by=by,
            host_id=host_id,
            host=host,
            address=address,
            command=command,
            result=Result(data["result"]),
            people=tuple(str(p) for p in people),
            as_account=str(data.get("as", "")),
            delay=delay if isinstance(delay, int) and not isinstance(delay, bool) else 0,
            reason=str(data.get("reason", "")),
            text=str(data.get("text", "")),
            run=str(data.get("run", "")),
            service=str(data.get("service", "")),
        )
    except (KeyError, TypeError, ValueError):
        return None
