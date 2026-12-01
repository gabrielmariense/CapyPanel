import logging
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from capypanel.core.remote import inventory, sessions, status, wake
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import BASE_PORTS, Answer, Status
from capypanel.core.tools.definitions import ToolDefinition

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Checks:
    status: bool = True
    users: bool = True
    ports: tuple[int, ...] = BASE_PORTS
    account: Account | None = None
    facts: bool = False
    pc: bool = False
    card: bool = False


@dataclass(frozen=True)
class Found:
    """What one run learned about a host. None means "not checked this time"."""

    status: Status | None = None
    sessions: tuple[Session, ...] | None = None
    users_error: RemoteError | None = None
    answered: Answer | None = None
    when: datetime = field(default_factory=lambda: datetime.now(UTC))
    space: DiskSpace | None = None
    restarted: datetime | None = None
    facts_error: Exception | None = None
    pc: PcFacts | None = None
    pc_error: Exception | None = None
    card: tuple[str, str] | None = None

    @property
    def errors(self) -> tuple[Exception, ...]:
        found = (self.users_error, self.facts_error, self.pc_error)
        return tuple(e for e in found if e is not None)


def run(address: str, checks: Checks) -> Found:
    found = _run(address, checks)
    if checks.card and found.status is Status.ONLINE and found.answered is not None:
        found = replace(found, card=_card(found.answered[0]))
    return found


def _card(ip: str) -> tuple[str, str] | None:
    try:
        net = wake.subnet_of(ip, wake.local_subnets())
        mac = wake.arp(ip) if net else ""
    except OSError as e:
        log.info("The network card behind %s couldn't be asked: %s", ip, e)
        return None
    return (mac, net) if mac else None


def _run(address: str, checks: Checks) -> Found:
    state, answered = status.probe(address, checks.ports) if checks.status else (None, None)
    if not (checks.users or checks.facts or checks.pc):
        return Found(state, answered=answered)
    if state is not None and state is not Status.ONLINE:
        gone = RemoteError(Reason.UNREACHABLE)
        return Found(
            state,
            users_error=gone if checks.users else None,
            answered=None if checks.users else answered,
            facts_error=gone if checks.facts else None,
            pc_error=gone if checks.pc else None,
        )
    found = Found(state, answered=answered)
    if checks.users:
        try:
            people = tuple(sessions.read_sessions(address, checks.account))
        except RemoteError as e:
            # The same account isn't tried again on a PC that just turned it away.
            return replace(found, users_error=e)
        found = replace(found, status=Status.ONLINE, sessions=people)
    if checks.facts:
        try:
            space = inventory.disk_space(address, checks.account)
            restarted = inventory.last_restart(address, checks.account)
        except Exception as e:
            found = replace(found, facts_error=e)
            if _reason(e) in (Reason.UNREACHABLE, Reason.REJECTED):
                return replace(found, pc_error=e if checks.pc else None)
        else:
            found = replace(found, space=space, restarted=restarted)
    if checks.pc:
        try:
            found = replace(found, pc=inventory.pc_facts(address, checks.account))
        except Exception as e:
            found = replace(found, pc_error=e)
    return found


def _reason(error: Exception | None) -> Reason | None:
    return error.reason if isinstance(error, RemoteError) else None


def account_rejected(found: Found | None, _error: Exception | None = None) -> bool:
    return found is not None and any(_reason(e) is Reason.REJECTED for e in found.errors)


def account_proven(found: Found | None, error: Exception | None) -> bool:
    if found is None:
        return False
    if found.sessions is not None or found.space is not None or found.pc is not None:
        return True
    return any(_reason(e) is Reason.NOT_ADMIN for e in found.errors)


def tool_ports(tools: Iterable[ToolDefinition]) -> tuple[int, ...]:
    """The usual ports and each tool's own, VNC's aside: UltraVNC up to 1.6.1 counts a
    connection that doesn't log in as a wrong password, and turns the PC away after six."""
    ports = {tool.port for tool in tools if tool.port and tool.kind != "vnc"}
    return tuple(sorted({*status.BASE_PORTS, *ports}))
