#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 FlClash MITM 广告拦截模块（Surge 模块语法，官方确认由 FlClash v0.9.6 读取）。

用法:
    python tools/build_module.py [--sources sources] [--out modules] [--reports reports]

输入（需先用 tools/fetch_sources.ps1 或 curl 下载到 sources/）:
    adguard_dns_filter_1.txt   AdGuard DNS filter（AdGuard 语法）
    pgl_yoyo_hosts.txt         Peter Lowe ad servers（hosts 格式）
    adaway_hosts.txt           AdAway default blocklist（hosts 格式）

转换策略（保守）:
    只采用「AdGuard DNS filter 的纯域名规则」∩「(Peter Lowe ∪ AdAway)」的交集，
    即至少两个独立维护源同时认定为广告/追踪域名，才生成默认启用的 REJECT 规则。
    AdGuard 侧只接受无修饰符、无通配、无路径的 `||domain^` 规则。
    `||domain^` 语义 = 该域名及其子域，映射为 `DOMAIN-SUFFIX,domain,REJECT`。
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path

# --- 语法与安全约束 ---------------------------------------------------------

# AdGuard 纯域名规则: ||domain^  （可带 $修饰符，修饰符一律跳过）
AG_DOMAIN_RULE = re.compile(r"^\|\|([A-Za-z0-9._-]+)\^(\$(?P<opts>[^\s]*))?$")
# 合法主机名（至少两个标签，不含下划线以外的非法字符）
HOSTNAME = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")

# 公共后缀/共享基础设施：若交集里出现这些「后缀本身」，直接丢弃（避免误伤整片主机）
PROTECTED_SUFFIXES = {
    "com", "net", "org", "io", "cn", "com.cn", "net.cn", "org.cn", "gov.cn", "co.uk",
    "co.jp", "com.hk", "com.tw", "github.io", "gitlab.io", "blogspot.com", "wordpress.com",
    "s3.amazonaws.com", "amazonaws.com", "cloudfront.net", "appspot.com", "herokuapp.com",
    "vercel.app", "netlify.app", "pages.dev", "workers.dev", "azureedge.net", "azurewebsites.net",
    "akamaized.net", "akamaihd.net", "akamaitechnologies.com", "fastly.net", "fastlylb.net",
    "cdn77.org", "jsdelivr.net", "unpkg.com", "googleusercontent.com", "gstatic.com",
    "googlevideo.com", "ytimg.com", "fbcdn.net", "twimg.com", "licdn.com", "cdninstagram.com",
    "windows.net", "microsoft.com", "apple.com", "icloud.com", "mzstatic.com", "google.com",
    "googleapis.com", "gvt1.com", "gvt2.com", "baidu.com", "qq.com", "weixin.qq.com",
    "taobao.com", "tmall.com", "alipay.com", "aliyun.com", "alicdn.com", "jd.com",
    "xiaomi.com", "huawei.com", "weibo.com", "zhihu.com", "bilibili.com", "douyin.com",
    "kuaishou.com", "163.com", "126.net", "sina.com.cn", "sohu.com", "github.com",
    "gitlab.com", "docker.io", "npmjs.com", "pypi.org", "ubuntu.com", "debian.org",
    "mozilla.org", "firefox.com", "steamcommunity.com", "steampowered.com", "epicgames.com",
    "playstation.net", "nintendo.net", "xboxlive.com", "netflix.com", "spotify.com",
    "telegram.org", "whatsapp.net", "line.me", "naver.com", "yandex.ru", "vk.com",
    "mail.ru", "dropbox.com", "zoom.us", "slack.com", "discord.com", "reddit.com",
    "linkedin.com", "pinterest.com", "snapchat.com", "twitch.tv", "vimeo.com",
    "dailymotion.com", "samsung.com", "sony.com", "nvidia.com", "intel.com", "amd.com",
    "oracle.com", "adobe.com", "autodesk.com", "vmware.com", "redhat.com", "suse.com",
    "canonical.com", "android.com", "chrome.com",
}


