# FlClash MITM 广告拦截模块

给 FlClash（v0.9.6+，Concord 内核）用的广告拦截模块：

- **主模块** `modules/FlClash-MITM-AdBlock.sgmodule`：2,464 条广告/追踪域名 `REJECT`，连接级拦截，**不解密任何主机**，不需要证书。
- **只屏蔽 B 站 + 微信** `modules/FlClash-MITM-BiliWeChat.sgmodule`：合并模块，一次导入即可（B 站信息流/开屏/频道横幅 + 微信广告主域与公众号文章广告），已剔除上游与广告无关的规则。
- **微信/腾讯广告联盟域名** `modules/FlClash-WeChat-AdHosts.sgmodule`：纯域名拦截，不需要证书。
- **应用内广告** `modules/apps/*.sgmodule`：40 个 App（B 站、微博、小红书、知乎、优酷、爱奇艺、淘宝、京东、美团…），
  通过 MITM 解密 + 响应体改写（jq）去掉信息流、开屏、频道横幅等广告。**需要安装并信任 FlClash 的 CA 证书。**

## 导入

FlClash → 配置 → MITM → 模块 → 右上角「+」→ 从文件导入 / 从 URL 导入。

- 模块只在 **配置 → MITM → 「HTTPS 解密」总开关** 打开时生效。
- 应用内广告模块需要 **配置 → MITM → 选项 → 生成并安装证书**（Android 需 root 装成系统证书）。
- 建议一次只启用一个 App 模块，逐个验收；出问题时关掉对应模块即可回滚。

> 注意：私有仓库的 raw 链接需要认证，FlClash 的 URL 导入不带认证头，拉不到。
> 需要 URL 导入时，请使用公开可访问的链接（见仓库 README 的说明）。

## 目录

```
modules/                 交付的模块文件
  FlClash-MITM-AdBlock.sgmodule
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
python tools/validate_module.py            # 静态检查
python tools/validate_app_modules.py       # 用本机 FlClash 内核逐个解析
python tools/functional_test.py            # 规则命中/放行/白名单/回滚
python tools/functional_test_jq.py         # jq 响应体改写与本地映射
```

## 许可

GPL-3.0（见 `LICENSE`），来源与归属见 `NOTICE.md` 与 `sources/SOURCES.md`。
