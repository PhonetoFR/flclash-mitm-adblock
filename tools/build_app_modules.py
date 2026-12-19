#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把社区维护的 Loon 插件（fmz200/wool_scripts，GPL-3.0）转换成 FlClash 可导入的 Surge 模块。

只做「可静态转换」的部分：
  Loon/QX 重写行            -> [URL Rewrite] / [Body Rewrite] / [Map Local]
  Loon 新语法 if…then       -> 同上
  [Rule] 域名/URL 规则      -> [Rule]
  [MitM] hostname           -> [MITM] hostname = %APPEND%
一律跳过（并计数）：
  [Script]、远程 jq 文件、gRPC 正文改写、参数占位符、命名策略、不可读的行。

每个 App 生成一个独立模块，便于单独启用/排查。
"""
from __future__ import annotations

import argparse
import base64
import fnmatch
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

REPO = "https://github.com/fmz200/wool_scripts"
RAW_BASE = "https://raw.githubusercontent.com/fmz200/wool_scripts/main/Loon/plugin/split"

APP_NAMES = {
    "bilibili.lpx": "哔哩哔哩",
    "WeChatOfficialAccount.lpx": "微信公众号",
    "WeiBo.lpx": "微博",
    "Xiaohongshu.lpx": "小红书",
    "Zhihu.lpx": "知乎",
    "NetEaseCloudMusic.lpx": "网易云音乐",
    "BaiduTieba.lpx": "百度贴吧",
    "QQMusic.lpx": "QQ音乐",
    "TencentAds.lpx": "腾讯广告联盟",
    "AdAlliance.lpx": "广告联盟",
    "Ximalaya.lpx": "喜马拉雅",
    "Kuaishou.lpx": "快手",
    "JD.com.lpx": "京东",
    "Meituan.lpx": "美团",
    "Taobao.lpx": "淘宝",
    "ByteDance.lpx": "字节跳动",
    "Youku.lpx": "优酷",
    "iQIYI.lpx": "爱奇艺",
    "TencentVideo.lpx": "腾讯视频",
    "MangoTV.lpx": "芒果TV",
    "FanQieNovel.lpx": "番茄小说",
    "QiDianReading.lpx": "起点读书",
    "KuGouMusic.lpx": "酷狗音乐",
    "KuwoMusic.lpx": "酷我音乐",
    "MiguVideo.lpx": "咪咕视频",
    "Pinduoduo.lpx": "拼多多",
    "Eleme.lpx": "饿了么",
    "XianYu.lpx": "闲鱼",
    "SMZDM.lpx": "什么值得买",
    "Douban.lpx": "豆瓣",
    "Hupu.lpx": "虎扑",
    "MaoYan.lpx": "猫眼",
    "Damai.lpx": "大麦",
    "BaiduMaps.lpx": "百度地图",
    "AutoNavi.lpx": "高德地图",
    "NetEaseNews.lpx": "网易新闻",
    "TencentNews.lpx": "腾讯新闻",
    "Ctrip.lpx": "携程",
    "Qunar.lpx": "去哪儿",
    "Hema.lpx": "盒马",
    "LuckinCoffee.lpx": "瑞幸咖啡",
    "QQBrowser.lpx": "QQ浏览器",
    "DingTalk.lpx": "钉钉",
}

BUILTIN_POLICIES = {
    "DIRECT", "REJECT", "REJECT-DROP", "REJECT-NO-DROP", "REJECT-TINYGIF",
    "REJECT-IMG", "REJECT-DICT", "REJECT-ARRAY", "REJECT-200", "REJECT-VIDEO",
}
RULE_TYPES = {
    "DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD", "IP-CIDR",
    "IP-CIDR6", "DEST-PORT", "DST-PORT", "SRC-PORT", "URL-REGEX", "USER-AGENT",
    "PROCESS-NAME", "GEOIP", "IP-ASN", "NETWORK",
}
REJECT_MAP = {
    "reject": "reject",
    "reject_dict": "reject-dict",
    "reject-dict": "reject-dict",
    "reject_img": "reject-img",
    "reject-img": "reject-img",
    "reject_array": "reject-array",
    "reject-array": "reject-array",
    "reject_200": "reject-200",
    "reject-200": "reject-200",
    "reject_video": "reject-200",
    "reject-tinygif": "reject-img",
}

NEW_SYNTAX = re.compile(r"^(request|response)\s+if\s+(.+?)\s+then\s+(.+)$", re.I)
COND_REGEX = re.compile(r"^\$\{url\}\s*~=\s*/(.+)/([a-z]*)$")
COND_EQUAL = re.compile(r"^\$\{url\}\s*==\s*\"(.+)\"$")

# 伪造会员/鉴权状态的改写一律剔除（任务要求：不采用绕过应用鉴权的规则）
PRIVILEGE = re.compile(
    r"(?i)(due_date|svip|is_vip|vip\s*\|=|\.vip\b[^']*status\s*[:=]|role\s*:\s*\d+|member_status)"
)


def is_privilege_spoof(text: str) -> bool:
    return bool(PRIVILEGE.search(text))


def unescape_pattern(p: str) -> str:
    """把 PCRE 写法整理成 Rust 正则可用的写法。"""
    p = p.replace("\\/", "/")
    return p


def host_of(pattern: str) -> str | None:
    p = unescape_pattern(pattern)
    m = re.match(r"^\^?https?://((?:[A-Za-z0-9_\-]|\\\.)+)", p)
    if not m:
        return None
    host = m.group(1).replace("\\.", ".").lower().strip(".")
    if not host or "." not in host:
        return None
    return host


def covered(host: str, entries: list[str]) -> bool:
    for e in entries:
        e = e.strip().lstrip("-")
        if not e:
            continue
        e = e.split(":")[0]
        if e == host or fnmatch.fnmatch(host, e):
            return True
    return False


def field(value: str) -> str:
    """需要时给字段加双引号（内核按空格切分，双引号内的空格算一个字段）。"""
    if value == "" or re.search(r"[\s\"]", value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def unquote_arg(text: str, delim: str) -> str:
    """反引号内容原样取用；双引号内容按 Loon/QX 的写法还原转义。"""
    if delim == "`":
        return text
    return text.replace('\\"', '"').replace("\\\\", "\\")


def split_actions(action: str) -> list[str]:
    """按 Loon 的 `|` 串联切分动作，但不切反引号/引号里的 `|`（jq 表达式大量使用管道）。"""
    parts: list[str] = []
    buf: list[str] = []
    tick = quote = False
    for ch in action:
        if ch == "`":
            tick = not tick
        elif ch == '"' and not tick:
            quote = not quote
        elif ch == "|" and not tick and not quote:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    parts.append("".join(buf).strip())
    return [p for p in parts if p]


class Converter:
    def __init__(self, path: Path, app: str):
        self.path = path
        self.app = app
        self.text = path.read_text(encoding="utf-8", errors="replace")
        self.url_rewrite: list[str] = []
        self.body_rewrite: list[str] = []
        self.map_local: list[str] = []
        self.rules: list[str] = []
        self.hosts: list[str] = []
        self.declared_hosts: list[str] = []
        self.stats: Counter[str] = Counter()
        self.notes: list[str] = []
        self.raw_url = ""
        self.raw_date = ""

    # --- 解析 -------------------------------------------------------------
    def parse(self) -> None:
        section = None
        for raw in self.text.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#!raw-url="):
                self.raw_url = line.split("=", 1)[1].strip()
                continue
            if line.startswith("#!date="):
                self.raw_date = line.split("=", 1)[1].strip()
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip().lower()
                continue
            if line.startswith(("#", "//", ";")):
                continue
            if section == "rewrite":
                self.rewrite_line(line)
            elif section == "rule":
                self.rule_line(line)
            elif section in ("mitm",):
                self.mitm_line(line)
            elif section == "script":
                self.stats["skip:script-section"] += 1
            elif section in ("argument", "host", "general"):
                self.stats[f"skip:{section}-section"] += 1
            else:
                self.stats["skip:other-section"] += 1

    def mitm_line(self, line: str) -> None:
        key, _, value = line.partition("=")
        if key.strip().lower() != "hostname":
            self.stats["skip:mitm-other-key"] += 1
            return
        for item in value.split(","):
            item = item.strip()
            if item and item not in self.declared_hosts:
                self.declared_hosts.append(item)

    # --- 重写 -------------------------------------------------------------
    def rewrite_line(self, line: str) -> None:
        # 只有 ${参数} 占位符才跳过；新语法里的 ${url} 是条件变量，必须保留
        if "${" in line.replace("${url}", ""):
            self.stats["skip:argument-placeholder"] += 1
            return
        m = NEW_SYNTAX.match(line)
        if m:
            self.new_syntax(m.group(2).strip(), m.group(3).strip())
            return
        self.legacy(line)

    def new_syntax(self, condition: str, action: str) -> None:
        if "&&" in condition or "||" in condition:
            self.stats["skip:complex-condition"] += 1
            return
        pattern = None
        m = COND_REGEX.match(condition)
        if m:
            pattern = m.group(1)
            if "i" in m.group(2):
                pattern = "(?i)" + pattern
        else:
            m = COND_EQUAL.match(condition)
            if m:
                pattern = re.escape(m.group(1))
        if pattern is None:
            self.stats["skip:unknown-condition"] += 1
            return
        pattern = unescape_pattern(pattern)

        if self.app == "哔哩哔哩":
            # 替换 tracker 地址曾使 Android 播放器构造出非法 URI。
            if "/x/pd-proxy/tracker" in pattern or "/xlive/open-interface/v2/tracker/conf" in pattern:
                self.stats["skip:bilibili-tracker"] += 1
                return
            # 不清空 HTTPDNS 结果，也不触碰装扮和番剧付费入口。
            if any(part in pattern for part in ("/resolve", "/x/resource/show/skin", "/pgc/view/v2/app/season")):
                self.stats["skip:bilibili-non-ad"] += 1
                return

        # 上游对「纯广告 gRPC 接口」用空 gRPC 帧 + grpc-status:0 应答。
        # 静态模块使用本地映射（Map Local），前提是 MITM 打开 h2。
        # 只转换「空帧」这种无副作用的应答；非空帧会改变 App 状态（如青少年模式、默认搜索词），跳过。
        gm = re.match(
            r'^response\.body\.mock\("text",\s*(`|")([^`"]+)\1,\s*(\d+),\s*true\)\s*\|\s*'
            r'response\.header\.set\("grpc-status",\s*"0"\)$',
            action,
        )
        if gm:
            data, status = gm.group(2), gm.group(3)
            try:
                raw = base64.b64decode(data, validate=True)
            except Exception:  # noqa: BLE001
                self.stats["skip:grpc-mock-invalid"] += 1
                return
            if raw != b"\x00\x00\x00\x00\x00":
                self.stats["skip:grpc-mock-non-empty"] += 1
                return
            # 放宽主机（上游脚本同时覆盖 grpc.biliapi.net 与 app.bilibili.com）并允许带端口；
            # 补上 gRPC 客户端要求的 Content-Type，避免客户端丢弃本地应答。
            wide = re.sub(
                r"^\^https://grpc\\\.biliapi\\\.net/",
                r"^https://(grpc\\.biliapi\\.net|app\\.bilibili\\.com)(:\\d+)?/",
                pattern,
            )
            self.map_local.append(
                f'{field(wide)} data-type=base64 data="{data}" '
                f'status-code={status} header="Content-Type:application/grpc|grpc-status:0"'
            )
            self.stats["map-local-grpc"] += 1
            return

        if "script(" in action or "jq_file(" in action:
            self.stats["skip:script-or-jq-file"] += 1
            return
        if "response.header" in action or "request.header" in action:
            self.stats["skip:header-edit"] += 1
            return

        parts = split_actions(action)
        handled = False
        for part in parts:
            if self.apply_action(pattern, part):
                handled = True
        if not handled:
            self.stats["skip:unsupported-action"] += 1

    def apply_action(self, pattern: str, action: str) -> bool:
        m = re.match(r"^(reject\w*)\((\d+)?\)$", action, re.I)
        if m:
            name = REJECT_MAP.get(m.group(1).lower())
            if not name:
                self.stats["skip:unknown-reject"] += 1
                return False
            self.url_rewrite.append(f"{field(pattern)} {name}")
            self.stats["url-rewrite"] += 1
            return True
        m = re.match(r"^response\.json\.jq\((`|\")(.+)\1\)$", action, re.S)
        if m:
            expr = unquote_arg(m.group(2), m.group(1))
            if is_privilege_spoof(expr):
                self.stats["skip:privilege-spoof"] += 1
                return False
            self.body_rewrite.append(f"http-response-jq {field(pattern)} '{expr}'")
            self.stats["body-rewrite-jq"] += 1
            return True
        m = re.match(r"^response\.json\.delete\((.+)\)$", action, re.S)
        if m:
            paths = re.findall(r'"([^"]+)"', m.group(1))
            if not paths:
                self.stats["skip:json-delete-unparsed"] += 1
                return False
            expr = " | ".join(f"del(.{p})" for p in paths)
            if is_privilege_spoof(expr):
                self.stats["skip:privilege-spoof"] += 1
                return False
            self.body_rewrite.append(f"http-response-jq {field(pattern)} '{expr}'")
            self.stats["body-rewrite-jq"] += 1
            return True
        m = re.match(
            r'^response\.body\.mock\("(\w+)",\s*(`|")(.+)\2,\s*(\d+)(?:,\s*(\w+))?\)$',
            action,
            re.S,
        )
        if m:
            kind, delim, data, status, flag = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
            if flag or kind != "json":
                self.stats["skip:grpc-or-non-json-mock"] += 1
                return False
            if is_privilege_spoof(data):
                self.stats["skip:privilege-spoof"] += 1
                return False
            try:
                minified = json.dumps(
                    json.loads(unquote_arg(data, delim)), ensure_ascii=False, separators=(",", ":")
                )
            except json.JSONDecodeError:
                self.stats["skip:mock-json-invalid"] += 1
                return False
            self.map_local.append(
                f'{field(pattern)} data-type=json data="{minified}" status-code={status}'
            )
            self.stats["map-local"] += 1
            return True
        m = re.match(r"^response\.body\.replace\((.+)\)$", action, re.S)
        if m:
            pairs = re.findall(r'/((?:[^/\\]|\\.)*)/\s*,\s*"([^"]*)"', m.group(1))
            if not pairs:
                self.stats["skip:body-replace-unparsed"] += 1
                return False
            args = " ".join(f"{field(a)} {field(b)}" for a, b in pairs)
            self.body_rewrite.append(f"http-response {field(pattern)} {args}")
            self.stats["body-rewrite-replace"] += 1
            return True
        self.stats["skip:unsupported-action"] += 1
        return False

    def legacy(self, line: str) -> None:
        if re.search(r"\bscript-(request|response)-body\b", line):
            self.stats["skip:script-line"] += 1
            return
        m = re.match(r"^(\S+)\s+(?:url\s+)?(?:response-body-json-jq|jsonjq-response-body)\s+(.+)$", line)
        if m:
            pattern = unescape_pattern(m.group(1))
            expr = m.group(2).strip()
            if len(expr) >= 2 and expr[0] == expr[-1] and expr[0] in "'\"":
                expr = expr[1:-1]
            self.body_rewrite.append(f"http-response-jq {field(pattern)} '{expr}'")
            self.stats["body-rewrite-jq"] += 1
            return
        m = re.match(r"^(\S+)\s+(?:url\s+)?response-body\s+(\S+)\s+response-body\s+(.+)$", line)
        if m:
            pattern = unescape_pattern(m.group(1))
            self.body_rewrite.append(
                f"http-response {field(pattern)} {field(m.group(2))} {field(m.group(3).strip())}"
            )
            self.stats["body-rewrite-replace"] += 1
            return
        m = re.match(r"^(\S+)\s+(?:url\s+)?(302|307)\s+(\S+)$", line)
        if m:
            pattern = unescape_pattern(m.group(1))
            self.url_rewrite.append(f"{field(pattern)} {field(m.group(3))} {m.group(2)}")
            self.stats["url-rewrite"] += 1
            return
        m = re.match(r"^(\S+)\s+(?:url\s+)?(reject(?:-[a-z0-9]+)?)$", line, re.I)
        if m:
            pattern = unescape_pattern(m.group(1))
            name = REJECT_MAP.get(m.group(2).lower(), m.group(2).lower())
            self.url_rewrite.append(f"{field(pattern)} {name}")
            self.stats["url-rewrite"] += 1
            return
        self.stats["skip:unparsed-rewrite"] += 1

    # --- 规则 -------------------------------------------------------------
    def rule_line(self, line: str) -> None:
        parts = [p.strip() for p in line.split(",")]
        kind = parts[0].upper()
        if self.app == "哔哩哔哩" and len(parts) >= 2:
            # 仅剔除已知的 DNS、备用 API 和全局端口规则，保留后续新增的广告域名。
            target = parts[1].lower()
            if (kind == "DOMAIN" and target in {
                "dns.google", "api.biliapi.com", "app.biliapi.com", "api.biliapi.net", "app.biliapi.net",
            }) or (kind in {"DEST-PORT", "DST-PORT"} and target in {"4480", "4483", "9102"}):
                self.stats["skip:bilibili-network"] += 1
                return
        if kind not in RULE_TYPES and kind not in ("AND", "OR", "NOT"):
            self.stats["skip:rule-type"] += 1
            return
        policy = parts[2].upper() if len(parts) > 2 else "DIRECT"
        if policy not in BUILTIN_POLICIES:
            self.stats["skip:rule-named-policy"] += 1
            return
        self.rules.append(line)
        self.stats["rule"] += 1

    # --- 主机名 -----------------------------------------------------------
    def resolve_hosts(self) -> None:
        declared = list(self.declared_hosts)
        needed: list[str] = []
        underived = 0
        lines = list(self.url_rewrite) + list(self.body_rewrite) + list(self.map_local)
        lines += [r for r in self.rules if r.upper().startswith("URL-REGEX")]
        for line in lines:
            pattern = line.split()[1] if line.startswith("http-") else line.split()[0]
            pattern = pattern.strip('"')
            if self.app == "哔哩哔哩":
                # 仅为这两个已知的组合正则展开主机，避免回退到全部声明（包括 www）。
                if pattern.startswith(r"^https://(grpc\.biliapi\.net|app\.bilibili\.com)"):
                    needed.extend(["grpc.biliapi.net", "app.bilibili.com"])
                    continue
                if pattern.startswith(r"^https://ap[ip]\.bilibili\.com/"):
                    needed.extend(["api.bilibili.com", "app.bilibili.com"])
                    continue
            host = host_of(pattern)
            if host is None:
                underived += 1
                continue
            if host not in needed:
                needed.append(host)

        if underived:
            # 有规则推不出主机名：保守起见保留上游声明的全部主机名
            hosts = declared + [h for h in needed if not covered(h, declared)]
            unused = [h for h in declared if not any(covered(n, [h]) for n in needed)]
            if unused:
                self.notes.append(
                    "以下主机名没有被本模块任何已转换的规则引用（上游为脚本/无法推导主机名的规则准备），"
                    "可按需删除以缩小解密范围：" + ", ".join(unused)
                )
        else:
            hosts = [h for h in declared if any(covered(n, [h]) for n in needed)]
            hosts += [h for h in needed if not covered(h, hosts)]
            dropped = [h for h in declared if h not in hosts]
            if dropped:
                self.notes.append(
                    "已剔除上游声明但本模块无对应规则的主机名（缩小解密范围）：" + ", ".join(dropped)
                )
        self.hosts = hosts

    # --- 输出 -------------------------------------------------------------
    def render(self) -> str:
        name = f"FlClash MITM 应用内广告 · {self.app}"
        src = self.raw_url or f"{RAW_BASE}/"
        out = [
            f"#!name={name}",
            f"#!desc=来自 fmz200/wool_scripts 的 {self.app} 去广告规则，已转换为 FlClash 可读语法。"
            f"仅保留 URL 重写/响应体改写/本地映射/域名规则；脚本、远程 jq、gRPC 改写已跳过。",
            "#!author=converted by tools/build_app_modules.py",
            "#!category=应用内广告",
            "",
            "# ---------------------------------------------------------------------------",
            f"# 规则来源：{REPO}（GPL-3.0）",
            f"# 原文件：{src}",
            f"# 原插件日期：{self.raw_date or '未知'}；本次转换：2026-12-19",
            "# 前置条件：",
            "#   1. 配置 → MITM → 打开「HTTPS 解密」总开关（模块只在总开关开启时生效）",
            "#   2. 配置 → MITM → 选项 → 生成并安装/信任 CA 证书",
            "#   3. Android：非 root 只能装用户证书，App 不信任用户证书，",
            "#      把这些主机写进 hostname 会让对应 App 连接失败 —— 需要 root（系统证书）",
            "# 风险：证书固定（cert pinning）的 App 会连接失败；被解密主机的 Cookie/令牌/密码",
            "#       都会经过 FlClash；MITM 有性能与耗电代价；App 改版后规则可能失效。",
            "# 维护：某条规则误伤就注释掉它；整个 App 出问题就关掉这个模块的开关。",
            "# ---------------------------------------------------------------------------",
            "",
            "[MITM]",
            f"hostname = %APPEND% {', '.join(self.hosts)}" if self.hosts else "# 原插件未声明主机名",
            "",
        ]
        if self.url_rewrite:
            out += ["[URL Rewrite]"] + self.url_rewrite + [""]
        if self.body_rewrite:
            out += ["[Body Rewrite]"] + self.body_rewrite + [""]
        if self.map_local:
            out += ["[Map Local]"] + self.map_local + [""]
        if self.rules:
            out += ["[Rule]"] + self.rules + [""]
        for note in self.notes:
            out.append(f"# 备注：{note}")
        return "\n".join(out).rstrip() + "\n"


def build(sources: Path, out_dir: Path, reports: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    summary: dict = {"modules": [], "skipped_modules": [], "generated": "2026-12-19"}
    for path in sorted(sources.glob("fmz200_*.lpx")):
        app = APP_NAMES.get(path.name.replace("fmz200_", ""))
        if app is None:
            continue
        conv = Converter(path, app)
        conv.parse()
        conv.resolve_hosts()
        if not (conv.url_rewrite or conv.body_rewrite or conv.map_local or conv.rules):
            summary["skipped_modules"].append({
                "app": app,
                "source": conv.raw_url or str(path),
                "reason": "上游插件没有任何可静态转换的规则（多为脚本或整段注释）",
                "stats": dict(conv.stats),
            })
            continue
        if any(r.upper().startswith("URL-REGEX") for r in conv.rules) and not conv.hosts:
            conv.notes.append(
                "含 URL-REGEX 规则但没有主机名：HTTPS 下不会生效，只对明文 HTTP 生效"
            )
        text = conv.render()
        target = out_dir / f"FlClash-MITM-AppAds-{path.stem.replace('fmz200_', '')}.sgmodule"
        target.write_text(text, encoding="utf-8", newline="\n")
        summary["modules"].append({
            "app": app,
            "module": str(target),
            "source": conv.raw_url or str(path),
            "source_date": conv.raw_date,
            "hosts": conv.hosts,
            "url_rewrite": len(conv.url_rewrite),
            "body_rewrite": len(conv.body_rewrite),
            "map_local": len(conv.map_local),
            "rules": len(conv.rules),
            "stats": dict(conv.stats),
            "notes": conv.notes,
        })
    (reports / "app_modules_report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="sources/community")
    ap.add_argument("--out", default="modules/apps")
    ap.add_argument("--reports", default="reports")
    args = ap.parse_args()
    summary = build(Path(args.sources), Path(args.out), Path(args.reports))
    for m in summary["modules"]:
        print(
            f"{m['app']:<12} hosts={len(m['hosts']):<3} url={m['url_rewrite']:<3} "
            f"body={m['body_rewrite']:<3} map={m['map_local']:<2} rule={m['rules']:<3} "
            f"skip={sum(v for k, v in m['stats'].items() if k.startswith('skip'))}"
        )


if __name__ == "__main__":
    main()
