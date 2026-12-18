# FlClash MITM 广告拦截模块 — 调研报告与语法说明

> 所有结论都来自本次实际读取的官方源码/文档；未确认的能力单列在「不支持或未确认」。

## 1. 版本与资料基线

| 项 | 值 | 证据 |
| --- | --- | --- |
| 本机安装版本 | FlClash **v0.9.6+2026121510**（`E:\Program Files\FlClash\FlClash.exe` 文件版本） | 本机实测 |
| 官方仓库 tag | `v0.9.6` = commit `dc3f620159197a3bfeb99f6d70185266d314de42`（2026-12-15 发布） | `git ls-remote --tags` |
| 该版本固定的内核 | concord submodule commit `1a5fa60285bc2a864a5cd539c55a81f13b31eba0`（2026-12-15） | `git ls-tree v0.9.6 concord` |
| Release Notes | v0.9.6：`mitm` — “Import Surge, Loon and Quantumult X modules to rewrite and script HTTPS traffic”；`core` — 改用 Concord 内核 | GitHub Releases v0.9.6 |
| 本报告读取的源码 | FlClash `v0.9.6` tag + concord `1a5fa60`（与本机内核同版本） | 本地 clone |

结论：**v0.9.6 是第一个带 MITM 模块导入的版本**，本模块针对它构建，并已用本机同版本内核验证。

## 2. 模块文件格式（官方确认）

- FlClash 读取 **四种**第三方模块：Surge 模块（`.sgmodule`）、Loon 插件、Quantumult X 片段、Stash 覆写（`.stoverride`）。
  证据：concord `docs/compatibility.md` 第 616 行；FlClash `arb/intl_zh.arb` 的 `mitmModuleInvalid`：「这不是 Surge 模块、Loon 插件、Quantumult X 片段或 Stash 覆写」；`test/lint/mitm_fixtures_test.dart:66` 的扩展名正则为 `\.(sgmodule|plugin|snippet|conf|stoverride|js)`。
- **扩展名不参与解析**：`lib/common/picker.dart:17` 的 `FilePicker.pickFile()` 没有 `allowedExtensions`，任意扩展名都能选；`lib/views/config/mitm_modules.dart:86` 用 `utf8.decode(await file.readBytes())` 读取，模块显示名取 `basenameWithoutExtension(file.name)`，但模块里的 `#!name` 优先（`lib/providers/actions/mitm_modules.dart` `_save`：`name: content.read.meta.name ?? current.name`）。
- **必须是无 BOM 的 UTF-8**：带 BOM 会让首行 `#!name` 解析失败；非法 UTF-8 会让导入直接抛错。
- 导入后文件存为 `mitm/modules/<id>.txt`（`lib/models/common.dart` 的 `MitmModuleExt.fileNameOf`）。
- 因此本次交付使用 **`.sgmodule`**（Surge 模块的官方扩展名，concord 文档明确点名），无需改扩展名；同内容改成 `.txt` 也能导入。

## 3. 段与字段支持（按 concord `crates/config/src/mitm/module/surge.rs`）

