import ctypes
from typing import Any

import pytest

from capypanel.core.remote import services
from capypanel.core.remote.access import Reason, RemoteError


def start_type(buffer: Any, needed: Any, start: int) -> bool:
    if buffer is None:
        needed._obj.value = 36
        ctypes.set_last_error(122)  # ERROR_INSUFFICIENT_BUFFER
        return False
    ctypes.c_uint32.from_buffer(buffer, 4).value = start
    return True


class FakeAdvapi:
    def __init__(self, states: list[int], stop_error: int = 0, start: int = 2) -> None:
        self.calls: list[str] = []
        self.states = states
        self.stop_error = stop_error
        self.start = start

    def QueryServiceConfigW(self, service: int, buffer: Any, size: int, needed: Any) -> bool:  # noqa: N802
        return start_type(buffer, needed, self.start)

    def OpenSCManagerW(self, host: str, database: None, access: int) -> int:  # noqa: N802
        self.calls.append(f"manager {host}")
        return 1

    def OpenServiceW(self, manager: int, name: str, access: int) -> int:  # noqa: N802
        self.calls.append(f"open {name}")
        return 2

    def ControlService(self, service: int, control: int, status: Any) -> bool:  # noqa: N802
        self.calls.append("stop")
        ctypes.set_last_error(self.stop_error)
        if self.stop_error:
            return False
        ctypes.cast(status, ctypes.POINTER(services._Status)).contents.state = 3
        return True

    def QueryServiceStatus(self, service: int, status: Any) -> bool:  # noqa: N802
        self.calls.append("query")
        state = self.states.pop(0) if self.states else 3
        ctypes.cast(status, ctypes.POINTER(services._Status)).contents.state = state
        return True

    def StartServiceW(self, service: int, count: int, args: None) -> bool:  # noqa: N802
        self.calls.append("start")
        return True

    def CloseServiceHandle(self, handle: int) -> bool:  # noqa: N802
        self.calls.append(f"close {handle}")
        return True


@pytest.fixture
def reachable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(services, "check_reachable", lambda host: None)


def test_a_restart_waits_for_the_stop_then_starts(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[3, 3, 1])  # stop pending twice, then stopped
    monkeypatch.setattr(services, "_advapi32", fake)
    services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert fake.calls == [
        "manager 192.0.2.10", "open Spooler", "stop", "query", "query", "query", "start",
        "close 2", "close 1",
    ]  # fmt: skip


def test_a_stopped_service_is_just_started(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[], stop_error=1062)  # ERROR_SERVICE_NOT_ACTIVE
    monkeypatch.setattr(services, "_advapi32", fake)
    services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert "start" in fake.calls and "query" not in fake.calls


def test_a_service_still_stopping_at_30_s_is_named_so_and_never_started(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[])
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(services.NotStopped) as caught:
        services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert caught.value.state == "stopping"
    assert fake.calls.count("query") == 60
    assert "start" not in fake.calls and fake.calls[-2:] == ["close 2", "close 1"]


def test_a_stop_that_ends_in_the_last_half_second_is_started(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[3] * 59 + [1])
    monkeypatch.setattr(services, "_advapi32", fake)
    services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert fake.calls[-3:] == ["start", "close 2", "close 1"]


def test_a_second_try_while_it_s_still_stopping_waits_then_starts(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[3, 3, 1], stop_error=1061)  # ERROR_SERVICE_CANNOT_ACCEPT_CTRL
    monkeypatch.setattr(services, "_advapi32", fake)
    services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert fake.calls[2:] == ["stop", "query", "query", "query", "start", "close 2", "close 1"]


def test_a_second_try_that_finds_it_already_stopped_starts_it(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[1], stop_error=1061)
    monkeypatch.setattr(services, "_advapi32", fake)
    services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert fake.calls[2:] == ["stop", "query", "start", "close 2", "close 1"]


def test_a_stop_refused_while_it_s_starting_says_why(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[2], stop_error=1061)
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(RemoteError) as caught:
        services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert caught.value.code == 1061 and "start" not in fake.calls


def test_a_refused_stop_says_why(monkeypatch: pytest.MonkeyPatch, reachable: None) -> None:
    monkeypatch.setattr(services, "_advapi32", FakeAdvapi(states=[], stop_error=5))
    with pytest.raises(RemoteError) as caught:
        services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert caught.value.reason is Reason.REJECTED


def test_an_unreachable_host_is_never_asked() -> None:
    with pytest.raises(RemoteError) as caught:
        services.restart_service("192.0.2.1", services.SPOOLER)
    assert caught.value.reason is Reason.UNREACHABLE


def test_the_state_is_read_and_the_handles_closed(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[4])
    monkeypatch.setattr(services, "_advapi32", fake)
    assert services.service_state("192.0.2.10", services.SPOOLER) == "running"
    assert fake.calls == ["manager 192.0.2.10", "open Spooler", "query", "close 2", "close 1"]


