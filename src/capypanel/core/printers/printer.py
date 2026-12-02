from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from capypanel.core.hosts.model import Host, HostList

KEY = "printer"

SNMP = "snmp"
DOC360 = "doc360"
COUNTER_SOURCES = (SNMP, DOC360)

_FIELDS = ("brand", "model", "serial", "asset_tag", "counter_source")
READ_FIELDS = ("brand", "model", "serial")
_FROM_PRINTER = "from_printer"


@dataclass(frozen=True)
class PrinterInfo:
    brand: str = ""
    model: str = ""
    serial: str = ""
    asset_tag: str = ""
    counter_source: str = SNMP
    from_printer: frozenset[str] = frozenset()
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def known_source(self) -> bool:
        return self.counter_source in COUNTER_SOURCES


def info_of(host: Host) -> PrinterInfo:
    data = host.extra.get(KEY)
    if not isinstance(data, Mapping):
        return PrinterInfo()
    texts = {name: data[name] for name in _FIELDS if isinstance(data.get(name), str)}
    marks = data.get(_FROM_PRINTER)
    known = isinstance(marks, list) and all(isinstance(m, str) for m in marks)
    taken = frozenset(m for m in marks if m in READ_FIELDS) if isinstance(marks, list) else None
    return PrinterInfo(
        **{name: value.strip() for name, value in texts.items() if name != "counter_source"},
        counter_source=texts.get("counter_source") or SNMP,
        from_printer=taken if known and taken is not None else frozenset(),
        extra={
            k: v for k, v in data.items() if k not in texts and not (k == _FROM_PRINTER and known)
        },
    )


def with_info(host: Host, info: PrinterInfo) -> Host:
    data: dict[str, Any] = dict(info.extra)
    for name in _FIELDS:
        value = getattr(info, name)
        if value and not (name == "counter_source" and value == SNMP):
            data[name] = value
    if info.from_printer:
        data[_FROM_PRINTER] = sorted(info.from_printer)
    extra = {k: v for k, v in host.extra.items() if k != KEY}
    if data:
        extra[KEY] = data
    return replace(host, extra=extra)


def keep_current(printers: HostList, given: Mapping[str, tuple[str, str, str]]) -> HostList:
    changed: dict[str, Host] = {}
    for printer in printers.hosts:
        values = given.get(printer.id)
        if values is None:
            continue
        info = info_of(printer)
        brand, model, serial = values
        read = {"brand": brand.strip().upper(), "model": model.strip(),
                "serial": serial.strip().upper()}  # fmt: skip
        marks = set(info.from_printer)
        taken: dict[str, str] = {}
        for name, value in read.items():
            if name in marks:
                if getattr(info, name) != value:
                    taken[name] = value
            elif value and not getattr(info, name):
                taken[name] = value
                marks.add(name)
        if taken:
            new = replace(info, **taken, from_printer=frozenset(marks))
            changed[printer.id] = with_info(printer, new)
    if not changed:
        return printers
    return replace(printers, hosts=tuple(changed.get(h.id, h) for h in printers.hosts))
