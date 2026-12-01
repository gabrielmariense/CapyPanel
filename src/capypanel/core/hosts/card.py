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
        return _("Not a MAC address: type six pairs of letters and digits, such as "
                 "00-1A-2B-3C-4D-5E")  # fmt: skip
    return None


def with_row(host: Host, row: ImportRow) -> Host:
    mac = parse_mac(dict(row.more).get(KEY, ""))
    return with_mac(host, mac) if mac else host
