"""Speed-test measurement against a local TLS server (no external network)."""
import shutil
import socket
import ssl
import subprocess
import threading
import time

import pytest

import main

pytestmark = pytest.mark.skipif(shutil.which("openssl") is None,
                                reason="openssl needed for a test certificate")


@pytest.fixture(scope="module")
def tls_server(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tls")
    cert, key = str(tmp / "cert.pem"), str(tmp / "key.pem")
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-keyout", key,
         "-out", cert, "-days", "1", "-nodes", "-subj", "/CN=speed.cloudflare.com"],
        check=True, capture_output=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    port = listener.getsockname()[1]
    state = {"mode": "ok"}

    def serve():
        while True:
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            try:
                tls = ctx.wrap_socket(conn, server_side=True)
                tls.recv(4096)
                mode = state["mode"]
                if mode == "forbidden":
                    tls.sendall(b"HTTP/1.0 403 Forbidden\r\nContent-Length: 3\r\n\r\nno!")
                elif mode == "stall":
                    body = b"x" * (256 * 1024)
                    tls.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: 99999999\r\n\r\n" + body)
                    time.sleep(5)          # client deadline hits mid-download
                else:
                    body = b"x" * (1024 * 1024)
                    tls.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: %d\r\n\r\n"
                                % len(body) + body)
                tls.close()
            except Exception:
                pass

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    yield port, state
    listener.close()


def test_speed_counts_body_and_requires_200(tls_server):
    port, state = tls_server
    worker = main.SpeedTestWorker([])
    state["mode"] = "ok"
    assert worker.download_speed("127.0.0.1", port) > 0
    state["mode"] = "forbidden"
    assert worker.download_speed("127.0.0.1", port) == 0.0


def test_speed_keeps_partial_bytes_on_timeout(tls_server):
    port, state = tls_server
    state["mode"] = "stall"
    worker = main.SpeedTestWorker([])
    worker.download_time_limit = 1.5
    # 256 KiB arrived before the stall: speed must not be zeroed.
    assert worker.download_speed("127.0.0.1", port) > 0
