#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实测：Concord 内核能否对 gRPC 请求（content-type: application/grpc）用 Map Local 直接应答，
以及是否需要打开 MITM 的 h2。

背景：上游 B 站插件对暂停广告等「纯广告 gRPC 接口」是用 mock 空 gRPC 帧实现的；
内核文档说「gRPC 正文永不重写」，但 Map Local 是本地应答而非改写，需要实测。
"""
from __future__ import annotations

import argparse
import base64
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
from functional_test_jq import make_cert  # noqa: E402

EMPTY_FRAME = base64.b64encode(b"\x00\x00\x00\x00\x00").decode()  # 空 gRPC 帧

MODULE = """#!name=自测 gRPC
[MITM]
hostname = %APPEND% test.local:0
[Map Local]
^https://test\\.local(:\\d+)?/bilibili\\.app\\.viewunite\\.v1\\.View/PlayPause$ data-type=base64 data="{frame}" status-code=200 header="grpc-status:0"
"""


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        body = b"ORIGIN-RESPONSE"
        self.send_response(200)
        self.send_header("Content-Type", "application/grpc")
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


def run_case(h2: bool, core_path: str | None) -> dict:
    home = Path(tempfile.mkdtemp(prefix=f"flclash-grpc-h2-{int(h2)}-"))
    cert, key = make_cert(home)
    port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    proxy = free_port()
    module = MODULE.format(frame=EMPTY_FRAME)
    config = {
        "log-level": "warning",
        "mixed-port": proxy,
        "allow-lan": False,
        "hosts": {"test.local": "127.0.0.1"},
        "rules": ["MATCH,DIRECT"],
        "mitm": {
            "enable": True,
            "h2": h2,
            "skip-server-cert-verify": True,
            "modules": [{"name": "T", "text": module, "enabled": True}],
        },
    }
    (home / "config.yaml").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    result: dict = {"h2": h2}
    core = Core(find_core(core_path), str(home))
    try:
        result["readModule_views"] = {
            k: len(v)
            for k, v in (
                core.call(
                    "mitm.readModule",
                    {"text": module, "arguments": {}, "attachments": {}, "language": "zh-Hans"},
                ).get("views")
                or {}
            ).items()
        }
        result["apply"] = core.call("config.apply", {})
        core.call("engine.start", {})
        ca = core.call("mitm.generateCertificate", {})["certificate"]["pem"]
        ca_file = home / "ca.pem"
        ca_file.write_text(ca, encoding="utf-8")
        time.sleep(1)
        node = subprocess.run(
            [
                "node",
                str(Path(__file__).parent / "h2_grpc_client.js"),
                str(proxy),
                str(port),
                str(ca_file),
                "/bilibili.app.viewunite.v1.View/PlayPause",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        result["node_exit"] = node.returncode
        result["node_stdout"] = node.stdout.strip()[:1200]
        result["node_stderr"] = node.stderr.strip()[:300]
    finally:
        core.close()
        server.shutdown()
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", default=None)
    ap.add_argument("--out", default="reports/functional_test_grpc.json")
    args = ap.parse_args()
    results = [run_case(False, args.core), run_case(True, args.core)]
    Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
