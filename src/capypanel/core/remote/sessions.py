import ctypes
import logging
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from capypanel.core.remote.access import Account, as_account, check_reachable, last_error

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Session:
    user: str
    domain: str
    kind: str
    state: str
    logon_time: datetime | None
    client: str = ""
    session_id: int = -1
    locked: bool | None = None


def read_sessions(host: str | None, account: Account | None = None) -> list[Session]:
    if host is not None:
        check_reachable(host)
    with as_account(account):
        return _enumerate(host)


def log_off(host: str, session_id: int, account: Account | None = None) -> None:
    _act(host, account, lambda server: _wts.WTSLogoffSession(server, session_id, False))


def disconnect(host: str, session_id: int, account: Account | None = None) -> None:
    _act(host, account, lambda server: _wts.WTSDisconnectSession(server, session_id, False))


def send_message(
    host: str, session_id: int, title: str, text: str, account: Account | None = None
) -> None:
    style = 0x40 | 0x40000  # an information icon, kept above the user's windows
    answer = wintypes.DWORD()

    def call(server: int) -> bool:
        return _wts.WTSSendMessageW(
            server, session_id, title, len(title) * 2, text, len(text) * 2, style, 0,
            ctypes.byref(answer), False,
        )  # fmt: skip

    _act(host, account, call)


def _act(host: str, account: Account | None, call: Callable[[int], bool]) -> None:
    check_reachable(host)
    with as_account(account):
        server = _wts.WTSOpenServerW(host)
        if not server:
            raise last_error()
        try:
            if not call(server):
                raise last_error()
        finally:
            _wts.WTSCloseServer(server)


_STATES = {
    0: "active", 1: "connected", 2: "connectquery", 3: "shadow", 4: "disconnected",
    5: "idle", 6: "listen", 7: "reset", 8: "down", 9: "init",
}  # fmt: skip
_USER_NAME, _STATION_NAME, _DOMAIN_NAME, _CLIENT_NAME, _INFO_EX = 5, 6, 7, 10, 25


class _SessionInfo(ctypes.Structure):
    _fields_ = [
        ("SessionId", wintypes.DWORD),
        ("pWinStationName", wintypes.LPWSTR),
        ("State", ctypes.c_int),
    ]


class _InfoEx1(ctypes.Structure):
    _fields_ = [
        ("SessionId", wintypes.DWORD),
        ("SessionState", ctypes.c_int),
        ("SessionFlags", ctypes.c_int),
        ("WinStationName", ctypes.c_wchar * 33),
        ("UserName", ctypes.c_wchar * 21),
        ("DomainName", ctypes.c_wchar * 18),
        ("LogonTime", ctypes.c_longlong),
        ("ConnectTime", ctypes.c_longlong),
        ("DisconnectTime", ctypes.c_longlong),
        ("LastInputTime", ctypes.c_longlong),
        ("CurrentTime", ctypes.c_longlong),
        ("IncomingBytes", ctypes.c_int),
        ("OutgoingBytes", ctypes.c_int),
        ("IncomingFrames", ctypes.c_int),
        ("OutgoingFrames", ctypes.c_int),
        ("IncomingCompressedBytes", ctypes.c_int),
        ("OutgoingCompressedBytes", ctypes.c_int),
    ]


class _InfoEx(ctypes.Structure):
    _fields_ = [("Level", ctypes.c_int), ("Reserved", ctypes.c_int), ("Data", _InfoEx1)]


_wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
_wts.WTSOpenServerW.restype = wintypes.HANDLE
_wts.WTSOpenServerW.argtypes = [wintypes.LPWSTR]
_wts.WTSCloseServer.argtypes = [wintypes.HANDLE]
_wts.WTSEnumerateSessionsW.restype = wintypes.BOOL
_wts.WTSEnumerateSessionsW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
    ctypes.POINTER(ctypes.POINTER(_SessionInfo)), ctypes.POINTER(wintypes.DWORD),
]  # fmt: skip
_wts.WTSQuerySessionInformationW.restype = wintypes.BOOL
_wts.WTSQuerySessionInformationW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, ctypes.c_int,
    ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD),
]  # fmt: skip
_wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
_wts.WTSLogoffSession.restype = wintypes.BOOL
_wts.WTSLogoffSession.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL]
_wts.WTSDisconnectSession.restype = wintypes.BOOL
_wts.WTSDisconnectSession.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL]
_wts.WTSSendMessageW.restype = wintypes.BOOL
_wts.WTSSendMessageW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, wintypes.DWORD, wintypes.LPWSTR,
    wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
]  # fmt: skip


