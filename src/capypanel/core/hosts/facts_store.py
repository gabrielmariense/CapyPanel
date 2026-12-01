import contextlib
import hashlib
import json
import logging
import os
from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from capypanel.core import files
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.core.remote.wake import parse_mac

log = logging.getLogger(__name__)
SCHEMA = 1
# Never .json: the lists folders show every .json file as a list.
SUFFIX = ".facts"
_PC_TEXTS = ("windows", "release", "build", "maker", "model", "serial", "bios")


@dataclass(frozen=True)
class KeptFacts:
    address: str
    quick_at: datetime | None = None
    space: DiskSpace | None = None
    restarted: datetime | None = None
    pc_at: datetime | None = None
    pc: PcFacts | None = None
    name_at: datetime | None = None
    name: str = ""
    also: frozenset[str] = frozenset()
    card_at: datetime | None = None
    card: str = ""
    card_net: str = ""
    cleaned_at: datetime | None = None


@dataclass(frozen=True)
class Places:
    shared: Path
    own: Path


def places(list_path: Path, user_dir: Path) -> Places:
    whole = os.path.normcase(os.path.abspath(list_path))
    digest = hashlib.sha256(whole.encode("utf-8")).hexdigest()[:12]
    own = user_dir / "facts" / f"{list_path.stem}-{digest}{SUFFIX}"
    return Places(list_path.with_suffix(SUFFIX), own)


def load(where: Places) -> dict[str, KeptFacts]:
    kept = _read(where.shared)[1]
    for host_id, facts in _read(where.own)[1].items():
        kept[host_id] = _newest(facts, kept.get(host_id))
    return kept


def save(where: Places, ours: Mapping[str, KeptFacts]) -> Path | None:
    if not ours:
        return None
    waiting = _read(where.own)[1]
    both = dict(waiting)
    for host_id, facts in ours.items():
        both[host_id] = _newest(facts, waiting.get(host_id))
    try:
        if _merge_into(where.shared, both):
            with contextlib.suppress(OSError):
                where.own.unlink(missing_ok=True)
            return where.shared
    except OSError as e:
        log.info("PC facts can't be kept beside the list (%s): kept in %s", e, where.own)
    try:
        _merge_into(where.own, ours)
    except OSError as e:
        log.warning("PC facts couldn't be kept in %s: %s", where.own, e)
        return None
    return where.own


def forget(where: Places, host_ids: Collection[str]) -> None:
    for path in (where.shared, where.own):
        schema, kept = _read(path)
        left = {i: f for i, f in kept.items() if i not in host_ids}
        if schema > SCHEMA or len(left) == len(kept):
            continue
        try:
            _write(path, left)
        except OSError as e:
            log.info("Kept PC facts couldn't be removed from %s: %s", path, e)


def for_hosts(kept: Mapping[str, KeptFacts], addresses: Mapping[str, str]) -> dict[str, KeptFacts]:
    return {i: f for i, f in kept.items() if addresses.get(i) == f.address}


def keep_names(where: Places, names: Mapping[str, tuple[str, str]], at: datetime) -> None:
    save(
        where,
        {i: KeptFacts(address, name_at=at, name=name) for i, (address, name) in names.items()},
    )


def keep_second_name(where: Places, host_id: str, address: str, name: str) -> None:
    save(where, {host_id: KeptFacts(address, also=frozenset({name}))})


def _merge_into(path: Path, ours: Mapping[str, KeptFacts]) -> bool:
    schema, theirs = _read(path)
    if schema > SCHEMA:
        log.info("%s was written by a newer CapyPanel: left as it is", path)
        return False
    both = dict(theirs)
    for host_id, facts in ours.items():
        both[host_id] = _newest(facts, theirs.get(host_id))
    if _hosts_data(both) != _hosts_data(theirs):
        _write(path, both)
    return True


def _newest(ours: KeptFacts, theirs: KeptFacts | None) -> KeptFacts:
    if theirs is None or theirs.address != ours.address:
        return ours
    quick = theirs if _after(theirs.quick_at, ours.quick_at) else ours
    pc = theirs if _after(theirs.pc_at, ours.pc_at) else ours
    named = theirs if _after(theirs.name_at, ours.name_at) else ours
    carded = theirs if _after(theirs.card_at, ours.card_at) else ours
    cleaned = theirs if _after(theirs.cleaned_at, ours.cleaned_at) else ours
    return KeptFacts(
        ours.address, quick.quick_at, quick.space, quick.restarted, pc.pc_at, pc.pc,
        named.name_at, named.name, ours.also | theirs.also,
        carded.card_at, carded.card, carded.card_net, cleaned.cleaned_at,
    )  # fmt: skip


def _after(a: datetime | None, b: datetime | None) -> bool:
    return a is not None and (b is None or a > b)