| 段 | FlClash/Concord 行为 |
| --- | --- |
| `[Rule]` | 支持。模块规则**排在配置自身规则之前**（`modules.rs::ahead`）。`FINAL`/`MATCH` 被忽略；设备类规则（CELLULAR-RADIO、SUBNET、DEVICE-NAME 等）被忽略；支持 `RULE-SET`/`DOMAIN-SET`（URL 会变成 rule provider，由内核后台下载） |
| `[MITM]` | 支持 `hostname`（`%APPEND%`/`%INSERT%`、`-` 排除、`<ip-address>`/`<ipv4-address>`/`<ipv6-address>`/`<simple-hostname>`、端口）、`hostname-disabled`、`h2`、`skip-server-cert-verify`（仅限模块自己的主机名，且不允许全量）、`client-source-address`、`skip_src_ip`、`skip_validating_cert`。**CA 相关键（`ca-p12`、`ca-passphrase` 等）一律忽略**，CA 由 FlClash 管理 |
| `[URL Rewrite]` | 支持动作：`header`、`302`、`307`、`reject`、`reject-200`、`reject-img`(`reject-tinygif`)、`reject-dict`、`reject-array` |
| `[Header Rewrite]` / `[Body Rewrite]` / `[Map Local]` | 支持（含 Concord 自有的 `request-head`/`response-head` 条件、`header-text-replace`、`http-response-jq`） |
| `[Script]` | 支持 `http-request`/`http-response`/`cron`/`event`/`generic`/`rule`/`dns`（QuickJS）。**声明脚本的模块启用前会弹窗征求同意** |
| `[General]` / `[Host]` | 仅部分键（`force-http-engine-hosts`、DNS/hosts/route 改动），其余按 `setting` 忽略；网络改动同样触发同意弹窗 |
| `[IP Rewrite]` | 支持 `reject`/`drop`，`reflect` 被忽略 |
| `[Proxy]`/`[Proxy Group]` | 忽略（模块不能改节点和策略组） |
| `[panel]`/`[tiles]`/`[dhcp]`/`[keystore]` 等 | 忽略（App 专属） |
| Loon `[Rewrite]`/`[Argument]`/`[Remote Rule]`、QX `[rewrite_local]`/`[filter_local]`/`[task_local]` | 支持（本次未使用） |

注释：`#`、`;`、`//` 开头的行是注释；`#!name`/`#!desc`/`#!author`/`#!category` 等元数据在 `#!` 行读取。

## 4. MITM 能力与前置条件

- **启用路径**：配置 → MITM → 「HTTPS 解密」开关。打开时若没有证书会提示生成（`lib/views/config/mitm.dart` `MitmEnableItem`）。
- **证书**：配置 → MITM → 选项，可生成/安装/导出/重新生成。Android 有 root 时装成系统证书（Magisk/KernelSU/APatch 模块「FlClash MITM CA」），无 root 只能装用户证书（Android 11 起需在系统设置里手动安装，只有信任用户证书的应用会被解密）；桌面装进系统信任库；Chrome/Firefox 需要 `certutil`；Flatpak 版浏览器要手动导入导出的证书。
- **模块只在 MITM 总开关开启时下发**（`lib/common/task.dart`：`if (realPatchConfig.mitm.enable) { 'modules': [...] }`）。也就是说，模块规则（包括域名 REJECT）必须先打开 MITM 才会生效。
- **解密范围**：只解密 `hostname` 列表里的主机——连接的域名、fake-ip/redir-host 还原出的域名，或纯 IP 443 时 ClientHello 的 SNI（FlClash `.agents/architecture.md`）。
- **与规则的关系**：上游连接照常按规则匹配；被规则拒绝的服务器不会被解密（留给隧道处理）。
- **QUIC/HTTP3**：`auto-quic-block` 默认 true（UI「阻止 QUIC」），对列表内主机的 UDP 直接丢包，客户端回退 TCP；MITM 本身只处理 TCP。
- **HTTP/2**：`h2` 默认关，只有打开时才向客户端提供 HTTP/2。
- **gRPC**：正文永不重写（framing/trailers 原样透传）。
- **URL 重写 reject 的实际响应**（本机实测）：`reject` 返回合成的 **404 空响应**；`reject-dict` 返回 **200 `{}`**；`reject-img` 返回 1x1 GIF。源码见 `crates/mitm/src/exchange.rs` 的 `reject_response`。

## 5. 模块生命周期

- 导入：配置 → MITM → 模块 → 右上「+」→ 新建模块 / 从 URL 导入 / 从文件导入。
- 启停：模块列表每行的开关；排序：长按拖动。
- 更新：远程模块可「更新」、可改 URL；本地模块可「编辑」。
- 调试：模块详情显示规则、**被忽略的行及原因**、远程文件状态、参数、附件；内核侧还有 `mitm.moduleStatus`（`refusedRules` 等）。
- 同意弹窗：模块声明脚本、改动网络设置、对某些主机跳过证书校验、限制客户端来源时，启用前会弹窗；本模块**四者都不涉及**（实测 `asksConsent: false`）。

## 6. 外部资源与兼容性映射

