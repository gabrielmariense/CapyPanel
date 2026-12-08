import ipaddress
import logging
import socket
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum

from capypanel.core.hosts.commands import PINNED
from capypanel.core.remote import identity
from capypanel.core.remote.identity import Verdict
from capypanel.core.remote.sessions import Session

log = logging.getLogger(__name__)
TYPED_FROM = 10
OPENS_ON = {"restart": 0, "shut-down": 5 * 60}
OPEN_TOOLS = ("c-share", "startup", "path", "computer-management", "event-viewer", "services")
ON_SEVERAL = (
    *OPEN_TOOLS,
    "message",
    "log-off",
    "spooler",
    "restart",
    "shut-down",
    "cancel-restart",
)


def on_several(command_id: str) -> bool:
    return command_id in ON_SEVERAL or command_id.startswith(PINNED)


class Place(IntEnum):
    AT_SCREEN = 0
    SIGNED_IN = 1
    UNCONFIRMED = 2
    REST = 3
    THIS_PC = 4


def needs_typed_number(command_id: str, count: int, delay: int = 0) -> bool:
    if count < TYPED_FROM:
        return False
    return command_id in ("shut-down", "log-off") or (command_id == "restart" and delay == 0)


def at_screen(session: Session) -> bool:
    return session.state == "active" and session.locked is not True


def place(found: Sequence[Session] | None, verdict: Verdict | None, *, this_pc: bool) -> Place:
    if this_pc:
        return Place.THIS_PC
    if found and any(at_screen(s) for s in found):
        return Place.AT_SCREEN
    if found:
        return Place.SIGNED_IN
    if verdict in (Verdict.OTHER, Verdict.UNKNOWN):
        return Place.UNCONFIRMED
    return Place.REST


@dataclass(frozen=True)
class ThisPc:
    names: frozenset[str]
    addresses: frozenset[str]

    @classmethod
    def read(cls) -> "ThisPc":
        names, addresses = {"localhost"}, frozenset[str]()
        try:
            own = socket.gethostname()
            names.add(identity.short_name(own))
            addresses = frozenset(socket.gethostbyname_ex(own)[2])
        except OSError as e:
            log.info("This PC's own name or addresses couldn't be read: %s", e)
        return cls(frozenset(names), addresses)

    def is_it(self, address: str, seen: str = "") -> bool:
        bare = address.strip().strip("[]")
        try:
            ip = ipaddress.ip_address(bare)
        except ValueError:
            if identity.short_name(bare) in self.names:
                return True
        else:
            if ip.is_loopback or bare in self.addresses:
                return True
        return bool(seen) and identity.short_name(seen) in self.names
