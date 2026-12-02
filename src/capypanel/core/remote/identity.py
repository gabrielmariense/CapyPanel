import ipaddress
import logging
import os
import socket
import struct
from dataclasses import dataclass
from enum import StrEnum

log = logging.getLogger(__name__)
TIMEOUT = 3.0  # seconds for each read; a PC that takes longer is "couldn't confirm"
SMB_PORT = 445
NETBIOS_PORT = 137
_NTLMSSP = b"NTLMSSP\x00"
_AV_NB_COMPUTER, _AV_DNS_COMPUTER = 1, 3
_NETBIOS_NAME = 15  # NetBIOS keeps the first 15 characters of a computer's name


class Verdict(StrEnum):
    SAME = "same"
    OTHER = "other"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Seen:
    verdict: Verdict
    name: str = ""


def read_name(address: str) -> str:
    for read in (_smb_name, _netbios_name):
        try:
            name = read(address)
        except OSError as e:
            log.info("Reading the name at %s (%s) failed: %s", address, read.__name__, e)
            continue
        if name:
            return name
    return ""


def check(address: str, known: str = "", also: frozenset[str] = frozenset()) -> Seen:
    name = read_name(address)
    if not name:
        return Seen(Verdict.UNKNOWN)
    expected = known if is_ip(address) else address
    if not expected:
        return Seen(Verdict.SAME, name)
    same = any(_same(name, wanted) for wanted in (expected, *also))
    return Seen(Verdict.SAME if same else Verdict.OTHER, name)


def short_name(name: str) -> str:
    return name.split(".", 1)[0].strip().casefold()


def _same(seen: str, wanted: str) -> bool:
    a, b = short_name(seen), short_name(wanted)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    return len(shorter) == _NETBIOS_NAME and longer.startswith(shorter)


def cut_short(seen: str, kept: str) -> bool:
    a, b = short_name(seen), short_name(kept)
    return len(a) == _NETBIOS_NAME and len(b) > len(a) and b.startswith(a)


def is_ip(address: str) -> bool:
    try:
        ipaddress.ip_address(address.strip("[]"))
    except ValueError:
        return False
    return True


def _smb_name(address: str) -> str:
    with socket.create_connection((address, SMB_PORT), timeout=TIMEOUT) as sock:
        sock.settimeout(TIMEOUT)
        _send(sock, _negotiate())
        _receive(sock)
        _send(sock, _session_setup())
        return challenge_name(_receive(sock))


def challenge_name(reply: bytes) -> str:
    at = reply.find(_NTLMSSP + b"\x02\x00\x00\x00")
    if at < 0 or len(reply) < at + 48:
        return ""
    message = reply[at:]
    length, _max, offset = struct.unpack_from("<HHI", message, 40)
    info = message[offset : offset + length]
    names: dict[int, str] = {}
    pos = 0
    while pos + 4 <= len(info):
        av_id, av_len = struct.unpack_from("<HH", info, pos)
        if av_id == 0:
            break
        value = info[pos + 4 : pos + 4 + av_len]
        names[av_id] = value.decode("utf-16-le", errors="replace")
        pos += 4 + av_len
    return names.get(_AV_DNS_COMPUTER) or names.get(_AV_NB_COMPUTER, "")


def _send(sock: socket.socket, message: bytes) -> None:
    sock.sendall(struct.pack(">I", len(message)) + message)


def _receive(sock: socket.socket) -> bytes:
    head = _exactly(sock, 4)
    return _exactly(sock, struct.unpack(">I", head)[0] & 0xFFFFFF)


def _exactly(sock: socket.socket, n: int) -> bytes:
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("the PC closed the connection")
        data += chunk
    return data


def _header(command: int, message_id: int) -> bytes:
    return struct.pack("<4sHHIHHIIQIIQ16s", b"\xfeSMB", 64, 0, 0, command, 1, 0, 0,
                       message_id, 0, 0, 0, b"\x00" * 16)  # fmt: skip


def _negotiate() -> bytes:
    dialects = (0x0202, 0x0210)
    body = struct.pack("<HHHHI16sQ", 36, len(dialects), 1, 0, 0, os.urandom(16), 0)
    return _header(0, 0) + body + struct.pack(f"<{len(dialects)}H", *dialects)


def _ntlm_negotiate() -> bytes:
    flags = 0xE0888207  # unicode, OEM, target, NTLM, sign, ESS, target info, 128, key exch, 56
    return _NTLMSSP + struct.pack("<II8s8s", 1, flags, b"\x00" * 8, b"\x00" * 8)


def _der(tag: int, content: bytes) -> bytes:
    n = len(content)
    size = bytes([n]) if n < 0x80 else bytes([0x81, n]) if n < 0x100 else b"\x82" + n.to_bytes(2)
    return bytes([tag]) + size + content


def _spnego(token: bytes) -> bytes:
    ntlm_oid = _der(0x06, bytes.fromhex("2b06010401823702020a"))
    init = _der(0x30, _der(0xA0, _der(0x30, ntlm_oid)) + _der(0xA2, _der(0x04, token)))
    spnego_oid = _der(0x06, bytes.fromhex("2b0601050502"))
    return _der(0x60, spnego_oid + _der(0xA0, init))


def _session_setup() -> bytes:
    blob = _spnego(_ntlm_negotiate())
    body = struct.pack("<HBBIIHHQ", 25, 0, 1, 0, 0, 64 + 24, len(blob), 0)
    return _header(1, 1) + body + blob


def _netbios_name(address: str) -> str:
    question = b"\x20" + b"CK" + b"A" * 30 + b"\x00"  # "*", NetBIOS's first-level encoding
    request = struct.pack(">HHHHHH", 0x4342, 0, 1, 0, 0, 0) + question + struct.pack(">HH", 0x21, 1)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(TIMEOUT)
        sock.sendto(request, (address, NETBIOS_PORT))
        reply, _sender = sock.recvfrom(2048)
    return node_status_name(reply)


def node_status_name(reply: bytes) -> str:
    pos = 12
    if pos < len(reply) and reply[pos] & 0xC0 == 0xC0:
        pos += 2
    else:
        while pos < len(reply) and reply[pos] != 0:
            pos += reply[pos] + 1
        pos += 1
    pos += 2 + 2 + 4 + 2  # type, class, TTL, data length
    if pos >= len(reply):
        return ""
    count = reply[pos]
    pos += 1
    for _ in range(count):
        entry = reply[pos : pos + 18]
        if len(entry) < 18:
            break
        name, suffix, flags = entry[:15], entry[15], struct.unpack(">H", entry[16:18])[0]
        if suffix == 0 and not flags & 0x8000:  # the computer's own name, not a group
            return name.decode("ascii", errors="replace").strip()
        pos += 18
    return ""