def parse_adguard_dns(text: str):
    """返回 (可用域名集合, 跳过原因计数)。"""
    domains: set[str] = set()
    skipped: Counter[str] = Counter()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("!"):
            continue
        if line.startswith("#"):
            skipped["comment"] += 1
            continue
        if line.startswith("@@"):
            skipped["exception"] += 1
            continue
        if not line.startswith("||"):
            skipped["not-domain-rule"] += 1
            continue
        m = AG_DOMAIN_RULE.match(line)
        if not m:
            if "^" not in line:
                skipped["path-or-regex"] += 1
            else:
                skipped["wildcard-or-unsupported"] += 1
            continue
        if m.group("opts"):
            skipped["has-modifier"] += 1
            continue
        domain = m.group(1).lower().rstrip(".")
        if not HOSTNAME.match(domain):
            skipped["invalid-hostname"] += 1
            continue
        domains.add(domain)
    return domains, skipped


def parse_hosts(text: str):
    """hosts 格式 -> (域名集合, 跳过计数)。"""
    domains: set[str] = set()
    skipped: Counter[str] = Counter()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2 or parts[0] not in ("0.0.0.0", "127.0.0.1", "::", "::1"):
            skipped["not-hosts-line"] += 1
            continue
        domain = parts[1].lower().rstrip(".")
        if domain in ("localhost", "0.0.0.0", "broadcasthost", "local", "ip6-localhost"):
            skipped["local"] += 1
            continue
        if not HOSTNAME.match(domain):
            skipped["invalid-hostname"] += 1
            continue
        domains.add(domain)
    return domains, skipped


def covered_by_shorter(domain: str, all_domains: set[str]) -> str | None:
    """若集合中存在更短的父后缀条目，则该条目冗余。"""
    labels = domain.split(".")
    for i in range(1, len(labels) - 1):
        parent = ".".join(labels[i:])
        if parent in all_domains:
            return parent
    return None


HEADER = """#!name=FlClash MITM 广告拦截
#!desc=默认启用：约 __COUNT__ 条广告/追踪域名 REJECT（连接级，HTTPS 无需解密即可拦截）。MITM 主机名默认留空，URL 级规则默认注释。适用于 FlClash v0.9.6 及以上（Concord 内核）。
#!author=generated by tools/build_module.py
#!category=广告拦截

# ---------------------------------------------------------------------------
# 适用版本：FlClash v0.9.6+（2026-12-15 发布，Concord 内核；模块解析见 concord crates/config/src/mitm/module）
# 模块用途：拦截广告与追踪域名（HTTPS/HTTP 均可），并为 URL 级（MITM）拦截预留入口
# 规则来源：AdGuard DNS filter ∩ (Peter Lowe ad servers ∪ AdAway) 三源交集
#           生成脚本 tools/build_module.py，生成时间 __DATE__
# 前置条件：模块只在「配置 → MITM → HTTPS 解密」总开关开启时生效；
#           本模块默认不要求安装/信任 CA 证书（默认不做任何解密）
# 白名单维护：见下方 [Rule] 的「白名单区」，取消对应行的注释即可
# 规则启停：注释掉（行首加 #）对应规则；或直接在模块列表里关闭整个模块
# ---------------------------------------------------------------------------

[MITM]
# 默认不解密任何主机。本模块的域名级规则在连接建立阶段就拒绝，HTTPS 广告同样被拦，
# 因此不需要解密，也不会影响证书固定（cert pinning）的应用。
hostname = %APPEND%
# 需要 URL 级（路径级）拦截时，把主机名加到下面并去掉行首 #（每行可写多个，逗号分隔）：
#   - 只想解密某几个主机：hostname = %APPEND% ads.example.com, *.ads.example.net
#   - 排除某个主机：      hostname = %INSERT% -pay.example.com
# 风险提示：被解密的主机，其 Cookie、令牌、密码都会经过 FlClash；证书固定的应用会连接失败。
# 需要在 FlClash 中生成并信任 CA 证书（配置 → MITM → 选项）后，解密才会成功。

[URL Rewrite]
# 默认没有 URL 级规则。启用上面某个主机名的解密后，可在此按 Surge 语法添加，例如：
# ^https?://ads\\.example\\.com/ads/ reject
# ^https?://ads\\.example\\.com/banner\\.js reject-img
# 说明：规则在请求阶段匹配完整 URL；reject 直接拒绝，reject-img 返回 1x1 GIF，
#       reject-dict 返回 {}，reject-200 返回空 200，302/307 重定向到给定 URL。

[Rule]
# ---------------------------------------------------------------------------
# 白名单区（默认全部注释）。模块规则排在配置自身规则之前，所以白名单必须写在本模块内。
# 取消注释即可放行；注意 DIRECT 表示强制直连，会覆盖你配置里对该域名的分流规则。
# DOMAIN-SUFFIX,example.com,DIRECT
# DOMAIN,ads.example.com,DIRECT
# ---------------------------------------------------------------------------
# 广告与追踪域名（默认启用，共 __COUNT__ 条）
# 语义：DOMAIN-SUFFIX 匹配该域名及其子域，不会影响其父域名。
# 来源交集：AdGuard DNS filter ∩ (Peter Lowe ∪ AdAway)
"""


