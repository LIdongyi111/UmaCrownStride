"""最小 MITM 代理：只为抓包取证用。

- 监听 0.0.0.0:8080
- 处理 CONNECT，用本地 CA 现场签发叶子证书
- 解密后把 请求/响应 头与 body 落盘到 runtime/mitm/capture/

依赖：标准库 + openssl.exe（Git 自带）。
"""

from __future__ import annotations

import json
import os
import socket
import ssl
import subprocess
import threading
import time
from pathlib import Path

BASE = Path(r"F:\UmaAuto\runtime\mitm")
CERT_DIR = BASE / "certs"
CAP_DIR = BASE / "capture"
CA_CRT = BASE / "ca.crt"
CA_KEY = BASE / "ca.key"
OPENSSL = r"C:\Program Files\Git\usr\bin\openssl.exe"

CERT_DIR.mkdir(parents=True, exist_ok=True)
CAP_DIR.mkdir(parents=True, exist_ok=True)

_lock = threading.Lock()
_counter = [0]
_cert_locks: dict[str, threading.Lock] = {}
_cert_guard = threading.Lock()


def _host_lock(host: str) -> threading.Lock:
    with _cert_guard:
        if host not in _cert_locks:
            _cert_locks[host] = threading.Lock()
        return _cert_locks[host]


def leaf_for(host: str) -> tuple[str, str]:
    crt = CERT_DIR / f"{host}.crt"
    key = CERT_DIR / f"{host}.key"
    if crt.exists() and key.exists():
        return str(crt), str(key)
    with _host_lock(host):
        if crt.exists() and key.exists():  # 双检，避免并发重复生成
            return str(crt), str(key)
        csr = CERT_DIR / f"{host}.csr"
        subprocess.run(
            [OPENSSL, "req", "-new", "-newkey", "rsa:2048", "-nodes",
             "-keyout", str(key), "-out", str(csr), "-subj", f"/CN={host}"],
            capture_output=True,
        )
        ext = CERT_DIR / f"{host}.ext"
        ext.write_text(f"subjectAltName=DNS:{host}\n", encoding="utf-8")
        subprocess.run(
            [OPENSSL, "x509", "-req", "-in", str(csr), "-CA", str(CA_CRT), "-CAkey", str(CA_KEY),
             "-CAcreateserial", "-out", str(crt), "-days", "825", "-extfile", str(ext)],
            capture_output=True,
        )
        return str(crt), str(key)


def log(host: str, kind: str, data: bytes) -> None:
    with _lock:
        _counter[0] += 1
        idx = _counter[0]
    stamp = time.strftime("%H%M%S")
    safe = host.replace(":", "_").replace("/", "_")
    p = CAP_DIR / f"{idx:04d}_{stamp}_{safe}_{kind}.bin"
    p.write_bytes(data)


def relay(src: ssl.SSLSocket | socket.socket, dst: ssl.SSLSocket | socket.socket, host: str, kind: str) -> None:
    src.settimeout(30)
    try:
        while True:
            buf = src.recv(65536)
            if not buf:
                break
            log(host, kind, buf)
            dst.sendall(buf)
    except Exception:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass


def handle(conn: socket.socket) -> None:
    host = "?"
    try:
        conn.settimeout(20)
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = conn.recv(4096)
            if not chunk:
                return
            head += chunk
            if len(head) > 65536:
                return

        line = head.split(b"\r\n", 1)[0].decode("latin-1")
        parts = line.split()
        if len(parts) < 2:
            return

        if parts[0].upper() == "CONNECT":
            host, _, port = parts[1].partition(":")
            port = int(port or 443)
            conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")

            crt, key = leaf_for(host)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(crt, key)
            ctx.set_alpn_protocols(["http/1.1"])
            tls_client = ctx.wrap_socket(conn, server_side=True)

            raw = socket.create_connection((host, port), timeout=20)
            ctx_out = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx_out.check_hostname = False
            ctx_out.verify_mode = ssl.CERT_NONE
            ctx_out.set_alpn_protocols(["http/1.1"])
            tls_server = ctx_out.wrap_socket(raw, server_hostname=host)

            t1 = threading.Thread(target=relay, args=(tls_client, tls_server, host, "req"), daemon=True)
            t2 = threading.Thread(target=relay, args=(tls_server, tls_client, host, "resp"), daemon=True)
            t1.start(); t2.start()
            t1.join(); t2.join()
            return

        # 明文 HTTP
        log("plain", "req", head)
        url = parts[1]
        if url.startswith("http://"):
            hostport = url[7:].split("/", 1)[0]
            host, _, port = hostport.partition(":")
            port = int(port or 80)
            raw = socket.create_connection((host, port), timeout=20)
            raw.sendall(head)
            relay(conn, raw, host, "resp")
    except Exception as exc:  # noqa: BLE001
        try:
            log(f"error_{host}", "exc", repr(exc).encode())
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main() -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 8080))
    srv.listen(64)
    print("mitm listening on 0.0.0.0:8080", flush=True)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle, args=(c,), daemon=True).start()


if __name__ == "__main__":
    main()
