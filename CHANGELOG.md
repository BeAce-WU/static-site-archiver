# 更新日志

本项目遵循语义化版本；版本号在应用、扩展、构建脚本与文档中保持一致。完整历史节点见下（早期迭代未单独打正式 Git tag）。

## [0.9.1] - 2026-12-23

### 同进程共享 SSLContext（性能修复）与正式候选

- 版本升级：**0.9.0 → 0.9.1**；统一 `APP_VERSION`、扩展 manifest、launcher manifest、应用标题/关于版本/User-Agent、WebView 数据目录与文档；构建脚本生成 `VERSION.txt`=`StaticSiteArchiver 0.9.1`。
- 性能修复：新增 `src/archiver/ssl_context.py` 的进程级按需 `SSLContext` 单例（双重检查 + `threading.Lock`，首次用 certifi CA 调 `ssl.create_default_context`；保持 `CERT_REQUIRED`、hostname 校验语义）。`HttpxTransport`（全项目唯一 client 构造点，同时服务 crawler engine 与 AssetCollector）传入共享 context；两个 AsyncClient/连接池仍各自创建，不跨 event loop 共享 client。消除同进程第二次 CA 加载（约 1.64s）。
- 同夹具回环 8 页复测（standard 1.5s、page_concurrency=1、resource_concurrency=4、clean HTML）：源码 total wall 24.87s→21.40s；`task.pre_crawl` 1.755s→10.5ms；`asset.collector_init` 1.638s→0.24ms；SSL `create_default_context` 整进程仅 1 次（首次按需约 1.5s），任务阶段 0 次额外调用；8 页/7 资源、失败 0/重试 0。标准模式限速/robots/同源/外域策略未改，TaskManager/缓存/镜像/清洗/导出语义未改。
- 完整 pytest：**243 passed, 99 subtests passed in 133.23s**（含 `test_ssl_context_reuse.py`），退出码 0。
- 正式候选便携版：`StaticSiteArchiver-v0.9.1`（同目录发布包）；含 24 个 Lucide SVG、完整 runtime/扩展/文档（文档含 README/使用说明/CHANGELOG/THIRD_PARTY_NOTICES/DISCLAIMER/LICENSE）；无 `data/output/tests/src/.git/.runtime`；历史便携测试目录保留未动。
- 打包 EXE `--smoke-test`：exit 0，`ok=true`，`ready=true`，`version=0.9.1`。打包运行时 WebView 烟测：`ok=true`、`window.__ssaErrors=[]`，标题/版本徽标/runtime version 均为 v0.9.1；一级大分类/卡片页/独立小窗/返回首页、标准灰/满血/专家三次确认/关闭专家回首页清状态、资源获取回环 2 文件 manifest/checksums、跨源拒绝均通过。
- 打包运行时回环 8 页 ZIP：total wall **21.7556s**，SSL 1 次，8 页/7 资源，失败 0/重试 0，ZIP 16 成员（5 stored/11 deflated），`testzip=None`，`hash.files=16`，UI poll errors=[]。folder：total wall **21.9767s**，SSL 1 次，8 页/7 资源，失败 0/重试 0，18 文件，`manifest.json` 含 16 个文件，`checksums.sha256` 16 条有效条目全部校验通过，UI poll errors=[]。
- 边界：外部 wget/HTTrack/Edge/Chrome **仅配置/探测/入口验证**；第三方用户工具未真实执行（仅界面保存/显隐/关闭）；GB 级缓存与长期资源续抓回归未复测。

## [0.9.0] - 2026-12-23

