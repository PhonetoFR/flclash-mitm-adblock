# 应用内广告模块（MITM 解密 + 响应体改写）

主模块 `modules/FlClash-MITM-AdBlock.sgmodule` 只做域名级拦截，不解密任何主机。
要在 App 内去掉广告（信息流、开屏、频道横幅等），必须解密对应业务域名并改写响应体，
B 站使用单文件 [FlClash-Bili-AdBlock.stoverride](../modules/FlClash-Bili-AdBlock.stoverride)。`modules/apps/` 另有 **38 个静态模块**，可按应用单独导入。

## 1. 规则来源与转换

| 项 | 内容 |
| --- | --- |
| 来源仓库 | https://github.com/fmz200/wool_scripts （GPL-3.0，2026-12 仍在更新） |
| 原始格式 | Loon 插件（`.lpx`），来源见 [NOTICE.md](../NOTICE.md) 和各模块头部 |
| 转换脚本 | `tools/build_app_modules.py` → `reports/app_modules_report.json` |
| 保留 | URL 重写（reject/reject-dict/reject-img/302）、响应体改写（jq、正则替换）、本地映射（Map Local）、域名/URL 规则 |
| 跳过（计数见报告） | `[Script]` 远程脚本、远程 jq 文件、gRPC 正文改写、参数占位符、命名策略、无法解析的行 |
| 主机名 | 以上游 `[MitM]` 为准；本模块用不到的声明主机名会被剔除并在注释里列出，减少解密范围 |

**所有应用模块均不引入上游脚本**。B 站模块使用本仓库维护的视频页脚本，由 FlClash 在启用后下载固定版本。

**鉴权类改写一律剔除**：上游 B 站插件里有一条把 `myinfo` 的会员状态改成「已开通」的 jq 规则，
属于绕过应用鉴权，已在转换阶段过滤（`skip:privilege-spoof`），并对全部生成模块做过关键词复扫。

## 2. 应用模块清单