| 外部语法 | 判定 | 说明 |
| --- | --- | --- |
| Surge `[Rule] DOMAIN/DOMAIN-SUFFIX,…,REJECT` | **可直接复用** | 本模块主体 |
| Surge `[MITM] hostname` | **可直接复用** | 本模块使用 `%APPEND%`（空值） |
| Surge `[URL Rewrite]` | **可直接复用** | 本模块默认注释，未启用 |
| Surge `[Header Rewrite]`/`[Body Rewrite]`/`[Map Local]` | 可直接复用 | 未使用（需要解密，风险高） |
| Surge `[Script]` | 可直接复用但需用户同意 | 未使用（避免引入脚本与同意弹窗） |
| Surge `RULE-SET`/`DOMAIN-SET` 远程 URL | 官方支持（内核后台下载） | 未使用，保证主模块自包含 |
| Quantumult X `rewrite_local`/`filter_local`/`task_local`/`hostname` | 官方支持 | 未使用 |
| Quantumult X `rewrite_remote`/`filter_remote` | 官方支持（宿主自行抓取） | 未使用 |
| AdGuard `\|\|domain^`（无修饰符、无路径、无通配） | **转换后可复用** | 语义＝该域名及其子域 → `DOMAIN-SUFFIX,domain,REJECT` |
| AdGuard 带 `$修饰符`/`@@`例外/路径/正则/通配规则 | **无法转换** | 记录跳过数（见下） |
| AdGuard 元素隐藏、脚本、扩展 CSS 规则 | **无法转换** | 依赖浏览器层能力，FlClash 无对应 |
| hosts 风格（`0.0.0.0 domain`） | **转换后可复用** | 取域名部分 |
| 社区模块里的远程脚本、关闭证书校验、绕过鉴权 | **不采用** | 按要求排除 |

### 本次转换统计（`reports/build_report.json`）

- AdGuard DNS filter 解析出纯域名规则 **206,417** 条；跳过：路径/正则 165、通配或不支持 377、非域名规则 131、带修饰符 7、`@@` 例外 216。
- Peter Lowe 3,578 条、AdAway 6,538 条（跳过本地条目 2）。
- 三源交集 **2,464** 条 → 全部生成 `DOMAIN-SUFFIX,…,REJECT`；无保护后缀被丢弃、无冗余子域条目。
- 抽样交叉核对：`reports/static_check.json` 的 `cross_check` 抽 40 条，**0 条**不满足「至少两个来源」。

## 7. 为什么默认不解密任何主机

数据支撑：AdGuard Base filter 里「纯 URL 路径规则」（`||host/path^`）只有 **178 条 / 160 个主机**，且绝大多数是站点专属横幅脚本；而广告网络本身都能在域名级整域拦截。也就是说，**通用的 URL 级广告拦截必须解密具体业务域名**，而这属于高风险操作：

- 被解密主机的 Cookie、令牌、密码都会经过 FlClash；
- 证书固定（cert pinning）的应用会直接连接失败（Surge 手册与 FlClash UI 都有明确警告）；
- 我无法在本机验证各 App 的固定策略。

因此按「高风险或未确认规则默认禁用」的要求：`[MITM] hostname` 默认留空，`[URL Rewrite]` 默认只有注释示例；默认启用的 2,464 条域名规则在连接阶段就拒绝，**HTTPS 广告无需解密即可拦截**。

## 8. 不支持或未确认

- 模块**不能**改 CA、节点、策略组；`FINAL`/`MATCH`、设备类规则会被忽略。
- Concord 官方自述的 MITM 限制：`cron` 脚本未端到端验证；WebSocket over HTTP/2、90 秒空闲后回收上游连接、zip bomb 分块限制未实现；body rewrite 超过 5 秒放弃；jq 过滤器嵌套 ≥128 层时放弃。
- 我**未验证**：Android / macOS / Linux 上的行为（本次仅 Windows + 本机内核）；Android 无 root 时只有信任用户证书的应用会被解密。
- 我**未执行**：在正在运行的 FlClash GUI 里点「从文件导入」（避免对用户正在使用的客户端做 UI 自动化）。等价验证见 `docs/verification_report.md`。