### 工具层与权限能力层统一
- 新增图吧工具箱式两级导航界面：顶栏 + 左侧 `toolboxSidebar` 只放一级大分类按钮（带 Lucide 图标：首页/任务中心、网页离线/镜像、资源获取、清洗/转换、打包/哈希、外部工具、专家扩展/用户工具（仅专家）、设置）+ 右侧 `mainPane`；默认首页/任务中心保留原统计筛选条、任务列表/分页与底部操作条，任务分类只在首页顶部统计条。左栏不再使用 details 展开树，不堆具体工具或任务状态，底部只留当前模式小字；点一级分类后主区切换为该分区的图吧式工具图标卡片页（`#zoneView .tool-card` 含图标/名称/说明，整卡可点，无锁定标记），再点卡片才弹独立小窗；点“首页 / 任务中心”返回首页，“设置”一级入口直接打开现有设置弹窗。原顶部/右侧工具面板和重复的任务状态侧栏移除；旧 TaskManager/缓存/镜像/清洗/导出核心未重写，旧任务兼容。
- 入口 → 独立小窗：归档/清洗/转换/打包复用原 `newTaskModal` 并带各自预设；同源资源获取、哈希校验、外部工具、专家用户工具使用独立 `#toolDialog`。完整离线镜像、高级/强制项只在窗口高级区显示并默认灰显，主界面没有锁定卡片或锁定提示；统一文案“需在设置开启满血/专家模式后解锁”。
- 工具注册与能力映射：`toolbox_capabilities` 新增 `advanced_options`（key/label/required_mode/locked）。标准下基础参数可填；满血一次确认解锁完整镜像、外部 wget/HTTrack/无头浏览器执行及深度/页数/并发/间隔等性能项；专家三次红色确认后解锁放宽整站、忽略 robots（默认仍关，单独勾选并确认）和专家用户工具。关闭模式保存后立即重新禁用/清空锁定项，专家分区及用户工具入口消失、用户工具小窗关闭、后端拒绝调用；不继承新用户/新会话。
- 新增同源文件资源获取工具：只允许同源文件，输出独立 `files/` 或 `downloads/`，生成 `manifest.json` 与 `checksums.sha256`（URL、本地路径、大小、SHA-256）；只下载不执行，外域拒绝且零请求。同步调用，不持久化、不占任务队列/断点缓存。
- 新增专家用户工具存储与显式执行：用户自填本机 exe/脚本、参数模板、输入输出约定，保存不执行，运行需专家模式且显式风险确认；不自动联网下载/执行未知工具，风险与责任由用户自担。
- 清洗/转换、打包/哈希、外部 wget/HTTrack、无头浏览器入口复用现有归档任务参数；外部工具缺失时给出安装/填写路径提示，不静默失败。
- 图标：`src/archiver/app/webui/assets/tool-icons/` 新增 24 个原始 Lucide `lucide-static@1.96.0` SVG（ISC License；`download`/`terminal`/`monitor`/`command`/`hash` 另含 Feather MIT），保留 `@license lucide-static v1.96.0 - ISC` 头，未改动/未重绘；来源、许可、映射与 SHA-256 见该目录 `README.md`、`LICENSE`、`_fetch-result.json` 及 `THIRD_PARTY_NOTICES.md`，未用图吧图标/品牌商标/闭源素材。
- 性能收尾（共享 SSLContext）：新增 `src/archiver/ssl_context.py` 进程级按需 `SSLContext` 单例（双重检查 + 线程锁，certifi CA、`CERT_REQUIRED`、hostname 校验语义不变），仅共享 context、不跨 event loop 共享 `httpx.AsyncClient`；crawler engine 与 AssetCollector 各自仍建独立 client/连接池。回环 8 页同夹具复测：SSL 只初始化 1 次（首次按需 1.5s），第二次约 1.64s 的 CA 加载消失；`task.pre_crawl` 1.755s→10.5ms，`asset.collector_init` 1.638s→0.24ms，total wall 24.87s→21.40s（源码）／21.77s（test3 打包 ZIP）／21.74s（test3 打包 folder）；8 页/7 资源、失败 0/重试 0，folder 的 manifest/checksums 16/16 通过，UI poll errors=[]。标准模式限速/robots/同源/外域策略未改。完整 pytest：**243 passed, 99 subtests passed in 131.03s**（含 `test_ssl_context_reuse.py`）。
- 版本保持 **0.9.0**（不升版本）；最新便携测试版为 `StaticSiteArchiver-v0.9.0-test3`（历史测试目录；`StaticSiteArchiver-v0.9.0-test` 与 `test2` 保留为旧结构历史目录），正式发布与版本号待确认。test3 打包文件 2927 个，含 24 个 Lucide SVG、完整 runtime/扩展/文档；无 `data/output/tests/src/.git/.runtime`。test3 exe 启动烟测 `ok=true`、`ready=true`；按打包后运行时（`runtime\python\python.exe`，3.12.10）与打包 runtime 的 pywebview 跑真实 WebView 烟测 `ok=true`、`window.__ssaErrors=[]`：左栏只显示一级分类（无 details/工具项）、默认首页任务中心、点分类切工具卡片页、点卡片弹独立小窗、关闭小窗回当前分类页、点首页返回、标准灰/满血解锁/专家三次确认解锁、关闭立即禁用并清状态、关闭专家回首页并关闭用户工具小窗、资源获取小窗回环下载 2 文件并生成 manifest/checksums、跨源拒绝且外域零请求。仅临时 home 与 127.0.0.1 回环，不重抓真实站点、不清缓存。
- 边界：同源文件资源获取为**同步调用，不持久化、不占任务队列/断点缓存**；外部 wget/HTTrack/Edge/Chrome **仅配置/探测/入口验证**，未做真实站点调用/复测；第三方用户工具未做真实第三方工具执行烟测（仅界面保存/显隐/关闭）；GB 级缓存与长期资源续抓回归未复测。

