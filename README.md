# FlClash MITM 广告拦截模块

给 FlClash（v0.9.6+，Concord 内核）用的广告拦截模块：

- **主模块** `modules/FlClash-MITM-AdBlock.sgmodule`：2,464 条广告/追踪域名 `REJECT`，连接级拦截，**不解密任何主机**，不需要证书。
- **只屏蔽 B 站 + 微信** `modules/FlClash-MITM-BiliWeChat.sgmodule`：合并模块，一次导入即可（B 站信息流/开屏/频道横幅 + 微信广告主域与公众号文章广告），已剔除上游与广告无关的规则。
- **微信/腾讯广告联盟域名** `modules/FlClash-WeChat-AdHosts.sgmodule`：纯域名拦截，不需要证书。
- **应用内广告** `modules/apps/*.sgmodule`：40 个 App（B 站、微博、小红书、知乎、优酷、爱奇艺、淘宝、京东、美团…），
  通过 MITM 解密 + 响应体改写（jq）去掉信息流、开屏、频道横幅等广告。**需要安装并信任 FlClash 的 CA 证书。**

## B 站 Android

1. 启用 [B 站基础模块](modules/apps/FlClash-MITM-AppAds-bilibili.sgmodule) 或 [B 站＋微信](modules/FlClash-MITM-BiliWeChat.sgmodule)，二选一。两者都处理开屏、首页信息流和暂停广告接口 `PlayPause`。确认应用访问控制允许 B 站流量经过 FlClash，打开 HTTPS 解密和 HTTP/2。
2. 如需处理播放器与「简介 / 评论」之间的横幅，再导入 [视频页补充模块](modules/FlClash-Bili-VideoAds.stoverride)。它内置一段脚本，仅处理 `AIRelateAsync`，不下载其他脚本，也不发起网络请求。请先核对脚本内容，再在 FlClash 中授权。单独更新基础模块不会启用脚本。
3. 重新打开视频，分别检查播放和手动暂停时的横幅、相关推荐。出现异常可单独关闭补充模块。排查结束后关闭「请求 → 抓包」，避免持续记录流量。详见[适用范围和实测结果](docs/app_modules.md#5-验证)。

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

GPL-3.0（见 `LICENSE`），来源与归属见 `NOTICE.md` 与 `sources/SOURCES.md`。
