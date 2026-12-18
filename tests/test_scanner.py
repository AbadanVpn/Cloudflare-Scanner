import ipaddress

import main
from main import (
    CF_IPV4_CIDRS, CF_IPV6_CIDRS, CloudflareScanner, download_speed_mbps,
    export_ip_list, finalize_speed_results, is_valid_region_code,
    parse_http_response_head, parse_int_range, parse_trace_colo,
    summarize_regions,
)

OFFICIAL_IPV6 = {
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32",
    "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32",
}


def test_ipv6_ranges_are_the_official_seven():
    assert set(CF_IPV6_CIDRS) == OFFICIAL_IPV6


def test_ipv4_generation_one_per_slash24_unique_and_in_range():
    scanner = CloudflareScanner(CF_IPV4_CIDRS, 4)
    ips = scanner.generate_ips()
    expected = sum(
        2 ** (24 - ipaddress.ip_network(c).prefixlen) for c in CF_IPV4_CIDRS)
    assert len(ips) == expected
    assert len(set(ips)) == len(ips)
    networks = [ipaddress.ip_network(c) for c in CF_IPV4_CIDRS]
    for ip in ips:
        addr = ipaddress.ip_address(ip)
        assert any(addr in net for net in networks)


def test_ipv6_generation_samples_every_range():
    scanner = CloudflareScanner(CF_IPV6_CIDRS, 6)
    ips = scanner.generate_ips()
    assert len(ips) == len(CF_IPV6_CIDRS) * main.IPV6_SAMPLES_PER_RANGE
    assert len(set(ips)) == len(ips)
    for cidr in CF_IPV6_CIDRS:
        network = ipaddress.ip_network(cidr)
        assert any(ipaddress.ip_address(ip) in network for ip in ips)


def test_parse_int_range_bounds_and_garbage():
    assert parse_int_range("150", 1, 300) == 150
    assert parse_int_range(1, 1, 300) == 1
    assert parse_int_range("0", 1, 300) is None        # Semaphore(0) guard
    assert parse_int_range("301", 1, 300) is None
    assert parse_int_range("abc", 1, 300) is None
    assert parse_int_range("", 1, 50) is None
    assert parse_int_range(None, 1, 50) is None


def test_region_code_validation():
    assert is_valid_region_code("FRA")
    assert is_valid_region_code("sjc")
    assert not is_valid_region_code("")
    assert not is_valid_region_code("FR")
    assert not is_valid_region_code("FRAA")
    assert not is_valid_region_code("F1A")


def test_parse_trace_colo():
    body = "fl=1\nh=speed.cloudflare.com\ncolo=FRA\nloc=DE\n"
    assert parse_trace_colo(body) == "FRA"
    assert parse_trace_colo("colo=unknown\n") is None
    assert parse_trace_colo("no colo here") is None
    assert parse_trace_colo("") is None


def test_parse_http_response_head():
    raw = b"HTTP/1.0 200 OK\r\nContent-Length: 5\r\n\r\nhello"
    status, head_len = parse_http_response_head(raw)
    assert status == 200
    assert raw[head_len:] == b"hello"          # headers are not body bytes
    assert parse_http_response_head(b"HTTP/1.0 200 OK\r\n") == (None, 0)
    status, _ = parse_http_response_head(b"HTTP/1.0 403 Forbidden\r\n\r\nx")
    assert status == 403


def test_download_speed_math():
    assert download_speed_mbps(1024 * 1024, 1.0) == 1.0
    assert download_speed_mbps(0, 1.0) == 0.0
    assert download_speed_mbps(1000, 0) == 0.0


def test_finalize_speed_results_drops_failures_and_sorts():
    results = [
        {"ip": "1.1.1.1", "download_speed": 0.0, "latency": 10},
        {"ip": "2.2.2.2", "download_speed": 5.0, "latency": 90},
        {"ip": "3.3.3.3", "download_speed": 9.5, "latency": 120},
        {"ip": "4.4.4.4", "download_speed": 5.0, "latency": 40},
    ]
    final = finalize_speed_results(results)
    assert [r["ip"] for r in final] == ["3.3.3.3", "4.4.4.4", "2.2.2.2"]


def test_export_prefers_speed_list_then_scan_list():
    scan = [{"ip": "1.1.1.1"}, {"ip": "2.2.2.2"}]
    speed = [{"ip": "2.2.2.2", "download_speed": 3.0}]
    assert export_ip_list(speed, scan) == ["2.2.2.2"]
    assert export_ip_list([], scan) == ["1.1.1.1", "2.2.2.2"]  # scan-only export
    assert export_ip_list([], []) == []


def test_summarize_regions_counts_unknown():
    results = [{"iata_code": "FRA"}, {"iata_code": "FRA"},
               {"iata_code": None}, {"iata_code": "SJC"}]
    counts, unknown = summarize_regions(results)
    assert counts["FRA"] == 2 and counts["SJC"] == 1
    assert unknown == 1


def test_every_translation_key_exists_in_both_languages():
    fa, en = main.TRANSLATIONS["fa"], main.TRANSLATIONS["en"]
    assert set(fa) == set(en)