## [0.8.5] - 2026-12-22

### 同源+同路径分支范围修正
- 新增 `infer_branch_prefix`：`/rust`、`/rust/`、`/rust/index.html` 均推断 `/rust`，`/rust-extra` 不匹配；显式路径前缀校验保留；专家模式默认仍按入口推断，只有显式 `/` 或勾选“放宽到整站”才放宽。
- 默认深度改为模式安全上限：标准 32 / 满血 256 / 专家 512；页数上限保留，镜像任务至少 5000。任务与日志显示有效前缀、深度上限、页数上限。
- 链接报告拆分 `out_of_domain` / `out_of_prefix`，继续统计 `depth_limited` / `max_pages_limited` / `static_resource`；每类保存最多 20 个样本 URL 到 `link_samples`、任务详情和日志，避免逐页报告淹没汇总。
- 镜像资源严格只请求同源主机（允许同源共享 `/wp-content` 等资源，不受页面前缀限制）；外域页面/资源不请求、不递归，HTML 保留绝对 URL；外域引用标为外部未收录，不计入 `missing_resources`、不触发 `integrity_ok=false`；同源失败仍按可重试/缺失统计。
- 预扫描结果与任务详情补显示有效前缀、默认深度/页数及范围摘要；本轮完成 v0.9.0 版本、完整测试、最小环境便携烟测与扫描→确认→抓取→离线打开验证。

## [0.8.4] - 2026-12-21

### 完整测试与正式收尾
- 完整 pytest 全部通过，新增镜像资源六分类与合规重试/跳过测试；最小环境便携烟测通过。
- 镜像归档：按来源主机名一级目录、保留原页面扩展名/路径与跨主机相对引用；资源状态统一为成功、可重试失败、不可本地收录、追踪器跳过、占位跳过、外部未收录；报告区分本轮新增成功与累计成功资源数。
- 离线重新打包复用任务分片缓存（不联网全量重抓）：Wikimedia 403 单次正常 UA+Referer 合规重试后仍 403 的 14 条与 Highcharts 21 条标不可本地收录，不绕过；本站 502/ReadError 退避重试，仍失败保留可重试失败；404/DNS旧主机/外域归可接受降级，不混入抓取失败。
- 完整性自检：全量校验本地引用/相对路径/0 字节/缺链，`missing_local=0`、`integrity_errors=[]` 且缺项不硬报成功；任务详情显示页面/资源统计/已下载与生成体积/缺失与跳过清单。
- 追踪器清理：移除 `<script src>` 及内联 `<script>` 动态创建 hm.baidu.com/cnzz/s11.cnzz.com 等埋点的代码，归档 HTML 主机残留为 0，正文图片/表格/代码块与样式保持正常。
- 工具链探测：内置依赖版本汇总，外部 wget/HTTrack/Edge/Chrome 可用性与获取提示；缺失时明确降级。保留既有离线重打包、站内 BFS、多语言/主题与本地 SHA-256 登记能力。

## [0.8.3] - 2026-12-21

