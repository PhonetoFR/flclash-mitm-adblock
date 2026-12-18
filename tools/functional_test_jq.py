#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证「响应体改写（jq）」与「本地映射」在本机内核上确实生效（走 HTTPS + MITM）。

用 B 站信息流那条 jq 规则做样本：本地 HTTPS 服务器返回带广告条目的 JSON，
经模块改写后广告条目应被剔除；Map Local 规则应直接返回伪造的空响应。

说明：明文 HTTP 不会被 MITM 引擎按这些列表改写（内核只在规则需要区分请求时才读明文 HTTP），
所以必须用 HTTPS + 内核 CA 才能验证。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from core_check import Core, find_core  # noqa: E402

FEED_JSON = {
    "code": 0,
    "data": {
        "items": [
            {"card_goto": "av", "card_type": "small_cover_v2", "ad_info": None, "title": "normal-1"},
            {"card_goto": "ad", "card_type": "small_cover_v2", "ad_info": {"id": 1}, "title": "AD"},
            {"card_goto": "av", "card_type": "large_cover_v1", "ad_info": None, "title": "normal-2"},
        ]
    },
}

MODULE = """#!name=自测 jq
[MITM]
hostname = %APPEND% test.local:0
[Body Rewrite]
http-response-jq ^https://test\\.local(:\\d+)?/x/v2/feed/index\\? 'if .data.items then .data.items |= map(select((.banner_item == null) and (.ad_info == null) and (.card_goto == "av") and (.card_type | IN("small_cover_v2", "large_cover_single_v9", "large_cover_v1")))) end'
[Map Local]
^https://test\\.local(:\\d+)?/x/v2/splash/list\\? data-type=json data="{"code":0,"message":"OK","ttl":1,"data":{"show":[],"list":[]}}" status-code=200
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path.startswith("/x/v2/feed/index"):
            body = json.dumps(FEED_JSON, ensure_ascii=False).encode()
        else:
            body = b'{"origin":"server"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # noqa: D102
        pass


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def make_cert(directory: Path) -> tuple[Path, Path]:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test.local")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=30))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("test.local")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_path = directory / "origin.crt"
    key_path = directory / "origin.key"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    return cert_path, key_path


def curl(proxy_port: int, url: str, extra: list[str]) -> dict:
    proc = subprocess.run(
        ["curl.exe", "-sS", "--max-time", "25", "-x", f"http://127.0.0.1:{proxy_port}", *extra, url],
        capture_output=True,
    )
    return {
        "exit": proc.returncode,
        "body": proc.stdout.decode("utf-8", "replace")[:400],
        "stderr": proc.stderr.decode("utf-8", "replace").strip()[:200],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", default=None)
    ap.add_argument("--out", default="reports/functional_test_jq.json")
    args = ap.parse_args()

    home = Path(tempfile.mkdtemp(prefix="flclash-jq-"))
    cert_path, key_path = make_cert(home)

    https_port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", https_port), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    proxy_port = free_port()
    config = {
        "log-level": "warning",
        "mixed-port": proxy_port,
        "allow-lan": False,
        "hosts": {"test.local": "127.0.0.1"},
        "rules": ["MATCH,DIRECT"],
        "mitm": {
            "enable": True,
            "skip-server-cert-verify": True,  # 仅测试用：源站是自签证书
            "modules": [{"name": "T", "text": MODULE, "enabled": True}],
        },
    }
    (home / "config.yaml").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    results: dict = {"https_port": https_port, "proxy_port": proxy_port}
    core = Core(find_core(args.core), str(home))
    try:
        results["readModule"] = {
            k: len(v)
            for k, v in (core.call("mitm.readModule", {
                "text": MODULE, "arguments": {}, "attachments": {}, "language": "zh-Hans",
            }).get("views") or {}).items()
        }
        results["apply"] = core.call("config.apply", {})
        core.call("engine.start", {})
        ca = core.call("mitm.generateCertificate", {})["certificate"]["pem"]
        ca_file = home / "ca.pem"
        ca_file.write_text(ca, encoding="utf-8")
        extra = ["--cacert", str(ca_file), "--ssl-no-revoke"]
        time.sleep(1)
        results["feed_after_rewrite"] = curl(
            proxy_port, f"https://test.local:{https_port}/x/v2/feed/index?build=1", extra
        )
        results["splash_map_local"] = curl(
            proxy_port, f"https://test.local:{https_port}/x/v2/splash/list?build=1", extra
        )
        results["untouched"] = curl(proxy_port, f"https://test.local:{https_port}/other", extra)
    finally:
        core.close()
        server.shutdown()

    Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
