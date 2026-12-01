"""Nothing is installed or run on the PC: its network card wakes it on a broadcast packet."""

import ipaddress
import logging
import re
import socket
from collections.abc import Mapping, Sequence

log = logging.getLogger(__name__)
PORT = 9
EVERYWHERE = "255.255.255.255"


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
