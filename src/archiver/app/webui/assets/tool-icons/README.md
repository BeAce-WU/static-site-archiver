# 工具箱小图标来源与许可

本目录为 StaticSiteArchiver v0.9.0 本轮界面增量新增的左侧分区/工具入口小图标，全部来自开源图标库 **Lucide**（https://lucide.dev ，仓库 https://github.com/lucide-icons/lucide ），不是品牌素材、不来自图吧工具箱或其他闭源软件。

- 包：`lucide-static`，固定版本 **1.96.0**（npm 元数据 `license: ISC`）
- 下载源：`https://unpkg.com/lucide-static@1.96.0/icons/<name>.svg`（部分缺失文件通过同版本 jsDelivr 镜像 `https://cdn.jsdelivr.net/npm/lucide-static@1.96.0/icons/<name>.svg` 补齐）
- 下载日期：2026-12-23
- 许可：**ISC License**（Copyright (c) 2026 Lucide Icons and Contributors），原始许可与 Feather 衍生图标 MIT 声明完整保存在本目录 [LICENSE](LICENSE)
- 文件清单、字节数与 SHA-256 见 [_fetch-result.json](_fetch-result.json)
- 使用方式：原样保留 SVG 文件，未改动/重绘图形；界面通过 CSS mask 使用其轮廓并按当前主题着色。SVG 文件头部保留 `@license lucide-static v1.96.0 - ISC` 注释。

> Lucide 许可说明：Lucide 整体以 ISC 许可提供；其中源自 Feather 的图标（本目录实际使用的有 `download`、`terminal`、`monitor`、`command`、`hash`）同时附有 Feather 项目的 MIT 声明（Copyright (c) 2013-present Cole Bemis），已随 [LICENSE](LICENSE) 一并收录。

## 界面图标映射

| 位置 | 图标文件 | Lucide 名称 |
|---|---|---|
| 工具箱品牌 | `layout-grid.svg` | layout-grid |
| 分区：网页离线 / 镜像 | `globe.svg` | globe |
| 分区：资源获取 | `download.svg` | download |
| 分区：清洗 / 转换 | `eraser.svg` | eraser |
| 分区：打包 / 哈希 | `package.svg` | package |
| 分区：外部工具引擎 | `wrench.svg` | wrench |
| 分区：专家扩展 / 用户工具 | `puzzle.svg` | puzzle |
| 分区：设置 / 扩展 / 日志 / 关于 | `settings.svg` | settings |
| 工具：网页离线归档 | `book-open-text.svg` | book-open-text |
| 工具：正文清洗 / 阅读归档 | `file-text.svg` | file-text |
| 工具：格式转换 | `file-output.svg` | file-output |
| 工具：打包归档 | `folder-archive.svg` | folder-archive |
| 工具：哈希 / 清单校验 | `fingerprint.svg` | fingerprint |
| 工具：同源文件资源获取 | `file-down.svg` | file-down |
| 工具：wget 外部镜像 | `terminal.svg` | terminal |
| 工具：HTTrack 外部镜像 | `copy.svg` | copy |
| 工具：无头浏览器渲染 | `app-window.svg` | app-window |
| 工具：设置 / 权限与能力 | `settings.svg` | settings |
| 工具：用户自加工具 | `wrench.svg` | wrench |
| 专家：添加用户工具 | `command.svg` | command |

同版本包一并取得的备用图标：`archive.svg`、`repeat-2.svg`、`shield-check.svg`、`network.svg`、`monitor.svg`、`hash.svg`。它们同样属于 `lucide-static@1.96.0`、ISC（`monitor`、`hash` 另含 Feather MIT）。

`THIRD_PARTY_NOTICES.md` 同步记录了来源、版本与许可；未使用任何品牌商标、图吧工具箱图标或闭源素材。
