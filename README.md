# StaticSiteArchiver v0.7.0

面向 Windows x64 的便携式静态网页归档与下载管理器。v0.7.0「满血开源版」保留默认 **标准静态模式**（httpx + protego + trafilatura + lxml），并新增需显式确认风险的 **满血 / 实验模式**（外部 wget/HTTrack 镜像引擎、公开页 Edge/Chrome headless 渲染、可调并发/间隔、可选忽略 robots）。整合扫描后确认再创建任务的流程、robots/限速、通用正文清洗、同源样式保留、HTML/TXT/Markdown/JSON、ZIP/文件夹、逐文件与整包 SHA-256 校验、浏览器扩展、九种语言和四种主题；界面为 **WebView2 + HTML/CSS/JS（pywebview）**。

> 仅用于个人学习、技术研究及离线备份公开可访问的静态页面。使用前请阅读 [DISCLAIMER.md](DISCLAIMER.md)，遵守 robots.txt、目标站条款与版权法。

## 启动

便携目录：`StaticSiteArchiver-v0.7.0`，双击 **`StaticSiteArchiver.exe`** 即可启动。无需安装 Python/Node；runtime 内置 Python 与必要依赖，Windows 10/11 自带 Edge WebView2 与 .NET Framework 4.x。交付目录首次启动为干净状态：不含个人设置、日志、任务历史、output、缓存或令牌，首次运行自动生成干净 `data/` 并写入 `data/version.txt` 当前版本标记。归档任务默认保存到当前用户系统标准下载目录（Windows `SHGetKnownFolderPath` 获取的 Downloads，如 `%USERPROFILE%\Downloads`；目录不存在时回退用户主目录），也可在扫描结果中浏览/手输其他目录并记住上次选择。不额外打 v0.7.0 ZIP。

关闭窗口默认收起到系统托盘，托盘图标使用项目图标；可在设置关闭“关闭到托盘”。窗口标题栏、任务栏、托盘与 EXE 都使用项目自有图标。

## 标准静态模式 vs 满血 / 实验模式

- **标准静态模式（默认）**：内置静态引擎 `httpx + protego + trafilatura + lxml`；遵守 robots.txt、同源限制与 1.5 秒基准请求间隔；默认页面并发 1、同源资源并发 4，可按站点情况在高级设置中调低并发/增大间隔；通用去广告/侧栏/评论、保留同源样式（完整离线网页）或纯净阅读；输出 HTML/TXT/Markdown/JSON、文件夹/ZIP，并做逐文件与整包 SHA-256 校验。不需要也不允许任何外部程序。
- **满血 / 实验模式（显式开启并确认风险后）**：在设置勾选“启用满血 / 实验模式”并在确认弹窗中确认自担责任；可选用外部镜像引擎（wget 或 HTTrack）、公开页浏览器渲染引擎（本机 Edge/Chrome headless）、忽略 robots（默认关闭）、低于 1.5 秒的间隔或更高并发。所有实验选项会写入任务日志与应用日志。
- 实验模式仍**不提供**验证码、登录、付费墙或 DRM 绕过；高并发/低间隔/忽略 robots 可能触发限流、封禁或合规风险，由使用者自行承担。仅抓取你有权访问的公开页面。

## 先扫描/预扫描、确认后再创建任务并开始的流程

主入口是最显眼的 **“新建任务 / 下载完整包”**：

