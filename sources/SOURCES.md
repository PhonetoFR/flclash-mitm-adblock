# 资源清单（全部为本次实际下载/访问，日期为实际获取日期）

| 资源 | URL | 获取日期 | 原始格式 | 维护状态 | 本次用途 |
| --- | --- | --- | --- | --- | --- |
| AdGuard DNS filter (filter_1) | https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt | 2026-12-18 | AdGuard 过滤语法（`\|\|domain^`），文件头写明 Version 1.0.90.48、Last modified 2026-12-18T15:09:21Z，由 hostlist-compiler v3.0.0 编译 | 活跃（AdGuard 官方每日构建） | 规则来源之一（域名侧） |
| AdGuard Base filter (filter_2) | https://raw.githubusercontent.com/AdguardTeam/FiltersRegistry/master/filters/filter_2_Base/filter.txt | 2026-12-18 | AdGuard 过滤语法（含大量元素隐藏/正则/修饰符规则） | 活跃（AdGuard 官方） | 仅用于分析「URL 路径级规则」规模，未采用其规则 |
| Peter Lowe ad servers | https://pgl.yoyo.org/adservers/serverlist.php?hostformat=hosts&showintro=0&mimetype=plaintext | 2026-12-18 | hosts 格式，文件头写明 last updated Fri, 18 Dec 2026、entries 3578 | 活跃（长期维护） | 规则来源之一（交叉验证） |
| AdAway default blocklist | https://adaway.org/hosts.txt | 2026-12-18 | hosts 格式，CC Attribution 3.0 | 活跃 | 规则来源之一（交叉验证） |
| Surge Manual — Module | https://manual.nssurge.com/profile/module.html | 2026-12-19 | HTML | 官方文档 | 确认 Surge 模块语法、可用段、`#!name`、`{{{参数}}}` |
| Surge Manual — URL Rewrite | https://manual.nssurge.com/http/url-rewrite.html | 2026-12-19 | HTML | 官方文档 | 确认 `模式 替换 302` / `模式 _ reject` 语法 |
| Surge Manual — HTTPS Decryption (MITM) | https://manual.nssurge.com/http/mitm.html | 2026-12-19 | HTML | 官方文档 | 确认 `hostname` 通配/排除/`hostname-disabled`、证书固定风险 |
| Surge Manual — Rule System Overview | https://manual.nssurge.com/rules/overview.html | 2026-12-19 | HTML | 官方文档 | 确认规则行语法与内联注释 |
| Surge Manual — Requirement Expressions | https://manual.nssurge.com/profile/requirement.html | 2026-12-19 | HTML | 官方文档 | 确认 `#!REQUIREMENT`（本模块未使用） |
| Quantumult X sample.conf | https://raw.githubusercontent.com/crossutility/Quantumult-X/master/sample.conf | 2026-12-19 | QX 配置（v1.9.0 build 973 注释） | 官方样例 | 确认 `[rewrite_local]`/`[rewrite_remote]`/`[mitm] hostname` 写法 |
| FlClash 仓库（tag v0.9.6） | https://github.com/concord-net/FlClash | 2026-12-18/19 | Dart 源码 | 官方 | 模块导入、存储、UI、MITM 开关与证书流程 |
| Concord 内核（v0.9.6 固定的 submodule commit 1a5fa60） | https://github.com/concord-net/concord | 2026-12-18/19 | Rust 源码 + docs/compatibility.md | 官方 | 模块解析器、MITM 引擎、规则合成、限制说明 |

本地副本：`sources/`（过滤器原文）、`sources/docs/`（Surge 手册页面与 QX 样例）。

## 社区资源（应用内广告规则，本次实际下载）

| 资源 | URL | 获取日期 | 原始格式 | 维护状态 | 用途 |
| --- | --- | --- | --- | --- | --- |
| fmz200/wool_scripts（B 站、微博、小红书、知乎、网易云、QQ音乐、淘宝、京东、快手、喜马拉雅、字节、美团、贴吧、微信公众号等 Loon 插件） | https://github.com/fmz200/wool_scripts | 2026-12-19 | Loon 插件 `.lpx` | 活跃（仓库 2026-12-18 仍有推送，GPL-3.0） | 应用内广告模块的唯一规则来源 |
| ddgksf2013/Rewrite | https://github.com/ddgksf2013/Rewrite | 2026-12-19 | Quantumult X 片段 | 活跃但未声明许可证 | 仅用于交叉印证（其微信规则自标「已失效」「不含朋友圈 AD」），**未采用其规则** |
| Belcheck-QX-AdBlock 文档 | https://github.com/belcheckyoung/Belcheck-QX-AdBlock/blob/main/Docs/WeChatAdClean.md | 2026-12-19 | Markdown | 活跃 | 佐证「朋友圈/视频号广告未覆盖 MMTLS 内部数据」 |
| k6nfmm7dbr-commits/wechat-lite | https://github.com/k6nfmm7dbr-commits/wechat-lite | 2026-12-19 | Surge/Loon/Egern 模块 | 活跃 | 佐证腾讯广告联盟素材域名拦截的做法与副作用 |
| V2EX 讨论帖 | https://v2ex.com/t/1195944 | 2026-12-19 | 网页 | 社区讨论 | 佐证 MITM 耗电、微信青少年模式等实际体验 |
| Sparkle | [固定版本的 `viewunite/v1/view.proto`](https://github.com/kokoryh/Sparkle/blob/a3106ee4dafc5bd1e82747b9b847d815e4969e14/proto/bilibili/app/viewunite/v1/view.proto) | 2026-12-19 | Protobuf | 社区协议定义 | 视频页补充模块的字段参考，未引入上游脚本 |

本地副本：`sources/community/`（本次下载的原始插件文件）。
