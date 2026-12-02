import pytest

from capypanel.core.hosts import several
from capypanel.core.hosts.several import Place, ThisPc
from capypanel.core.remote.identity import Verdict
from capypanel.core.remote.sessions import Session

AT_DESK = Session("ana", "EXAMPLE", "console", "active", None, session_id=1, locked=False)
LOCKED = Session("bruno", "EXAMPLE", "console", "active", None, session_id=2, locked=True)
AWAY = Session("caio", "EXAMPLE", "rdp", "disconnected", None, session_id=3)


@pytest.mark.parametrize(
    ("command_id", "count", "delay", "typed"),
    [
        ("restart", 10, 0, True),
        ("restart", 10, 300, False),
        ("restart", 9, 0, False),
        ("shut-down", 10, 300, True),
        ("log-off", 12, 0, True),
        ("cancel-restart", 40, 0, False),
        ("spooler", 40, 0, False),
    ],
)
def test_the_number_is_typed_only_from_ten_and_only_when_nothing_takes_it_back(
    command_id: str, count: int, delay: int, typed: bool
) -> None:
    assert several.needs_typed_number(command_id, count, delay) is typed


def test_people_at_their_screens_come_first_and_this_pc_last() -> None:
    assert several.place([AT_DESK], Verdict.SAME, this_pc=False) is Place.AT_SCREEN
    assert several.place([LOCKED, AWAY], Verdict.SAME, this_pc=False) is Place.SIGNED_IN
    assert several.place([], Verdict.UNKNOWN, this_pc=False) is Place.UNCONFIRMED
    assert several.place(None, Verdict.OTHER, this_pc=False) is Place.UNCONFIRMED
    assert several.place([], Verdict.SAME, this_pc=False) is Place.REST
    assert several.place([AT_DESK], Verdict.SAME, this_pc=True) is Place.THIS_PC
    assert sorted(Place) == [Place.AT_SCREEN, Place.SIGNED_IN, Place.UNCONFIRMED, Place.REST,
                             Place.THIS_PC]  # fmt: skip


def test_this_pc_is_known_by_its_name_its_addresses_or_the_name_it_gave() -> None:
    me = ThisPc(frozenset({"localhost", "desk-me"}), frozenset({"192.0.2.250"}))
    assert me.is_it("127.0.0.1") and me.is_it("[::1]") and me.is_it("localhost")
    assert me.is_it("DESK-ME.example.com") and me.is_it("192.0.2.250")
    assert me.is_it("192.0.2.40", seen="desk-me.example.com")
    assert not me.is_it("192.0.2.40", seen="DESK-04") and not me.is_it("desk-04")