1. 点击 **新建任务 / 下载完整包** 打开一个小窗口，只需粘贴/输入公开 HTTP/HTTPS URL，点 **扫描 / 预扫描**。扫描不创建正式任务、不写入任务历史、不开始抓取。
2. 扫描在后台执行并显示“扫描中…”/等待限速、样本进度与当前 URL，不阻塞 UI；可点 **取消** 或关闭窗口。扫描只读 robots.txt、入口页、同源链接与有限样本（最多 3 页），不下载全量资源，遵守最低 1.5 秒限速与同源限制。
3. 扫描完成后同一窗口展示结果：起始 URL、**预计页数 / 体积 / 耗时**、来自样本的 **候选页面 / 候选样式图片资源**（默认全选，可取消勾选部分项，入口页固定保留）、**保存位置**（默认系统下载目录，可浏览/手输）、**容器 ZIP/文件夹**、**内容格式 HTML/TXT/Markdown/JSON**、页面输出方式（完整离线网页 / 纯净阅读）与折叠的高级参数（路径前缀、最大深度、最大页数、请求间隔、页面并发、同源资源并发、保留同源图片/字体）。此结果窗口不提供预期 SHA-256 输入；抓取引擎与满血选项在设置中集中配置。
4. 结果窗口底部三个按钮：**【创建任务并开始】** 创建正式任务并立即开始抓取；**【仅创建任务】** 只创建任务进入队列（状态 queued，之后点开始按钮启动）；**【取消】** 或关闭窗口不创建任务、不留任务记录、不留 output。任务列表只显示已确认创建的任务。
5. 任务创建后状态按实际阶段流转：抓取中、等待限速、清洗中、导出中、哈希计算中、已完成、失败、暂停（以及仅创建后的队列）。进度列显示阶段、页数/文件进度与当前 URL；网络、抓取、清洗、导出、哈希全部后台执行，前端 500ms 节流刷新。
6. 支持暂停（**仅当前会话可继续**）、继续、全部停止、失败/停止后重试、删除已完成/缺失记录、打开输出目录/日志。任务历史与结果保存到 `data/tasks.json`；重启后中断/暂停的任务明确标为“上次会话中断（重新开始将从头抓取）”，不假装断点续传。取消或失败会清理暂存，导出完成前不覆盖旧归档。
7. 完成后后台自动计算 **每个生成文件的 SHA-256** 与 **整包 SHA-256**（ZIP 为归档文件字节哈希，文件夹为按相对路径排序、含文件名与文件字节的稳定哈希）；右键 **哈希/校验哈希** 或打开详情可查看文件清单与哈希，支持复制单个/全部哈希；输入预期 SHA-256 点 **校验**，一致显示通过，不一致显示简短人话提示并把预期/实际写日志。哈希重算/重新校验在后台进行，不阻塞 UI。

标准模式默认参数：深度 2、页数 100、间隔 1.5 秒（标准模式最低）、始终遵守 robots、HTML、保留同源样式。满血/实验模式经显式确认后可调整并发/间隔（最低 0.1 秒）或忽略 robots；PDF / PNG 仍明确禁用并标“后续版本”，不做假开关、不新增不稳定打印依赖。

## 主窗口

- 顶部紧凑菜单：任务、设置、帮助、语言、主题、关于。
- 顶部可点击统计筛选栏：所有任务、队列、进行中、未完成、已完成、失败/缺失；左侧分类同步计数，可折叠，可切换左/右侧栏，可在设置开启分页并设每页数量。
- 任务表列：来源 / 域名、任务名、保存路径、格式、大小、进度、状态、操作。
- 底部常用按钮：新建任务 / 下载完整包、开始、暂停、继续、全部停止、打开输出目录。
- 右键任务：打开、打开所在目录、暂停/继续、停止、删除、查看日志、哈希/校验哈希。删除先确认，只移除任务记录，不删归档文件。
- 顶部/筛选/列表计数共用同一状态快照，实时一致。错误只显示简短人话，详情写 `data/archiver.log`，任务日志可右键查看。

## 输出格式与哈希

- 页面内容格式：**HTML、TXT、Markdown、JSON**；容器 ZIP 或文件夹。
- HTML：根级 `index.html`、`pages/` 清理后的页面与可选 `assets/`；含归档导航、本地 CSS/图片/字体、严格 CSP（允许本地样式/图片/字体、禁止脚本）。
- TXT/Markdown/JSON：生成 `index.txt|md|json` 与 `pages/` 同名内容文件；JSON 含标题、来源、语言、纯文本、标题层级与链接；TXT/Markdown 保留标题、段落与列表等通用结构。不会把任何特定站点写死；没有正文的页面也不会伪造“未知内容”。
- SHA-256：完成后自动记录整包哈希与每个生成文件的 SHA-256（ZIP 为各成员内容哈希，文件夹为各文件内容哈希）；详情提供复制单个/全部哈希与预期值比对，校验结果写任务日志。
- 不覆盖已有归档；先写 `.staging/` 成功后改名；失败清理暂存。

## 保留原站样式（默认开启，可关闭）

页面输出方式为二选一：

