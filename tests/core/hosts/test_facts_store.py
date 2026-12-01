import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from capypanel.core import files
from capypanel.core.hosts import facts_store
from capypanel.core.hosts.facts_store import KeptFacts, Places
from capypanel.core.remote.inventory import DiskSpace, PcFacts

NOON = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
PC = PcFacts(
    "Windows 11 Pro", "25H2", "26200.1", "Maker", "Model 5", "SAMPLE123", "1.4.0", 16 << 30
)


def _places(tmp_path: Path) -> Places:
    return facts_store.places(tmp_path / "lists" / "Clinic.json", tmp_path / "user")


def _facts(
    address: str = "192.0.2.11", *, quick: datetime = NOON, pc: datetime = NOON
) -> KeptFacts:
    return KeptFacts(
        address, quick, DiskSpace(40 << 30, 256 << 30), NOON - timedelta(days=5), pc, PC
    )


def test_the_file_sits_beside_the_list_and_is_never_a_json_file(tmp_path: Path) -> None:
    where = _places(tmp_path)
    assert where.shared == tmp_path / "lists" / "Clinic.facts"
    assert where.own.parent == tmp_path / "user" / "facts" and where.own.suffix == ".facts"
    other = facts_store.places(tmp_path / "elsewhere" / "Clinic.json", tmp_path / "user")
    assert other.own != where.own


def test_what_was_read_comes_back_after_a_restart(tmp_path: Path) -> None:
    where = _places(tmp_path)
    assert facts_store.load(where) == {}
    assert facts_store.save(where, {"h1": _facts()}) == where.shared
    assert facts_store.load(where) == {"h1": _facts()}
    raw = where.shared.read_bytes()
    assert b"\r\n" not in raw and raw.endswith(b"\n")
    assert json.loads(raw)["schema"] == 1


def test_the_network_card_is_kept_and_an_older_file_reads_without_it(tmp_path: Path) -> None:
    where = _places(tmp_path)
    carded = replace(_facts(), pc=replace(PC, mac="00:1A:2B:3C:4D:5E", net="192.0.2.0/24"))
    facts_store.save(where, {"h1": carded})
    data = json.loads(where.shared.read_bytes())
    assert data["hosts"]["h1"]["pc"]["mac"] == "00:1A:2B:3C:4D:5E"
    assert facts_store.load(where)["h1"] == carded
    data["hosts"]["h1"]["pc"].pop("mac")
    data["hosts"]["h1"]["pc"].pop("net")
    where.shared.write_bytes(json.dumps(data).encode())
    kept = facts_store.load(where)["h1"].pc
    assert kept is not None and (kept.mac, kept.net, kept.serial) == ("", "", "SAMPLE123")


def test_a_card_heard_on_the_network_is_kept_and_the_newest_wins(tmp_path: Path) -> None:
    where = _places(tmp_path)
    heard = KeptFacts("192.0.2.11", card_at=NOON, card="00:1A:2B:3C:4D:5E", card_net="192.0.2.0/24")
    facts_store.save(where, {"h1": heard})
    facts_store.save(where, {"h1": _facts()})
    kept = facts_store.load(where)["h1"]
    assert (kept.card, kept.card_net, kept.card_at, kept.pc) == (
        "00:1A:2B:3C:4D:5E",
        "192.0.2.0/24",
        NOON,
        PC,
    )
    raw = json.loads(where.shared.read_bytes())["hosts"]["h1"]["card"]
    assert raw == {"at": "2026-11-28T12:00:00+00:00", "mac": "00:1A:2B:3C:4D:5E",
                   "net": "192.0.2.0/24"}  # fmt: skip
    older = replace(heard, card_at=NOON - timedelta(hours=1), card="00:1A:2B:3C:4D:5F")
    facts_store.save(where, {"h1": older})
    assert facts_store.load(where)["h1"].card == "00:1A:2B:3C:4D:5E"
    data = json.loads(where.shared.read_bytes())
    data["hosts"]["h1"]["card"]["mac"] = "not a card"
    where.shared.write_bytes(json.dumps(data).encode())
    assert facts_store.load(where)["h1"].card_at is None


def test_when_a_host_was_last_cleaned_is_kept_beside_what_was_read(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts()})
    facts_store.save(where, {"h1": KeptFacts("192.0.2.11", cleaned_at=NOON)})
    kept = facts_store.load(where)["h1"]
    assert (kept.cleaned_at, kept.pc) == (NOON, PC)
    raw = json.loads(where.shared.read_bytes())["hosts"]["h1"]["cleaned"]
    assert raw == {"at": "2026-11-28T12:00:00+00:00"}
    facts_store.save(where, {"h1": KeptFacts("192.0.2.11", cleaned_at=NOON - timedelta(days=1))})
    assert facts_store.load(where)["h1"].cleaned_at == NOON


def test_saving_nothing_new_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts()})
    monkeypatch.setattr(files, "write_atomic", lambda *_a: pytest.fail("nothing changed"))
    assert facts_store.save(where, {"h1": _facts()}) == where.shared
    assert facts_store.save(where, {}) is None


def test_another_person_s_reads_survive_ours_and_the_newest_of_each_part_wins(
    tmp_path: Path,
) -> None:
    where = _places(tmp_path)
    later = NOON + timedelta(hours=2)
    facts_store.save(where, {"h1": _facts(quick=later), "h2": _facts("192.0.2.12")})
    ours = _facts(pc=later)
    facts_store.save(where, {"h1": ours})
    kept = facts_store.load(where)
    assert kept["h2"] == _facts("192.0.2.12")
    assert kept["h1"].quick_at == later and kept["h1"].pc_at == later


