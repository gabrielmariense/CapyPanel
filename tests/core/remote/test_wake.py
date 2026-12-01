import socket
from typing import Any

import pytest

from capypanel.core.remote import wake


def test_a_card_address_reads_in_every_usual_form() -> None:
    for typed in ("00-1A-2b-3C-4d-5E", "00:1a:2b:3c:4d:5e", "001A.2B3C.4D5E", "001a2b3c4d5e"):
        assert wake.parse_mac(typed) == "00:1A:2B:3C:4D:5E", typed
    wrongs = ("", "00-1A-2B-3C-4D", "00-1A-2B-3C-4D-5G", "00:00:00:00:00:00", "FF-FF-FF-FF-FF-FF")
    for wrong in wrongs:
        assert wake.parse_mac(wrong) == "", wrong


def test_the_packet_is_six_ff_then_the_address_sixteen_times() -> None:
    data = wake.packet("00-1A-2B-3C-4D-5E")
    card = bytes([0x00, 0x1A, 0x2B, 0x3C, 0x4D, 0x5E])
    assert len(data) == 102 and data[:6] == bytes([0xFF] * 6) and data[6:] == card * 16
    with pytest.raises(ValueError, match="not a network card address"):
        wake.packet("SAMPLE")


def test_it_goes_to_this_subnet_and_the_pc_s_own() -> None:
    assert wake.broadcasts("") == ["255.255.255.255"]
    assert wake.broadcasts("192.0.2.0/24") == ["255.255.255.255", "192.0.2.255"]
    assert wake.broadcasts("198.51.100.64/26") == ["255.255.255.255", "198.51.100.127"]
    assert wake.broadcasts("192.0.2.7/32") == ["255.255.255.255"]
    assert wake.subnet("192.0.2.40", "255.255.255.0") == "192.0.2.0/24"
    assert wake.subnet("fe80::1", "64") == ""


class _Socket:
    sent: list[tuple[bytes, tuple[str, int]]]
    refused: frozenset[str] = frozenset()

    def __init__(self, *_args: Any) -> None:
        self.options: list[tuple[int, int, int]] = []

    def __enter__(self) -> "_Socket":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def setsockopt(self, level: int, name: int, value: int) -> None:
        self.options.append((level, name, value))

    def sendto(self, data: bytes, where: tuple[str, int]) -> None:
        if where[0] in self.refused:
            raise OSError("refused")
        type(self).sent.append((data, where))


def test_sending_never_touches_the_network_here(monkeypatch: pytest.MonkeyPatch) -> None:
    _Socket.sent = []
    monkeypatch.setattr(socket, "socket", _Socket)
    assert wake.send("00:1A:2B:3C:4D:5E", "192.0.2.0/24") == ["255.255.255.255", "192.0.2.255"]
    assert [where for _data, where in _Socket.sent] == [("255.255.255.255", 9), ("192.0.2.255", 9)]
    monkeypatch.setattr(_Socket, "refused", frozenset({"255.255.255.255"}))
    assert wake.send("00:1A:2B:3C:4D:5E", "192.0.2.0/24") == ["192.0.2.255"]
    monkeypatch.setattr(_Socket, "refused", frozenset({"255.255.255.255", "192.0.2.255"}))
    with pytest.raises(OSError, match="couldn't be sent"):
        wake.send("00:1A:2B:3C:4D:5E", "192.0.2.0/24")


def test_the_card_is_the_one_that_carries_the_address_reached() -> None:
    cards = [
        {"mac": "00:1A:2B:3C:4D:01", "ips": ["198.51.100.9"], "masks": ["255.255.255.0"],
         "gateway": [None]},
        {"mac": "00:1A:2B:3C:4D:02", "ips": ["192.0.2.40", "fe80::2"],
         "masks": ["255.255.255.0", "64"], "gateway": ["192.0.2.1"]},
    ]  # fmt: skip
    assert wake.network_card(cards, "198.51.100.9") == ("00:1A:2B:3C:4D:01", "198.51.100.0/24")
    assert wake.network_card(cards, "DESK-01") == ("00:1A:2B:3C:4D:02", "192.0.2.0/24")
    assert wake.network_card(cards[:1], "DESK-01") == ("00:1A:2B:3C:4D:01", "198.51.100.0/24")
    assert wake.network_card([], "DESK-01") == ("", "")
    assert wake.network_card(None, "DESK-01") == ("", "")
    one = {"mac": "00:1A:2B:3C:4D:03", "ips": "192.0.2.41", "masks": "255.255.255.128"}
    assert wake.network_card([one], "192.0.2.41") == ("00:1A:2B:3C:4D:03", "192.0.2.0/25")


def test_a_pc_is_in_reach_when_its_subnet_is_one_of_this_pc_s() -> None:
    local = ["192.0.2.0/24", "198.51.100.0/25"]
    assert wake.reaches(("00:1A:2B:3C:4D:5E", "192.0.2.0/24"), "192.0.2.9", local)
    assert wake.reaches(("00:1A:2B:3C:4D:5E", "198.51.100.0/24"), "198.51.100.9", local)
    assert not wake.reaches(("00:1A:2B:3C:4D:5E", "203.0.113.0/24"), "203.0.113.9", local)
    assert wake.reaches(("00:1A:2B:3C:4D:5E", ""), "192.0.2.77", local)
    assert not wake.reaches(("00:1A:2B:3C:4D:5E", ""), "203.0.113.9", local)
    assert not wake.reaches(("00:1A:2B:3C:4D:5E", ""), "desk-01.example.com", local)
    assert not wake.reaches(("00:1A:2B:3C:4D:5E", "not a subnet"), "192.0.2.9", local)


def test_this_pc_s_subnets_leave_out_loopback_and_links_that_reach_nothing_or_everything() -> None:
    pairs = [("192.0.2.10", "255.255.255.0"), ("127.0.0.1", "255.0.0.0"),
             ("198.51.100.7", "0.0.0.0"), ("198.51.100.9", "255.255.255.255"),
             ("203.0.113.4", "255.255.255.254"), ("192.0.2.11", "255.255.255.0"),
             ("0.0.0.0", "255.255.255.0"), ("203.0.113.70", "255.255.255.192")]  # fmt: skip
    assert wake.own_subnets(pairs) == ["192.0.2.0/24", "203.0.113.64/26"]


def test_this_pc_s_subnets_are_read_from_its_own_settings() -> None:
    found = wake.local_subnets()
    assert wake.own_subnets((net.split("/")[0], net.split("/")[1]) for net in found) == found


def test_the_subnet_an_address_sits_on_is_one_of_this_pc_s() -> None:
    local = ["192.0.2.0/24", "198.51.100.0/25"]
    assert wake.subnet_of("198.51.100.9", local) == "198.51.100.0/25"
    assert wake.subnet_of("198.51.100.200", local) == ""
    assert wake.subnet_of("2001:db8::1", local) == ""
    assert wake.subnet_of("desk-01.example.com", local) == ""
