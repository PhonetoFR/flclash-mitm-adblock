# 第三方来源与许可

本仓库的模块由以下第三方公开资源转换/派生而来，原始文件未随仓库分发（链接见 `sources/SOURCES.md`）。

| 模块 | 来源 | 许可 |
| --- | --- | --- |
| `modules/FlClash-MITM-AdBlock.sgmodule` | AdGuard DNS filter、AdGuard Base filter（仅分析）、Peter Lowe ad servers、AdAway hosts | AdGuard 过滤器为 GPL-3.0；AdAway 为 CC BY 3.0；Peter Lowe 列表见其 policy 页 |
| `modules/apps/*.sgmodule` | https://github.com/fmz200/wool_scripts 的 Loon 插件（`Loon/plugin/split/**.lpx`、`Loon/plugin/WeChatMiniAds.plugin`） | GPL-3.0 |
| `modules/FlClash-WeChat-AdHosts.sgmodule` | https://github.com/k6nfmm7dbr-commits/wechat-lite（`surge/wechat-lite.sgmodule`）与 fmz200 微信小程序插件 | 见各自仓库 |
| 文档与语法依据 | Surge Manual、Quantumult X sample.conf、FlClash 与 Concord 源码 | 各自所有，仅引用不转载 |

因此本仓库整体按 **GPL-3.0** 发布（见 `LICENSE`）。每个模块文件头部都写明了来源 URL 与原始日期。

转换过程中做了三件事，请在再分发时保留：

1. 只保留可静态转换的规则（URL 重写、响应体改写、本地映射、域名规则）；
2. **不引入任何脚本或远程 jq 文件**；
3. **剔除绕过应用鉴权的改写**（例如伪造会员状态）。