- **完整离线网页**（默认）：保留通用正文结构，保存同源 CSS（含 `<style>` 与 CSS `url()` 引用的同源背景/字体）和正文 `<img>` 到 `assets/`，改写为本地相对路径；保留安全 `class/id/style`，移除危险样式（远程 url、@import、expression、javascript:、behavior 等）。仍删除 script、on*、iframe/object/embed/form 等主动内容（保留可见文本）；通用过滤广告、推荐/推广卡片、左右栏、评论/回复、分享、导航、页脚、上一页/下一页条。选择正文核心容器后，在归档页面最后的 normalize 层中和原站 grid/flex/固定宽度/float/position 与 `rem` 根字号，避免“删了侧栏却仍按原站窄栏布局”；正文居中铺开（72rem≈1152px），顶部只保留归档导航。
- **纯净阅读**：只导出通用正文核心，套干净响应式阅读模板；正文居中、图片/代码/表格自适应。仍会保存正文中可用的同源图片到 `assets/`（不取得内容时不引用远程图片，无法保存的只留 alt），不下载/套用原站 CSS，CSP 更严格。

离线 HTML 响应式：`body` 100% 宽、`main/article/.archive-content` 最大 72rem（约 1152px）居中、窄屏自动缩小；图片 `max-width:100%;height:auto`，`pre/table` 可横向滚动；样式保留模式额外加载安全 normalize，覆盖原站把正文锁窄、隐藏或溢出视口的样式，同时保留正文和图片。原站样式不是完整镜像，脚本/跨域/懒加载内容可能缺失；同源资源受 robots、安全地址、最低限速（标准模式 1.5 秒）与上限（单文件 5 MB、单任务总量 25 MB、最多 256 个）约束。TXT/Markdown/JSON 等转换失败时保留 HTML 并写日志。

## 语言、主题与设置

- 语言包：简体中文、繁體中文、English、日本語、한국어、Français、Deutsch、Español、Русский。所有菜单、按钮、字段、状态、筛选项、确认与简短错误/提示走语言包，顶部语言菜单切换即时刷新；任务/日志等动态内容随当前语言渲染。
- 主题：默认、浅色、深色、星空（低对比星点深空 CSS，不含任何版权壁纸）；可选节日点缀。可关闭动态背景或降低动效，星空动态仅背景亮度轻微变化。
- 设置集中：语言、主题/背景、节日点缀、动态背景、降低动效、侧栏位置、分页/每页数、默认输出目录、默认深度/页数/间隔/页面并发/资源并发、保留同源图片/字体、满血/实验模式开关、抓取引擎、外部引擎路径与输出方式、浏览器路径、忽略 robots（默认关）、关闭到托盘、浏览器扩展本地接口、配对码复制/刷新、扩展加载与配对说明、打开日志、关于/版本/LICENSE/DISCLAIMER、恢复默认设置、清空缓存。
- 开机自启仍为禁用的后续版本，不写注册表或启动项。

## 浏览器扩展（手动）

`extension/` 为原生 Manifest V3（manifest 版本 0.7.0），权限 `activeTab`、`storage`、`http://127.0.0.1/*`；不含内容脚本、`<all_urls>` 或账号自动连接。手动加载步骤：打开 Chrome/Edge 的“扩展管理”→ 开启“开发者模式”→ 点“加载已解压的扩展程序”→ 选择成品中的 `extension` 文件夹 → 在 App 设置中确认启用浏览器集成并复制配对码 → 粘贴到扩展弹窗保存 → 在扩展中点击预扫描。本地接口关闭时请求返回 403 并明确提示被拒绝。不会自动安装扩展、不接浏览器账号、不发布 GitHub。

## 外部引擎与浏览器渲染配置（满血 / 实验模式）

设置 → 满血 / 实验模式中先勾选启用并确认风险，然后选择抓取引擎：