| 模块文件 | App | 解密主机 | URL 重写 | 响应体改写 | 本地映射 | 规则 |
| --- | --- | --- | --- | --- | --- | --- |
| `FlClash-MITM-AppAds-AutoNavi.sgmodule` | 高德地图 | 3 | 4 | 0 | 0 | 14 |
| `FlClash-MITM-AppAds-BaiduMaps.sgmodule` | 百度地图 | 6 | 6 | 0 | 0 | 4 |
| `FlClash-MITM-AppAds-BaiduTieba.sgmodule` | 百度贴吧 | 0 | 0 | 0 | 0 | 1 |
| `FlClash-Bili-AdBlock.stoverride` | 哔哩哔哩 | 5 | 2 | 4（另有 1 条脚本） | 4 | 0 |
| `FlClash-MITM-AppAds-ByteDance.sgmodule` | 字节跳动 | 6 | 7 | 0 | 0 | 20 |
| `FlClash-MITM-AppAds-Ctrip.sgmodule` | 携程 | 3 | 4 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-Damai.sgmodule` | 大麦 | 2 | 2 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-DingTalk.sgmodule` | 钉钉 | 2 | 1 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-Douban.sgmodule` | 豆瓣 | 1 | 5 | 0 | 0 | 2 |
| `FlClash-MITM-AppAds-Eleme.sgmodule` | 饿了么 | 5 | 10 | 0 | 0 | 5 |
| `FlClash-MITM-AppAds-FanQieNovel.sgmodule` | 番茄小说 | 11 | 13 | 0 | 0 | 22 |
| `FlClash-MITM-AppAds-Hema.sgmodule` | 盒马 | 2 | 6 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-Hupu.sgmodule` | 虎扑 | 4 | 8 | 0 | 0 | 5 |
| `FlClash-MITM-AppAds-iQIYI.sgmodule` | 爱奇艺 | 2 | 4 | 0 | 0 | 45 |
| `FlClash-MITM-AppAds-JD.com.sgmodule` | 京东 | 2 | 1 | 0 | 0 | 16 |
| `FlClash-MITM-AppAds-Kuaishou.sgmodule` | 快手 | 8 | 2 | 5 | 0 | 4 |
| `FlClash-MITM-AppAds-KuGouMusic.sgmodule` | 酷狗音乐 | 0 | 0 | 0 | 0 | 56 |
| `FlClash-MITM-AppAds-KuwoMusic.sgmodule` | 酷我音乐 | 6 | 1 | 0 | 0 | 17 |
| `FlClash-MITM-AppAds-LuckinCoffee.sgmodule` | 瑞幸咖啡 | 4 | 1 | 3 | 0 | 0 |
| `FlClash-MITM-AppAds-MangoTV.sgmodule` | 芒果TV | 1 | 6 | 0 | 0 | 29 |
| `FlClash-MITM-AppAds-MaoYan.sgmodule` | 猫眼 | 1 | 2 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-Meituan.sgmodule` | 美团 | 0 | 0 | 0 | 0 | 10 |
| `FlClash-MITM-AppAds-MiguVideo.sgmodule` | 咪咕视频 | 8 | 7 | 0 | 0 | 8 |
| `FlClash-MITM-AppAds-NetEaseCloudMusic.sgmodule` | 网易云音乐 | 4 | 5 | 0 | 0 | 5 |
| `FlClash-MITM-AppAds-NetEaseNews.sgmodule` | 网易新闻 | 1 | 1 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-Pinduoduo.sgmodule` | 拼多多 | 3 | 2 | 1 | 0 | 0 |
| `FlClash-MITM-AppAds-QiDianReading.sgmodule` | 起点读书 | 3 | 12 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-QQBrowser.sgmodule` | QQ浏览器 | 1 | 1 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-QQMusic.sgmodule` | QQ音乐 | 3 | 7 | 0 | 0 | 32 |
| `FlClash-MITM-AppAds-Qunar.sgmodule` | 去哪儿 | 3 | 3 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-SMZDM.sgmodule` | 什么值得买 | 8 | 1 | 0 | 0 | 11 |
| `FlClash-MITM-AppAds-Taobao.sgmodule` | 淘宝 | 3 | 9 | 0 | 0 | 32 |
| `FlClash-MITM-AppAds-TencentNews.sgmodule` | 腾讯新闻 | 2 | 2 | 0 | 0 | 0 |
| `FlClash-MITM-AppAds-WeiBo.sgmodule` | 微博 | 3 | 16 | 2 | 0 | 32 |
| `FlClash-MITM-AppAds-XianYu.sgmodule` | 闲鱼 | 2 | 7 | 8 | 0 | 1 |
| `FlClash-MITM-AppAds-Xiaohongshu.sgmodule` | 小红书 | 10 | 7 | 0 | 0 | 4 |
| `FlClash-MITM-AppAds-Ximalaya.sgmodule` | 喜马拉雅 | 8 | 14 | 4 | 1 | 9 |
| `FlClash-MITM-AppAds-Youku.sgmodule` | 优酷 | 3 | 1 | 0 | 0 | 28 |
| `FlClash-MITM-AppAds-Zhihu.sgmodule` | 知乎 | 6 | 22 | 1 | 0 | 10 |

未生成模块的源：广告联盟、腾讯广告联盟、腾讯视频（上游只有脚本，或把重写整段注释掉了）。

## 3. 导入顺序与前置条件

1. 配置 → MITM → 选项 → **生成证书并安装/信任**。
2. 按需导入对应应用模块。只需要 B 站过滤时，导入 [README 中的唯一链接](../README.md#b-站-android一个链接)即可。
3. 模块规则优先于配置自身规则；多个模块同时启用时，顺序即优先级。

### 证书必须是 FlClash 自己生成的那一张

FlClash 的 MITM 用它自己管理的 CA（应用数据目录 `mitm/ca.crt` + `ca.key`）签发伪造证书。
**只有这张 CA 被系统信任，解密才会成功**；装了别的 App 的证书不会生效。
核对方法：配置 → MITM → 选项 → 点证书条目查看 SHA-256 指纹，与系统证书库里那张「FlClash CA …」比对。
root 环境下 FlClash 会通过 Magisk / KernelSU / APatch 模块「FlClash MITM CA」把它装进系统信任的根证书。

### Android（手机）

- **有 root（本次已确认）**：FlClash 可把 CA 装成系统证书，App 会信任 → 本目录的模块可以真正解密生效。
- **证书固定**：部分应用版本会固定证书，表现为连接失败或功能异常；此时关掉对应模块。
- **耗电与性能**：社区反馈开启 MITM 后耗电明显上升（V2EX 2026 讨论），按需开启、一次只开一个。
- **QUIC**：FlClash 的「阻止 QUIC」默认开启，会对解密列表内主机丢 UDP 让客户端回退 TCP，保持开启。

## 4. 覆盖范围与已知做不到的部分

- **B 站信息流广告**：已转换 `app.bilibili.com/x/v2/feed/index` 与 `/feed/index/story` 的 jq 规则（剔除带 `ad_info`、
  `banner_item`、广告 `card_goto` 的卡片）。这两条规则仅覆盖相应 JSON 接口。
- **B 站解密范围**仅覆盖规则涉及的 5 个 HTTPS 主机。模块不改写 HTTPDNS、tracker、番剧付费入口或装扮，也没有全局拦截规则。
- **B 站 gRPC 纯广告接口**（暂停广告 `viewunite.v1.View/PlayPause`、播放结束页 `ViewEndPage`、详情页推广位 `view.v1.View/TFInfo`）：
  已用 **Map Local 返回空 gRPC 帧 + `grpc-status:0`** 处理（`tools/functional_test_grpc.py` 实测：内核可以对 gRPC 请求做本地映射）。
  **前提是 配置 → MITM → 选项 → 打开「HTTP/2」**；h2 关闭时内核不向客户端提供 HTTP/2，gRPC 不会被解密，规则不生效。
- **B 站视频页横幅**：实机抓到 `PlayPause` 返回 5 字节空帧时，播放器下方仍能显示来自 `AIRelateAsync` 的广告。二进制响应脚本只处理这个接口，跳过顶层字段 `1`（`cm`），保留字段 `2`（相关推荐）及未知字段。字段定义参见 [Sparkle 的 viewunite 协议说明](https://github.com/kokoryh/Sparkle/blob/a3106ee4dafc5bd1e82747b9b847d815e4969e14/proto/bilibili/app/viewunite/v1/view.proto)。
  脚本保留上游压缩协商，用内核自带的 `ungzip` 读取 gzip 帧，修改后返回未压缩的单帧。遇到多帧、未知压缩、截断、超限或缺少推荐字段时原样放行。它不处理评论区、推荐列表中的商品卡或视频内嵌广告。

## 5. 验证

- `tools/validate_app_modules.py` → `reports/app_modules_core_check.json`：38 个静态应用模块经本机内核解析，无忽略行或问题。
- `tools/functional_test_jq.py` → `reports/functional_test_jq.json`：本地 HTTPS 服务器 + 内核 MITM 实测：
  B 站那条 jq 规则把响应里的广告条目**成功剔除**；Map Local **返回伪造空响应**；未匹配 URL **原样放行**。
- `node tools/test_bili_video.js`：验证模块只引用本仓库的固定版本脚本，并检查 URL 范围、普通和 gzip 帧、未知字段保留、异常消息放行。
- 本机 Concord 内核从空缓存下载脚本后，预览显示 1 条脚本、无报错。HTTP/2 联调的 16 个请求均通过，包括开屏、信息流、暂停、横幅、普通播放器 `View` 和装扮正常放行。
- 合并前同一套规则在 Android 17、B 站 9.24.0 做过实机验证：播放和暂停未显示目标横幅，能打开推荐视频，长暂停后可继续播放；抽查两次 `PlayPause` 均返回 5 字节。广告投放有随机性，结果仅代表测试样本。

### 脚本下载与更新

旧版使用内置脚本时，FlClash 0.9.6 的预览可能误报 JS 文件不存在。更新模块并启用后，FlClash 会自动下载脚本；如果详情里还显示下载失败，在「远程文件」选「重新下载」，显示「已下载」后重新打开详情。下载失败期间，模块的静态规则仍可使用。

修改脚本时，先发布 `scripts/bili-video-ads.js`，再把模块中的脚本 URL 更新到包含该文件的提交。用户继续用原来的模块链接更新。
