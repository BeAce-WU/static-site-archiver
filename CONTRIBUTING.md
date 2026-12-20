# 参与贡献 / Contributing

感谢你愿意改进 StaticSiteArchiver。提交 issue、文档修正、测试或代码前，请先阅读本文件与 [DISCLAIMER.md](DISCLAIMER.md)。

## 开发环境

- Windows 10/11 x64（WebView2 桌面壳使用 Windows 自带 WebView2/.NET Framework 4.x；核心抓取/清洗可跨平台测试）。
- Python 3.12 x64。
- 核心与测试依赖：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements.lock
$env:PYTHONPATH = "src"
.venv\Scripts\python -B -m pytest -q -W error -p no:cacheprovider
```

`requirements.lock` 覆盖核心抓取、清洗、导出与 pytest；桌面 WebView2 界面还需要 pywebview/pythonnet 等（见 `THIRD_PARTY_NOTICES.md`）。仓库不提交虚拟环境、便携 Python runtime、编译后的 exe 或安装包。

## 构建便携成品

仅在本地 Windows + 已准备的便携 Python/site-packages 上构建；需要系统自带 .NET Framework `csc.exe`。构建脚本会现编译 `packaging/launcher.cs` 与 `packaging/FolderPicker.cs`，仓库不提交预编译的 `FolderPicker.exe` 或 `StaticSiteArchiver.exe`。

```powershell
python scripts/build_portable.py --stage-dir build/stage-v0.7.0 `
  --python-source <便携Python目录> --packages-source <site-packages目录>
```

`--stage-dir` 必须是新目录。构建后建议用全新 home 做烟测：

```powershell
.\\build\\stage-v0.7.0\\StaticSiteArchiver-v0.7.0\\StaticSiteArchiver.exe --home <全新临时目录> --smoke-test
```

`--home` 只用于开发/测试，不要在仓库内创建个人 data；临时目录请自行放在仓库外并清理。

## 代码边界与安全要求

- 标准静态模式必须保持：httpx + protego + trafilatura + lxml、robots、同源/路径范围、默认 1.5 秒基准限速、无登录/Cookie/认证、无验证码/付费墙/DRM 绕过。
- 满血/实验模式能力必须显式确认风险后启用；默认关闭；所有实验选择（外部引擎、浏览器渲染、忽略 robots、低间隔/高并发）要记入任务/应用日志；不得默认启用。
- 不添加验证码、登录、付费墙、DRM、WAF 绕过；不抓取内网/本机/非公开目标；不提交真实网站抓取产物。
- 外部 wget/HTTrack/SingleFile/Edge/Chrome 等不随仓库分发二进制、不下载第三方工具；只接受用户指定的可执行文件路径并调用其自身能力。
- 不提交 `output/`、`*.zip`、`*.pdf`、`*.log`、`data/`、`.runtime/`、`runtime/`、`env/`、`cache/`、`.venv/`、`__pycache__/`、`*.pyc`、`.pytest_cache/`、`node_modules/`、`target/`、settings/tasks、token/密钥/个人路径。
- 不把真实用户目录、用户名、邮箱、手机号、序列号、token、API Key 写入源码、测试、文档或提交信息；测试统一使用临时目录与自写 `127.0.0.1` 夹具。
- 遇到隐私/安全漏洞请不要在公开 issue 中粘贴密钥或完整抓取内容，先联系维护者私下处理（仓库地址确认后补充安全联系方式）。

## 提交前检查

1. `git status --short` 仅包含预期源码/文档/测试；不应出现 runtime、output、日志、缓存、data、密钥、exe、zip、pdf。
2. `git diff --check` 无空白错误。
3. 运行完整 pytest；若改动抓取/清洗/导出/引擎，补对应测试。
4. 若改版本号：同步 `src/archiver/app/settings.py` 的 `APP_VERSION`、`extension/manifest.json`、`packaging/launcher.manifest`、`scripts/build_portable.py`、README/使用说明/CHANGELOG/应用内 about/help。
5. 更新 `CHANGELOG.md` 的未发布/当前版本条目；文档保持标准模式与满血模式风险说明一致。
6. 不添加远端或 push，除非维护者明确授权。

## 代码风格与结构

- 核心代码在 `src/archiver/`：`crawler/`（URL/robots/pacing/transport/engine）、`cleaning/`（提取与清洗）、`styling.py`（同源资源/样式）、`exporting/`（渲染、格式、ZIP、哈希、路径）、`estimator/`、`browser_transport.py`。
- 桌面/应用层在 `src/archiver/app/`：`tasks.py`（任务与引擎调度）、`settings.py`、`webapp.py`（WebView2 API）、`engines.py`（外部引擎路径与命令）、`errors.py`、`maintenance.py`、`webui/`（HTML/CSS/JS/i18n）。
- 打包源码在 `packaging/` 与 `scripts/`；扩展在 `extension/`；回归测试与自写夹具在 `tests/`。
- 提交信息建议使用 Conventional Commits 风格（如 `feat: ...`、`fix: ...`、`docs: ...`、`test: ...`）；提交信息草案由维护者在推送前确认。
- 新增界面文案请同时更新 `src/archiver/app/webui/i18n.js`、`i18n-extra.js`、`i18n-more.js` 中已有语言（当前 9 种：zh-CN、zh-TW、en-US、ja-JP、ko-KR、fr-FR、de-DE、es-ES、ru-RU），至少保证 zh-CN/en-US 完整；不要写死个人路径。

## 许可证

贡献的代码默认按项目根目录 [LICENSE](LICENSE) 的 MIT License 授权。第三方依赖/外部工具保留其各自许可证；详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 与 README。
