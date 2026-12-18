# 验证报告

被测对象：`modules/FlClash-MITM-AdBlock.sgmodule`（96,128 字节，2,507 行，2,464 条规则）
验证环境：Windows，本机已安装的 FlClash **v0.9.6+2026121510**，内核二进制 `E:\Program Files\FlClash\FlClashCore.exe`（concord 0.1.0）。
验证方式：**独立进程 + 临时 home 目录 + 独立 TCP 端口**，不触碰正在运行的 FlClash，不声明任何对外监听（功能测试用一个本地随机端口的 mixed 代理，被测域名通过配置 `hosts` 指到 127.0.0.1，不访问任何外部广告服务器）。

## 1. 已完成的静态检查（`tools/validate_module.py` → `reports/static_check.json`）

| 项 | 结果 |
| --- | --- |
| 编码 | UTF-8，**无 BOM**，LF 换行，可被 `utf8.decode` 读取 |
| 头部元数据 | `#!name` / `#!desc` / `#!author` / `#!category` 齐全 |
| 段 | 仅 `[MITM]`、`[URL Rewrite]`、`[Rule]`，全部是内核读取的段 |
| `[MITM]` | 仅一行 `hostname = %APPEND%`（空值，FlClash 官方模板同样写法），无 CA 键 |
| `[Rule]` 逐行语法 | 2,464 行全部为 `DOMAIN-SUFFIX,<合法域名>,REJECT`；类型、载荷、策略均合法 |
| 重复/冲突规则 | 0 |
| 白名单顺序 | 当前无启用中的白名单行（示例为注释），无顺序问题 |
| 冗余后缀条目 | 0 |
| 通配符/非法主机名 | 0 |
| 与来源交叉核对 | 抽 40 条，**0 条**不满足「≥2 个来源」 |
| problems / warnings | **0 / 0** |

## 2. 已完成的实机内核验证（`tools/core_check.py` → `reports/core_check.json`）

用**本机真实内核**执行 FlClash 导入时调用的同一个接口 `mitm.readModule`：

| 项 | 结果 |
| --- | --- |
| 识别格式 | `surge` |
| 模块名 | `FlClash MITM 广告拦截`（`#!name` 生效） |
| `off`（整体不生效） | `null` |
| 规则数 | **2464**（与文件一致） |
| **被忽略的行** | **0** |
| **解析问题 issues** | **0** |
| `asksConsent` | `false`（无脚本、无网络改动、无跳过校验、无来源限制 → 启用时不弹同意窗） |
| 声明脚本 / 远程资源 / 参数 | 0 / 0 / 0 |
| 端到端 `config.apply`（模块置于 `mitm.modules`） | `warnings: []` |
| `mitm.moduleStatus` | `enabled: true, inForce: true, refusedRules: []`（**2,464 条规则全部被内核接受**） |

## 3. 已完成的功能验证（`tools/functional_test.py` → `reports/functional_test.json`）

被测域名取自模块规则表第一行（`1rx.io`），通过配置 `hosts` 指向本地 HTTP 服务器。

| 场景 | 期望 | 实测 |
| --- | --- | --- |
| 模块启用 + 命中广告域名 | 被拒绝 | **HTTP 502**（代理层 REJECT，未到达本地服务器） |
| 模块启用 + 正常域名 | 放行 | **HTTP 200** |
| 在 `[Rule]` 顶部加白名单 `DOMAIN-SUFFIX,1rx.io,DIRECT` | 恢复 | **HTTP 200** |
| 模块 `enabled: false`（回滚） | 恢复 | **HTTP 200** |
| MITM 解密链路（**测试用模块**，非交付模块）：`hostname = %APPEND% example.com` + 生成 CA，curl 用该 CA | 客户端信任伪造证书 | `https://example.com/` → **200**，返回真实页面 HTML |
| 同上 + `[URL Rewrite] ^https://example\.com/ads-probe/ reject-dict` | 被 URL 重写拦截 | `https://example.com/ads-probe/` → **200，响应体 `{}`**（内核合成，非源站 404） |

> 说明：`[URL Rewrite]` 的 `reject` 在 Concord 中是**合成的 404 空响应**，与源站 404 无法区分，所以第 6 项特意用 `reject-dict` 以便区分。

## 4. 尚未完成的验证及原因

| 项 | 原因 |
| --- | --- |
| 在正在运行的 FlClash GUI 中点击「从文件导入」 | 未执行：为避免对用户正在使用的客户端做 UI 自动化（可能误触 MITM/代理开关）。已用**同一内核二进制 + 同一导入解析接口 + 完整配置应用**完成等价验证 |
| Android / macOS / Linux 实机 | 环境只有 Windows |
| 真实 App 的证书固定影响 | 本模块默认不解密任何主机，无此风险；如用户自行添加主机名，需自行验证 |
| 长期稳定性 / 性能 | 未做长时间运行测试；2,464 条域名规则为常规量级 |
| 远程规则集（`RULE-SET` URL） | 本模块未使用远程依赖，故未验证 |

## 5. 复现方式

```powershell
python tools/build_module.py        # 由 sources/ 重新生成模块与报告
python tools/validate_module.py     # 静态检查
python tools/core_check.py --module modules/FlClash-MITM-AdBlock.sgmodule   # 真实内核解析 + 配置应用
python tools/functional_test.py     # 规则命中/放行/白名单/回滚 + MITM 链路
```