def _enumerate(host: str | None) -> list[Session]:
    server = (
        _wts.WTSOpenServerW(host) if host else wintypes.HANDLE(0).value
    )  # 0 is WTS_CURRENT_SERVER_HANDLE: this PC
    if host and not server:
        raise last_error()
    try:
        listing = ctypes.POINTER(_SessionInfo)()
        count = wintypes.DWORD()
        if not _wts.WTSEnumerateSessionsW(server, 0, 1, ctypes.byref(listing), ctypes.byref(count)):
            raise last_error()
        try:
            found, seen = [], []
            for index in range(count.value):
                info = listing[index]
                user = _text(server, info.SessionId, _USER_NAME)
                station = info.pWinStationName or _text(server, info.SessionId, _STATION_NAME)
                state = _STATES.get(info.State, "unknown")
                seen.append(f"{info.SessionId}:{station or '-'}:{state}:{'user' if user else '-'}")
                if not user:
                    continue
                logon_time, locked = _ex_info(server, info.SessionId)
                found.append(
                    Session(
                        user=user,
                        domain=_text(server, info.SessionId, _DOMAIN_NAME),
                        kind=session_kind(station or ""),
                        state=state,
                        logon_time=logon_time,
                        client=_text(server, info.SessionId, _CLIENT_NAME),
                        session_id=info.SessionId,
                        locked=locked if state == "active" else None,
                    )
                )
            log.info("Sessions on %s: %s", host or "this PC", " ".join(seen))
            return found
        finally:
            _wts.WTSFreeMemory(listing)
    finally:
        if host:
            _wts.WTSCloseServer(server)


def session_kind(station: str) -> str:
    station = station.casefold()
    if station == "console":
        return "console"
    return "rdp" if station.startswith("rdp-tcp") else "unknown"


def filetime(value: int) -> datetime | None:
    """A Windows FILETIME (100 ns steps since 1601, UTC) as a datetime; None when unset."""
    if value <= 0:
        return None
    try:
        return datetime(1601, 1, 1, tzinfo=UTC) + timedelta(microseconds=value // 10)
    except OverflowError:
        return None


def _query(server: int | None, session: int, kind: int) -> ctypes.c_void_p | None:
    buffer, size = ctypes.c_void_p(), wintypes.DWORD()
    if not _wts.WTSQuerySessionInformationW(
        server, session, kind, ctypes.byref(buffer), ctypes.byref(size)
    ):
        return None
    return buffer


def _text(server: int | None, session: int, kind: int) -> str:
    buffer = _query(server, session, kind)
    if buffer is None:
        return ""
    try:
        return ctypes.wstring_at(buffer) if buffer.value else ""
    finally:
        _wts.WTSFreeMemory(buffer)


def _ex_info(server: int | None, session: int) -> tuple[datetime | None, bool | None]:
    buffer = _query(server, session, _INFO_EX)
    if buffer is None:
        return None, None
    try:
        info = ctypes.cast(buffer, ctypes.POINTER(_InfoEx)).contents
        if info.Level != 1:
            return None, None
        return filetime(info.Data.LogonTime), lock_state(info.Data.SessionFlags)
    finally:
        _wts.WTSFreeMemory(buffer)


def lock_state(flags: int) -> bool | None:
    # WTS_SESSIONSTATE_LOCK is 0 and UNLOCK 1; Windows 7 and Server 2008 R2 swap the two.
    return {0: True, 1: False}.get(flags)
