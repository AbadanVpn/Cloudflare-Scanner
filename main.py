"""Cloudflare Scanner — find clean Cloudflare IPs, check ping/region/speed.

Single-file PySide6 app (FA/EN, RTL/LTR). Bundled assets (Vazirmatn fonts,
app icon) live in ``assets/`` and are resolved through :func:`resource_path`
so the same code works from source and from the PyInstaller one-file build.

TLS note: connections go directly to a candidate IP while presenting
``speed.cloudflare.com`` as Host/SNI, so the certificate (issued for the
hostname, not the IP) cannot be verified the usual way and verification is
disabled for those probes. The region (``colo``) is read over HTTPS on the
user-selected port and should be treated as a hint, not proof.
"""

import asyncio
import ipaddress
import os
import random
import re
import socket
import ssl
import sys
import time
from collections import Counter
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import aiohttp
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractSpinBox, QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QTextEdit,
    QVBoxLayout, QWidget,
)

__version__ = "1.1.0"

CURRENT_LANG = "fa"

# Sane input bounds (enforced by the spin boxes and re-checked in code).
WORKERS_MIN, WORKERS_MAX = 1, 300
SPEED_COUNT_MIN, SPEED_COUNT_MAX = 1, 50
LATENCY_MIN, LATENCY_MAX = 10, 2000

TRANSLATIONS = {
    "fa": {
        "title": "اسکنر پیشرفته کلودفلر",
        "subtitle": "یافتن آی‌پی تمیز کلودفلر · پینگ، منطقه و سرعت",
        "btn_ipv4": "اسکن IPv4",
        "btn_ipv6": "اسکن IPv6",
        "btn_stop": "توقف",
        "btn_area": "تست منطقه",
        "btn_full": "تست کامل",
        "btn_export": "خروجی TXT",
        "placeholder_region": "مثلاً FRA",
        "label_region": "کد منطقه (IATA)",
        "label_speed_cnt": "تعداد تست سرعت",
        "label_port": "پورت",
        "label_workers": "تردهای هم‌زمان",
        "label_latency": "حداکثر پینگ",
        "label_lang": "زبان",
        "label_version": "نسخه",
        "tab_btn_log": "گزارش زنده",
        "tab_btn_speed": "آی‌پی‌های تمیز",
        "status_ready": "آماده برای شروع",
        "status_speed": "{speed:.1f} آی‌پی/ثانیه",
        "status_test_progress": "تست سرعت: {cur} از {total}",
        "status_scanning": "در حال بررسی رنج‌های IPv{version}…",
        "status_full_testing": "در حال سنجش سرعت دانلود…",
        "status_region_testing": "در حال تست سرعت منطقه {region}…",
        "status_scan_finished": "اسکن پایان یافت — {count} آی‌پی یافت شد",
        "status_test_finished": "تست سرعت پایان یافت — {count} آی‌پی سالم",
        "status_stopped": "عملیات توسط کاربر متوقف شد",
        "status_no_ip": "آی‌پی معتبری یافت نشد",
        "confirm_stop_msg": "آیا از توقف عملیات جاری مطمئن هستید؟",
        "confirm_close_msg": "عملیات در حال انجام است. برنامه بسته شود؟",
        "error_threads": "تعداد تردها باید بین ۱ تا ۳۰۰ باشد",
        "error_latency": "حداکثر پینگ باید بین ۱۰ تا ۲۰۰۰ میلی‌ثانیه باشد",
        "error_no_scan_results": "لطفاً ابتدا اسکن را اجرا کنید!",
        "error_speed_count": "تعداد آی‌پی باید بین ۱ تا ۵۰ باشد!",
        "error_no_region": "لطفاً کد منطقه را وارد کنید",
        "error_region_format": "کد منطقه باید سه حرف انگلیسی باشد (مثلاً FRA)",
        "dialog_save_title": "ذخیره فایل خروجی",
        "export_success": "لیست آی‌پی‌ها با موفقیت ذخیره شد:\n{fname}",
        "export_failed": "خطا در ذخیره فایل: {error}",
        "copy_btn": "کپی",
        "copied_status": "آی‌پی {ip} کپی شد",
        "unknown_region": "نامشخص",
        "empty_results": "هنوز نتیجه‌ای نیست؛ ابتدا یک اسکن اجرا کنید.",
        "card_speed": "سرعت {speed:.2f} MB/s",
        "card_speed_none": "سرعت: تست نشده",
        "card_ping": "پینگ {ping:.0f} ms",
        "card_region": "منطقه {region}",
        "log_start_scan": "در حال شروع اسکن IPv{version}...",
        "log_scanning": "در حال اسکن: {cur}/{total} ({ok} آی‌پی یافت شد)",
        "log_gen_ips": "در حال تولید آی‌پی‌های تصادفی از رنج‌های رسمی کلودفلر... (پورت: {port})",
        "log_gen_count": "تعداد {count} آی‌پی تولید شد.",
        "log_start_ping": "شروع تست پینگ روی {count} آی‌پی...",
        "log_user_cancel": "عملیات توسط کاربر متوقف شد؛ نتایج ناقص نمایش داده می‌شود.",
        "log_scan_err": "خطا در حین اسکن: {e}",
        "log_speed_err_no_ip": "آی‌پی برای تست سرعت یافت نشد.",
        "log_speed_region_start": "شروع تست سرعت منطقه: {region_code} (پورت: {current_port})",
        "log_speed_region_found": "تعداد {count} آی‌پی در این منطقه یافت شد.",
        "log_speed_region_not_found": "هیچ آی‌پی‌ای در منطقه {region_code} یافت نشد. کد منطقه را بررسی کنید یا اسکن جدیدی بگیرید.",
        "log_speed_full_start": "شروع تست سرعت کامل...",
        "log_speed_target_count": "تست سرعت بر روی {count} آی‌پی برتر انجام می‌شود.",
        "log_speed_testing_ip": "[{cur}/{total}] تست سرعت دانلود آی‌پی {ip}",
        "log_speed_fail_ip": "تست سرعت ناموفق برای {ip} (از لیست حذف شد)",
        "log_speed_ip_res": " نتیجه: {dl_speed} مگابایت/ثانیه",
        "log_speed_all_done": "تست سرعت پایان یافت.",
        "log_summary_no_ip": "\nآی‌پی معتبری یافت نشد.",
        "log_summary_title": "\n=========================\nآمار نهایی اسکن:",
        "log_summary_count": "آی‌پی‌های معتبر IPv{version}: {count} عدد",
        "log_summary_region_stats": "تفکیک منطقه‌ای:",
        "log_summary_region_item": "  {iata}: {cnt} آی‌پی",
        "log_summary_unknown": "  نامشخص: {cnt} آی‌پی",
        "log_summary_footer": "\nپورت بررسی شده: {port}\nمی‌توانید تست سرعت یا خروجی را شروع کنید.",
        "yes": "بله",
        "no": "خیر",
        "ok": "تأیید",
    },
    "en": {
        "title": "Cloudflare Advanced Scanner",
        "subtitle": "Find clean Cloudflare IPs · ping, region & speed",
        "btn_ipv4": "Scan IPv4",
        "btn_ipv6": "Scan IPv6",
        "btn_stop": "Stop",
        "btn_area": "Region Test",
        "btn_full": "Full Speed Test",
        "btn_export": "Export TXT",
        "placeholder_region": "e.g. FRA",
        "label_region": "Region code (IATA)",
        "label_speed_cnt": "Speed-test count",
        "label_port": "Port",
        "label_workers": "Threads",
        "label_latency": "Max ping",
        "label_lang": "Language",
        "label_version": "Version",
        "tab_btn_log": "Live Logs",
        "tab_btn_speed": "Clean IPs",
        "status_ready": "Ready to start",
        "status_speed": "{speed:.1f} IP/s",
        "status_test_progress": "Speed test: {cur} of {total}",
        "status_scanning": "Checking IPv{version} ranges…",
        "status_full_testing": "Measuring download speed…",
        "status_region_testing": "Testing {region} download speed…",
        "status_scan_finished": "Scan finished — {count} IPs found",
        "status_test_finished": "Speed test finished — {count} healthy IPs",
        "status_stopped": "Stopped by user",
        "status_no_ip": "No valid IPs found",
        "confirm_stop_msg": "Are you sure you want to stop the current task?",
        "confirm_close_msg": "A task is running. Close the app anyway?",
        "error_threads": "Threads must be between 1 and 300",
        "error_latency": "Max ping must be between 10 and 2000 ms",
        "error_no_scan_results": "Please run a scan first!",
        "error_speed_count": "Count must be between 1 and 50!",
        "error_no_region": "Please enter a region code",
        "error_region_format": "Region code must be three letters (e.g. FRA)",
        "dialog_save_title": "Save Export File",
        "export_success": "IP list saved successfully:\n{fname}",
        "export_failed": "Export failed: {error}",
        "copy_btn": "Copy",
        "copied_status": "IP {ip} copied to clipboard",
        "unknown_region": "Unknown",
        "empty_results": "No results yet — run a scan first.",
        "card_speed": "{speed:.2f} MB/s",
        "card_speed_none": "Speed: not tested",
        "card_ping": "Ping {ping:.0f} ms",
        "card_region": "Region {region}",
        "log_start_scan": "Starting IPv{version} scan...",
        "log_scanning": "Scanning: {cur}/{total} ({ok} active found)",
        "log_gen_ips": "Generating random IPs from official Cloudflare ranges... (Port: {port})",
        "log_gen_count": "Generated {count} IPs.",
        "log_start_ping": "Starting latency test for {count} IPs...",
        "log_user_cancel": "Stopped by user; partial results are shown.",
        "log_scan_err": "Scan error: {e}",
        "log_speed_err_no_ip": "No IPs found for speed testing.",
        "log_speed_region_start": "Starting regional speed test: {region_code} (Port: {current_port})",
        "log_speed_region_found": "Found {count} IPs in this region.",
        "log_speed_region_not_found": "No IPs found in region {region_code}. Check the code or run a new scan.",
        "log_speed_full_start": "Starting full speed test...",
        "log_speed_target_count": "Testing the top {count} IPs.",
        "log_speed_testing_ip": "[{cur}/{total}] Testing download for {ip}",
        "log_speed_fail_ip": "Speed test failed for {ip} (removed from list)",
        "log_speed_ip_res": " Result: {dl_speed} MB/s",
        "log_speed_all_done": "Speed test finished.",
        "log_summary_no_ip": "\nNo valid IPs found.",
        "log_summary_title": "\n=========================\nScan summary:",
        "log_summary_count": "Valid IPv{version} IPs: {count}",
        "log_summary_region_stats": "Regional breakdown:",
        "log_summary_region_item": "  {iata}: {cnt} IPs",
        "log_summary_unknown": "  Unknown: {cnt} IPs",
        "log_summary_footer": "\nScanned port: {port}\nYou can now run a speed test or export.",
        "yes": "Yes",
        "no": "No",
        "ok": "OK",
    },
}


