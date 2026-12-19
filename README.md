# FlClash MITM 广告拦截模块

给 FlClash（v0.9.6+，Concord 内核）用的广告拦截模块：

- **主模块** `modules/FlClash-MITM-AdBlock.sgmodule`：2,464 条广告/追踪域名 `REJECT`，连接级拦截，**不解密任何主机**，不需要证书。
- **只屏蔽 B 站 + 微信** `modules/FlClash-MITM-BiliWeChat.sgmodule`：合并模块，一次导入即可（B 站信息流/开屏/频道横幅 + 微信广告主域与公众号文章广告），已剔除上游与广告无关的规则。
- **微信/腾讯广告联盟域名** `modules/FlClash-WeChat-AdHosts.sgmodule`：纯域名拦截，不需要证书。
- **应用内广告** `modules/apps/*.sgmodule`：40 个 App（B 站、微博、小红书、知乎、优酷、爱奇艺、淘宝、京东、美团…），
  通过 MITM 解密 + 响应体改写（jq）去掉信息流、开屏、频道横幅等广告。**需要安装并信任 FlClash 的 CA 证书。**

## B 站 Android：快速导入

| 模块 | 作用 | FlClash 导入地址 |
| --- | --- | --- |
| [B 站基础版](modules/apps/FlClash-MITM-AppAds-bilibili.sgmodule) | 开屏、首页信息流、暂停广告接口 `PlayPause` | [Raw 链接][bili-raw] |
| [B 站＋微信](modules/FlClash-MITM-BiliWeChat.sgmodule) | B 站基础过滤，加上微信广告域名和公众号规则 | [Raw 链接][bili-wechat-raw] |
| [B 站视频页补充模块](modules/FlClash-Bili-VideoAds.stoverride) | 过滤播放器与「简介 / 评论」之间的横幅，保留相关推荐 | [Raw 链接][bili-video-raw] |

1. 基础版和合并版二选一。复制上表的 Raw 链接到 FlClash 的「从 URL 导入」。确认 B 站未被应用访问控制排除，并在 MITM 中打开 HTTPS 解密和 HTTP/2。
2. 如需过滤视频页横幅，再导入补充模块。它内置脚本，仅处理 `AIRelateAsync`，不下载其他脚本，也不发起网络请求。核对内容后在 FlClash 中授权。
3. 重新打开视频，检查播放、手动暂停和相关推荐。如果脚本详情提示「无效」，见[预览问题与本地附件安装](docs/app_modules.md#视频页补充模块提示脚本无效时)。

**实测：** Android 17、B 站 9.24.0，播放、暂停和恢复播放正常，测试样本的目标广告未出现。基础版移除 8 条无关全局规则，解密主机由 6 个减至 5 个。补充模块不处理视频内嵌广告、评论区或推荐列表中的商品卡。详见[适用范围和验证](docs/app_modules.md#4-覆盖范围与已知做不到的部分)。

已从 URL 导入的模块可在详情页更新。若原链接包含提交哈希（例如 `5171afb…`），它固定在旧版本；请改用上表的 `main` 分支链接，避免同时启用两份。

[bili-raw]: https://raw.githubusercontent.com/PhonetoFR/flclash-mitm-adblock/main/modules/apps/FlClash-MITM-AppAds-bilibili.sgmodule
[bili-wechat-raw]: https://raw.githubusercontent.com/PhonetoFR/flclash-mitm-adblock/main/modules/FlClash-MITM-BiliWeChat.sgmodule
[bili-video-raw]: https://raw.githubusercontent.com/PhonetoFR/flclash-mitm-adblock/main/modules/FlClash-Bili-VideoAds.stoverride

## 导入

Android：FlClash → 工具 → 进阶配置 → MITM → 模块 → 右上角「+」→ 从文件导入 / 从 URL 导入。部分版本的 MITM 入口位于「配置」。

- 模块只在 **MITM → 「HTTPS 解密」总开关** 打开时生效。
- 应用内广告模块需要 **MITM → 选项 → 生成并安装证书**（Android 需 root 装成系统证书）。
- 建议一次只启用一个 App 模块，逐个验收；出问题时关掉对应模块即可回滚。

> 通过 URL 导入时，请使用可公开访问的原始文件地址（GitHub 文件页的 **Raw**）。私有仓库请先下载再从文件导入。

## 目录

```
modules/                 交付的模块文件
  FlClash-MITM-AdBlock.sgmodule
  FlClash-MITM-BiliWeChat.sgmodule
  FlClash-Bili-VideoAds.stoverride
  FlClash-WeChat-AdHosts.sgmodule
  apps/                  40 个应用内广告模块
tools/                   构建、静态检查、内核验证、功能测试脚本
docs/                    调研报告、验证报告、应用模块说明
reports/                 构建/检查/验证的原始结果
sources/                 来源清单（SOURCES.md）与社区插件原文
```

## 重建与验证

```powershell
powershell -File tools/fetch_sources.ps1   # 下载原始过滤器（约 13 MB，未入库）
python tools/build_module.py               # 重新生成主模块
python tools/build_app_modules.py          # 重新生成应用模块
python tools/build_bili_wechat.py          # 重新生成 B 站＋微信；视频页补充模块独立维护
node tools/test_bili_video.js              # 离线验证视频页脚本（含 gzip 和异常输入）
python tools/validate_module.py            # 静态检查
python tools/validate_app_modules.py       # 用本机 FlClash 内核逐个解析
python tools/functional_test.py            # 规则命中/放行/白名单/回滚
python tools/functional_test_jq.py         # jq 响应体改写与本地映射
```

## 许可

项目以 [GPL-3.0](LICENSE) 开源。第三方来源与各自的许可见 [NOTICE.md](NOTICE.md) 和[资源清单](sources/SOURCES.md)。
