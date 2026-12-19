# FlClash MITM 广告拦截模块

给 FlClash（v0.9.6+，Concord 内核）用的开源广告拦截模块。

## B 站 Android：一个链接

```text
https://raw.githubusercontent.com/PhonetoFR/flclash-mitm-adblock/main/modules/FlClash-Bili-AdBlock.stoverride
```

上面的模块覆盖 B 站开屏、首页信息流、暂停广告和播放器与「简介 / 评论」之间的横幅，保留相关推荐。FlClash 会自动下载本仓库的固定版本脚本，无需第二个导入链接或手动添加附件。

1. FlClash → 工具 → 进阶配置 → MITM → 模块 →「+」→「从 URL 导入」，粘贴上面的地址。
2. 确认应用访问控制允许 B 站流量经过 FlClash，并开启 HTTPS 解密和 HTTP/2。需要信任 FlClash 的 CA；在脚本授权提示中核对内容后启用。
3. 以后长按模块点「更新」，沿用同一个 `main` 链接。初次下载脚本后可重新打开模块详情，在「远程文件」确认状态为「已下载」。

模块不处理视频内嵌广告、评论区或推荐列表中的商品卡。详见[适用范围和验证](docs/app_modules.md#4-覆盖范围与已知做不到的部分)。

## 其他模块

- [通用域名模块](modules/FlClash-MITM-AdBlock.sgmodule)：2,464 条广告和追踪域名规则，不解密流量。
- [其他应用模块](modules/apps/)：38 个独立模块，按需使用，不是 B 站模块的依赖。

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
  FlClash-Bili-AdBlock.stoverride
  apps/                  38 个静态应用内广告模块
tools/                   构建、静态检查、内核验证、功能测试脚本
scripts/                 由 B 站模块按固定提交引用的过滤脚本
docs/                    调研报告、验证报告、应用模块说明
reports/                 构建/检查/验证的原始结果
sources/                 来源清单（SOURCES.md）与社区插件原文
```

## 重建与验证

```powershell
powershell -File tools/fetch_sources.ps1   # 下载原始过滤器（约 13 MB，未入库）
python tools/build_module.py               # 重新生成主模块
python tools/build_app_modules.py          # 重新生成其他应用模块；B 站单文件独立维护
node tools/test_bili_video.js              # 离线验证视频页脚本（含 gzip 和异常输入）
python tools/validate_module.py            # 静态检查
python tools/validate_app_modules.py       # 用本机 FlClash 内核逐个解析
python tools/functional_test.py            # 规则命中/放行/白名单/回滚
python tools/functional_test_jq.py         # jq 响应体改写与本地映射
```

## 许可

项目以 [GPL-3.0](LICENSE) 开源。第三方来源与各自的许可见 [NOTICE.md](NOTICE.md) 和[资源清单](sources/SOURCES.md)。