def t(key, **kwargs):
    text = TRANSLATIONS.get(CURRENT_LANG, TRANSLATIONS["fa"]).get(key, key)
    return text.format(**kwargs) if kwargs else text


def resource_path(*parts) -> str:
    """Path to a bundled asset, from source or inside PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


_FONT_FAMILY = None


def register_fonts() -> Optional[str]:
    """Register every bundled Vazirmatn weight; return the family name."""
    global _FONT_FAMILY
    if _FONT_FAMILY is not None:
        return _FONT_FAMILY
    if QApplication.instance() is None:
        return None
    families = []
    for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Medium.ttf",
                 "Vazirmatn-SemiBold.ttf", "Vazirmatn-Bold.ttf"):
        path = resource_path("assets", "fonts", name)
        if os.path.exists(path):
            font_id = QFontDatabase.addApplicationFont(path)
            if font_id != -1:
                families.extend(QFontDatabase.applicationFontFamilies(font_id))
    _FONT_FAMILY = families[0] if families else "Segoe UI"
    return _FONT_FAMILY


# Official Cloudflare ranges: https://www.cloudflare.com/ips/
CF_IPV4_CIDRS = [
    "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22", "104.16.0.0/13",
    "104.24.0.0/14", "108.162.192.0/18", "131.0.72.0/22", "141.101.64.0/18",
    "162.158.0.0/15", "172.64.0.0/13", "173.245.48.0/20", "188.114.96.0/20",
    "190.93.240.0/20", "197.234.240.0/22", "198.41.128.0/17",
]
CF_IPV6_CIDRS = [
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32",
    "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32",
]
IPV6_SAMPLES_PER_RANGE = 50
PORT_OPTIONS = ["443", "2053", "2083", "2087", "2096", "8443"]
TEST_HOST = "speed.cloudflare.com"


# --------------------------------------------------------------------------
# Pure helpers (unit-tested)
# --------------------------------------------------------------------------
def parse_int_range(text, lo: int, hi: int) -> Optional[int]:
    """Parse an int and require lo <= value <= hi; None when invalid."""
    try:
        value = int(str(text).strip())
    except (TypeError, ValueError):
        return None
    return value if lo <= value <= hi else None


def is_valid_region_code(text) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]{3}", str(text or "").strip()))


def parse_trace_colo(text: str) -> Optional[str]:
    """Extract the colo/IATA code from a /cdn-cgi/trace response body."""
    for line in (text or "").strip().splitlines():
        if line.startswith("colo="):
            colo = line.split("=", 1)[1].strip().upper()
            if colo and colo != "UNKNOWN":
                return colo
    return None


def parse_http_response_head(data: bytes) -> Tuple[Optional[int], int]:
    """Return (status, header_length) for a raw HTTP response head.

    header_length is 0 while the header terminator has not arrived yet.
    """
    end = data.find(b"\r\n\r\n")
    if end == -1:
        return None, 0
    first_line = data[:end].split(b"\r\n", 1)[0].decode("latin-1", "replace")
    parts = first_line.split()
    status = None
    if len(parts) >= 2 and parts[1].isdigit():
        status = int(parts[1])
    return status, end + 4


def download_speed_mbps(body_bytes: int, elapsed_seconds: float) -> float:
    """MB/s (mebibytes per second) for the given body size and duration."""
    if body_bytes <= 0 or elapsed_seconds <= 0:
        return 0.0
    return round((body_bytes / 1024 / 1024) / elapsed_seconds, 2)


def finalize_speed_results(results: List[Dict]) -> List[Dict]:
    """Drop failed (zero-speed) entries; sort by speed, then ping."""
    healthy = [r for r in results if (r.get("download_speed") or 0) > 0]
    return sorted(healthy, key=lambda r: (-r["download_speed"],
                                          r.get("latency", float("inf"))))


def export_ip_list(speed_results: List[Dict], scan_results: List[Dict]) -> List[str]:
    """IPs to export: speed-tested list if present, else scan results."""
    source = speed_results if speed_results else scan_results
    return [r["ip"] for r in source if r.get("ip")]


def summarize_regions(results: List[Dict]) -> Tuple[Counter, int]:
    """(known region counts, unknown count) for a result list."""
    counts = Counter(r["iata_code"] for r in results if r.get("iata_code"))
    unknown = sum(1 for r in results if not r.get("iata_code"))
    return counts, unknown


# --------------------------------------------------------------------------
# Network probes
# --------------------------------------------------------------------------
def _unverified_tls_context() -> ssl.SSLContext:
    # We connect to a bare IP but present TEST_HOST as SNI/Host; the cert is
    # issued for the hostname, not the IP, so hostname verification cannot
    # pass. This is a reachability probe, not a trusted channel.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


async def get_iata_code_async(session: aiohttp.ClientSession, ip: str,
                              port: int = 443, timeout: float = 2.5) -> Optional[str]:
    """Region (colo) of an IP, over HTTPS on the user-selected port."""
    host = f"[{ip}]" if ":" in ip else ip
    url = f"https://{host}:{port}/cdn-cgi/trace"
    headers = {"User-Agent": "Mozilla/5.0", "Host": TEST_HOST}
    try:
        async with session.get(
            url, headers=headers, ssl=_unverified_tls_context(),
            timeout=aiohttp.ClientTimeout(total=timeout),
            allow_redirects=False,
        ) as resp:
            if resp.status == 200:
                return parse_trace_colo(await resp.text())
    except Exception:
        return None
    return None


async def async_tcp_ping(ip: str, port: int, timeout: float = 1.0) -> Optional[float]:
    try:
        start = time.monotonic()
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, port), timeout=timeout)
        latency = (time.monotonic() - start) * 1000
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return round(latency, 2)
    except Exception:
        return None


async def measure_tcp_latency(ip: str, port: int, ping_times: int = 2,
                              timeout: float = 1.0) -> Optional[float]:
    latencies = []
    for i in range(ping_times):
        lat = await async_tcp_ping(ip, port, timeout)
        if lat is not None:
            latencies.append(lat)
        if i < ping_times - 1:
            await asyncio.sleep(0.05)
    return min(latencies) if latencies else None


class CloudflareScanner:
    def __init__(self, cidrs, ip_version, log_callback=None,
                 progress_callback=None, port=443, max_workers=100,
                 latency_threshold=150):
        self.cidrs = cidrs
        self.ip_version = ip_version
        self.max_workers = max(1, min(max_workers, WORKERS_MAX))
        self.timeout = 1.0
        self.ping_times = 2
        self.running = True
        self.cancelled = False
        self.log_callback = log_callback
        self.progress_callback = progress_callback
        self.port = port
        self.latency_threshold = latency_threshold
        self._loop = None
        self._tasks = set()

    def generate_ips(self) -> List[str]:
        ip_list = []
        for cidr in self.cidrs:
            network = ipaddress.ip_network(cidr, strict=False)
            if self.ip_version == 4:
                for subnet in network.subnets(new_prefix=24):
                    hosts = list(subnet.hosts())
                    if hosts:
                        ip_list.append(str(random.choice(hosts)))
            else:
                lo = int(network.network_address) + 1
                hi = int(network.broadcast_address) - 1
                for _ in range(IPV6_SAMPLES_PER_RANGE):
                    ip_list.append(str(ipaddress.IPv6Address(random.randint(lo, hi))))
        ip_list = list(dict.fromkeys(ip_list))  # de-duplicate, keep order
        random.shuffle(ip_list)  # no CIDR is favoured if stopped early
        return ip_list

    async def test_single_ip(self, session, ip):
        if not self.running:
            return None
        latency = await measure_tcp_latency(ip, self.port, self.ping_times, self.timeout)
        if latency is None or latency >= self.latency_threshold:
            return None
        iata = None
        if self.running:
            iata = await get_iata_code_async(session, ip, self.port)
        # Keep the IP even when the region lookup failed: it is reachable on
        # the selected port, just labelled "unknown" in the UI.
        return {"ip": ip, "latency": latency, "iata_code": iata,
                "success": True, "ip_version": self.ip_version, "port": self.port}

    async def batch_test_ips(self, ip_list):
        self._loop = asyncio.get_running_loop()
        semaphore = asyncio.Semaphore(self.max_workers)
        family = socket.AF_INET6 if self.ip_version == 6 else socket.AF_INET
        connector = aiohttp.TCPConnector(
            limit=self.max_workers, force_close=True,
            enable_cleanup_closed=True, family=family)
        successful = []
        start_time = time.monotonic()
        async with aiohttp.ClientSession(connector=connector) as session:
            async def _test(ip):
                async with semaphore:
                    return await self.test_single_ip(session, ip)

            tasks = [asyncio.create_task(_test(ip)) for ip in ip_list]
            self._tasks = set(tasks)
            total = len(tasks)
            completed = 0
            try:
                for fut in asyncio.as_completed(tasks):
                    if not self.running:
                        break
                    try:
                        result = await fut
                    except asyncio.CancelledError:
                        break
                    completed += 1
                    if result:
                        successful.append(result)
                    if completed % 5 == 0 or completed == total:
                        elapsed = time.monotonic() - start_time
                        speed = completed / elapsed if elapsed > 0 else 0
                        if self.progress_callback:
                            self.progress_callback(completed, total,
                                                   len(successful), speed)
            finally:
                pending = [task for task in tasks if not task.done()]
                for task in pending:
                    task.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                self._tasks = set()
        return successful

    async def run_scan_async(self):
        if self.log_callback:
            self.log_callback(t("log_gen_ips", port=self.port))
        ip_list = self.generate_ips()
        if not ip_list:
            raise RuntimeError(t("log_summary_no_ip").strip())
        if self.log_callback:
            self.log_callback(t("log_gen_count", count=len(ip_list)))
            self.log_callback(t("log_start_ping", count=len(ip_list)))
        return await self.batch_test_ips(ip_list)

    def stop(self):
        """Really stop: flag off + cancel in-flight tasks (thread-safe)."""
        self.running = False
        self.cancelled = True
        loop, tasks = self._loop, list(self._tasks)
        if loop is not None and tasks:
            def _cancel_all():
                for task in tasks:
                    task.cancel()
            try:
                loop.call_soon_threadsafe(_cancel_all)
            except RuntimeError:
                pass


class ScanWorker(QThread):
    progress_update = Signal(int, int, int, float)
    status_message = Signal(str)
    scan_completed = Signal(list, bool)   # results, cancelled
    scan_failed = Signal(str)

    def __init__(self, ip_version, port=443, max_workers=150, latency_threshold=220):
        super().__init__()
        self.ip_version = ip_version
        self.port = port
        self.max_workers = max_workers
        self.latency_threshold = latency_threshold
        self.scanner = None

    def run(self):
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        cidrs = CF_IPV4_CIDRS if self.ip_version == 4 else CF_IPV6_CIDRS
        self.scanner = CloudflareScanner(
            cidrs=cidrs, ip_version=self.ip_version,
            log_callback=lambda msg: self.status_message.emit(msg),
            progress_callback=lambda c, tot, ok, sp: self.progress_update.emit(c, tot, ok, sp),
            port=self.port, max_workers=self.max_workers,
            latency_threshold=self.latency_threshold)
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            results = loop.run_until_complete(self.scanner.run_scan_async())
            results.sort(key=lambda r: r.get("latency", float("inf")))
            self.scan_completed.emit(results, self.scanner.cancelled)
        except Exception as exc:  # surfaced in the UI, never swallowed
            self.scan_failed.emit(str(exc) or exc.__class__.__name__)
        finally:
            loop.close()

    def stop(self):
        if self.scanner:
            self.scanner.stop()


class SpeedTestWorker(QThread):
    progress_update = Signal(int, int)
    status_message = Signal(str)
    speed_test_completed = Signal(list, bool)  # healthy results, cancelled

    def __init__(self, results, region_code=None, max_test_count=10, current_port=443):
        super().__init__()
        self.results = list(results)
        self.region_code = region_code.upper() if region_code else None
        self.max_test_count = max_test_count
        self.download_time_limit = 3.0
        self.running = True
        self.current_port = current_port

    def download_speed(self, ip: str, port: int) -> float:
        """Single-connection download speed in MB/s.

        The timer covers connect + TLS + transfer, only body bytes count,
        the HTTP status must be 200, and bytes received before a timeout
        still count. HTTP/1.0 avoids chunked framing in the byte count.
        """
        ctx = _unverified_tls_context()
        request = (
            f"GET /__down?bytes=20000000 HTTP/1.0\r\nHost: {TEST_HOST}\r\n"
            "User-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n"
        ).encode()
        start = time.monotonic()
        deadline = start + self.download_time_limit
        body = 0
        sock = None
        try:
            sock = socket.create_connection((ip, port), timeout=3)
            sock.settimeout(0.4)
            tls = ctx.wrap_socket(sock, server_hostname=TEST_HOST)
            sock = tls
            tls.sendall(request)
            buffer = b""
            head_done = False
            while self.running and time.monotonic() < deadline:
                try:
                    chunk = tls.recv(65536)
                except (socket.timeout, TimeoutError):
                    continue
                if not chunk:
                    break
                if not head_done:
                    buffer += chunk
                    status, head_len = parse_http_response_head(buffer)
                    if head_len == 0:
                        if len(buffer) > 65536:
                            return 0.0
                        continue
                    if status != 200:
                        return 0.0
                    body += len(buffer) - head_len
                    buffer = b""
                    head_done = True
                else:
                    body += len(chunk)
            if not head_done:
                return 0.0
            return download_speed_mbps(body, time.monotonic() - start)
        except Exception:
            # Keep whatever body bytes already arrived instead of zeroing.
            if body > 0:
                return download_speed_mbps(body, time.monotonic() - start)
            return 0.0
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

    def run(self):
        if not self.results:
            self.status_message.emit(t("log_speed_err_no_ip"))
            self.speed_test_completed.emit([], False)
            return
        if self.region_code:
            self.status_message.emit(t(
                "log_speed_region_start", region_code=self.region_code,
                current_port=self.current_port))
            filtered = [r for r in self.results
                        if (r.get("iata_code") or "").upper() == self.region_code]
            self.status_message.emit(t("log_speed_region_found", count=len(filtered)))
            if not filtered:
                self.status_message.emit(t(
                    "log_speed_region_not_found", region_code=self.region_code))
                self.speed_test_completed.emit([], False)
                return
        else:
            self.status_message.emit(t("log_speed_full_start"))
            filtered = list(self.results)
        filtered.sort(key=lambda r: r.get("latency", float("inf")))
        targets = filtered[:min(self.max_test_count, len(filtered))]
        self.status_message.emit(t("log_speed_target_count", count=len(targets)))
        speed_results = []
        for i, info in enumerate(targets, 1):
            if not self.running:
                break
            ip = info["ip"]
            self.progress_update.emit(i, len(targets))
            self.status_message.emit(t("log_speed_testing_ip", cur=i,
                                       total=len(targets), ip=ip))
            dl_speed = self.download_speed(ip, self.current_port)
            if dl_speed > 0:
                self.status_message.emit(t("log_speed_ip_res", dl_speed=dl_speed))
            else:
                self.status_message.emit(t("log_speed_fail_ip", ip=ip))
            speed_results.append({
                "ip": ip, "download_speed": dl_speed,
                "latency": info.get("latency"),
                "iata_code": info.get("iata_code"),
                "port": self.current_port,
            })
        cancelled = not self.running
        if cancelled:
            self.status_message.emit(t("log_user_cancel"))
        else:
            self.status_message.emit(t("log_speed_all_done"))
        self.speed_test_completed.emit(finalize_speed_results(speed_results), cancelled)

    def stop(self):
        self.running = False


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------
GLOBAL_STYLE = """
    QWidget { background-color: #101318; color: #E6EBF2;
              font-family: 'Vazirmatn', 'Segoe UI', sans-serif; font-size: 13px; }
    QLabel { color: #A8B3C7; background: transparent; }
    QLabel#title { color: #F5F7FA; font-size: 19px; font-weight: 700; }
    QLabel#subtitle { color: #8B96A9; font-size: 12px; }
    QLabel#fieldLabel { color: #A8B3C7; font-size: 12px; font-weight: 600; }
    QLabel#status { color: #F5F7FA; font-weight: 600; }
    QLabel#rate { color: #F6821F; font-weight: 600; }
    QFrame#card { background-color: #171C24; border: 1px solid #232B38;
                  border-radius: 14px; }
    QFrame#resultCard { background-color: #171C24; border: 1px solid #232B38;
                        border-radius: 12px; }
    QLabel#rank { color: #F6821F; font-weight: 700; font-size: 14px; }
    QLabel#ip { color: #F5F7FA; font-size: 14px; font-weight: 600; }
    QLineEdit, QSpinBox, QComboBox {
        background-color: #10141B; border: 1px solid #2A3444; border-radius: 9px;
        padding: 6px 10px; color: #F5F7FA; min-height: 22px; }
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border: 1px solid #F6821F; }
    QComboBox QAbstractItemView { background-color: #171C24; color: #F5F7FA;
        selection-background-color: #2A3444; border: 1px solid #2A3444; }
    QPushButton { background-color: #1E2633; color: #E6EBF2; border: 1px solid #2A3444;
                  border-radius: 10px; padding: 8px 6px; font-weight: 600; }
    QPushButton:hover { background-color: #273244; }
    QPushButton:disabled { background-color: #141922; color: #5B6779;
                           border: 1px solid #1E2633; }
    QPushButton#primary { background-color: #F6821F; color: #16100A; border: none; }
    QPushButton#primary:hover { background-color: #FF9435; }
    QPushButton#primary:disabled { background-color: #3A2A1A; color: #8B96A9; }
    QPushButton#danger { background-color: transparent; color: #F87171;
                         border: 1px solid #5B2A2A; }
    QPushButton#danger:hover { background-color: #2A1717; }
    QPushButton#danger:disabled { color: #5B6779; border: 1px solid #1E2633;
                                  background-color: transparent; }
    QPushButton#copy { padding: 5px 14px; border-radius: 8px; }
    QProgressBar { background-color: #141922; border: 1px solid #232B38;
                   border-radius: 5px; }
    QProgressBar::chunk { background-color: #F6821F; border-radius: 4px; }
    QTextEdit { background-color: #12161E; border: 1px solid #232B38;
                border-radius: 12px; color: #B9C6D8; padding: 10px; }
    QScrollArea { border: none; background: transparent; }
    QScrollBar:vertical { background: transparent; width: 9px; margin: 2px; }
    QScrollBar::handle:vertical { background: #2A3444; border-radius: 4px;
                                  min-height: 28px; }
    QScrollBar::handle:vertical:hover { background: #3A4659; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


class CustomDialog(QDialog):
    def __init__(self, message, buttons=QDialogButtonBox.Ok, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)
        self.setStyleSheet(
            "QDialog { background-color: #171C24; border: 1px solid #2A3444;"
            " border-radius: 14px; }"
            "QLabel { color: #E6EBF2; font-size: 13px; background: transparent; }"
            "QPushButton { background-color: #1E2633; color: #E6EBF2;"
            " border: 1px solid #2A3444; border-radius: 8px; padding: 7px 20px;"
            " font-weight: 600; min-width: 64px; }"
            "QPushButton:hover { background-color: #273244; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(16)
        label = QLabel(message)
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
        layout.addWidget(label)
        bbox = QDialogButtonBox(buttons)
        bbox.setCenterButtons(True)
        yes = bbox.button(QDialogButtonBox.Yes)
        no = bbox.button(QDialogButtonBox.No)
        ok = bbox.button(QDialogButtonBox.Ok)
        if yes:
            yes.setText(t("yes"))
        if no:
            no.setText(t("no"))
        if ok:
            ok.setText(t("ok"))
        bbox.accepted.connect(self.accept)
        bbox.rejected.connect(self.reject)
        layout.addWidget(bbox)
        # Size to the content (long export paths wrap instead of truncating).
        self.setMinimumWidth(320)
        self.setMaximumWidth(560)
        self.adjustSize()

    @staticmethod
    def warning(parent, msg):
        CustomDialog(msg, QDialogButtonBox.Ok, parent).exec()

    @staticmethod
    def question(parent, msg):
        return CustomDialog(
            msg, QDialogButtonBox.Yes | QDialogButtonBox.No, parent
        ).exec() == QDialog.Accepted


class CloudflareScanUI(QWidget):
    def __init__(self):
        super().__init__()
        register_fonts()
        self.setStyleSheet(GLOBAL_STYLE)
        icon_path = resource_path("assets", "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.setMinimumSize(400, 560)
        self.resize(480, 800)
        self._fit_to_screen()

        self.active_worker = None
        self.busy_kind = None
        self.scan_results = []
        self.speed_results = []
        self.current_scan_port = 443
        self.current_scan_version = 4
        self._displayed = []
        self.init_ui()

    def _fit_to_screen(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        width = min(self.width(), max(400, available.width() - 24))
        height = min(self.height(), max(560, available.height() - 24))
        self.resize(width, height)
        self.move(available.x() + max(0, (available.width() - width) // 2),
                  available.y() + max(0, (available.height() - height) // 2))

    # -- construction ------------------------------------------------------
    def _button(self, object_name=""):
        btn = QPushButton()
        if object_name:
            btn.setObjectName(object_name)
        btn.setMinimumHeight(40)
        btn.setMinimumWidth(0)
        btn.setCursor(Qt.PointingHandCursor)
        return btn

    def _field(self, label_key, widget):
        cell = QWidget()
        cell.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        label = QLabel()
        label.setObjectName("fieldLabel")
        label.setWordWrap(True)
        layout.addWidget(label)
        layout.addWidget(widget)
        return cell, label

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setMinimumWidth(368)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        main = QVBoxLayout(content)
        main.setContentsMargins(18, 18, 18, 18)
        main.setSpacing(12)

        # Header: icon + title/subtitle + language
        header = QHBoxLayout()
        header.setSpacing(12)
        icon_label = QLabel()
        icon_path = resource_path("assets", "icon.png")
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path)
            icon_label.setPixmap(pixmap.scaled(
                48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        icon_label.setFixedSize(48, 48)
        header.addWidget(icon_label)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.title_label = QLabel(
            '<span style="color:#F6821F;">CLOUDFLARE</span> '
            '<span style="color:#F5F7FA;">SCANNER</span>')
        self.title_label.setObjectName("title")
        self.title_label.setMinimumWidth(0)
        self.title_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("subtitle")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setMinimumWidth(0)
        self.subtitle_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        titles.addWidget(self.title_label)
        titles.addWidget(self.subtitle_label)
        header.addLayout(titles, 1)
        self.combo_lang = QComboBox()
        self.combo_lang.addItems(["فارسی", "English"])
        self.combo_lang.setMinimumWidth(96)
        self.combo_lang.currentIndexChanged.connect(self.switch_language)
        header.addWidget(self.combo_lang, 0, Qt.AlignTop)
        main.addLayout(header)

        # Actions card
        actions = QFrame()
        actions.setObjectName("card")
        actions_layout = QVBoxLayout(actions)
        actions_layout.setContentsMargins(14, 14, 14, 14)
        actions_layout.setSpacing(10)
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        self.btn_ipv4 = self._button("primary")
        self.btn_ipv4.clicked.connect(lambda: self.start_scan(4))
        self.btn_ipv6 = self._button()
        self.btn_ipv6.clicked.connect(lambda: self.start_scan(6))
        self.btn_stop = self._button("danger")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.confirm_stop)
        row1.addWidget(self.btn_ipv4, 2)
        row1.addWidget(self.btn_ipv6, 2)
        row1.addWidget(self.btn_stop, 1)
        row2 = QHBoxLayout()
        row2.setSpacing(10)
        self.btn_area = self._button()
        self.btn_area.setEnabled(False)
        self.btn_area.clicked.connect(self.start_region_speed)
        self.btn_full = self._button()
        self.btn_full.setEnabled(False)
        self.btn_full.clicked.connect(self.start_full_speed)
        self.btn_export = self._button()
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self.export_results)
        row2.addWidget(self.btn_area, 1)
        row2.addWidget(self.btn_full, 1)
        row2.addWidget(self.btn_export, 1)
        actions_layout.addLayout(row1)
        actions_layout.addLayout(row2)
        main.addWidget(actions)

        # Settings card
        settings = QFrame()
        settings.setObjectName("card")
        grid = QGridLayout(settings)
        grid.setContentsMargins(14, 14, 14, 14)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)

        self.input_region = QLineEdit()
        self.input_region.setMaxLength(3)
        self.input_region.setAlignment(Qt.AlignCenter)
        self.input_region.textChanged.connect(self.auto_uppercase)
        self.spin_speed_count = QSpinBox()
        self.spin_speed_count.setButtonSymbols(QAbstractSpinBox.PlusMinus)
        self.spin_speed_count.setRange(SPEED_COUNT_MIN, SPEED_COUNT_MAX)
        self.spin_speed_count.setValue(10)
        self.combo_port = QComboBox()
        self.combo_port.addItems(PORT_OPTIONS)
        self.spin_workers = QSpinBox()
        self.spin_workers.setButtonSymbols(QAbstractSpinBox.PlusMinus)
        self.spin_workers.setRange(WORKERS_MIN, WORKERS_MAX)
        self.spin_workers.setValue(150)
        self.spin_latency = QSpinBox()
        self.spin_latency.setButtonSymbols(QAbstractSpinBox.PlusMinus)
        self.spin_latency.setRange(LATENCY_MIN, LATENCY_MAX)
        self.spin_latency.setValue(220)
        self.spin_latency.setSuffix(" ms")

        fields = [
            ("label_region", self.input_region),
            ("label_speed_cnt", self.spin_speed_count),
            ("label_port", self.combo_port),
            ("label_workers", self.spin_workers),
            ("label_latency", self.spin_latency),
        ]
        self._field_labels = {}
        for index, (key, widget) in enumerate(fields):
            cell, label = self._field(key, widget)
            self._field_labels[key] = label
            grid.addWidget(cell, index // 3, index % 3)
        version_value = QLabel(f"v{__version__}")
        version_value.setAlignment(Qt.AlignCenter)
        version_value.setStyleSheet(
            "background-color: #10141B; border: 1px solid #2A3444;"
            " border-radius: 9px; padding: 6px 10px; color: #8B96A9;"
            " min-height: 22px;")
        cell, label = self._field("label_version", version_value)
        self._field_labels["label_version"] = label
        grid.addWidget(cell, 1, 2)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        main.addWidget(settings)

        # Status + progress
        status_row = QHBoxLayout()
        self.status_label = QLabel()
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)
        self.speed_label = QLabel("")
        self.speed_label.setObjectName("rate")
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.speed_label)
        main.addLayout(status_row)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        main.addWidget(self.progress_bar)

        # Segmented tabs
        tab_row = QHBoxLayout()
        tab_row.setSpacing(8)
        self.tab_btn_log = QPushButton()
        self.tab_btn_log.setMinimumHeight(36)
        self.tab_btn_log.setCursor(Qt.PointingHandCursor)
        self.tab_btn_log.clicked.connect(lambda: self.switch_tab(0))
        self.tab_btn_speed = QPushButton()
        self.tab_btn_speed.setMinimumHeight(36)
        self.tab_btn_speed.setCursor(Qt.PointingHandCursor)
        self.tab_btn_speed.clicked.connect(lambda: self.switch_tab(1))
        tab_row.addWidget(self.tab_btn_log, 1)
        tab_row.addWidget(self.tab_btn_speed, 1)
        main.addLayout(tab_row)

        self.stacked = QStackedWidget()
        self.stacked.setMinimumHeight(252)
        self.status_display = QTextEdit()
        self.status_display.setReadOnly(True)
        self.stacked.addWidget(self.status_display)

        self.speed_scroll = QScrollArea()
        self.speed_scroll.setWidgetResizable(True)
        self.speed_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.speed_container = QWidget()
        self.speed_layout = QVBoxLayout(self.speed_container)
        self.speed_layout.setContentsMargins(2, 2, 2, 2)
        self.speed_layout.setSpacing(8)
        self.speed_layout.addStretch()
        self.speed_scroll.setWidget(self.speed_container)
        self.stacked.addWidget(self.speed_scroll)
        main.addWidget(self.stacked, 1)

        self.switch_tab(0)
        self.switch_language(0)
        self._render_results([])

    # -- language / tabs ---------------------------------------------------
    def switch_language(self, index):
        global CURRENT_LANG
        CURRENT_LANG = "fa" if index == 0 else "en"
        self.setLayoutDirection(Qt.RightToLeft if index == 0 else Qt.LeftToRight)
        self.update_ui_texts()
        self._render_results(self._displayed)

    def update_ui_texts(self):
        self.setWindowTitle(f"{t('title')}  ·  v{__version__}")
        self.subtitle_label.setText(t("subtitle"))
        self.btn_ipv4.setText(t("btn_ipv4"))
        self.btn_ipv6.setText(t("btn_ipv6"))
        self.btn_stop.setText(t("btn_stop"))
        self.btn_area.setText(t("btn_area"))
        self.btn_full.setText(t("btn_full"))
        self.btn_export.setText(t("btn_export"))
        self.input_region.setPlaceholderText(t("placeholder_region"))
        for key, label in self._field_labels.items():
            label.setText(t(key))
        self.tab_btn_log.setText(t("tab_btn_log"))
        self.tab_btn_speed.setText(t("tab_btn_speed"))
        if self.busy_kind is None:
            self.status_label.setText(t("status_ready"))

    def switch_tab(self, idx):
        self.stacked.setCurrentIndex(idx)
        active = ("background-color: #F6821F; color: #16100A; border: none;"
                  " border-radius: 9px; font-weight: 700;")
        inactive = ("background-color: #171C24; color: #A8B3C7;"
                    " border: 1px solid #232B38; border-radius: 9px;"
                    " font-weight: 600;")
        self.tab_btn_log.setStyleSheet(active if idx == 0 else inactive)
        self.tab_btn_speed.setStyleSheet(active if idx == 1 else inactive)

    def auto_uppercase(self, text):
        upper = text.upper()
        if text != upper:
            cursor = self.input_region.cursorPosition()
            self.input_region.setText(upper)
            self.input_region.setCursorPosition(cursor)

    # -- state -------------------------------------------------------------
    @property
    def busy(self):
        return self.busy_kind is not None

    def update_ui_state(self):
        busy = self.busy
        self.btn_stop.setEnabled(busy)
        self.btn_ipv4.setEnabled(not busy)
        self.btn_ipv6.setEnabled(not busy)
        self.btn_full.setEnabled(not busy and bool(self.scan_results))
        self.btn_area.setEnabled(not busy and bool(self.scan_results))
        self.btn_export.setEnabled(
            not busy and bool(export_ip_list(self.speed_results, self.scan_results)))
        for widget in (self.input_region, self.spin_speed_count, self.combo_port,
                       self.spin_workers, self.spin_latency, self.combo_lang):
            widget.setEnabled(not busy)

    def _set_busy(self, kind, worker):
        self.busy_kind = kind
        self.active_worker = worker
        self.update_ui_state()

    def _clear_busy(self):
        self.busy_kind = None
        self.active_worker = None
        self.speed_label.setText("")
        self.update_ui_state()

    # -- actions -----------------------------------------------------------
    def confirm_stop(self):
        if CustomDialog.question(self, t("confirm_stop_msg")):
            self.stop_all()

    def stop_all(self):
        if self.active_worker is not None:
            self.active_worker.stop()

    def start_scan(self, version):
        if self.busy:
            return
        workers = parse_int_range(self.spin_workers.value(), WORKERS_MIN, WORKERS_MAX)
        latency = parse_int_range(self.spin_latency.value(), LATENCY_MIN, LATENCY_MAX)
        if workers is None:
            CustomDialog.warning(self, t("error_threads"))
            return
        if latency is None:
            CustomDialog.warning(self, t("error_latency"))
            return
        # No stale results may survive into the new scan.
        self.scan_results = []
        self.speed_results = []
        self._render_results([])
        self.status_display.clear()
        self.progress_bar.setValue(0)
        self.current_scan_port = int(self.combo_port.currentText())
        self.current_scan_version = version
        self.status_label.setText(t("status_scanning", version=version))
        self.switch_tab(0)
        worker = ScanWorker(version, port=self.current_scan_port,
                            max_workers=workers, latency_threshold=latency)
        worker.progress_update.connect(self.update_progress)
        worker.status_message.connect(self.update_status)
        worker.scan_completed.connect(self.scan_finished)
        worker.scan_failed.connect(self.scan_failed)
        worker.finished.connect(self._clear_busy)
        self._set_busy("scan", worker)
        worker.start()

    def scan_finished(self, results, cancelled):
        self.scan_results = results
        self.speed_results = []
        self._render_results(results)
        self.progress_bar.setValue(100)
        if cancelled:
            self.update_status(t("log_user_cancel"))
            self.status_label.setText(t("status_stopped"))
        elif results:
            self.status_label.setText(t("status_scan_finished", count=len(results)))
        else:
            self.status_label.setText(t("status_no_ip"))
        self._log_summary(results)
        if results:
            self.switch_tab(1)
        self.update_ui_state()

    def scan_failed(self, message):
        self.update_status(t("log_scan_err", e=message))
        self.status_label.setText(t("log_scan_err", e=message))
        self.progress_bar.setValue(0)
        self.update_ui_state()

    def _log_summary(self, results):
        if not results:
            self.update_status(t("log_summary_no_ip"))
            return
        lines = [t("log_summary_title"),
                 t("log_summary_count", version=self.current_scan_version,
                   count=len(results)),
                 t("log_summary_region_stats")]
        counts, unknown = summarize_regions(results)
        for iata, cnt in counts.most_common():
            lines.append(t("log_summary_region_item", iata=iata, cnt=cnt))
        if unknown:
            lines.append(t("log_summary_unknown", cnt=unknown))
        if not counts and not unknown:
            lines.append(t("log_summary_no_ip").strip())
        lines.append(t("log_summary_footer", port=self.current_scan_port))
        self.update_status("\n".join(lines))

    def start_full_speed(self):
        self.run_speed_test(None)

    def start_region_speed(self):
        region = self.input_region.text().strip().upper()
        if not region:
            CustomDialog.warning(self, t("error_no_region"))
            return
        if not is_valid_region_code(region):
            CustomDialog.warning(self, t("error_region_format"))
            return
        self.run_speed_test(region)

    def run_speed_test(self, region):
        if self.busy:
            return
        if not self.scan_results:
            CustomDialog.warning(self, t("error_no_scan_results"))
            return
        count = parse_int_range(self.spin_speed_count.value(),
                                SPEED_COUNT_MIN, SPEED_COUNT_MAX)
        if count is None:
            CustomDialog.warning(self, t("error_speed_count"))
            return
        self.speed_results = []          # never export the previous test
        self._render_results([])
        self.progress_bar.setValue(0)
        self.status_label.setText(
            t("status_region_testing", region=region) if region
            else t("status_full_testing"))
        self.switch_tab(0)
        worker = SpeedTestWorker(self.scan_results, region_code=region,
                                 max_test_count=count,
                                 current_port=self.current_scan_port)
        worker.progress_update.connect(self.update_speed_progress)
        worker.status_message.connect(self.update_status)
        worker.speed_test_completed.connect(self.speed_test_finished)
        worker.finished.connect(self._clear_busy)
        self._set_busy("speed", worker)
        worker.start()

    def speed_test_finished(self, results, cancelled):
        self.speed_results = results
        self.progress_bar.setValue(100)
        if results:
            self._render_results(results)
            self.switch_tab(1)
            self.status_label.setText(
                t("status_stopped") if cancelled
                else t("status_test_finished", count=len(results)))
        else:
            # Fall back to the scan list so export stays honest and usable.
            self._render_results(self.scan_results)
            self.status_label.setText(
                t("status_stopped") if cancelled else t("status_no_ip"))
        self.update_ui_state()

    def export_results(self):
        ips = export_ip_list(self.speed_results, self.scan_results)
        if not ips:
            CustomDialog.warning(self, t("error_no_scan_results"))
            return
        default_name = f"clean_ips_{datetime.now().strftime('%Y%m%d')}.txt"
        fname, _ = QFileDialog.getSaveFileName(
            self, t("dialog_save_title"), default_name, "Text Files (*.txt)")
        if not fname:
            return
        if not fname.lower().endswith(".txt"):
            fname += ".txt"
        try:
            with open(fname, "w", encoding="utf-8") as handle:
                handle.write("\n".join(ips) + "\n")
            CustomDialog.warning(self, t("export_success", fname=fname))
        except Exception as exc:
            self.update_status(t("export_failed", error=str(exc)))
            CustomDialog.warning(self, t("export_failed", error=str(exc)))

    # -- rendering ---------------------------------------------------------
    def _render_results(self, results):
        self._displayed = list(results)
        while self.speed_layout.count() > 1:
            item = self.speed_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        if not results:
            empty = QLabel(t("empty_results"))
            empty.setAlignment(Qt.AlignCenter)
            empty.setWordWrap(True)
            empty.setMinimumHeight(80)
            self.speed_layout.insertWidget(0, empty)
            return
        for index, result in enumerate(results, 1):
            self.speed_layout.insertWidget(
                self.speed_layout.count() - 1, self._result_card(index, result))

    def _result_card(self, index, result):
        card = QFrame()
        card.setObjectName("resultCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        rank = QLabel(f"#{index}")
        rank.setObjectName("rank")
        ip_label = QLabel(result["ip"])
        ip_label.setObjectName("ip")
        ip_label.setLayoutDirection(Qt.LeftToRight)
        ip_label.setWordWrap(True)
        # A long IPv6 literal has no spaces to wrap at; never let it force
        # the card wider than the window.
        ip_label.setMinimumWidth(0)
        ip_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        ip_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        copy_btn = QPushButton(t("copy_btn"))
        copy_btn.setObjectName("copy")
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.clicked.connect(lambda _=False, ip=result["ip"]: self.copy_ip(ip))
        top.addWidget(rank)
        top.addWidget(ip_label, 1)
        top.addWidget(copy_btn)
        layout.addLayout(top)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        speed = result.get("download_speed")
        speed_chip = QLabel(
            t("card_speed", speed=speed) if speed else t("card_speed_none"))
        speed_chip.setStyleSheet(
            "background-color: #2A1E12; color: #FB923C; border-radius: 8px;"
            " padding: 3px 9px; font-weight: 700;" if speed else
            "background-color: #1E2633; color: #A8B3C7; border-radius: 8px;"
            " padding: 3px 9px;")
        chips.addWidget(speed_chip)
        if result.get("latency") is not None:
            ping_chip = QLabel(t("card_ping", ping=result["latency"]))
            ping_chip.setStyleSheet(
                "background-color: #1E2633; color: #C7D2E0; border-radius: 8px;"
                " padding: 3px 9px;")
            chips.addWidget(ping_chip)
        region_chip = QLabel(t(
            "card_region", region=result.get("iata_code") or t("unknown_region")))
        region_chip.setStyleSheet(
            "background-color: #1E2633; color: #C7D2E0; border-radius: 8px;"
            " padding: 3px 9px;")
        chips.addWidget(region_chip)
        chips.addStretch()
        layout.addLayout(chips)
        return card

    # -- progress / misc ---------------------------------------------------
    def update_progress(self, cur, total, ok, speed):
        if total:
            self.progress_bar.setValue(int(cur / total * 100))
        self.status_label.setText(t("log_scanning", cur=cur, total=total, ok=ok))
        self.speed_label.setText(t("status_speed", speed=speed))

    def update_speed_progress(self, cur, total):
        if total:
            self.progress_bar.setValue(int(cur / total * 100))
        self.status_label.setText(t("status_test_progress", cur=cur, total=total))

    def update_status(self, msg):
        self.status_display.append(msg)

    def copy_ip(self, ip):
        QApplication.clipboard().setText(ip)
        self.status_label.setText(t("copied_status", ip=ip))
        QTimer.singleShot(
            2000, lambda: self.status_label.setText(
                t("status_ready") if not self.busy else self.status_label.text()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        size = 19 if event.size().width() >= 450 else 15
        self.title_label.setStyleSheet(
            f"color: #F5F7FA; font-size: {size}px; font-weight: 700;"
            " background: transparent;")

    def closeEvent(self, event):
        if self.busy:
            if not CustomDialog.question(self, t("confirm_close_msg")):
                event.ignore()
                return
            self.stop_all()
            if self.active_worker is not None:
                # Cancellation is prompt; never destroy a running QThread.
                if not self.active_worker.wait(5000):
                    event.ignore()
                    return
        event.accept()


def main():
    app = QApplication(sys.argv)
    family = register_fonts()
    if family:
        app.setFont(QFont(family, 10))
    icon_path = resource_path("assets", "icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    window = CloudflareScanUI()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