def test_facts_read_from_another_address_are_replaced_and_never_shown(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts("192.0.2.11", quick=NOON + timedelta(hours=9))})
    moved = _facts("192.0.2.99")
    facts_store.save(where, {"h1": moved})
    assert facts_store.load(where) == {"h1": moved}
    assert facts_store.for_hosts({"h1": moved}, {"h1": "192.0.2.11"}) == {}
    assert facts_store.for_hosts({"h1": moved}, {"h1": "192.0.2.99"}) == {"h1": moved}


def test_a_removed_host_takes_its_facts_with_it(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts(), "h2": _facts("192.0.2.12")})
    facts_store.forget(where, {"h1"})
    assert list(facts_store.load(where)) == ["h2"]


def test_a_list_folder_that_cant_be_written_keeps_the_facts_on_the_person_s_own_pc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h2": _facts("192.0.2.12")})
    write = files.write_atomic

    def refused(path: Path, content: bytes) -> None:
        if path == where.shared:
            raise PermissionError(13, "Access is denied")
        write(path, content)

    monkeypatch.setattr(files, "write_atomic", refused)
    assert facts_store.save(where, {"h1": _facts()}) == where.own
    assert set(facts_store.load(where)) == {"h1", "h2"}
    monkeypatch.setattr(files, "write_atomic", write)
    assert facts_store.save(where, {"h3": _facts("192.0.2.13")}) == where.shared
    assert not where.own.exists()
    assert set(facts_store.load(where)) == {"h1", "h2", "h3"}


@pytest.mark.parametrize("raw", [b"{", b"[]", b'{"hosts": 3}', b"\xff\xfe\x00", b""])
def test_a_broken_file_reads_as_empty_and_is_left_alone(tmp_path: Path, raw: bytes) -> None:
    where = _places(tmp_path)
    where.shared.parent.mkdir(parents=True)
    where.shared.write_bytes(raw)
    assert facts_store.load(where) == {}
    assert where.shared.read_bytes() == raw


def test_a_bad_entry_is_skipped_and_the_others_are_read(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts()})
    data = json.loads(where.shared.read_bytes())
    data["hosts"]["h2"] = {"address": "192.0.2.12", "quick": {"at": "yesterday"}}
    data["hosts"]["h3"] = "not an entry"
    where.shared.write_bytes(json.dumps(data).encode("utf-8"))
    assert facts_store.load(where) == {"h1": _facts()}


def test_a_file_from_a_newer_capypanel_is_never_rewritten(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts()})
    data = json.loads(where.shared.read_bytes())
    data["schema"] = 2
    newer = json.dumps(data).encode("utf-8")
    where.shared.write_bytes(newer)
    assert facts_store.save(where, {"h2": _facts("192.0.2.12")}) == where.own
    facts_store.forget(where, {"h1"})
    assert where.shared.read_bytes() == newer
    assert set(facts_store.load(where)) == {"h1", "h2"}


def test_the_name_a_pc_gave_and_its_second_names_outlive_later_facts(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.keep_names(where, {"h1": ("192.0.2.11", "DESK-08")}, NOON)
    facts_store.keep_second_name(where, "h1", "192.0.2.11", "front-desk")
    facts_store.save(where, {"h1": _facts()})
    kept = facts_store.load(where)["h1"]
    assert (kept.name, kept.name_at, kept.also) == ("DESK-08", NOON, frozenset({"front-desk"}))
    assert kept.pc == PC
    raw = json.loads(where.shared.read_bytes())["hosts"]["h1"]
    assert raw["name"] == {"at": "2026-11-28T12:00:00+00:00", "said": "DESK-08"}
    assert raw["also"] == ["front-desk"]


def test_the_newest_name_wins_and_second_names_from_anyone_add_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    where = _places(tmp_path)
    facts_store.keep_names(where, {"h1": ("192.0.2.11", "DESK-08")}, NOON + timedelta(hours=1))
    facts_store.keep_second_name(where, "h1", "192.0.2.11", "front-desk")
    write = files.write_atomic

    def refused(path: Path, content: bytes) -> None:
        if path == where.shared:
            raise PermissionError(13, "Access is denied")
        write(path, content)

    monkeypatch.setattr(files, "write_atomic", refused)
    facts_store.keep_names(where, {"h1": ("192.0.2.11", "DESK-OLD")}, NOON)
    facts_store.keep_second_name(where, "h1", "192.0.2.11", "desk-08.example.com")
    kept = facts_store.load(where)["h1"]
    assert kept.name == "DESK-08"
    assert kept.also == {"front-desk", "desk-08.example.com"}


def test_a_new_address_drops_the_names_the_old_one_gave(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.keep_names(where, {"h1": ("192.0.2.11", "DESK-08")}, NOON)
    facts_store.keep_second_name(where, "h1", "192.0.2.11", "front-desk")
    facts_store.keep_names(where, {"h1": ("192.0.2.99", "DESK-09")}, NOON)
    kept = facts_store.load(where)["h1"]
    assert (kept.address, kept.name, kept.also) == ("192.0.2.99", "DESK-09", frozenset())


def test_a_bad_name_is_skipped_with_its_entry(tmp_path: Path) -> None:
    where = _places(tmp_path)
    facts_store.save(where, {"h1": _facts()})
    data = json.loads(where.shared.read_bytes())
    data["hosts"]["h2"] = {"address": "192.0.2.12", "name": {"at": 5, "said": "DESK-02"}}
    data["hosts"]["h3"] = {"address": "192.0.2.13", "also": ["DESK-03", 7, ""]}
    where.shared.write_bytes(json.dumps(data).encode("utf-8"))
    kept = facts_store.load(where)
    assert set(kept) == {"h1", "h3"} and kept["h3"].also == {"DESK-03"}
