#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用本机已安装的 FlClash 内核（FlClashCore.exe）做可控目标的功能验证。

不触碰正在运行的 FlClash：独立端口 + 临时 home + 本地 HTTP 服务器，
被测域名通过配置里的 hosts 指到 127.0.0.1，不访问任何外部广告服务器。

验证项：
  1. 广告域名命中：模块启用时，被模块规则覆盖的域名请求被拒绝
  2. 正常请求放行：不在规则里的域名请求正常返回 200
  3. 白名单恢复：在模块 [Rule] 顶部加一条 DIRECT 白名单后，同一域名恢复访问
  4. 模块禁用回滚：模块 enabled=false 后，同一域名恢复访问
  5. MITM 解密能力（测试用模块，非交付模块）：生成 CA、列出主机名、
     curl 用该 CA 信任被伪造的证书，证明解密链路可用
"""
from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from core_check import Core, find_core  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = b"local-test-ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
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


def curl(proxy_port: int, url: str, extra: list[str] | None = None, timeout: int = 20):
    cmd = [
        "curl.exe", "-sS", "-o", "NUL", "-w", "%{http_code}",
        "--max-time", str(timeout),
        "-x", f"http://127.0.0.1:{proxy_port}",
    ]
    if extra:
        cmd += extra
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "exit": proc.returncode,
        "http_code": proc.stdout.strip(),
        "stderr": proc.stderr.strip()[:300],
    }


def curl_body(proxy_port: int, url: str, extra: list[str] | None = None, timeout: int = 20):
    cmd = [
        "curl.exe", "-sS", "--max-time", str(timeout),
        "-x", f"http://127.0.0.1:{proxy_port}",
    ]
    if extra:
        cmd += extra
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "exit": proc.returncode,
        "body_head": proc.stdout[:120],
        "stderr": proc.stderr.strip()[:200],
    }


def write_config(home: Path, proxy_port: int, module_text: str, enabled: bool, hosts: dict):
    config = {
        "log-level": "warning",
        "mixed-port": proxy_port,
        "allow-lan": False,
        "hosts": hosts,
        "rules": ["MATCH,DIRECT"],
        "mitm": {
            "enable": True,
            "modules": [
                {
                    "name": "FlClash-MITM-AdBlock",
                    "text": module_text,
                    "enabled": enabled,
                }
            ],
        },
    }
    (home / "config.yaml").write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", default="modules/FlClash-MITM-AdBlock.sgmodule")
    ap.add_argument("--core", default=None)
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()

    module_path = Path(args.module)
    module_text = module_path.read_text(encoding="utf-8")
    blocked = "1rx.io"  # 模块规则表里的第一条
    assert f"DOMAIN-SUFFIX,{blocked},REJECT" in module_text
    allowed = "normal-test.example"

    http_port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", http_port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    proxy_port = free_port()
    home = Path(tempfile.mkdtemp(prefix="flclash-func-"))
    hosts = {blocked: "127.0.0.1", allowed: "127.0.0.1"}
    results: dict = {
        "module": str(module_path),
        "blocked_domain": blocked,
        "allowed_domain": allowed,
        "local_http_port": http_port,
        "proxy_port": proxy_port,
    }

    core = Core(find_core(args.core), str(home))
    try:
        # 场景 1+2：模块启用
        write_config(home, proxy_port, module_text, True, hosts)
        results["apply_enabled"] = core.call("config.apply", {})
        core.call("engine.start", {})
        time.sleep(0.5)
        results["blocked_when_enabled"] = curl(proxy_port, f"http://{blocked}:{http_port}/")
        results["allowed_when_enabled"] = curl(proxy_port, f"http://{allowed}:{http_port}/")

        # 场景 3：白名单（在 [Rule] 顶部插入 DIRECT）
        whitelist_line = f"DOMAIN-SUFFIX,{blocked},DIRECT\n"
        marker = "[Rule]\n"
        idx = module_text.index(marker) + len(marker)
        whitelisted = module_text[:idx] + whitelist_line + module_text[idx:]
        write_config(home, proxy_port, whitelisted, True, hosts)
        results["apply_whitelist"] = core.call("config.apply", {})
        core.call("engine.start", {})
        time.sleep(0.5)
        results["blocked_when_whitelisted"] = curl(proxy_port, f"http://{blocked}:{http_port}/")

        # 场景 4：模块禁用
        write_config(home, proxy_port, module_text, False, hosts)
        results["apply_disabled"] = core.call("config.apply", {})
        core.call("engine.start", {})
        time.sleep(0.5)
        results["blocked_when_disabled"] = curl(proxy_port, f"http://{blocked}:{http_port}/")

        # 场景 5：MITM 解密链路（测试用模块，不是交付模块）
        mitm_module = (
            "#!name=MITM 自测\n"
            "[MITM]\nhostname = %APPEND% example.com\n"
            "[URL Rewrite]\n^https://example\\.com/ads-probe/ reject-dict\n"
        )
        write_config(home, proxy_port, mitm_module, True, {})
        results["apply_mitm"] = core.call("config.apply", {})
        core.call("engine.start", {})
        try:
            cert = core.call("mitm.generateCertificate", {})
            pem = (cert or {}).get("certificate", {}).get("pem") if isinstance(cert, dict) else None
            if pem:
                ca_file = home / "ca.pem"
                ca_file.write_text(pem, encoding="utf-8")
                results["mitm_ca_subject"] = (cert or {}).get("certificate", {}).get("subject")
                results["mitm_plain_https"] = curl(
                    proxy_port, "https://example.com/", ["--cacert", str(ca_file), "--ssl-no-revoke"]
                )
                results["mitm_plain_https_body"] = curl_body(
                    proxy_port, "https://example.com/", ["--cacert", str(ca_file), "--ssl-no-revoke"]
                )
                results["mitm_rewritten_path"] = curl(
                    proxy_port, "https://example.com/ads-probe/", ["--cacert", str(ca_file), "--ssl-no-revoke"]
                )
                results["mitm_rewritten_path_body"] = curl_body(
                    proxy_port, "https://example.com/ads-probe/", ["--cacert", str(ca_file), "--ssl-no-revoke"]
                )
            else:
                results["mitm_ca"] = "certificate not generated"
        except Exception as exc:  # noqa: BLE001
            results["mitm_error"] = str(exc)
    finally:
        core.close()
        server.shutdown()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "functional_test.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