def _read(path: Path) -> tuple[int, dict[str, KeptFacts]]:
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except FileNotFoundError:
        return 0, {}
    except (OSError, UnicodeDecodeError, ValueError) as e:
        log.warning("Kept PC facts in %s can't be read: %s", path, e)
        return 0, {}
    hosts = data.get("hosts") if isinstance(data, dict) else None
    if not isinstance(hosts, dict):
        return 0, {}
    schema = data.get("schema")
    kept: dict[str, KeptFacts] = {}
    for host_id, item in hosts.items():
        facts = _from_data(item)
        if facts is not None:
            kept[str(host_id)] = facts
    return (schema if isinstance(schema, int) else 0), kept


def _write(path: Path, kept: Mapping[str, KeptFacts]) -> None:
    data = {"schema": SCHEMA, "hosts": _hosts_data(kept)}
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    files.write_atomic(path, text.encode("utf-8"))


def _hosts_data(kept: Mapping[str, KeptFacts]) -> dict[str, Any]:
    return {host_id: _to_data(kept[host_id]) for host_id in sorted(kept)}


def _to_data(facts: KeptFacts) -> dict[str, Any]:
    data: dict[str, Any] = {"address": facts.address}
    if facts.quick_at is not None:
        data["quick"] = {
            "at": _iso(facts.quick_at),
            "free": facts.space.free if facts.space else None,
            "total": facts.space.total if facts.space else None,
            "restarted": _iso(facts.restarted) if facts.restarted else None,
        }
    if facts.pc_at is not None and facts.pc is not None:
        pc: dict[str, Any] = {name: getattr(facts.pc, name) for name in _PC_TEXTS}
        data["pc"] = {"at": _iso(facts.pc_at), **pc, "memory": facts.pc.memory}
        data["pc"].update({k: v for k, v in (("mac", facts.pc.mac), ("net", facts.pc.net)) if v})
    if facts.name_at is not None and facts.name:
        data["name"] = {"at": _iso(facts.name_at), "said": facts.name}
    if facts.also:
        data["also"] = sorted(facts.also)
    if facts.card_at is not None and facts.card:
        data["card"] = {"at": _iso(facts.card_at), "mac": facts.card, "net": facts.card_net}
    if facts.cleaned_at is not None:
        data["cleaned"] = {"at": _iso(facts.cleaned_at)}
    return data


def _from_data(item: object) -> KeptFacts | None:
    if not isinstance(item, dict) or not isinstance(item.get("address"), str):
        return None
    facts = KeptFacts(item["address"])
    quick, pc = item.get("quick"), item.get("pc")
    try:
        if isinstance(quick, dict):
            free, total, restarted = quick.get("free"), quick.get("total"), quick.get("restarted")
            space = None
            if isinstance(free, int) and isinstance(total, int):
                space = DiskSpace(free, total)
            facts = KeptFacts(
                facts.address,
                quick_at=_time(quick["at"]),
                space=space,
                restarted=_time(restarted) if restarted else None,
            )
        if isinstance(pc, dict):
            windows, release, build, maker, model, serial, bios = (
                str(pc.get(name) or "") for name in _PC_TEXTS
            )
            memory = pc.get("memory")
            facts = KeptFacts(
                facts.address,
                facts.quick_at,
                facts.space,
                facts.restarted,
                pc_at=_time(pc["at"]),
                pc=PcFacts(
                    windows,
                    release,
                    build,
                    maker,
                    model,
                    serial,
                    bios,
                    memory if isinstance(memory, int) else 0,
                    mac=parse_mac(str(pc.get("mac") or "")),
                    net=str(pc.get("net") or ""),
                ),
            )
        named, also, card = item.get("name"), item.get("also"), item.get("card")
        cleaned = item.get("cleaned")
        if isinstance(named, dict) and isinstance(named.get("said"), str) and named["said"]:
            facts = replace(facts, name_at=_time(named["at"]), name=named["said"])
        if isinstance(also, list):
            facts = replace(facts, also=frozenset(n for n in also if isinstance(n, str) and n))
        mac = parse_mac(str(card.get("mac") or "")) if isinstance(card, dict) else ""
        if isinstance(card, dict) and mac:
            facts = replace(
                facts, card_at=_time(card["at"]), card=mac, card_net=str(card.get("net") or "")
            )
        if isinstance(cleaned, dict):
            facts = replace(facts, cleaned_at=_time(cleaned["at"]))
    except (KeyError, TypeError, ValueError):
        return None
    return facts


def _iso(when: datetime) -> str:
    return when.astimezone(UTC).isoformat(timespec="seconds")


def _time(text: object) -> datetime:
    if not isinstance(text, str):
        raise TypeError(text)
    when = datetime.fromisoformat(text)
    return when if when.tzinfo else when.replace(tzinfo=UTC)
