import json
from dataclasses import replace
from pathlib import Path

from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.core.printers.printer import (
    DOC360,
    SNMP,
    PrinterInfo,
    info_of,
    keep_current,
    with_info,
)


def _list_with(info: PrinterInfo) -> HostList:
    printers, host = HostList().add_host("RECEPTION", NO_GROUP, address="192.0.2.10")
    return printers.update_host(with_info(host, info))


def test_details_round_trip_through_the_list_file(tmp_path: Path) -> None:
    info = PrinterInfo(brand="SAMSUNG", model="M4070", serial="SAMPLE1", counter_source=DOC360)
    path = tmp_path / "printers.json"
    listfile.save(path, _list_with(info), expected=None)
    [host] = listfile.load(path).hosts.hosts
    assert info_of(host) == info


def test_the_file_is_a_plain_host_list_with_one_extra_key(tmp_path: Path) -> None:
    path = tmp_path / "printers.json"
    listfile.save(path, _list_with(PrinterInfo(brand="RICOH", serial="X1")), expected=None)
    [entry] = json.loads(path.read_text(encoding="utf-8"))["hosts"]
    assert entry["address"] == "192.0.2.10"
    assert entry["printer"] == {"brand": "RICOH", "serial": "X1"}


def test_a_host_without_details_is_an_snmp_printer() -> None:
    [host] = HostList().add_host("PC", NO_GROUP)[0].hosts
    assert info_of(host) == PrinterInfo()
    assert info_of(host).counter_source == SNMP
    assert "printer" not in with_info(host, PrinterInfo()).extra


def test_odd_values_are_kept_as_found() -> None:
    _printers, host = HostList().add_host("P", NO_GROUP)
    odd = {"brand": 7, "counter_source": "papercut", "toner_alert": 15}
    host = replace(host, extra={"printer": odd})
    info = info_of(host)
    assert info.brand == "" and info.counter_source == "papercut" and not info.known_source
    assert with_info(host, info).extra["printer"] == odd


def test_a_new_value_replaces_an_odd_one() -> None:
    _printers, host = HostList().add_host("P", NO_GROUP)
    host = with_info(host, PrinterInfo(extra={"brand": 7}))
    info = info_of(host)
    edited = with_info(host, PrinterInfo(brand="BROTHER", extra=info.extra))
    assert edited.extra["printer"]["brand"] == "BROTHER"


def test_refresh_fills_empty_fields_marks_them_and_never_touches_typed_ones() -> None:
    printers = _list_with(PrinterInfo(brand="HP", serial="SAMPLE0001"))
    [host] = printers.hosts
    new = keep_current(printers, {host.id: ("hp", "Color LaserJet M479", "sample0099")})
    info = info_of(new.hosts[0])
    assert (info.brand, info.model, info.serial) == ("HP", "Color LaserJet M479", "SAMPLE0001")
    assert info.from_printer == {"model"}


def test_refresh_keeps_the_printer_s_fields_current_after_a_swap() -> None:
    printers = _list_with(PrinterInfo(model="M479", serial="SAMPLE1", from_printer=frozenset(
        {"model", "serial"})))  # fmt: skip
    [host] = printers.hosts
    swapped = keep_current(printers, {host.id: ("BROTHER", "HL-L5100", "sample2")})
    info = info_of(swapped.hosts[0])
    assert (info.brand, info.model, info.serial) == ("BROTHER", "HL-L5100", "SAMPLE2")
    assert info.from_printer == {"brand", "model", "serial"}
    silent = info_of(keep_current(swapped, {host.id: ("BROTHER", "HL-L5100", "")}).hosts[0])
    assert silent.serial == "" and "serial" in silent.from_printer


def test_nothing_read_or_nothing_new_leaves_the_list_as_it_is() -> None:
    printers = _list_with(PrinterInfo(brand="HP", from_printer=frozenset({"brand"})))
    [host] = printers.hosts
    assert keep_current(printers, {}) is printers
    assert keep_current(printers, {host.id: ("HP", "", "")}) is printers


def test_the_printer_s_marks_round_trip_and_odd_ones_are_kept_as_found(tmp_path: Path) -> None:
    info = PrinterInfo(serial="SAMPLE1", from_printer=frozenset({"serial"}))
    path = tmp_path / "printers.json"
    listfile.save(path, _list_with(info), expected=None)
    assert json.loads(path.read_text(encoding="utf-8"))["hosts"][0]["printer"]["from_printer"] == [
        "serial"
    ]
    [host] = listfile.load(path).hosts.hosts
    assert info_of(host) == info
    odd = replace(host, extra={"printer": {"serial": "SAMPLE1", "from_printer": "serial"}})
    assert info_of(odd).from_printer == frozenset()
    assert info_of(with_info(odd, info_of(odd))).extra == {"from_printer": "serial"}