### 模板对齐：按来源主机目录的完整离线镜像（满血/专家完整离线 HTML）
- 新增满血/专家模式完整离线样式时的镜像归档：归档根目录按来源主机名建一级目录（www.runoob.com、static.*、cdn.* 等），页面保留 .html/.htm/.php 等原始扩展名和路径层级，资源同样按来源主机目录和原始路径存放。
- 资源发现覆盖 link rel=stylesheet/icon/preload、script src、img src/srcset、video/audio/source/object/embed、inline style、style 块、CSS url()/@import/@font-face、SVG href/url、JS 字符串/动态资源 URL 与 PDF/MP4/ZIP 等锚点媒体；完整镜像不再删除 stylesheet/script，也不把全站压平成 pages/+assets/。
- 所有本地收录引用改写成相对路径（含跨主机相对路径），未收录的外部资源保留绝对 URL 并写入缺失/外部未收录清单；HTML 统一 UTF-8；CSS/JS/SVG 内部引用同样本地化。同源/跨主机抓取仍受标准、满血/专家模式边界、robots（专家可显式忽略）、限速与公开地址策略约束；标准模式仍是主站同源清洗归档，不启用该镜像布局。
- 深度/BFS 报告：新增每页链接发现报告（发现/纳入候选/超深度/外域/已访问/robots 不允许/排除/静态资源/页数上限），写入任务详情日志；镜像模式把 .htm/.php 等可浏览链接作为页面继续 BFS，静态资源链接单独镜像；镜像任务整站默认最低 5000 页上限（可显式设更高，仍受模式上限约束）。
- 本地完整性自检：发布前校验 HTML/CSS/SVG 引用的本地 CSS/图片/字体/JS/其他文件是否存在、是否相对路径、是否越出根目录、是否有 0 字节文件；逐条写入 `integrity_report`、详情页和日志，失败时不发布并 `integrity_failed` 报错，不把缺本地资源的包报成功。详情展示页面数、HTML/CSS/图片/字体/JS/其他统计、已下载/已生成体积、缺失/跳过/自检错误清单与链接发现汇总。
- 工具链探测：新增内置依赖版本汇总（Python、httpx/protego/trafilatura/lxml 等），外部可选 wget/HTTrack/Edge/Chrome 可用性与获取提示；缺失时明确提示并降级，不影响内置静态引擎。README/THIRD_PARTY_NOTICES 区分内置随包与外部可选引擎。
- 外部引擎仍不随包分发二进制；Edge/Chrome 已安装时可直接探测；wget/HTTrack 用户自行安装并指定/检测。内置 runtime 版本+哈希锁定保持 requirements.lock。

## [0.8.1] - 2026-12-21

### 修复：合法 `<header>` 被误报为 forbidden raw element
- 修复导出前校验把 `_DANGEROUS_RAW_STARTS` 的 `"<head"` 子串检查误命中合法 styled 元素 `<header>`（runoob 任务 11 页的全部报错根因）的问题：改为标签名边界匹配，`<header>` 合法保留，`<head>`/`<script>`/`<svg>`/`<iframe>` 等危险原始元素仍拦截。
- 导出契约错误信息现在包含具体 raw marker、当前归档页面路径和片段；本地打包失败仍归类为 packaging_failed、不误报网络。
- 任务暂存清单新增 `failed_events`/`skipped_events`，离线重新打包保留完整成功/跳过/失败清单（包括重复失败次数与 SVG/EOT 字体跳过记录）；兼容读取 v0.8.0 旧缓存并从任务清单恢复原始 12 失败/44 跳过记录。

## [0.8.0] - 2026-12-21

### 模式层级重构
- 正式升级到 v0.8.0（应用/扩展 manifest/启动器 manifest/构建脚本/文档/测试统一）。
- **满血/实验模式**（默认关，一次确认）：合并 v0.7 专家常规能力——并发/间隔（最低 0.05 秒、页面并发最高 32、资源并发最高 64）、深度最高 256、页数最高 1,000,000、外部 wget/HTTrack 镜像、本机 Edge/Chrome headless 公开页渲染、放宽路径前缀、更多同源资源；仍默认遵守 robots，不能忽略 robots，不自动开启专家。
- **专家/自担责任模式**（默认关，三次确认）：高风险公开网页离线归档增强；第1次红色警告“仍要继续”、第2次“我已知晓”、第3次必须勾选完整责任声明；三次通过后状态变“启用”且“忽略 robots”才可点击，仍需用户单独勾选并确认才真正忽略 robots（默认仍关）。关闭专家/忽略 robots 均需确认，确认只写本机日志。更高可控并发/更低间隔：最低 0.02 秒、页面并发最高 64、资源并发最高 128、深度最高 512、页数最高 2,000,000；允许用户明确输入的公开网页或自有私网/本地单一页面目标，仅该单页，不做网段/端口扫描/批量探测；标准/满血仍拒绝私网。
- 明确禁止并绝不实现：DDoS/DoS、无限并发/0 间隔轰炸、代理池/IP 轮换、WAF 对抗、验证码破解、登录态复制、登录/付费墙/DRM 绕过、窃取隐私/非公开数据、破坏/篡改/注入/越权/扫描内网设备。工具仅抓取用户输入网页的内容。

