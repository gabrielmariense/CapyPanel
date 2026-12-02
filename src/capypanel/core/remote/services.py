import ctypes
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from capypanel.core.remote.access import (
    Account,
    Reason,
    RemoteError,
    as_account,
    check_reachable,
    last_error,
)
from capypanel.core.remote.inventory import reads, run_cim

SPOOLER = "Spooler"
STOP_TIMEOUT = 30.0  # seconds
_CONNECT = 0x0001
_CONFIG, _QUERY, _DEPENDENTS, _START, _STOP = 0x0001, 0x0004, 0x0008, 0x0010, 0x0020
_DISABLED_START = 4  # SERVICE_DISABLED
_SHORT_BUFFER = 122  # ERROR_INSUFFICIENT_BUFFER
_ACTIVE = 0x0001  # SERVICE_ACTIVE: running, paused or on the way to either
_STOPPED, _STOPPING, _STOP_CONTROL = 1, 3, 1
STATES = {
    1: "stopped", 2: "starting", 3: "stopping", 4: "running",
    5: "continuing", 6: "pausing", 7: "paused",
}  # fmt: skip
_NOT_ACTIVE = 1062  # ERROR_SERVICE_NOT_ACTIVE: stopping one that's already stopped
_BUSY = 1061  # ERROR_SERVICE_CANNOT_ACCEPT_CTRL: a stop or a start is still under way
_RUNNING_ALREADY = 1056  # ERROR_SERVICE_ALREADY_RUNNING
DISABLED = 1058  # ERROR_SERVICE_DISABLED
_MORE_DATA = 234
_WMI_STATES = {
    "Stopped": "stopped", "Start Pending": "starting", "Stop Pending": "stopping",
    "Running": "running", "Continue Pending": "continuing", "Pause Pending": "pausing",
    "Paused": "paused",
}  # fmt: skip


class StartType(StrEnum):
    AUTOMATIC = "automatic"
    DELAYED = "delayed"
    MANUAL = "manual"
    DISABLED = "disabled"


@dataclass(frozen=True)
class Service:
    name: str
    display: str
    state: str
    start: StartType

    @property
    def vnc(self) -> bool:
        return is_vnc(self.name, self.display)


def is_vnc(name: str, display: str) -> bool:
    return "vnc" in name.casefold() or "vnc" in display.casefold()


@dataclass(frozen=True)
class Dependent:
    name: str
    display: str


class NotStopped(TimeoutError):
    def __init__(self, state: str) -> None:
        super().__init__(f"the service is {state} after {STOP_TIMEOUT:.0f} s, so it wasn't started")
        self.state = state


class NotStartedAgain(RuntimeError):
    def __init__(
        self, dependents: tuple[Dependent, ...], error: BaseException, *, restarted: bool = False
    ) -> None:
        names = ", ".join(dependent.display for dependent in dependents)
        super().__init__(f"{names} stayed stopped: {error}")
        self.dependents = dependents
        self.error = error
        self.restarted = restarted


class _Status(ctypes.Structure):
    _fields_ = [
        (name, wintypes.DWORD)
        for name in ("type", "state", "accepted", "exit", "service_exit", "checkpoint", "wait")
    ]


class _Entry(ctypes.Structure):
    _fields_ = [("name", wintypes.LPWSTR), ("display", wintypes.LPWSTR), ("status", _Status)]


_SERVICES = r"""
try {
  Send @(Get-CimInstance -CimSession $session Win32_Service | ForEach-Object {
    @{name = $_.Name; display = $_.DisplayName; state = $_.State; start = $_.StartMode
      delayed = $_.DelayedAutoStart} })
} catch { Send @{error = [int64]$_.Exception.HResult}; exit 1 }
finally { Remove-CimSession $session }
"""


@reads(_SERVICES)
def _services_direct(wmi: Any, _values: Mapping[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "name": row.Name,
            "display": row.DisplayName,
            "state": row.State,
            "start": row.StartMode,
            "delayed": getattr(row, "DelayedAutoStart", None),
        }  # fmt: skip
        for row in wmi.rows("SELECT * FROM Win32_Service")
    ]


def read_services(host: str, account: Account | None = None) -> list[Service]:
    check_reachable(host)
    found = [_service(entry) for entry in run_cim(_SERVICES, host, account) or []]
    return sorted(found, key=lambda service: (service.display.casefold(), service.name.casefold()))


def _service(entry: Mapping[str, Any]) -> Service:
    name = str(entry.get("name") or "")
    mode = str(entry.get("start") or "").casefold()
    if mode == "disabled":
        start = StartType.DISABLED
    elif mode == "manual":
        start = StartType.MANUAL
    else:
        start = StartType.DELAYED if entry.get("delayed") else StartType.AUTOMATIC
    return Service(
        name=name,
        display=str(entry.get("display") or name),
        state=_WMI_STATES.get(str(entry.get("state") or ""), "unknown"),
        start=start,
    )


def running_dependents(
    host: str, name: str, account: Account | None = None
) -> tuple[Dependent, ...]:
    check_reachable(host)
    with as_account(account), _manager(host) as manager, _open(manager, name, _DEPENDENTS) as one:
        return _dependents(one)


