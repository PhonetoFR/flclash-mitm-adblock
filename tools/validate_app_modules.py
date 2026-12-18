#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用本机 FlClash 内核逐个解析 modules/apps 下的应用内广告模块，报告被忽略的行与问题。"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from core_check import Core, find_core  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="modules/apps")
    ap.add_argument("--core", default=None)
    ap.add_argument("--out", default="reports/app_modules_core_check.json")
    args = ap.parse_args()

    modules = sorted(Path(args.dir).glob("*.sgmodule"))
    home = tempfile.mkdtemp(prefix="flclash-apps-")
    core = Core(find_core(args.core), home)
    results = []
    try:
        for path in modules:
            text = path.read_text(encoding="utf-8")
            read = core.call("mitm.readModule", {
                "text": text,
                "arguments": {},
                "attachments": {},
                "language": "zh-Hans",
            })
            views = read.get("views") or {}
            results.append({
                "module": str(path),
                "name": (read.get("meta") or {}).get("name"),
                "format": read.get("format"),
                "off": read.get("off"),
                "asksConsent": read.get("asksConsent"),
                "declaredScripts": len(read.get("declaredScripts") or []),
                "resources": len(read.get("resources") or []),
                "rules": len(read.get("rules") or []),
                "views": {k: len(v) for k, v in views.items()},
                "issues": read.get("issues") or {},
                "ignored": read.get("ignored") or [],
            })
    finally:
        core.close()

    Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    bad = 0
    for r in results:
        problems = []
        if r["ignored"]:
            problems.append(f"忽略 {len(r['ignored'])} 行")
        if r["issues"]:
            problems.append(f"问题 {json.dumps(r['issues'], ensure_ascii=False)[:120]}")
        if r["declaredScripts"]:
            problems.append(f"声明脚本 {r['declaredScripts']}")
        if r["resources"]:
            problems.append(f"远程资源 {r['resources']}")
        if r["asksConsent"]:
            problems.append("需要同意弹窗")
        if r["off"]:
            problems.append(f"整体不生效 {r['off']}")
        if problems:
            bad += 1
        print(f"{Path(r['module']).name:<48} rules={r['rules']:<3} "
              f"views={r['views']} {'OK' if not problems else ' | '.join(problems)}")
        for line in r["ignored"][:6]:
            print("    ignored:", json.dumps(line, ensure_ascii=False)[:200])
    print(f"\n共 {len(results)} 个模块，{bad} 个存在问题")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
