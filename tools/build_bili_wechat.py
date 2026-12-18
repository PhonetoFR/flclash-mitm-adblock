#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「只屏蔽哔哩哔哩 + 微信广告」的合并模块。

从已生成的三个模块里按「广告相关」挑出规则，剔除与广告无关、可能误伤的上游规则：
  * 剔除：dns.google、api/app.biliapi.* 域名拒绝、直播 P2P 端口与 tracker、装扮、付费入口、resolve 改写
  * 主机名收窄为规则实际用到的主机（不再解密 grpc.biliapi.net / www.bilibili.com）
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

BILI = "modules/apps/FlClash-MITM-AppAds-bilibili.sgmodule"
WECHAT_MP = "modules/apps/FlClash-MITM-AppAds-WeChatOfficialAccount.sgmodule"
WECHAT_HOSTS = "modules/FlClash-WeChat-AdHosts.sgmodule"

# 只保留这些关键词命中的 B 站规则（广告/推广相关）
BILI_KEEP = re.compile(
    r"(get_shopping_info|large_card_material|pgc/page/channel|x/v2/splash/|x/v2/feed/index"
    r"|x/resource/top/activity|v2/search/square|vip/ads/materials|pgc/activity/deliver"
    r"|TFInfo|PlayPause|ViewEndPage)"
)

HEADER = """#!name=FlClash MITM 广告拦截 · 哔哩哔哩 + 微信
#!desc=只处理 B 站与微信的广告：B 站信息流/开屏/频道横幅/直播电商卡片，微信广告主域与腾讯广告联盟素材、公众号文章广告。需要 MITM 解密与系统证书。
#!author=converted by tools/build_bili_wechat.py
#!category=广告拦截

# ---------------------------------------------------------------------------
# 规则来源（GPL-3.0，见仓库 NOTICE.md）：
#   B 站：https://github.com/fmz200/wool_scripts  Loon/plugin/split/partB/bilibili.lpx（2026-11-05）
#   公众号：同仓库 Loon/plugin/split/partW/WeChatOfficialAccount.lpx（2026-11-11）
#   微信/腾讯广告联盟域名：https://github.com/k6nfmm7dbr-commits/wechat-lite（2026-10-06）
#         与同仓库 Loon/plugin/WeChatMiniAds.plugin（2024-09-27）
#
# 与上游的差异（为了「只屏蔽广告、不误伤」）：
#   * 剔除了与广告无关的规则：dns.google、api/app.biliapi.* 域名拒绝、直播 P2P 端口(4480/4483/9102)、
#     tracker/stun 改写、装扮(common_equip)、付费入口(payment)、resolve 改写
#   * 主机名只保留规则实际用到的：grpc.biliapi.net / app.bilibili.com / api.bilibili.com /
#     api.live.bilibili.com / line3-h5-mobile-api.biligame.com / mp.weixin.qq.com
#
# gRPC 相关（暂停广告、播放结束页广告、详情页推广位）：
#   内核不改写 gRPC 正文，但实测可以对 gRPC 请求做本地映射（Map Local 返回空 gRPC 帧 + grpc-status:0）。
#   前提：配置 → MITM → 选项 → 打开「HTTP/2」。h2 关闭时内核不向客户端提供 HTTP/2，gRPC 不会被解密，
#   这些规则不会生效（本仓库 tools/functional_test_grpc.py 有实测记录）。
#   解密 grpc.biliapi.net 会让 B 站全部 gRPC 流量被解密（耗电、证书固定风险）；若 B 站异常，
#   把 hostname 里的 grpc.biliapi.net 删掉即可（同时失去这三条规则）。
#   * 不含任何脚本、远程 jq 文件、鉴权类改写
#
# 前置条件：配置 → MITM → 打开「HTTPS 解密」；B 站与公众号规则需要解密，CA 须为系统信任。
# 效果边界：
#   * B 站视频详情页、评论区等走 gRPC 的广告去不掉（内核不改写 gRPC 正文）
#   * 微信朋友圈广告去不掉（数据走 MMTLS，代理层读不到）；域名规则只能减少素材加载，广告位可能留白
#   * 公众号文章广告规则上游标注「可能已失效」，需实机确认
# 维护：某条规则误伤就注释掉它；整个模块出问题就关掉开关。
# ---------------------------------------------------------------------------

[MITM]
hostname = %APPEND% grpc.biliapi.net, app.bilibili.com, api.bilibili.com, api.live.bilibili.com, line3-h5-mobile-api.biligame.com, mp.weixin.qq.com

[URL Rewrite]
{url_rewrite}

[Body Rewrite]
{body_rewrite}

[Map Local]
{map_local}

[Rule]
# 微信广告主域、腾讯广告联盟（广点通）素材与上报、小程序广告素材
{wechat_rules}
"""


def sections(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    current = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip().lower()
            out.setdefault(current, [])
            continue
        if current:
            out[current].append(line)
    return out


def build(root: Path, out: Path) -> dict:
    bili = sections(root / BILI)
    mp = sections(root / WECHAT_MP)
    hosts = sections(root / WECHAT_HOSTS)

    bili_url = [l for l in bili.get("url rewrite", []) if BILI_KEEP.search(l)]
    bili_body = [l for l in bili.get("body rewrite", []) if BILI_KEEP.search(l)]
    bili_map = [l for l in bili.get("map local", []) if BILI_KEEP.search(l)]

    mp_url = mp.get("url rewrite", [])
    mp_body = mp.get("body rewrite", [])
    wechat_rules = hosts.get("rule", [])

    dropped = {
        "bili_url_rewrite_dropped": [l for l in bili.get("url rewrite", []) if l not in bili_url],
        "bili_body_rewrite_dropped": [l for l in bili.get("body rewrite", []) if l not in bili_body],
        "bili_map_local_dropped": [l for l in bili.get("map local", []) if l not in bili_map],
        "bili_rule_dropped": bili.get("rule", []),
    }

    text = HEADER.format(
        url_rewrite="\n".join(bili_url + mp_url),
        body_rewrite="\n".join(bili_body + mp_body),
        map_local="\n".join(bili_map),
        wechat_rules="\n".join(wechat_rules),
    )
    out.write_text(text, encoding="utf-8", newline="\n")
    return {
        "module": str(out),
        "url_rewrite": len(bili_url) + len(mp_url),
        "body_rewrite": len(bili_body) + len(mp_body),
        "map_local": len(bili_map),
        "rule": len(wechat_rules),
        "dropped": dropped,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="modules/FlClash-MITM-BiliWeChat.sgmodule")
    args = ap.parse_args()
    stats = build(Path(args.root), Path(args.root) / args.out)
    print(f"已生成 {stats['module']}")
    print(f"URL 重写 {stats['url_rewrite']} / 响应体改写 {stats['body_rewrite']} / "
          f"本地映射 {stats['map_local']} / 域名规则 {stats['rule']}")
    for key, lines in stats["dropped"].items():
        if lines:
            print(f"  剔除 {key}: {len(lines)} 条")
            for l in lines:
                print("     -", l[:110])


if __name__ == "__main__":
    main()
