from collections.abc import Mapping
from dataclasses import replace

from capypanel.core.hosts.bulk import ImportRow
from capypanel.core.hosts.model import Host
from capypanel.core.i18n import _
from capypanel.core.remote.wake import parse_mac

KEY = "mac"
MORE: Mapping[str, frozenset[str]] = {
    KEY: frozenset({"mac", "mac address", "endereço mac", "physical address", "endereço físico"}),
}


def mac_of(host: Host) -> str:
    value = host.extra.get(KEY)
    return parse_mac(value) if isinstance(value, str) else ""


def with_mac(host: Host, mac: str) -> Host:
    extra = {k: v for k, v in host.extra.items() if k != KEY}
    return replace(host, extra={**extra, KEY: mac} if mac else extra)


def problem(row: ImportRow) -> str | None:
    typed = dict(row.more).get(KEY, "").strip()
    if typed and not parse_mac(typed):
        return _("Not a MAC address: use the form 00:1A:2B:3C:4D:5E")
    return None


def with_row(host: Host, row: ImportRow) -> Host:
    mac = parse_mac(dict(row.more).get(KEY, ""))
    return with_mac(host, mac) if mac else host


def kept_form(row: ImportRow) -> ImportRow:
    cells = dict(row.more)
    mac = parse_mac(cells.get(KEY, ""))
    if not mac:
        return row
    return replace(row, more=tuple((k, mac if k == KEY else v) for k, v in row.more))