class FakeScm:
    def __init__(
        self,
        dependents: tuple[tuple[str, str], ...] = (),
        refuse_stop: tuple[str, ...] = (),
        refuse_start: tuple[str, ...] = (),
    ) -> None:
        self.calls: list[str] = []
        self.names: dict[int, str] = {}
        self.dependents = dependents
        self.refuse_stop, self.refuse_start = refuse_stop, refuse_start
        self.keep: list[Any] = []

    def QueryServiceConfigW(self, service: int, buffer: Any, size: int, needed: Any) -> bool:  # noqa: N802
        return start_type(buffer, needed, 2)

    def OpenSCManagerW(self, host: str, database: None, access: int) -> int:  # noqa: N802
        return 1

    def OpenServiceW(self, manager: int, name: str, access: int) -> int:  # noqa: N802
        handle = 10 + len(self.names)
        self.names[handle] = name
        return handle

    def ControlService(self, service: int, control: int, status: Any) -> bool:  # noqa: N802
        name = self.names[service]
        self.calls.append(f"stop {name}")
        if name in self.refuse_stop:
            ctypes.set_last_error(5)
            return False
        ctypes.cast(status, ctypes.POINTER(services._Status)).contents.state = 1
        return True

    def QueryServiceStatus(self, service: int, status: Any) -> bool:  # noqa: N802
        ctypes.cast(status, ctypes.POINTER(services._Status)).contents.state = 1
        return True

    def StartServiceW(self, service: int, count: int, args: None) -> bool:  # noqa: N802
        name = self.names[service]
        self.calls.append(f"start {name}")
        if name in self.refuse_start:
            ctypes.set_last_error(1058)  # ERROR_SERVICE_DISABLED
            return False
        return True

    def EnumDependentServicesW(  # noqa: N802
        self, service: int, state: int, buffer: Any, size: int, needed: Any, count: Any
    ) -> bool:
        if buffer is not None or not self.dependents:
            self.calls.append(f"dependents {self.names[service]}")
        entries = (services._Entry * len(self.dependents))()
        for entry, (name, display) in zip(entries, self.dependents, strict=True):
            entry.name, entry.display = name, display
        self.keep.append(entries)
        needed._obj.value, count._obj.value = ctypes.sizeof(entries), len(self.dependents)
        if not self.dependents:
            return True
        if size < ctypes.sizeof(entries):
            ctypes.set_last_error(234)  # ERROR_MORE_DATA
            return False
        assert buffer is not None
        ctypes.memmove(buffer, entries, ctypes.sizeof(entries))
        return True

    def CloseServiceHandle(self, handle: int) -> bool:  # noqa: N802
        return True


FAX = ("Fax", "Fax")
SCAN = ("ScanAgent", "Scan agent")


