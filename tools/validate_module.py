#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块静态检查（不依赖内核），按 concord crates/config/src/mitm/module 的解析规则逐行核对。

检查项：编码/扩展名、头部元数据、段名是否被官方读取、每行语法、重复与冲突规则、
白名单顺序、主机名合法性、与来源清单的抽样交叉核对。
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

# --- 官方解析器支持的段（surge.rs read_line）---
READ_SECTIONS = {
    "general", "host", "rule", "ip rewrite", "url rewrite", "header rewrite",
    "body rewrite", "map local", "mitm", "script", "rewrite",
    "rewrite_local", "filter_local", "task_local", "remote rule",
}
# 官方会忽略（带原因）的段
IGNORED_SECTIONS = {
    "proxy", "proxy group", "proxy-groups", "proxies", "panel", "ponte", "dhcp",
    "ssid setting", "mtproto", "snell server", "replica", "tiles", "keystore",
    "wireguard", "http_backend", "server_local", "policy",
}
MITM_KEYS = {
    "hostname", "hostname-disabled", "h2", "skip-server-cert-verify",
    "client-source-address", "skip_validating_cert", "skip_src_ip",
}
MITM_IGNORED_KEYS = {
    "ca-p12", "ca-passphrase", "ca-keystore-name", "keystore", "p12", "passphrase",
}
RULE_TYPES = {
    "DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD", "DOMAIN-REGEX",
    "IP-CIDR", "IP-CIDR6", "SRC-IP", "SRC-IP-CIDR", "DEST-PORT", "DST-PORT",
    "SRC-PORT", "IN-PORT", "PROCESS-NAME", "PROCESS-PATH", "GEOIP", "IP-ASN",
    "GEOSITE", "NETWORK", "URL-REGEX", "USER-AGENT", "SCRIPT", "RULE-SET", "DOMAIN-SET",
}
DEVICE_TYPES = {
    "CELLULAR-RADIO", "CELLULAR-CARRIER", "SUBNET", "DEVICE-NAME", "MAC-ADDRESS",
    "HOSTNAME-TYPE",
}
BUILTIN_POLICIES = {
    "DIRECT", "REJECT", "REJECT-DROP", "REJECT-NO-DROP", "REJECT-TINYGIF",
    "REJECT-IMG", "REJECT-DICT", "REJECT-ARRAY", "REJECT-200", "REJECT-VIDEO",
}
URL_ACTIONS = {
    "header", "302", "307", "reject", "reject-200", "reject-img", "reject-tinygif",
    "reject-dict", "reject-array",
}
HOSTNAME = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")
SECTION = re.compile(r"^\[([^\]]+)\]$")


def is_comment(line: str) -> bool:
    return line.startswith("#") or line.startswith(";") or line.startswith("//")


