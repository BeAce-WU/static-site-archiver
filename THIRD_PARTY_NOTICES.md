# Third-party notices — StaticSiteArchiver v0.9.1

布局参考（仅参考公开界面结构与交互习惯，不复制品牌、图标、截图、源码）：

- Motrix — https://github.com/agalwood/Motrix
- AriaNg — https://github.com/mayswind/AriaNg
- 图吧工具箱 TubaWinUi3 — https://github.com/luolangaga/tubatools
- 7-Zip Add to Archive dialog — https://7-zip.opensource.jp/chm/fm/plugins/7-zip/add.htm

应用/项目图标与界面图形为本项目自绘或由本项目标准库脚本生成，不使用上述项目素材；v0.9.0 本轮界面增量起左侧工具箱分区/工具入口小图标来自 Lucide（`lucide-static@1.96.0`，ISC；部分 Feather 衍生图标另含 MIT），清单与许可见下表及 `src/archiver/app/webui/assets/tool-icons/README.md`。`FolderPicker.exe` 为本项目自写 C# 源码，使用 Windows 自带 .NET Framework 编译器构建。

随便携运行时提供的新增 UI 依赖（未修改系统 Python/PATH/注册表）：

| 包 | 版本 | 许可（元数据） | 来源 | 文件大小 | SHA-256 |
|---|---|---|---|---|---|
| pywebview | 6.2.1 | BSD-3-Clause | PyPI | 525,463 B | 9d07275f53894ab4d5e2e0e996227193e7187dec276d9b624dcccbc029216b46 |
| pythonnet | 3.2.1 | MIT | PyPI | 222,572 B | dd5668b74b0c903d9a24e1ba86f728fc490f8e919d56b3c24bf06739b9ee2b7f |
| clr_loader | 0.3.1 | MIT | PyPI | 55,730 B | cbad189de20d202a7d621956b0fc38049e13c9bf7ca2923441eff725cd121aa1 |
| cffi | 2.1.1 | MIT | PyPI | 185,919 B | f53e442b08449d42821fa4a4fba000095af9f62742a500f978a9f557ec44339a |
| pycparser | 3.12 | BSD-3-Clause | PyPI | 62,600 B | a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e |
| bottle | 0.13.5 | MIT | PyPI | 104,846 B | 34b4b21ca35a387d7870a5d05550620eb4eedc19210b8746040f809358f7ffa8 |
| proxy_tools | 0.1.0 | MIT | PyPI | 2,978 B | ccb3751f529c047e2d8a58440d86b205303cf0fe8146f784d1cbcd94f0a28010 |

既有 CPython 与 requirements.lock 中已锁定的运行依赖仍按其原始许可提供。WebView2 Runtime 与 .NET Framework 为 Windows 系统组件，未随成品重分发。

## 工具链与依赖分类（v0.9.1）

### 内置随包（版本锁定、可复现）

| 类别 | 组件 / 版本记录 | 许可证（元数据） | 来源 | 用途 |
|---|---|---|---|---|
| Python runtime | CPython 3.12.x（当前成品 3.12.10）便携 runtime（成品 `runtime/python/`） | PSF License | python.org / portable-runtime | 无系统 Python/Node 运行全部内置模块 |
| 核心锁定依赖 | httpx、httpcore、h11、anyio、certifi、idna、charset-normalizer、protego、trafilatura、lxml、courlan、htmldate、dateparser、python-dateutil、tzlocal、regex、urllib3、pytz、tzdata 等 | 各自 MIT/BSD/Apache/MPL 等；逐项版本、来源与文件哈希见 `requirements.lock` | PyPI | HTTP(S)、robots、正文抽取、HTML 清洗/镜像改写、编码与日期解析 |
| UI 运行时依赖 | pywebview 6.2.1、pythonnet 3.2.1、clr_loader 0.3.1、cffi 2.1.1、pycparser 3.12、bottle 0.13.5、proxy_tools 0.1.0 | BSD-3-Clause / MIT（上表） | PyPI | 本机 WebView2 小窗口与本地 API |
| 项目自写 | 爬虫/BFS、HostRateLimiter、TaskStagingCache、Host-directory Mirror、完整性自检、ZIP/哈希/启动器/目录选择器（C#/Python/JS/CSS） | MIT | 本项目仓库 | 全部归档业务与界面，不含第三方源码复制 |
| 系统组件（未重分发） | WebView2 Runtime、.NET Framework 4.x、Windows Edge | Microsoft 各自许可 | Windows | 成品运行前置，不写注册表/系统设置 |

`requirements.lock` 是源依赖的版本+哈希锁；便携 runtime 由构建脚本打包并记录每个第三方文件的 SHA-256。源码环境重建：`python -m pip install --require-hashes -r requirements.lock`（隔离 venv 内）。第三方源码/二进制不提交到仓库；成品不含 tests、缓存、用户 data、密钥或个人路径。

### 外部可选引擎（不随包分发；可由用户自备）

| 引擎 | 用途 | 推荐/版本要求 | 来源/获取方式 | 许可证 | 缺失行为 |
|---|---|---|---|---|---|
| GNU wget | 满血/专家外部镜像引擎 | 较新的稳定版，支持 `--version` | GNU wget 官方渠道或系统包管理器；在设置检测/填写 exe | GPL | 内置静态引擎仍可用；明确 `external_engine_path_required`/找不到引擎提示，不静默成功 |
| HTTrack | 满血/专家外部镜像引擎 | HTTrack 3.x 稳定版，支持 `--version` | HTTrack 官方渠道或系统包管理器；检测/填写 `httrack.exe` | GPL | 同上 |
| Microsoft Edge | 公开页 JS 渲染（实验/专家） | 已安装且支持 `--headless --remote-debugging-port=0` 的官方版本 | Microsoft Edge 官方安装；检测/填写 `msedge.exe` | Microsoft 专有 | 明确提示安装/指定路径；静态引擎仍可用 |
| Google Chrome | 公开页 JS 渲染（实验/专家） | 已安装且支持上述 CDP 参数的官方版本 | Google Chrome 官方安装；检测/填写 `chrome.exe` | Google 专有 | 同上 |

应用通过 `toolchain_status()`/`detect_engines()` 探测内置包版本与外部引擎可用性，返回用途、许可、路径和 `install_hint`；启动/设置时可用，缺失给明确提示并降级为内置静态引擎。为遵守 GPL/专有二进制分发边界且不依赖系统 PATH，本版不把 wget/HTTrack/Edge/Chrome 放入 `vendor/` 或成品 runtime，也不下载/安装它们；已可随包便携化的 Python 与全部运行库均随包分发。

## 工具箱界面小图标（v0.9.0 增量）

| 素材 | 版本 | 许可 | 来源 | 使用范围 |
|---|---|---|---|---|
| Lucide 图标（`lucide-static`） | 1.96.0（npm 元数据 `license: ISC`） | ISC License；源自 Feather 的图标另含 MIT | https://lucide.dev / https://github.com/lucide-icons/lucide / `https://unpkg.com/lucide-static@1.96.0/`（同版本 jsDelivr 镜像补齐缺失文件） | 左侧工具箱 7 个分区图标、各工具入口图标、工具箱品牌图标 |

图标原件位于 `src/archiver/app/webui/assets/tool-icons/`，SVG 未改动、保留 `@license lucide-static v1.96.0 - ISC` 头注释；原始 ISC 许可与 Feather MIT 声明见该目录 `LICENSE`；逐文件字节数/SHA-256 见 `_fetch-result.json`；映射与下载记录见该目录 `README.md`。未使用品牌商标、图吧工具箱图标或闭源素材。