def restart_service(
    host: str,
    name: str,
    account: Account | None = None,
    sleep: Callable[[float], None] = time.sleep,
    *,
    dependents: bool = False,
) -> tuple[Dependent, ...]:
    check_reachable(host)
    rights = _CONFIG | _QUERY | _START | _STOP | (_DEPENDENTS if dependents else 0)
    with as_account(account), _manager(host) as manager, _open(manager, name, rights) as service:
        if _start_type(service) == _DISABLED_START:
            raise RemoteError(Reason.OTHER, DISABLED)
        found = _dependents(service) if dependents else ()
        stopped: list[Dependent] = []
        try:
            for dependent in found:
                with _open(manager, dependent.name, _QUERY | _STOP) as handle:
                    _stop(handle, sleep)
                stopped.append(dependent)
            _stop(service, sleep)
        except BaseException as error:
            _start_again(manager, stopped, error)
            raise
        if not _advapi32.StartServiceW(service, 0, None):
            error = last_error()
            if dependents:
                raise NotStartedAgain(tuple(stopped), error) from error
            raise error
        _start_again(manager, stopped, restarted=True)
        return found


def start_service(host: str, name: str, account: Account | None = None) -> None:
    check_reachable(host)
    with as_account(account), _manager(host) as manager, _open(manager, name, _START) as service:
        _start(service)


def service_state(host: str, name: str, account: Account | None = None) -> str:
    check_reachable(host)
    with as_account(account), _manager(host) as manager, _open(manager, name, _QUERY) as service:
        status = _Status()
        if not _advapi32.QueryServiceStatus(service, ctypes.byref(status)):
            raise last_error()
        return STATES.get(status.state, "unknown")


@contextmanager
def _manager(host: str) -> Iterator[int]:
    manager = _advapi32.OpenSCManagerW(host, None, _CONNECT)
    if not manager:
        raise last_error()
    try:
        yield manager
    finally:
        _advapi32.CloseServiceHandle(manager)


@contextmanager
def _open(manager: int, name: str, rights: int) -> Iterator[int]:
    service = _advapi32.OpenServiceW(manager, name, rights)
    if not service:
        raise last_error()
    try:
        yield service
    finally:
        _advapi32.CloseServiceHandle(service)


def _start(service: int) -> None:
    if not _advapi32.StartServiceW(service, 0, None):
        error = last_error()
        if error.code != _RUNNING_ALREADY:
            raise error


def _start_again(
    manager: int,
    stopped: list[Dependent],
    error: BaseException | None = None,
    *,
    restarted: bool = False,
) -> None:
    failed: list[Dependent] = []
    for dependent in reversed(stopped):
        try:
            with _open(manager, dependent.name, _START) as handle:
                _start(handle)
        except RemoteError as e:
            failed.append(dependent)
            error = error or e
    if failed and error is not None:
        raise NotStartedAgain(tuple(failed), error, restarted=restarted) from error


def _start_type(service: int) -> int:
    needed = wintypes.DWORD()
    if _advapi32.QueryServiceConfigW(service, None, 0, ctypes.byref(needed)):
        raise RemoteError(Reason.OTHER)
    error = last_error()
    if error.code != _SHORT_BUFFER:
        raise error
    buffer = ctypes.create_string_buffer(needed.value)
    if not _advapi32.QueryServiceConfigW(service, buffer, needed.value, ctypes.byref(needed)):
        raise last_error()
    return ctypes.c_uint32.from_buffer(buffer, 4).value


def _dependents(service: int) -> tuple[Dependent, ...]:
    """In the order they stop in: Windows lists them the reverse of how they start."""
    needed, count = wintypes.DWORD(), wintypes.DWORD()
    if _advapi32.EnumDependentServicesW(
        service, _ACTIVE, None, 0, ctypes.byref(needed), ctypes.byref(count)
    ):
        return ()
    error = last_error()
    if error.code != _MORE_DATA:
        raise error
    buffer = ctypes.create_string_buffer(needed.value)
    if not _advapi32.EnumDependentServicesW(
        service, _ACTIVE, buffer, needed.value, ctypes.byref(needed), ctypes.byref(count)
    ):
        raise last_error()
    entries = ctypes.cast(buffer, ctypes.POINTER(_Entry * count.value)).contents
    return tuple(Dependent(e.name or "", e.display or e.name or "") for e in entries)


def _stop(service: int, sleep: Callable[[float], None]) -> None:
    status = _Status()
    if not _advapi32.ControlService(service, _STOP_CONTROL, ctypes.byref(status)):
        error = last_error()
        if error.code == _NOT_ACTIVE:
            return
        if error.code != _BUSY:
            raise error
        if not _advapi32.QueryServiceStatus(service, ctypes.byref(status)):
            raise last_error()
        if status.state not in (_STOPPED, _STOPPING):
            raise error
    waited = 0.0
    while status.state != _STOPPED:
        if waited >= STOP_TIMEOUT:
            raise NotStopped(STATES.get(status.state, "unknown"))
        sleep(0.5)
        waited += 0.5
        if not _advapi32.QueryServiceStatus(service, ctypes.byref(status)):
            raise last_error()


_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_advapi32.OpenSCManagerW.restype = wintypes.HANDLE
_advapi32.OpenSCManagerW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
_advapi32.OpenServiceW.restype = wintypes.HANDLE
_advapi32.OpenServiceW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD]
_advapi32.ControlService.restype = wintypes.BOOL
_advapi32.ControlService.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(_Status)]
_advapi32.QueryServiceStatus.restype = wintypes.BOOL
_advapi32.QueryServiceStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Status)]
_advapi32.StartServiceW.restype = wintypes.BOOL
_advapi32.StartServiceW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p]
_advapi32.EnumDependentServicesW.restype = wintypes.BOOL
_advapi32.EnumDependentServicesW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
]  # fmt: skip
_advapi32.QueryServiceConfigW.restype = wintypes.BOOL
_advapi32.QueryServiceConfigW.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]  # fmt: skip
_advapi32.CloseServiceHandle.restype = wintypes.BOOL
_advapi32.CloseServiceHandle.argtypes = [wintypes.HANDLE]
