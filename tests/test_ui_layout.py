"""Layout guards: nothing clipped at default / smaller / larger-font sizes."""
import pytest
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QPushButton

import main

DEMO_RESULTS = [
    {"ip": "104.16.23.45", "download_speed": 18.42, "latency": 42.0,
     "iata_code": "FRA"},
    {"ip": "2606:4700:4700:0:0:0:0:1111", "download_speed": 9.10,
     "latency": 87.0, "iata_code": None},
]


@pytest.fixture()
def window(qapp):
    win = main.CloudflareScanUI()
    win.show()
    qapp.processEvents()
    yield win
    win.close()
    qapp.processEvents()


def _assert_buttons_fit(win):
    for btn in win.findChildren(QPushButton):
        if not btn.isVisible() or not btn.text():
            continue
        needed = btn.fontMetrics().horizontalAdvance(btn.text()) + 16  # 6px padding x2 + borders
        assert btn.width() >= needed, (
            f"button {btn.text()!r} clipped: {btn.width()} < {needed}")


def _assert_cards_inside(win):
    container = win.speed_container
    for i in range(win.speed_layout.count()):
        widget = win.speed_layout.itemAt(i).widget()
        if widget is None:
            continue
        assert widget.x() >= 0
        assert widget.x() + widget.width() <= container.width() + 1


@pytest.mark.parametrize("width,height", [(480, 800), (400, 560), (440, 640)])
def test_layout_at_sizes(window, qapp, width, height):
    window.resize(width, height)
    window._render_results(DEMO_RESULTS)
    window.switch_tab(1)
    qapp.processEvents()
    _assert_buttons_fit(window)
    _assert_cards_inside(window)


def test_layout_with_larger_font(window, qapp):
    # ~125% scaling equivalent: bigger application font, smaller window.
    original = qapp.font()
    bigger = QFont(original)
    bigger.setPointSizeF(original.pointSizeF() * 1.25)
    qapp.setFont(bigger)
    try:
        window.resize(400, 560)
        window._render_results(DEMO_RESULTS)
        window.switch_tab(1)
        qapp.processEvents()
        _assert_buttons_fit(window)
        _assert_cards_inside(window)
    finally:
        qapp.setFont(original)


def test_english_layout(window, qapp):
    window.combo_lang.setCurrentIndex(1)
    window.resize(400, 560)
    window._render_results(DEMO_RESULTS)
    window.switch_tab(1)
    qapp.processEvents()
    _assert_buttons_fit(window)
    _assert_cards_inside(window)


def test_spin_ranges_match_validation_bounds(window):
    assert (window.spin_workers.minimum(), window.spin_workers.maximum()) == \
        (main.WORKERS_MIN, main.WORKERS_MAX)
    assert (window.spin_speed_count.minimum(),
            window.spin_speed_count.maximum()) == \
        (main.SPEED_COUNT_MIN, main.SPEED_COUNT_MAX)
    assert (window.spin_latency.minimum(), window.spin_latency.maximum()) == \
        (main.LATENCY_MIN, main.LATENCY_MAX)


def test_stale_results_cleared_on_new_speed_test(window, qapp, monkeypatch):
    window.scan_results = [{"ip": "104.16.23.45", "latency": 42.0,
                            "iata_code": "FRA"}]
    window.speed_results = [{"ip": "9.9.9.9", "download_speed": 1.0}]
    started = {}

    class FakeWorker:
        def __init__(self, *a, **k):
            started["args"] = a
            self.progress_update = _Signal()
            self.status_message = _Signal()
            self.speed_test_completed = _Signal()
            self.finished = _Signal()

        def start(self):
            pass

        def stop(self):
            pass

    class _Signal:
        def connect(self, _slot):
            pass

    monkeypatch.setattr(main, "SpeedTestWorker", FakeWorker)
    window.run_speed_test(None)
    assert window.speed_results == []       # previous test cannot be exported
    assert "args" in started
    window._clear_busy()