def test_a_restart_with_dependents_stops_them_first_and_starts_them_after(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeScm(dependents=(SCAN, FAX))
    monkeypatch.setattr(services, "_advapi32", fake)
    found = services.restart_service("192.0.2.10", "Spooler", sleep=lambda s: None, dependents=True)
    assert [d.display for d in found] == ["Scan agent", "Fax"]
    assert fake.calls == [
        "dependents Spooler", "stop ScanAgent", "stop Fax", "stop Spooler", "start Spooler",
        "start Fax", "start ScanAgent",
    ]  # fmt: skip


def test_the_running_dependents_are_read_in_the_order_they_stop(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    monkeypatch.setattr(services, "_advapi32", FakeScm(dependents=(SCAN, FAX)))
    found = services.running_dependents("192.0.2.10", "Spooler")
    assert found == (services.Dependent(*SCAN), services.Dependent(*FAX))
    monkeypatch.setattr(services, "_advapi32", FakeScm())
    assert services.running_dependents("192.0.2.10", "Spooler") == ()


def test_a_dependent_that_wont_stop_leaves_the_service_running_and_the_others_started(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeScm(dependents=(SCAN, FAX), refuse_stop=("Fax",))
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(RemoteError) as caught:
        services.restart_service("192.0.2.10", "Spooler", sleep=lambda s: None, dependents=True)
    assert caught.value.code == 5
    assert fake.calls == ["dependents Spooler", "stop ScanAgent", "stop Fax", "start ScanAgent"]


def test_a_service_that_wont_start_again_names_the_dependents_left_stopped(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeScm(dependents=(SCAN, FAX), refuse_start=("Spooler",))
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(services.NotStartedAgain) as caught:
        services.restart_service("192.0.2.10", "Spooler", sleep=lambda s: None, dependents=True)
    assert [d.name for d in caught.value.dependents] == ["ScanAgent", "Fax"]
    assert isinstance(caught.value.error, RemoteError) and caught.value.error.code == 1058
    assert "start Fax" not in fake.calls


def test_a_dependent_that_wont_start_again_is_named_after_the_rest_start(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeScm(dependents=(SCAN, FAX), refuse_start=("Fax",))
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(services.NotStartedAgain) as caught:
        services.restart_service("192.0.2.10", "Spooler", sleep=lambda s: None, dependents=True)
    assert [d.name for d in caught.value.dependents] == ["Fax"]
    assert fake.calls[-3:] == ["start Spooler", "start Fax", "start ScanAgent"]


def test_a_service_with_no_dependents_that_wont_start_again_says_it_stayed_stopped(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeScm(refuse_start=("Spooler",))
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(services.NotStartedAgain) as caught:
        services.restart_service("192.0.2.10", "Spooler", sleep=lambda s: None, dependents=True)
    assert caught.value.dependents == () and not caught.value.restarted
    assert fake.calls == ["dependents Spooler", "stop Spooler", "start Spooler"]
    monkeypatch.setattr(services, "_advapi32", FakeScm(refuse_start=("Spooler",)))
    with pytest.raises(services.NotStartedAgain) as caught:
        services.restart_service("192.0.2.10", "Spooler", sleep=lambda s: None)
    assert caught.value.dependents == () and not caught.value.restarted


def test_a_disabled_service_is_never_stopped(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeAdvapi(states=[], start=4)  # SERVICE_DISABLED
    monkeypatch.setattr(services, "_advapi32", fake)
    with pytest.raises(RemoteError) as caught:
        services.restart_service("192.0.2.10", services.SPOOLER, sleep=lambda s: None)
    assert caught.value.code == services.DISABLED
    assert fake.calls == ["manager 192.0.2.10", "open Spooler", "close 2", "close 1"]


def test_start_takes_a_running_service_as_done_and_says_why_one_wont(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    fake = FakeScm(refuse_start=("Disabled",))
    monkeypatch.setattr(services, "_advapi32", fake)
    services.start_service("192.0.2.10", "Spooler")
    with pytest.raises(RemoteError) as caught:
        services.start_service("192.0.2.10", "Disabled")
    assert caught.value.code == 1058
    assert fake.calls == ["start Spooler", "start Disabled"]
    fake = FakeAdvapi(states=[])
    fake.StartServiceW = lambda *a: ctypes.set_last_error(1056) or False  # type: ignore[method-assign]
    monkeypatch.setattr(services, "_advapi32", fake)
    services.start_service("192.0.2.10", "Spooler")


def test_the_list_reads_state_and_start_type_sorted_by_display_name(
    monkeypatch: pytest.MonkeyPatch, reachable: None
) -> None:
    rows = [
        {"name": "wuauserv", "display": "Windows Update", "state": "Stopped",
         "start": "Manual", "delayed": False},
        {"name": "uvnc_service", "display": "uvnc_service", "state": "Running",
         "start": "Auto", "delayed": False},
        {"name": "BITS", "display": "Background Intelligent Transfer Service",
         "state": "Start Pending", "start": "Auto", "delayed": True},
        {"name": "Fax", "display": "Fax", "state": "Stopped", "start": "Disabled",
         "delayed": None},
        {"name": "Odd", "display": None, "state": "Weird", "start": None},
    ]  # fmt: skip
    seen: list[str] = []
    monkeypatch.setattr(
        services, "run_cim", lambda script, host, account: seen.append(host) or rows
    )
    found = services.read_services("192.0.2.10")
    assert seen == ["192.0.2.10"]
    assert [(s.name, s.state, s.start) for s in found] == [
        ("BITS", "starting", services.StartType.DELAYED),
        ("Fax", "stopped", services.StartType.DISABLED),
        ("Odd", "unknown", services.StartType.AUTOMATIC),
        ("uvnc_service", "running", services.StartType.AUTOMATIC),
        ("wuauserv", "stopped", services.StartType.MANUAL),
    ]
    assert [s.name for s in found if s.vnc] == ["uvnc_service"]


def test_the_direct_wmi_read_takes_every_service_with_or_without_delayed_start() -> None:
    class Row:
        def __init__(self, **fields: Any) -> None:
            self.__dict__.update(fields)

    class Wmi:
        def rows(self, wql: str) -> list[Row]:
            assert wql == "SELECT * FROM Win32_Service"
            return [
                Row(Name="tvnserver", DisplayName="TightVNC Server", State="Running",
                    StartMode="Auto", DelayedAutoStart=True),
                Row(Name="Old", DisplayName="Old one", State="Paused", StartMode="Manual"),
            ]  # fmt: skip

    found = services._services_direct(Wmi(), {})
    assert [services._service(entry) for entry in found] == [
        services.Service("tvnserver", "TightVNC Server", "running", services.StartType.DELAYED),
        services.Service("Old", "Old one", "paused", services.StartType.MANUAL),
    ]