- **外部镜像引擎**：先由用户自行安装 wget 或 HTTrack（本软件不下载、不捆绑、不再分发任何外部二进制）。选择 `wget` 或 `HTTrack`，点“检测”尝试从 PATH/常见安装位置查找，或手动填写已安装 exe 的完整路径。应用以参数向量（非 shell 字符串）调用子进程，输出到所选目录的暂存区；可选 **纯镜像保留（原始文件夹）** 或 **继续现有清洗 / 打包 / 哈希**。外部引擎遵守其自身许可证与站点规则；忽略 robots 选项仅在显式确认后向 wget 传递对应参数，请自行确认合规性。
- **公开页浏览器渲染引擎（实验）**：点“检测”或手动填写本机已安装的 Microsoft Edge / Google Chrome 的 exe 路径。应用使用全新临时 user-data-dir 调用 `--headless --dump-dom` 渲染公开页面，解决静态抓取拿不到的 JS 公开内容；不登录、不读取个人浏览器配置、不使用 Cookie、不自动过验证码/WAF。页面仍受 robots（除非显式忽略）、同源、深度/页数、限速与范围限制。
- **内置静态引擎（默认）**：无需配置，即 `httpx + protego + trafilatura + lxml` 标准引擎。

外部工具许可证提示（仅作说明，不随包分发、不使用其代码）：GNU wget 为 GPL；HTTrack 为 GPL；SingleFile 为 AGPL（本版本未捆绑/未集成）；Microsoft Edge、Google Chrome 为各自专有许可证。若你自行安装/调用它们，应遵守相应许可证与站点条款，作者不提供授权或二进制。

## 安全与合规边界

标准模式仅抓取同源、路径前缀内、公开 HTTP(S) 页面；遵守 robots、最低 1.5 秒限速、不登录、不携带 Cookie/认证、不绕过付费墙/DRM/验证码、不抓外链/内网/系统文件。不执行目标站脚本、不加载远程资源、不保存 SVG/音视频。满血/实验模式可显式选择外部镜像引擎、JS 浏览器渲染、忽略 robots、低间隔或高并发，但这些选择不代表作者鼓励绕过站点限制，相关风险与责任由使用者自行承担；任何模式都不提供验证码/登录/付费墙/DRM 绕过。所有原站 CSS/图片/字体权利归原作者；仅限自用/合理引用，详见 DISCLAIMER。

## 界面参考与许可

布局只借鉴公开项目与文档的交互习惯，不复制品牌、图标、截图或源代码：

