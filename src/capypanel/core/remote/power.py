import ctypes
import logging
from ctypes import wintypes

from capypanel.core.remote.access import (
    Account,
    RemoteError,
    as_account,
    check_reachable,
    last_error,
)

log = logging.getLogger(__name__)

MAX_DELAY = 15 * 60  # seconds
# "Other (Planned)": what `shutdown /m` reports when given no reason.
_PLANNED = 0x80000000
_IN_PROGRESS, _NONE_PENDING = 1115, 1116


def restart(host: str, delay: int = 0, message: str = "", account: Account | None = None) -> None:
    _shut_down(host, delay, message, True, account)


def shut_down(host: str, delay: int = 0, message: str = "", account: Account | None = None) -> None:
    _shut_down(host, delay, message, False, account)


def cancel(host: str, account: Account | None = None) -> bool:
    check_reachable(host)
    with as_account(account):
        if _advapi32.AbortSystemShutdownW(f"\\\\{host}"):
            log.info("Pending restart or shutdown on %s cancelled", host)
            return True
        error = last_error()
        if error.code == _NONE_PENDING:
            log.info("Nothing pending on %s to cancel", host)
            return False
        log.warning("Cancel on %s refused: %s", host, error)
        raise error


def already_pending(error: RemoteError) -> bool:
    return error.code == _IN_PROGRESS


def _shut_down(host: str, delay: int, message: str, restart: bool, account: Account | None) -> None:
    if not 0 <= delay <= MAX_DELAY:
        raise ValueError(f"delay must be 0 to {MAX_DELAY} seconds")
    check_reachable(host)
    what = "Restart" if restart else "Shutdown"
    with as_account(account):
        if not _advapi32.InitiateSystemShutdownExW(
            f"\\\\{host}", message or None, delay, True, restart, _PLANNED
        ):
            error = last_error()
            log.warning("%s on %s refused: %s", what, host, error)
            raise error
    log.info("%s sent to %s, in %d s, apps forced closed", what, host, delay)


_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_advapi32.InitiateSystemShutdownExW.restype = wintypes.BOOL
_advapi32.InitiateSystemShutdownExW.argtypes = [
    wintypes.LPWSTR, wintypes.LPWSTR, wintypes.DWORD, wintypes.BOOL, wintypes.BOOL,
    wintypes.DWORD,
]  # fmt: skip
_advapi32.AbortSystemShutdownW.restype = wintypes.BOOL
_advapi32.AbortSystemShutdownW.argtypes = [wintypes.LPWSTR]