### 边抓边存、断点续抓与增量重新打包
- 新增任务暂存缓存 `data/task-cache/<task-id>/`：页面 HTML、CSS、图片、字体分别落桶 `pages/ styles/ images/ fonts/ other/`，每次获取立即写入并原子更新 manifest.json（已完成/失败/待处理、URL、类型、本地路径、大小、SHA-256、深度/最终 URL）。
- 页面抓取与 CSS/图片/字体资产在获取时逐项落盘；暂停/继续不重抓；停止/退出后再次开始或失败重试从缓存续抓，只补未完成/失败/缺失 URL；从已缓存页面重新发现链接时追加新候选，不重复已完成 URL。暂存文件缺失/哈希不符/签名不一致时明确提示只能重新开始并重置缓存。
- 新增“仅从暂存重新打包（不联网）”：只读本地缓存重新组装完整离线文件夹/ZIP，自动唯一新名称不覆盖旧归档、重新计算本地产物 SHA-256；任务记录删除前缓存保留；任务详情/右键均提供入口。单资源缺失降级并保留清单，不丢弃其他成功 CSS/图片，不让整包结构不一致。
- 保留并整合：尽量全量打包软上限、长路径/路径安全、ZIP 流式/ZIP_STORED、错误分类与本地失败重试、本地产物 SHA-256/checksums.sha256/manifest.json、自定义哈希比对、扫描→确认→开始、去广告/样式保留/纯净阅读、HTML/TXT/MD/JSON、多语言/主题/托盘/扩展。
- README/使用说明/DISCLAIMER/应用内关于/帮助同步更新模式层级、三次确认、责任与禁止用途、断点续抓与离线重打包说明。

## [0.7.0-local] - local increment (2026-12-21)

### 尽量全量打包与本地打包健壮性
- 资源数量/单资源大小/总大小阈值改为软警告（单文件 5 MB、总资源 25 MB、256 个），默认不拦任务；只保留取消/停止、磁盘不足、内存耗尽的硬停止。单资源下载/异常只记日志并继续，完成后任务详情/日志给出成功/跳过/失败清单。
- ZIP 改为逐成员流式写入（`ZipFile.open` + copyfileobj），已压缩资源继续 ZIP_STORED，文本快速 deflate；写文件后关闭句柄并 fsync；文件夹模式同样支持大体积；资源按并发分批下载（默认 4，专家最高 64）。
- 长路径支持（Windows `\\\\?\\` 扩展路径）、确定性哈希短文件名、重名防覆盖/大小写冲突；非法文件名/保留设备名/尾部点空格校验、Unicode/百分号编码处理；路径过长/权限/磁盘/ZIP/内存等本地打包错误分类为人话，不再误报网络错误。
- 打包失败保留暂存目录用于排查；任务详情/右键提供查看日志与“重试 / 重新打包”入口；仍先暂存后原子发布、不覆盖旧归档、不留下“已完成”半成品。

### 专家 / 自担责任模式
- 新增默认关闭的专家模式（需先启用满血并二次弹窗勾选确认）；可关闭 robots（默认仍关）、放宽路径前缀（空白=全站点）/深度最高 256/页数最高 1,000,000、间隔最低 0.05 秒、页面并发最高 32、资源并发最高 64。满血模式继续默认遵守 robots（最低间隔 0.1 秒，页面并发最多 8、资源最多 16）。
- 首次开启专家模式的确认记录只写本机日志、不上传；设置可关闭恢复标准/满血边界，新用户默认标准，不继承旧设置专家开关。任何模式均不提供验证码/登录/付费墙/DRM 绕过、伪造身份/指纹、代理池/IP 轮换、WAF 对抗、无限并发/0 间隔攻击；403/429/503/WAF/验证码/登录页只提示并退避。

### 本地产物 SHA-256 指纹
- 明确哈希仅代表本次本地产物（逐文件、整包），不是源站官方校验值，不要求/不查询网上原哈希；无自定义输入正常完成。
- 文件夹模式新增 `checksums.sha256` 与 `manifest.json`（文件、大小、SHA-256）；详情/右键可查看/复制；用户可选输入自定义预期值/登记值，不一致只提示并写日志，不删除产物、不阻塞导出。

## [0.7.0] - 2026-12-20

