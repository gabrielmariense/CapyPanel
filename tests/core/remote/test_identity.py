import socket
import struct
import threading

import pytest

from capypanel.core.remote import identity
from capypanel.core.remote.identity import Seen, Verdict

NTLMSSP = b"NTLMSSP\x00"


def _challenge(names: dict[int, str]) -> bytes:
    info = b"".join(
        struct.pack("<HH", key, len(value.encode("utf-16-le"))) + value.encode("utf-16-le")
        for key, value in names.items()
    ) + b"\x00\x00\x00\x00"  # fmt: skip
    head = (
        NTLMSSP + struct.pack("<I", 2) + struct.pack("<HHI", 0, 0, 56) + struct.pack("<I", 0)
        + b"\x11" * 8 + b"\x00" * 8 + struct.pack("<HHI", len(info), len(info), 56) + b"\x00" * 8
    )  # fmt: skip
    return b"\xa1\x81\x99\x30\x81\x96" + head + info  # an SPNEGO answer's first bytes


def test_the_challenge_gives_the_full_name_before_the_short_one() -> None:
    both = _challenge({1: "DESK-04", 3: "desk-04.example.com"})
    assert identity.challenge_name(b"\xfeSMB" + b"\x00" * 70 + both) == "desk-04.example.com"
    assert identity.challenge_name(_challenge({2: "EXAMPLE", 1: "DESK-04"})) == "DESK-04"
    assert identity.challenge_name(b"no challenge here") == ""


def _node_status(*names: tuple[str, int, int]) -> bytes:
    rows = b"".join(n.ljust(15).encode() + bytes([suffix]) + struct.pack(">H", flags)
                    for n, suffix, flags in names)  # fmt: skip
    question = b"\x20" + b"CK" + b"A" * 30 + b"\x00"
    return (
        struct.pack(">HHHHHH", 0x4342, 0x8400, 0, 1, 0, 0) + question
        + struct.pack(">HHIH", 0x21, 1, 0, 1 + 18 * len(names)) + bytes([len(names)]) + rows
    )  # fmt: skip


def test_netbios_gives_the_computer_s_own_name_never_its_group() -> None:
    reply = _node_status(("WORKGROUP", 0x00, 0x8400), ("DESK-04", 0x00, 0x0400),
                         ("DESK-04", 0x20, 0x0400))  # fmt: skip
    assert identity.node_status_name(reply) == "DESK-04"
    assert identity.node_status_name(_node_status(("WORKGROUP", 0x00, 0x8400))) == ""
    assert identity.node_status_name(b"\x43\x42") == ""


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    names: dict[str, str] = {}
    monkeypatch.setattr(identity, "read_name", lambda address: names.get(address, ""))
    return names


def test_a_name_address_is_compared_with_its_first_label(answers: dict[str, str]) -> None:
    answers["desk-04.example.com"] = "DESK-04.example.com"
    answers["desk-05"] = "DESK-07"
    assert identity.check("desk-04.example.com") == Seen(Verdict.SAME, "DESK-04.example.com")
    assert identity.check("desk-05") == Seen(Verdict.OTHER, "DESK-07")
    assert identity.check("desk-06") == Seen(Verdict.UNKNOWN)


def test_an_ip_address_is_compared_with_the_name_it_gave_last_time(
    answers: dict[str, str],
) -> None:
    answers["192.0.2.10"] = "DESK-08"
    assert identity.check("192.0.2.10") == Seen(Verdict.SAME, "DESK-08")
    assert identity.check("192.0.2.10", known="desk-08") == Seen(Verdict.SAME, "DESK-08")
    assert identity.check("192.0.2.10", known="DESK-09") == Seen(Verdict.OTHER, "DESK-08")


def test_a_second_name_the_person_confirmed_counts_as_the_same_pc(
    answers: dict[str, str],
) -> None:
    answers["front-desk"] = "DESK-07"
    assert identity.check("front-desk").verdict is Verdict.OTHER
    assert identity.check("front-desk", also=frozenset({"desk-07"})).verdict is Verdict.SAME


def test_netbios_s_fifteen_characters_still_match_the_longer_name(
    answers: dict[str, str],
) -> None:
    answers["reception-desk-0412"] = "RECEPTION-DESK-"
    answers["reception-desk-0413.example.com"] = "RECEPTION-DESK"
    assert identity.check("reception-desk-0412").verdict is Verdict.SAME
    assert identity.check("reception-desk-0413.example.com").verdict is Verdict.OTHER
    assert identity.cut_short("RECEPTION-DESK-", "reception-desk-0412.example.com")
    assert not identity.cut_short("RECEPTION-DESK-0412", "reception-desk-0412")
    assert not identity.cut_short("RECEPTION-DESK-", "front-desk-0412")


class FakeSmb:
    def __init__(self, challenge: bytes) -> None:
        self.received: list[bytes] = []
        self._challenge = challenge
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen()
        self.port = self.server.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        conn, _peer = self.server.accept()
        with conn:
            for answer in (b"\xfeSMB" + b"\x00" * 60, b"\xfeSMB" + b"\x00" * 68 + self._challenge):
                head = conn.recv(4)
                if len(head) < 4:
                    return
                size = struct.unpack(">I", head)[0]
                data = b""
                while len(data) < size:
                    data += conn.recv(size - len(data))
                self.received.append(data)
                conn.sendall(struct.pack(">I", len(answer)) + answer)
            self.received.append(conn.recv(4096))

    def close(self) -> None:
        self.server.close()
        self.thread.join(5)


def test_the_name_is_read_over_file_sharing_without_any_account(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = FakeSmb(_challenge({1: "DESK-04", 3: "desk-04.example.com"}))
    monkeypatch.setattr(identity, "SMB_PORT", server.port)
    monkeypatch.setattr(identity, "_netbios_name", lambda _a: pytest.fail("NetBIOS asked"))
    try:
        assert identity.read_name("127.0.0.1") == "desk-04.example.com"
    finally:
        server.close()
    negotiate, setup, after = server.received
    assert negotiate[:4] == b"\xfeSMB" and negotiate[12] == 0
    assert setup[:4] == b"\xfeSMB" and setup[12] == 1
    token = setup[setup.find(NTLMSSP) :]
    assert struct.unpack_from("<I", token, 8)[0] == 1  # a NEGOTIATE: no name, no password
    assert token[16:32] == b"\x00" * 16  # no domain, no workstation
    assert NTLMSSP + b"\x03" not in setup + after  # never an AUTHENTICATE
    assert after == b""


def test_netbios_answers_when_file_sharing_doesn_t(monkeypatch: pytest.MonkeyPatch) -> None:
    def closed(_address: str) -> str:
        raise ConnectionRefusedError("445 closed")

    monkeypatch.setattr(identity, "_smb_name", closed)
    monkeypatch.setattr(identity, "_netbios_name", lambda _a: "DESK-04")
    assert identity.read_name("192.0.2.10") == "DESK-04"
    monkeypatch.setattr(identity, "_netbios_name", closed)
    assert identity.read_name("192.0.2.10") == ""
