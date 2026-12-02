from dataclasses import dataclass
from datetime import datetime

from capypanel.core.remote.inventory import DiskSpace, PcFacts


@dataclass(frozen=True)
class Facts:
    when: datetime
    address: str = ""
    quick_reading: bool = True
    pc_reading: bool = True
    space: DiskSpace | None = None
    restarted: datetime | None = None
    quick_error: BaseException | None = None
    pc: PcFacts | None = None
    pc_error: BaseException | None = None
    quick_at: datetime | None = None
    pc_at: datetime | None = None

    @property
    def reading(self) -> bool:
        return self.quick_reading or self.pc_reading

    @property
    def quick_kept(self) -> bool:
        return self.space is not None or self.restarted is not None

    @property
    def read(self) -> datetime:
        times = [t for t in (self.quick_at, self.pc_at) if t is not None]
        return min(times) if times else self.when


@dataclass(frozen=True)
class Woken:
    at: datetime
    name: str
    address: str


@dataclass(frozen=True)
class PendingPower:
    restart: bool
    at: datetime
    asked: datetime
    told: tuple[str, ...] = ()
    went_down: bool = False
    name: str = ""
    address: str = ""


@dataclass(frozen=True)
class Card:
    address: str
    mac: str
    net: str
    at: datetime
