#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用本机已安装的 FlClash 内核（FlClashCore.exe，Concord 内核）真实解析模块。

原理（全部来自 concord 源码，非猜测）：
  * concord/crates/ipc/src/frame.rs: 地址全是数字时，内核拨号 127.0.0.1:<port>；
    报文是 u32 小端长度 + JSON。
  * concord/crates/ipc/src/auth.rs: 内核先发 16 字节 nonce；监听方回
    16 字节 nonce + HMAC-SHA256(key=token, "concord-ipc/1" || role=2 || 发起方nonce || 响应方nonce)；
    内核再发 role=1 的 32 字节证明。会话令牌由宿主写进内核 stdin 的第一行（32 位小写十六进制）。
  * crates/proto/src/registry.rs: core.hello / core.init / mitm.readModule / config.apply 等方法。

本脚本不触碰正在运行的 FlClash：使用独立的 TCP 端口和临时 home 目录，
并且不声明任何监听器，因此不会接管任何流量。

用法:
    python tools/core_check.py --module modules/FlClash-MITM-AdBlock.sgmodule
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LABEL = b"concord-ipc/1"
NONCE_LEN = 16
PROOF_LEN = 32


def u32(n: int) -> bytes:
    return struct.pack("<I", n)


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("peer closed")
        buf.extend(chunk)
    return bytes(buf)


def recv_frame(sock: socket.socket) -> bytes:
    (length,) = struct.unpack("<I", recv_exact(sock, 4))
    return recv_exact(sock, length)


def send_frame(sock: socket.socket, body: bytes) -> None:
    sock.sendall(u32(len(body)) + body)


def proof(token: bytes, role: int, initiator: bytes, responder: bytes) -> bytes:
    msg = LABEL + bytes([role]) + initiator + responder
    return hmac.new(token, msg, hashlib.sha256).digest()


class Core:
    def __init__(self, core_path: str, home: str, verbose: bool = True):
        self.verbose = verbose
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(1)
        self.server.settimeout(30)
        self.port = self.server.getsockname()[1]
        self.token = os.urandom(16).hex()
        self.proc = subprocess.Popen(
            [core_path, str(self.port)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        assert self.proc.stdin is not None
        self.proc.stdin.write((self.token + "\n").encode())
        self.proc.stdin.close()
        self.sock, _ = self.server.accept()
        self.sock.settimeout(120)
        self._handshake()
        self.next_id = 0
        self.hello = self.call("core.hello", {
            "protocol": {"min": 1, "max": 1},
            "client": {"name": "flclash", "version": "0.9.6"},
        })
        self.call("core.init", {"home": home})

    def _handshake(self) -> None:
        frame = recv_frame(self.sock)
        if len(frame) != NONCE_LEN:
            raise RuntimeError(f"bad nonce frame: {len(frame)} bytes")
        initiator = frame
        ours = os.urandom(NONCE_LEN)
        reply = ours + proof(self.token.encode(), 2, initiator, ours)
        send_frame(self.sock, reply)
        claimed = recv_frame(self.sock)
        if len(claimed) != PROOF_LEN:
            raise RuntimeError(f"bad proof frame: {len(claimed)} bytes")
        expected = proof(self.token.encode(), 1, initiator, ours)
        if not hmac.compare_digest(expected, claimed):
            raise RuntimeError("core proof mismatch")

    def call(self, method: str, params: dict | None = None, timeout: float = 120):
        self.next_id += 1
        rid = self.next_id
        message = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            message["params"] = params
        send_frame(self.sock, json.dumps(message).encode("utf-8"))
        deadline = time.time() + timeout
        while time.time() < deadline:
            body = recv_frame(self.sock)
            try:
                msg = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                continue
            if msg.get("id") != rid:
                continue  # 通知或别的事件
            if "error" in msg:
                raise RuntimeError(f"{method} failed: {json.dumps(msg['error'], ensure_ascii=False)}")
            return msg.get("result")
        raise TimeoutError(method)

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=10)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        try:
            self.server.close()
        except Exception:
            pass


def find_core(explicit: str | None) -> str:
    if explicit:
        return explicit
    candidates = [
        r"E:\Program Files\FlClash\FlClashCore.exe",
        r"C:\Program Files\FlClashHelperService\FlClashCore.exe",
        str(Path.home() / "AppData/Local/Programs/FlClash/FlClashCore.exe"),
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    raise SystemExit("找不到 FlClashCore.exe，请用 --core 指定")


def summarize_read(result: dict) -> dict:
    views = result.get("views") or {}
    return {
        "format": result.get("format"),
        "meta": result.get("meta"),
        "off": result.get("off"),
        "arguments": len(result.get("arguments") or []),
        "resources": len(result.get("resources") or []),
        "declaredScripts": len(result.get("declaredScripts") or []),
        "asksConsent": result.get("asksConsent"),
        "rules": len(result.get("rules") or []),
        "ruleSets": len(result.get("ruleSets") or []),
        "views": {k: len(v) for k, v in views.items()},
        "issues": {k: len(v) for k, v in (result.get("issues") or {}).items()},
        "ignored": result.get("ignored") or [],
        "network": result.get("network"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", required=True)
    ap.add_argument("--core", default=None)
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()

    module_path = Path(args.module)
    text = module_path.read_text(encoding="utf-8")
    core_path = find_core(args.core)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    home = tempfile.mkdtemp(prefix="flclash-core-check-")
    report: dict = {"core": core_path, "module": str(module_path), "home": home}

    core = Core(core_path, home)
    try:
        report["hello"] = core.hello
        # 1) 导入时 FlClash 调用的解析接口
        read = core.call("mitm.readModule", {
            "text": text,
            "arguments": {},
            "attachments": {},
            "language": "zh-Hans",
        })
        (out_dir / "core_readmodule.json").write_text(
            json.dumps(read, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summary = summarize_read(read)
        report["readModule"] = summary

        # 2) 端到端：把模块放进 profile 的 mitm.modules 并应用配置
        config = {
            "log-level": "warning",
            "rules": ["MATCH,DIRECT"],
            "mitm": {
                "enable": True,
                "modules": [
                    {"name": "FlClash-MITM-AdBlock", "text": text, "enabled": True}
                ],
            },
        }
        (Path(home) / "config.yaml").write_text(
            json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        try:
            applied = core.call("config.apply", {})
            report["configApply"] = applied
        except Exception as exc:  # noqa: BLE001
            report["configApplyError"] = str(exc)
        try:
            report["lastWarnings"] = core.call("core.lastWarnings", {})
        except Exception as exc:  # noqa: BLE001
            report["lastWarningsError"] = str(exc)
        try:
            report["moduleStatus"] = core.call("mitm.moduleStatus", {})
        except Exception as exc:  # noqa: BLE001
            report["moduleStatusError"] = str(exc)
    finally:
        core.close()

    (out_dir / "core_check.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2)[:8000])


if __name__ == "__main__":
    main()