### 满血 / 实验模式（显式确认风险）
- 新增“满血 / 实验模式”总开关与风险确认弹窗；未开启时非静态引擎、忽略 robots 或低于 1.5 秒间隔会被拒绝并归一化为标准安全默认值。
- 新增抓取引擎选择：内置静态引擎（默认）、外部镜像引擎（wget / HTTrack）、公开页浏览器渲染引擎（实验）。
- 外部镜像引擎：检测或手动填写用户本机已安装 exe，参数向量子进程调用（不做 shell 拼接），可选“纯镜像保留”或“继续现有清洗 / 打包 / 哈希”；取消/停止会终止外部进程并清理暂存。
- 公开页浏览器渲染：调用本机 Edge/Chrome `--headless=new --dump-dom`，每个任务新临时 user-data-dir；不登录、不读个人浏览器数据、不绕过验证码/WAF/付费墙/DRM。
- 高级设置可调深度、页数、页面并发、资源并发、请求间隔、保留样式、同源图片/字体、忽略 robots（默认关）；高并发/低间隔/忽略 robots/外部引擎选择写入任务和应用日志。
- 错误分类细化：无效 URL、内网拒绝、DNS、超时、TLS、robots 禁止/不可用、403/429/503/WAF、非 HTML、重定向越界、需要 JS/登录/验证码/付费墙等；界面显示简短人话，原始详情写日志。

### 版本与许可
- 版本统一为 0.7.0：应用、关于/帮助、扩展 manifest、启动器 manifest、构建脚本和文档。
- 核心 LICENSE 保持 MIT；外部 wget/HTTrack（GPL）、SingleFile（AGPL，未集成/未捆绑）、Edge/Chrome（各自许可证）不随包分发二进制，由用户自行安装并指定路径。
- 补充 CONTRIBUTING.md、CHANGELOG.md；README/使用说明/DISCLAIMER/应用内关于/帮助/风险确认同步更新。

## [0.6.0] - 2026-12-20

- 重构为 WebView2 + pywebview 现代桌面界面：简洁下载器主界面、任务表/统计筛选、侧栏/分页、设置、帮助、九种语言、四种主题（含节日点缀/降低动效）。
- 新任务流程：只输入 URL → 后台预扫描/估算（不创建任务、不留历史、不产出 output）→ 结果窗口选择候选页面/资源与格式/容器/保存目录 → 确认后创建并开始。
- 逐文件与整包 SHA-256 哈希；哈希详情、复制、预期值校验、后台重算；任务历史持久化与阶段状态。
- 通用排版清洗（广告/侧栏/评论/上一页下一页等）、完整离线样式（同源 CSS/图片/字体 + 安全 normalize + 受限 CSP）、纯净阅读、HTML/TXT/Markdown/JSON；转换失败回退 HTML。
- 默认输出目录改用 Windows `SHGetKnownFolderPath` 系统 Downloads，回退用户主目录并记住上次选择；不再写死盘符路径。
- 使用设置/清空缓存按钮；启动时应用目录内残留清理并写 `data/cleanup.log`；版本标记 `data/version.txt`。
- 并发/限速保守优化：默认页面并发 1、同源资源并发 4、1.5 秒基准间隔；同域聚合限速、连接复用、URL/资源去重；429/503 指数退避并遵守 Retry-After；已压缩资源 ZIP_STORED、其余快速 deflate；先暂存后原子发布、不覆盖旧归档。
- 事务式便携更新脚本：暂存、逐文件校验、备份替换、失败回滚，保护 data 与外部归档。
- 便携成品干净交付，首次运行生成干净 data；无系统 Python/Node 可用内嵌 runtime 启动。

## [0.3.1] - 2026-12-20（早期便携预览）

- 打包 Windows x64 便携预览 ZIP 与本地 WebView2 原型，验证可独立启动。
- 核心静态抓取（httpx + protego）、robots/1.5 秒 pacing、URL/内网安全范围与重定向限制。
- 初版正文提取与噪声清理、同源资源收集、离线 HTML 渲染、文件夹/ZIP 导出与哈希原型。
- 浏览器扩展预扫描/配对流程与任务持久化初版。

## [0.1.0] - 2026-12-20

- 初始项目骨架与约束：核心 MIT LICENSE、DISCLAIMER、示例占位站、基础源码/测试/构建目录。
- 需求与设计基线：Windows 便携静态归档器、标准静态抓取、robots/同源/限速、公开页面离线归档、不绕过访问控制。
