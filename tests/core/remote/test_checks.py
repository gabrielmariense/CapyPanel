from datetime import UTC, datetime

import pytest

from capypanel.core.remote import checks, inventory, sessions, status, wake
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.core.tools.definitions import ToolDefinition

DESK = Session("ana", "CORP", "console", "active", None)
UP = Status.ONLINE
SPACE = DiskSpace(1, 2)
BOOT = datetime(2026, 11, 20, tzinfo=UTC)
PC = PcFacts("Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk", "SAMPLE1", "1.0", 8)


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []
    monkeypatch.setattr(
        status, "probe", lambda host, _p: seen.append(f"status {host}") or (UP, ("10.0.0.9", 445))
    )
    monkeypatch.setattr(
        sessions, "read_sessions", lambda host, _a=None: seen.append(f"users {host}") or [DESK]
    )
    return seen


def test_both_checks(calls: list[str]) -> None:
    found = checks.run("pc1", Checks())
    assert found.status is Status.ONLINE and found.sessions == (DESK,)
    assert found.answered == ("10.0.0.9", 445)
    assert calls == ["status pc1", "users pc1"]


def test_an_offline_pc_isnt_asked_for_users(
    calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status, "probe", lambda _h, _p: (Status.OFFLINE, None))
    found = checks.run("pc1", Checks())
    assert found.status is Status.OFFLINE and found.sessions is None
    assert found.users_error is not None and found.users_error.reason is Reason.UNREACHABLE
    assert calls == []


def test_reading_users_alone_also_shows_the_pc_is_up(calls: list[str]) -> None:
    found = checks.run("pc1", Checks(status=False))
    assert found.status is Status.ONLINE and calls == ["users pc1"]


def test_a_failed_users_read_alone_leaves_the_status_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(_host: str, _account: Account | None = None) -> list[Session]:
        raise RemoteError(Reason.UNREACHABLE)

    monkeypatch.setattr(sessions, "read_sessions", refuse)
    found = checks.run("pc1", Checks(status=False))
    assert found.status is None and found.users_error is not None


def test_which_outcomes_prove_or_reject_an_account() -> None:
    def failed(reason: Reason) -> Found:
        return Found(users_error=RemoteError(reason))

    assert checks.account_proven(Found(sessions=()), None)
    assert checks.account_proven(failed(Reason.NOT_ADMIN), None)
    assert not checks.account_proven(failed(Reason.UNREACHABLE), None)
    assert checks.account_rejected(failed(Reason.REJECTED))
    assert not checks.account_rejected(failed(Reason.NOT_ADMIN))


@pytest.fixture
def facts(calls: list[str], monkeypatch: pytest.MonkeyPatch) -> list[str]:
    monkeypatch.setattr(
        inventory, "disk_space", lambda host, _a=None: calls.append(f"space {host}") or SPACE
    )
    monkeypatch.setattr(
        inventory, "last_restart", lambda host, _a=None: calls.append(f"restart {host}") or BOOT
    )
    monkeypatch.setattr(
        inventory, "pc_facts", lambda host, _a=None: calls.append(f"pc {host}") or PC
    )
    return calls


def test_the_light_facts_are_read_after_the_users_and_the_slow_ones_only_when_asked(
    facts: list[str],
) -> None:
    found = checks.run("pc1", Checks(facts=True))
    assert (found.space, found.restarted, found.pc) == (SPACE, BOOT, None)
    assert facts == ["status pc1", "users pc1", "space pc1", "restart pc1"]
    facts.clear()
    found = checks.run("pc1", Checks(status=False, users=False, facts=True, pc=True))
    assert found.status is None and (found.space, found.pc) == (SPACE, PC) and not found.errors
    assert facts == ["space pc1", "restart pc1", "pc pc1"]


def test_no_fact_is_read_from_an_offline_pc_or_one_that_refused_the_users_read(
    facts: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(_host: str, _account: Account | None = None) -> list[Session]:
        raise RemoteError(Reason.REJECTED)

    monkeypatch.setattr(sessions, "read_sessions", refuse)
    found = checks.run("pc1", Checks(facts=True, pc=True))
    assert found.space is None and found.facts_error is None and facts == ["status pc1"]
    assert checks.account_rejected(found)
    monkeypatch.setattr(status, "probe", lambda _h, _p: (Status.OFFLINE, None))
    facts.clear()
    found = checks.run("pc1", Checks(users=False, facts=True, pc=True))
    assert found.status is Status.OFFLINE and facts == [] and len(found.errors) == 2
    assert found.users_error is None


def test_an_account_the_light_read_turns_away_is_never_tried_on_the_slow_one(
    facts: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(_host: str, _account: Account | None = None) -> DiskSpace:
        raise RemoteError(Reason.REJECTED)

    monkeypatch.setattr(inventory, "disk_space", refuse)
    found = checks.run("pc1", Checks(status=False, users=False, facts=True, pc=True))
    assert facts == [] and found.pc is None and found.pc_error is found.facts_error
    assert checks.account_rejected(found) and not checks.account_proven(found, None)

    def not_admin(_host: str, _account: Account | None = None) -> DiskSpace:
        raise RemoteError(Reason.NOT_ADMIN)

    monkeypatch.setattr(inventory, "disk_space", not_admin)
    found = checks.run("pc1", Checks(status=False, users=False, facts=True, pc=True))
    assert facts == ["pc pc1"] and found.pc == PC and found.space is None
    assert checks.account_proven(found, None) and not checks.account_rejected(found)
    assert checks.account_proven(Found(space=SPACE), None)


def test_the_tools_ports_join_the_usual_ones_but_never_a_vnc_port() -> None:
    def tool(kind: str, port: int | None) -> ToolDefinition:
        return ToolDefinition(f"{kind}-{port}", "Viewer", kind, (), port=port)

    tools = [tool("vnc", 5900), tool("rdp", 3389), tool("vnc", 5901), tool("rdp", None)]
    assert checks.tool_ports([*tools, tool("rdp", 3389)]) == (22, 445, 3389)


def test_a_pc_that_answers_on_this_pc_s_subnet_gives_its_card_without_signing_in(
    calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    monkeypatch.setattr(wake, "local_subnets", lambda: ["10.0.0.0/24"])
    monkeypatch.setattr(wake, "arp", lambda ip: asked.append(ip) or "00:1A:2B:3C:4D:5E")
    found = checks.run("pc1", Checks(users=False, card=True))
    assert found.card == ("00:1A:2B:3C:4D:5E", "10.0.0.0/24") and asked == ["10.0.0.9"]
    assert checks.run("pc1", Checks(users=False)).card is None and len(asked) == 1
    monkeypatch.setattr(wake, "local_subnets", lambda: ["192.0.2.0/24"])
    assert checks.run("pc1", Checks(users=False, card=True)).card is None and len(asked) == 1
    monkeypatch.setattr(status, "probe", lambda _h, _p: (Status.OFFLINE, None))
    assert checks.run("pc1", Checks(users=False, card=True)).card is None and len(asked) == 1


def test_a_card_that_can_t_be_asked_leaves_the_rest_of_the_check(
    calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> list[str]:
        raise OSError(87, "The parameter is incorrect")

    monkeypatch.setattr(wake, "local_subnets", broken)
    found = checks.run("pc1", Checks(card=True))
    assert found.card is None and found.sessions == (DESK,)
    monkeypatch.setattr(wake, "local_subnets", lambda: ["10.0.0.0/24"])
    monkeypatch.setattr(wake, "arp", lambda ip: "")
    assert checks.run("pc1", Checks(card=True)).card is None
