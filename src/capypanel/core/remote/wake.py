"""Nothing is installed or run on the PC: its network card wakes it on a broadcast packet."""

import ctypes
import ipaddress
import logging
import re
import socket
from collections.abc import Iterable, Mapping, Sequence
from ctypes import wintypes

log = logging.getLogger(__name__)
PORT = 9
EVERYWHERE = "255.255.255.255"


class _AddressRow(ctypes.Structure):
    _fields_ = (
        ("address", wintypes.DWORD),
        ("index", wintypes.DWORD),
        ("mask", wintypes.DWORD),
        ("broadcast", wintypes.DWORD),
        ("largest", wintypes.DWORD),
        ("unused", wintypes.USHORT),
        ("kind", wintypes.USHORT),
    )


def local_subnets() -> list[str]:
    """This PC's own IPv4 subnets, read from its own settings: nothing goes on the network."""
    iphlpapi = ctypes.WinDLL("iphlpapi")
    size = wintypes.ULONG(0)
    iphlpapi.GetIpAddrTable(None, ctypes.byref(size), False)
    buffer = ctypes.create_string_buffer(size.value)
    if not size.value or iphlpapi.GetIpAddrTable(buffer, ctypes.byref(size), False):
        return []
    count = ctypes.cast(buffer, ctypes.POINTER(wintypes.DWORD))[0]
    rows = (_AddressRow * count).from_buffer(buffer, ctypes.sizeof(wintypes.DWORD))
    return own_subnets(
        (socket.inet_ntoa(row.address.to_bytes(4, "little")),  # kept in network order
         socket.inet_ntoa(row.mask.to_bytes(4, "little")))
        for row in rows
    )  # fmt: skip


def own_subnets(pairs: Iterable[tuple[str, str]]) -> list[str]:
    found: list[str] = []
    for address, mask in pairs:
        net = subnet(address, mask)
        # A /0 would put every PC in reach; /31 and /32 links carry no broadcast.
        wide = net and 0 < ipaddress.IPv4Network(net).prefixlen < 31
        if wide and not address.startswith(("127.", "0.")) and net not in found:
            found.append(net)
    return found


def subnet_of(ip: str, local: Sequence[str]) -> str:
    try:
        address = ipaddress.IPv4Address(ip)
    except ValueError:
        return ""
    return next((net for net in local if address in ipaddress.IPv4Network(net)), "")


def arp(ip: str) -> str:
    """The card behind an address on this PC's own subnet: Windows' ARP table, else one ARP ask."""
    found = (ctypes.c_ubyte * 8)()
    size = wintypes.ULONG(len(found))
    dest = int.from_bytes(socket.inet_aton(ip), "little")  # kept in network order
    if ctypes.WinDLL("iphlpapi").SendARP(wintypes.DWORD(dest), 0, found, ctypes.byref(size)):
        return ""
    return parse_mac(bytes(found[: size.value]).hex()) if size.value == 6 else ""


def reaches(card: tuple[str, str], address: str, local: Sequence[str]) -> bool:
    nets = [ipaddress.IPv4Network(net) for net in local]
    try:
        if card[1]:
            return any(ipaddress.IPv4Network(card[1]).overlaps(net) for net in nets)
        return any(ipaddress.IPv4Address(address) in net for net in nets)
    except ValueError:
        return False


def parse_mac(text: str) -> str:
    plain = re.sub(r"[-:. ]", "", text.strip())
    if not re.fullmatch(r"[0-9A-Fa-f]{12}", plain) or int(plain, 16) in (0, 2**48 - 1):
        return ""
    return ":".join(plain[i : i + 2] for i in range(0, 12, 2)).upper()


def packet(mac: str) -> bytes:
    card = parse_mac(mac)
    if not card:
        raise ValueError(f"not a network card address: {mac!r}")
    return b"\xff" * 6 + bytes.fromhex(card.replace(":", "")) * 16


def subnet(address: str, mask: str) -> str:
    try:
        return str(ipaddress.IPv4Network(f"{address}/{mask}", strict=False))
    except ValueError:
        return ""


def broadcasts(net: str) -> list[str]:
    found = [EVERYWHERE]
    try:
        network = ipaddress.IPv4Network(net, strict=False)
    except ValueError:
        return found
    if network.prefixlen < 31:
        found.append(str(network.broadcast_address))
    return found


def send(mac: str, net: str = "", port: int = PORT) -> list[str]:
    data = packet(mac)
    sent: list[str] = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for address in broadcasts(net):
            try:
                sock.sendto(data, (address, port))
            except OSError as e:
                log.info("Wake for %s couldn't go to %s: %s", mac, address, e)
                continue
            sent.append(address)
    if not sent:
        raise OSError(f"Wake for {mac} couldn't be sent")
    return sent


def network_card(cards: object, address: str) -> tuple[str, str]:
    """The card that carries the address CapyPanel reached, else the one with a gateway."""
    found = [c for c in cards if isinstance(c, Mapping)] if isinstance(cards, list) else []

    def texts(card: Mapping[str, object], key: str) -> list[str]:
        value = card.get(key)
        items: Sequence[object] = (
            value if isinstance(value, (list, tuple)) else [value] if value else []
        )
        return [str(item) for item in items if item]

    picked = (
        next((c for c in found if address in texts(c, "ips")), None)
        or next((c for c in found if texts(c, "gateway")), None)
        or (found[0] if found else None)
    )
    if picked is None:
        return "", ""
    mac = parse_mac(str(picked.get("mac") or ""))
    nets = (
        subnet(ip, mask)
        for ip, mask in zip(texts(picked, "ips"), texts(picked, "masks"), strict=False)
    )
    return mac, next((net for net in nets if net), "")