def check(path: Path) -> dict:
    problems: list[str] = []
    warnings: list[str] = []
    raw = path.read_bytes()
    if raw[:3] == b"\xef\xbb\xbf":
        problems.append("文件带 UTF-8 BOM，FlClash 用 utf8.decode 读取后首行 #!name 会失效")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        problems.append(f"不是合法 UTF-8：{exc}")
        return {"problems": problems}
    if "\r\n" in text:
        warnings.append("使用 CRLF 换行（内核可解析，但建议 LF）")

    lines = text.split("\n")
    meta: dict[str, str] = {}
    section = None
    sections_seen: Counter[str] = Counter()
    rules: list[tuple[int, str, str, str]] = []  # (行号, 类型, 载荷, 策略)
    url_rewrites: list[tuple[int, str]] = []
    mitm_lines: list[tuple[int, str, str]] = []
    data_lines = 0

    for number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#!"):
            key, _, value = line[2:].partition("=")
            meta.setdefault(key.strip().lower(), value.strip())
            continue
        if is_comment(line):
            continue
        m = SECTION.match(line)
        if m:
            section = m.group(1).strip().lower()
            sections_seen[section] += 1
            if section not in READ_SECTIONS and not section.startswith("ruleset "):
                if section in IGNORED_SECTIONS:
                    warnings.append(f"第 {number} 行 [{m.group(1)}] 会被内核忽略（App 专属/代理段）")
                else:
                    problems.append(f"第 {number} 行 [{m.group(1)}] 不是内核读取的段")
            continue
        data_lines += 1
        if section is None:
            problems.append(f"第 {number} 行不在任何段内（内核会按 noSection 忽略）")
            continue
        if section == "rule":
            parts = [p.strip() for p in line.split(",")]
            kind = parts[0].upper()
            if kind in ("FINAL", "MATCH"):
                problems.append(f"第 {number} 行 {kind} 会被内核忽略（模块规则排在配置规则之前）")
                continue
            if kind in DEVICE_TYPES:
                problems.append(f"第 {number} 行 {kind} 属于设备规则，内核不支持")
                continue
            if kind not in RULE_TYPES:
                problems.append(f"第 {number} 行 未知规则类型 {kind}")
                continue
            if len(parts) < 2 or not parts[1]:
                problems.append(f"第 {number} 行 缺少载荷")
                continue
            policy = parts[2].upper() if len(parts) > 2 else "DIRECT"
            if policy not in BUILTIN_POLICIES:
                warnings.append(f"第 {number} 行 策略 {policy} 不是内置策略，将按命名策略映射")
            payload = parts[1]
            if kind in ("DOMAIN", "DOMAIN-SUFFIX"):
                if not HOSTNAME.match(payload.lower()):
                    problems.append(f"第 {number} 行 非法域名 {payload}")
            rules.append((number, kind, payload.lower(), policy))
        elif section == "url rewrite":
            fields = line.split()
            if len(fields) < 2:
                problems.append(f"第 {number} 行 URL Rewrite 需要 模式 + 动作")
                continue
            try:
                re.compile(fields[0])
            except re.error as exc:
                problems.append(f"第 {number} 行 正则无法编译：{exc}")
            action = fields[-1]
            if action not in URL_ACTIONS and not action.startswith("http"):
                if len(fields) == 2:
                    warnings.append(f"第 {number} 行 动作 {action} 可能是替换 URL")
            url_rewrites.append((number, line))
        elif section == "mitm":
            key, _, value = line.partition("=")
            key = key.strip().lower()
            if key in MITM_IGNORED_KEYS:
                problems.append(f"第 {number} 行 {key} 会被内核忽略（CA 由 FlClash 管理）")
            elif key not in MITM_KEYS:
                problems.append(f"第 {number} 行 MITM 键 {key} 不被内核读取")
            mitm_lines.append((number, key, value.strip()))
        else:
            warnings.append(f"第 {number} 行 位于 [{section}]，本检查器未逐行校验该段")

    # 头部
    if "name" not in meta or not meta["name"]:
        problems.append("缺少 #!name")
    if "desc" not in meta:
        warnings.append("缺少 #!desc")

    # 重复与冲突
    seen: dict[tuple[str, str], tuple[int, str]] = {}
    for number, kind, payload, policy in rules:
        key = (kind, payload)
        if key in seen:
            first_line, first_policy = seen[key]
            if first_policy != policy:
                problems.append(
                    f"第 {number} 行与第 {first_line} 行规则冲突：{kind},{payload} 策略不同"
                )
            else:
                problems.append(f"第 {number} 行与第 {first_line} 行重复：{kind},{payload}")
        else:
            seen[key] = (number, policy)

    # 白名单顺序：DIRECT 必须排在同域 REJECT 之前
    direct = [(n, k, p) for n, k, p, pol in rules if pol == "DIRECT"]
    for n, k, p in direct:
        for rn, rk, rp, rpol in rules:
            if rpol.startswith("REJECT") and rn < n:
                if (rk == k and rp == p) or (
                    rk == "DOMAIN-SUFFIX" and p.endswith("." + rp)
                ):
                    problems.append(
                        f"第 {n} 行白名单 {p} 排在第 {rn} 行拦截规则 {rp} 之后，不会生效"
                    )

    # 后缀冗余（同一后缀下还有更长的子域条目）
    suffixes = {p for _, k, p, _ in rules if k == "DOMAIN-SUFFIX"}
    redundant = [
        p for _, k, p, _ in rules
        if k == "DOMAIN-SUFFIX" and any(p.endswith("." + s) and p != s for s in suffixes)
    ]

    return {
        "file": str(path),
        "bytes": len(raw),
        "lines": len(lines),
        "data_lines": data_lines,
        "meta": meta,
        "sections": dict(sections_seen),
        "rules": len(rules),
        "rule_kinds": dict(Counter(k for _, k, _, _ in rules)),
        "policies": dict(Counter(p for _, _, _, p in rules)),
        "url_rewrite_lines": len(url_rewrites),
        "mitm_lines": [
            {"line": n, "key": k, "value": v} for n, k, v in mitm_lines
        ],
        "redundant_suffix_entries": len(redundant),
        "problems": problems,
        "warnings": warnings,
    }


def cross_check(module: Path, manifest: Path, sample: int = 40) -> dict:
    rows = list(csv.DictReader(manifest.open(encoding="utf-8")))
    by_domain = {r["domain"]: r for r in rows}
    rules = [
        line.strip()
        for line in module.read_text(encoding="utf-8").splitlines()
        if line.startswith("DOMAIN-SUFFIX,")
    ]
    picked = random.sample(rules, min(sample, len(rules)))
    bad = []
    for rule in picked:
        domain = rule.split(",")[1]
        row = by_domain.get(domain)
        if row is None:
            bad.append({"rule": rule, "why": "不在来源清单里"})
            continue
        sources = sum(
            1 for k in ("in_adguard_dns", "in_pgl", "in_adaway") if row[k] == "True"
        )
        if sources < 2:
            bad.append({"rule": rule, "why": f"只有 {sources} 个来源"})
    return {
        "manifest_rows": len(rows),
        "module_rules": len(rules),
        "sampled": len(picked),
        "mismatches": bad,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", default="modules/FlClash-MITM-AdBlock.sgmodule")
    ap.add_argument("--manifest", default="reports/rules_manifest.csv")
    ap.add_argument("--out", default="reports/static_check.json")
    args = ap.parse_args()
    module = Path(args.module)
    result = check(module)
    if Path(args.manifest).exists():
        result["cross_check"] = cross_check(module, Path(args.manifest))
    Path(args.out).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("problems"):
        sys.exit(1)


if __name__ == "__main__":
    main()