- [Motrix](https://github.com/agalwood/Motrix)：下载管理器侧栏/列表/底部操作结构参考。
- [AriaNg](https://github.com/mayswind/AriaNg)：任务表字段、状态筛选与操作信息参考。
- [图吧工具箱 TubaWinUi3](https://github.com/luolangaga/tubatools)：紧凑工具风信息组织参考（未使用其 GPL 代码）。
- [7-Zip Add to Archive](https://7-zip.opensource.jp/chm/fm/plugins/7-zip/add.htm)：简洁表单、分组与固定底部按钮参考。
- 外部工具仅作为可选用户自备引擎：GNU wget（GPL）、HTTrack（GPL）、SingleFile（AGPL，未捆绑/未集成）、Microsoft Edge / Google Chrome（各自专有许可证）。本软件不复制其代码、不默认分发其二进制。

核心 LICENSE 为 **MIT**。便携 UI 依赖（仅成品 runtime 内，BSD-3-Clause/MIT 等）：pywebview 6.2.1、pythonnet 3.2.1、clr_loader 0.3.1、cffi 2.1.1、pycparser 3.12、bottle 0.13.5、proxy_tools 0.1.0；详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。图标与界面图片为项目自绘/自生成。

## 成品内容

```text
StaticSiteArchiver-v0.7.0/
├─ StaticSiteArchiver.exe
├─ app/FolderPicker.exe        # 本项目自编译原生目录选择器
├─ app/archiver/                # 核心 + WebView2 后端 + webui 资源
├─ runtime/                     # 便携 Python、既有依赖与新 UI 依赖
├─ extension/                   # 手动加载扩展
├─ README.md / 使用说明.txt / THIRD_PARTY_NOTICES.md
├─ DISCLAIMER.md / LICENSE / VERSION.txt
```

成品不含 tests、output、运行数据/日志、缓存、密钥或个人路径。

## 开发测试与构建

```powershell
python -m pip install --require-hashes -r requirements.lock
python -B -m pytest -q -W error -p no:cacheprovider
```

`requirements.lock` 覆盖核心抓取、清洗与 pytest 依赖；桌面 WebView2 UI 还需 `THIRD_PARTY_NOTICES.md` 列出的 pywebview/pythonnet 等运行时依赖，源码仓库不提交虚拟环境或这些依赖的二进制。测试仅使用自写夹具与 `127.0.0.1` 回环服务器；覆盖核心回归、样式资源、TXT/MD/JSON、SHA-256、WebAPI 扫描与候选勾选流程、任务持久化、转换失败回退、多语言/主题静态契约、响应式 HTML、广告/侧栏清理、并发/退避、外部引擎/浏览器渲染（测试替身）、错误分类与便携清理等。

构建便携成品（需本机 Windows .NET Framework 自带 `csc.exe`、一份便携 CPython 3.12 与准备好的 site-packages；二者不随源码仓库提交）：

```powershell
python scripts/build_portable.py --stage-dir build/stage-v0.7.0 `
  --python-source <便携Python目录> --packages-source <site-packages目录>
```

脚本会从 `packaging/launcher.cs`、`packaging/FolderPicker.cs` 现编译启动器和原生目录选择器，不依赖仓库中预编译 exe；`--stage-dir` 必须是新目录（已存在会拒绝）。构建后可对 `StaticSiteArchiver.exe --home <临时目录> --smoke-test` 做无 Python 环境烟测。仓库只提交源码/脚本/测试，不提交 `build/`、`runtime/`、`data/` 或成品二进制。

## 下载并发、限速与退避（v0.7.0）

- 默认保守参数：请求间隔 1.5 秒、页面并发 1、同源资源并发 4；可在扫描结果高级参数和设置中调整（页面并发 1–8、资源并发 1–16）。页面与同源 CSS/图片/字体仍遵守 robots、同源限制与大小/数量上限。
- 同域总速率受限：页面与资源使用聚合限速器，单域每 1.5 秒最多 `并发数` 个请求（起始间隔 `1.5 / 并发数`，并受并发信号量约束）；资源不再每个都额外空等 1.5 秒。HTTP 客户端复用连接，URL/资源去重（并发 in-flight 去重），跳过重复/非 HTML/不支持类型/超大资源。
- 429/503 指数退避（2s、4s，上限 60s）并优先遵守 `Retry-After`（秒数或 HTTP 日期）；退避期间同域其他请求一起冷却，重试 2 次后仍失败才按错误/限流记录，不猛冲。
- 暂停/全部停止/取消会通过协作取消与暂停门中断等待/进行中请求，关闭 HTTP 连接、取消资源任务并清理暂存；归档先写 `.staging`，成功后原子改名，失败不留半成品、不覆盖旧归档。
- ZIP：png/jpg/jpeg/gif/webp/avif/bmp/ico/woff/woff2/zip/gz/br/xz/7z/rar/音视频/pdf 等已压缩资源使用 `ZIP_STORED`，HTML/TXT/MD/JSON/CSS 等使用快速 `ZIP_DEFLATED`（level 1）。哈希/导出/转换仍在后台线程，不阻塞 UI。

## 默认目录、便携更新与清理

- 默认输出目录不再写死盘符：使用 Windows `SHGetKnownFolderPath` 获取当前用户的系统下载目录（如 `%USERPROFILE%\Downloads`），目录不存在时回退用户主目录；用户手动选择或保存过的目录会通过设置记住，设置“恢复默认设置”可回到系统默认下载目录。
- 更新脚本 `scripts/update_portable.py` 只在目标便携目录内操作：先列出旧产品/残留路径并写日志 → 新版本复制到目录内暂存区并逐文件 SHA-256 校验 → 备份旧产品（目录内）→ 替换 → 再次校验 → 删除备份/暂存。失败自动回滚保留旧版。`data/`（settings/任务历史等）与 `output/` 受保护，不删除外部归档产物。
- 启动时 `maintenance.prepare_home` 清理应用目录内旧 `tmp/cache/build/dist/__pycache__/.pytest_cache/*.tmp/*.part/*.log` 以及 app 下 `__pycache__`，清理前把路径清单写入 `data/cleanup.log`；写入 `data/version.txt` 当前版本标记。设置中“恢复默认设置”“清空缓存”两个按钮均需确认；清空缓存只清理应用目录内 WebView/临时缓存，不动设置、任务历史与归档。

## License

[MIT](LICENSE)

贡献与发布历史见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [CHANGELOG.md](CHANGELOG.md)。
