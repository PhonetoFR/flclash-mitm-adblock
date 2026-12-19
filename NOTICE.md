# 第三方来源与许可

本仓库的模块使用以下公开资源。规则文件、协议参考和获取方式见 [资源清单](sources/SOURCES.md)；部分社区插件原文保留在 `sources/community/`。

| 模块 | 来源 | 许可 |
| --- | --- | --- |
| `modules/FlClash-MITM-AdBlock.sgmodule` | AdGuard DNS filter、AdGuard Base filter（仅分析）、Peter Lowe ad servers、AdAway hosts | AdGuard 过滤器为 GPL-3.0；AdAway 为 CC BY 3.0；Peter Lowe 列表见其 policy 页 |
| `modules/apps/*.sgmodule` | https://github.com/fmz200/wool_scripts 的 Loon 插件（`Loon/plugin/split/**.lpx`、`Loon/plugin/WeChatMiniAds.plugin`） | GPL-3.0 |
| `modules/FlClash-MITM-BiliWeChat.sgmodule` | 合并本仓库的 B 站、微信公众号和微信域名模块 | 各来源见本表对应条目 |
| `modules/FlClash-WeChat-AdHosts.sgmodule` | https://github.com/k6nfmm7dbr-commits/wechat-lite（`surge/wechat-lite.sgmodule`）与 fmz200 微信小程序插件 | 见各自仓库 |
| `modules/FlClash-Bili-VideoAds.stoverride` | 本仓库实现的内联脚本；字段定义参考 [Sparkle 的 `AIRelateAsyncReply`](https://github.com/kokoryh/Sparkle/blob/a3106ee4dafc5bd1e82747b9b847d815e4969e14/proto/bilibili/app/viewunite/v1/view.proto) | 本仓库脚本按 GPL-3.0 发布 |
| 文档与语法依据 | Surge Manual、Quantumult X sample.conf、FlClash 与 Concord 源码 | 各自所有，仅引用不转载 |

本项目按 **GPL-3.0** 发布（见 [LICENSE](LICENSE)）。第三方素材的许可见上表和相应上游。再分发时请保留来源和许可说明。

应用内广告模块的转换原则：

1. 只保留可静态转换的规则（URL 重写、响应体改写、本地映射、域名规则）；
2. **不引入上游脚本或远程 jq 文件**；独立的视频页补充模块内置本地脚本；
3. **剔除绕过应用鉴权的改写**（例如伪造会员状态）。