def build(sources: Path, out_dir: Path, reports: Path) -> dict:
    ag_text = (sources / "adguard_dns_filter_1.txt").read_text(encoding="utf-8", errors="replace")
    pgl_text = (sources / "pgl_yoyo_hosts.txt").read_text(encoding="utf-8", errors="replace")
    adw_text = (sources / "adaway_hosts.txt").read_text(encoding="utf-8", errors="replace")

    ag, ag_skipped = parse_adguard_dns(ag_text)
    pgl, pgl_skipped = parse_hosts(pgl_text)
    adw, adw_skipped = parse_hosts(adw_text)

    consensus = ag & (pgl | adw)
    stats = {
        "adguard_dns_domains": len(ag),
        "pgl_domains": len(pgl),
        "adaway_domains": len(adw),
        "consensus_raw": len(consensus),
        "skipped": {
            "adguard_dns": dict(ag_skipped),
            "pgl": dict(pgl_skipped),
            "adaway": dict(adw_skipped),
        },
    }

    dropped = Counter()
    kept: set[str] = set()
    for d in sorted(consensus):
        if d in PROTECTED_SUFFIXES:
            dropped["protected-suffix"] += 1
            continue
        kept.add(d)

    # 去冗余：被更短后缀条目覆盖的域名不再单独成条
    final: list[str] = []
    for d in sorted(kept):
        parent = covered_by_shorter(d, kept)
        if parent:
            dropped["covered-by-shorter-entry"] += 1
            continue
        final.append(d)

    stats["dropped"] = dict(dropped)
    stats["final_rules"] = len(final)

    today = dt.date.today().isoformat()
    lines = [HEADER.replace("__COUNT__", str(len(final))).replace("__DATE__", today)]
    for d in final:
        lines.append(f"DOMAIN-SUFFIX,{d},REJECT\n")

    out_dir.mkdir(parents=True, exist_ok=True)
    module_path = out_dir / "FlClash-MITM-AdBlock.sgmodule"
    module_path.write_text("".join(lines), encoding="utf-8", newline="\n")

    # 规则清单（辅助产物）
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "rules_manifest.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["domain", "rule", "in_adguard_dns", "in_pgl", "in_adaway"])
        for d in final:
            w.writerow([d, f"DOMAIN-SUFFIX,{d},REJECT", d in ag, d in pgl, d in adw])

    stats["module_path"] = str(module_path)
    stats["module_bytes"] = module_path.stat().st_size
    stats["module_lines"] = len(module_path.read_text(encoding="utf-8").splitlines())
    stats["generated"] = dt.datetime.now().isoformat(timespec="seconds")
    (reports / "build_report.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="sources")
    ap.add_argument("--out", default="modules")
    ap.add_argument("--reports", default="reports")
    args = ap.parse_args()
    stats = build(Path(args.sources), Path(args.out), Path(args.reports))
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
