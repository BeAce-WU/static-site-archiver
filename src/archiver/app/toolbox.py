"""v0.9 toolbox layer: tool registry, capability mapping, file downloader and expert user tools.

This module is an additive production layer. It does not replace TaskManager,
the crawl/cache/mirror/clean/export pipeline, or the existing settings model.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import posixpath
import secrets
import shlex
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

from archiver.crawler.config import CrawlConfig
from archiver.crawler.url_policy import UrlPolicyError, normalize_http_url
from archiver.mirror import MirrorArchiver

CATEGORIES = [
    ("web_archive", "网页离线 / 镜像"),
    ("resource_fetch", "资源获取（files / downloads）"),
    ("clean_convert", "清洗 / 转换"),
    ("pack_hash", "打包 / 哈希"),
    ("external_tools", "外部工具引擎"),
    ("expert_user", "专家扩展 / 用户工具"),
    ("settings_hub", "设置 / 扩展 / 日志 / 关于"),
]
TOOL_DEFS = [
    {"id": "web_archive", "category": "web_archive", "name": "网页离线归档", "description": "扫描→确认→抓取→清洗/归档→ZIP/文件夹；保留任务队列、缓存与完整性自检。完整离线镜像等高级选项在打开工具窗口后按模式解锁。", "required_mode": "standard", "kind": "archive", "engine": "static", "preset": {"content_format": "html", "preserve_style": True}},
    {"id": "clean_reader", "category": "clean_convert", "name": "正文清洗 / 阅读归档", "description": "保留正文、标题与结构，去除广告/侧栏/评论/脚本；复用现有清洗与归档流程。", "required_mode": "standard", "kind": "archive", "engine": "static", "preset": {"content_format": "markdown", "preserve_style": False}},
    {"id": "convert_formats", "category": "clean_convert", "name": "格式转换（HTML/TXT/Markdown/JSON）", "description": "在工具窗口选择输出格式，复用现有网页归档/导出的格式转换能力。", "required_mode": "standard", "kind": "archive", "engine": "static", "preset": {"content_format": "html", "preserve_style": True}},
    {"id": "pack_zip", "category": "pack_hash", "name": "打包归档（ZIP / 文件夹）", "description": "复用现有资源、页面与导出器组装 ZIP 或文件夹，不覆盖已有输出。", "required_mode": "standard", "kind": "archive", "engine": "static", "preset": {"content_format": "html", "preserve_style": True, "container": "zip"}},
    {"id": "hash_verify", "category": "pack_hash", "name": "哈希 / 清单校验", "description": "复用现有 SHA-256、checksums.sha256、manifest.json 与任务详情本地指纹校验。", "required_mode": "standard", "kind": "hash_verify", "engine": "static"},
    {"id": "file_downloader", "category": "resource_fetch", "name": "同源文件资源获取（同步调用，不持久化）", "description": "下载同源 zip/7z/rar/iso/pdf/msi/exe/tar/gz/apk 等文件到 files/ 或 downloads/，生成 manifest 与 checksums；只下载不执行，不抓外域。同步调用，不写入任务历史/缓存，不占任务队列。", "required_mode": "standard", "kind": "file_download"},
    {"id": "wget_engine", "category": "external_tools", "name": "wget 外部镜像", "description": "可选外部工具；基础路径配置可使用，执行高阶外部镜像需满血模式解锁；本软件不捆绑、不自动下载。", "required_mode": "full", "kind": "archive", "engine": "external", "external_engine": "wget"},
    {"id": "httrack_engine", "category": "external_tools", "name": "HTTrack 外部镜像", "description": "可选外部工具；基础路径配置可使用，执行高阶外部镜像需满血模式解锁；本软件不捆绑、不自动下载。", "required_mode": "full", "kind": "archive", "engine": "external", "external_engine": "httrack"},
    {"id": "browser_render", "category": "external_tools", "name": "无头浏览器渲染", "description": "可选 Edge/Chrome 公开页 JS 渲染；基础浏览器路径配置可使用，执行渲染需满血模式解锁。", "required_mode": "full", "kind": "archive", "engine": "browser"},
    {"id": "settings_hub", "category": "settings_hub", "name": "设置 / 权限与能力", "description": "打开设置，管理满血/专家模式、外部引擎路径、语言/主题、扩展配对、日志与关于。", "required_mode": "standard", "kind": "settings"},
]


def _mode_rank(full: bool, expert: bool) -> int:
    return 2 if expert else (1 if full else 0)


def _mode_name(rank: int) -> str:
    return "expert" if rank >= 2 else ("full" if rank == 1 else "standard")


_OPTION_RANKS = {"standard": 0, "full": 1, "expert": 2}
# v0.9.1 UI mapping: tools stay clickable; only these advanced options are gated.
# Keys are shared with webui/app.js (#archiveAdvancedHint + control ids) and toolbox.js.
_ARCHIVE_ADVANCED = [
    ("mirror", "完整离线镜像", "full"),
    ("path_prefix", "起始路径前缀", "full"),
    ("max_depth", "最大深度", "full"),
    ("max_pages", "最大页数", "full"),
    ("interval", "请求间隔", "full"),
    ("page_concurrency", "页面并发", "full"),
    ("resource_concurrency", "资源并发", "full"),
    ("keep_images", "保留图片", "full"),
    ("keep_fonts", "保留字体", "full"),
    ("relax_whole_site", "放宽到整站", "expert"),
    ("ignore_robots", "忽略 robots.txt（风险自担）", "expert"),
]
_EXTERNAL_ADVANCED = [
    ("execute", "外部引擎执行", "full"),
]


def _advanced_options(item: dict, rank: int) -> list[dict]:
    if item.get("kind") == "archive":
        defs = _EXTERNAL_ADVANCED if item.get("engine") in {"external", "browser"} else _ARCHIVE_ADVANCED
    else:
        defs = []
    return [
        {
            "key": key,
            "label": label,
            "required_mode": required,
            "required_mode_name": _mode_name(_OPTION_RANKS[required]),
            "locked": rank < _OPTION_RANKS[required],
        }
        for key, label, required in defs
    ]


def toolbox_capabilities(settings, toolchain: dict | None = None) -> dict:
    rank = _mode_rank(bool(settings.full_mode_enabled), bool(settings.expert_mode_enabled))
    toolchain = toolchain or {}
    paths = {item.get("name"): item.get("path") for item in toolchain.get("external_engines", [])}
    tools = []
    for item in TOOL_DEFS:
        needed = {"standard": 0, "full": 1, "expert": 2}[item["required_mode"]]
        locked = rank < needed
        available = not locked
        missing = ""
        if item["id"] in {"wget_engine", "httrack_engine", "browser_render"} and available:
            if item["id"] == "wget_engine" and not (settings.external_engine_path or paths.get("wget")):
                available = False; missing = "未检测到 wget；请自行安装并在设置/工具配置中填写路径"
            elif item["id"] == "httrack_engine" and not (settings.external_engine_path or paths.get("httrack")):
                available = False; missing = "未检测到 HTTrack；请自行安装并在设置/工具配置中填写路径"
            elif item["id"] == "browser_render" and not (settings.browser_path or paths.get("edge") or paths.get("chrome")):
                available = False; missing = "未检测到 Edge/Chrome；请自行安装或填写浏览器 exe 路径"
        tools.append({**item, "locked": locked, "available": available, "missing_hint": missing, "required_mode_name": _mode_name(needed), "advanced_options": _advanced_options(item, rank)})
    categories = []
    for key, label in CATEGORIES:
        if key == "expert_user" and rank < 2:
            continue  # standard/full never show expert user tools
        categories.append({"id": key, "name": label})
    return {"mode": _mode_name(rank), "full_mode_enabled": bool(settings.full_mode_enabled), "expert_mode_enabled": bool(settings.expert_mode_enabled), "categories": categories, "tools": tools, "user_tools_enabled": rank >= 2}


class ToolboxService:
    def __init__(self, manager):
        self.manager = manager
        self.paths = manager.paths

    # ------------------------------------------------------------ expert user tools
    def _tools_path(self) -> Path:
        return self.paths.data_dir / "user-tools.json"

    def _load_tools(self) -> list[dict]:
        try:
            data = json.loads(self._tools_path().read_text(encoding="utf-8"))
            return [item for item in data if isinstance(item, dict) and item.get("id")] if isinstance(data, list) else []
        except Exception:
            return []

    def _save_tools(self, tools: list[dict]) -> None:
        path = self._tools_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(tools, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    def list_user_tools(self) -> dict:
        if not self.manager.settings.expert_mode_enabled:
            return {"ok": False, "error_code": "expert_mode_required"}
        return {"ok": True, "tools": self._load_tools()}

    def save_user_tool(self, payload: dict) -> dict:
        if not self.manager.settings.expert_mode_enabled:
            return {"ok": False, "error_code": "expert_mode_required"}
        if not isinstance(payload, dict):
            return {"ok": False, "error_code": "invalid_input"}
        name = str(payload.get("name") or "").strip()[:120]
        exe = str(payload.get("executable") or "").strip().strip('"')
        if not name or not exe:
            return {"ok": False, "error_code": "invalid_input"}
        try:
            resolved = Path(exe).expanduser().resolve()
        except OSError:
            return {"ok": False, "error_code": "invalid_input"}
        if not resolved.is_file():
            return {"ok": False, "error_code": "tool_path_missing"}
        args = payload.get("args_template") or []
        if isinstance(args, str):
            args = shlex.split(args, posix=False)
        if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
            return {"ok": False, "error_code": "invalid_input"}
        tools = [t for t in self._load_tools() if t.get("id") != payload.get("id")]
        tool_id = str(payload.get("id") or ("ut_" + secrets.token_hex(5)))
        tools.append({
            "id": tool_id, "name": name, "category": "expert_user", "kind": "user_tool",
            "description": str(payload.get("description") or "")[:500],
            "executable": str(resolved), "args_template": args[:80],
            "input_path": str(payload.get("input_path") or "")[:500],
            "output_path": str(payload.get("output_path") or "")[:500],
            "risk_note": "用户自行提供的外部工具；仅专家模式显式调用；不自动执行/不自动下载；使用后果与法律责任自担。",
            "updated_at": time.time(),
        })
        self._save_tools(tools)
        self.manager.write_log(f"专家扩展工具已保存（未执行）: {name} -> {resolved}")
        return {"ok": True, "tool": tools[-1]}

    def delete_user_tool(self, payload: dict) -> dict:
        if not self.manager.settings.expert_mode_enabled:
            return {"ok": False, "error_code": "expert_mode_required"}
        tool_id = str((payload or {}).get("id") or "")
        tools = [t for t in self._load_tools() if t.get("id") != tool_id]
        self._save_tools(tools)
        return {"ok": True}

    def run_user_tool(self, payload: dict) -> dict:
        if not self.manager.settings.expert_mode_enabled:
            return {"ok": False, "error_code": "expert_mode_required"}
        if not isinstance(payload, dict) or not payload.get("confirm_risk"):
            return {"ok": False, "error_code": "risk_confirmation_required"}
        tool_id = str(payload.get("id") or "")
        tool = next((t for t in self._load_tools() if t.get("id") == tool_id), None)
        if tool is None:
            return {"ok": False, "error_code": "tool_not_found"}
        exe = Path(tool.get("executable") or "")
        if not exe.is_file():
            return {"ok": False, "error_code": "tool_path_missing"}
        out_dir = Path(str(payload.get("output_dir") or self.manager.settings.default_output_dir or ".")).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        input_value = str(payload.get("input") or "")
        args = [exe.name if False else str(exe)]
        for item in tool.get("args_template") or []:
            args.append(str(item).replace("{input}", input_value).replace("{output}", str(out_dir)))
        if not any("{output}" in str(x) for x in tool.get("args_template") or []):
            args.extend(["--input", input_value, "--output", str(out_dir)])
        try:
            proc = subprocess.run(args, shell=False, capture_output=True, timeout=120, check=False)
        except Exception as exc:
            return {"ok": False, "error_code": "tool_run_failed", "error": str(exc)[:300]}
        self.manager.write_log(f"专家扩展工具已显式执行: {tool.get('name')} rc={proc.returncode} args={args[:6]}")
        return {"ok": proc.returncode == 0, "returncode": proc.returncode, "stdout": proc.stdout.decode("utf-8", "replace")[-2000:], "stderr": proc.stderr.decode("utf-8", "replace")[-2000:], "output_dir": str(out_dir)}

    # --------------------------------------------------------------- file downloader
    def download_resources(self, payload: dict) -> dict:
        urls = payload.get("urls") or []
        if isinstance(urls, str):
            urls = [line.strip() for line in urls.splitlines() if line.strip()]
        if not isinstance(urls, list) or not urls:
            return {"ok": False, "error_code": "invalid_input"}
        try:
            normalized = [normalize_http_url(str(u).strip()) for u in urls]
        except (UrlPolicyError, ValueError) as exc:
            return {"ok": False, "error_code": "invalid_input", "error": str(exc)[:200]}
        origin = normalized[0].origin
        if any(u.origin != origin for u in normalized):
            return {"ok": False, "error_code": "same_origin_required", "error": "只允许同一来源主机的文件；外域链接不下载"}
        folder = str(payload.get("folder") or "files")
        if folder not in {"files", "downloads"}:
            folder = "files"
        root = Path(str(payload.get("output_dir") or self.manager.settings.default_output_dir or ".")).expanduser()
        base_name = str(payload.get("name") or "").strip()
        if not base_name:
            base_name = "resources-" + time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        # never overwrite an existing output folder
        dest = root / base_name
        if dest.exists():
            dest = root / (base_name + "-" + secrets.token_hex(3))
        dest = dest / folder
        dest.mkdir(parents=True, exist_ok=False)
        config = CrawlConfig(start_url=normalized[0].url, full_mode=bool(self.manager.settings.full_mode_enabled), expert_mode=bool(self.manager.settings.expert_mode_enabled), ignore_robots=True, request_interval_seconds=min(1.5, max(0.05, float(self.manager.settings.request_interval_seconds))), resource_concurrency=min(4, max(1, int(self.manager.settings.resource_concurrency))), timeout_seconds=30)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=bool(getattr(self.manager, "_allow_loopback", False)), resolver=getattr(self.manager, "_resolver", None) or __import__("archiver.crawler.url_policy", fromlist=["resolve_socket_addresses"]).resolve_socket_addresses, preloaded_assets=[], download_allowed=True)
        records = []
        async def run_all():
            try:
                for index, parsed in enumerate(normalized):
                    try:
                        status, final_url, body, content_type = await archiver._http_get(parsed.url, referer="")
                        if status != 200 or not body:
                            records.append({"url": parsed.url, "ok": False, "error": f"HTTP {status} / empty"}); continue
                        raw_name = posixpath.basename(unquote(urlsplit(final_url).path)) or f"resource-{index+1}.bin"
                        name = raw_name.replace("\\", "_").replace("/", "_").replace("..", "_")[:180] or f"resource-{index+1}.bin"
                        target = dest / name
                        if target.exists():
                            stem, ext = posixpath.splitext(name); target = dest / f"{stem}-{index+1}{ext}"
                        target.write_bytes(body)
                        digest = hashlib.sha256(body).hexdigest()
                        records.append({"url": parsed.url, "final_url": final_url, "content_type": content_type, "local_path": f"{folder}/{target.name}", "size": len(body), "sha256": digest, "ok": True})
                    except Exception as exc:
                        records.append({"url": parsed.url, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:240]})
            finally:
                await archiver._transport.aclose()
        asyncio.run(run_all())
        manifest = {"tool": "file_downloader", "created_at": time.time(), "origin": origin, "folder": folder, "records": records}
        (dest.parent / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        checks = "\n".join(f"{r['sha256']}  {r['local_path']}" for r in records if r.get("ok")) + ("\n" if records else "")
        (dest.parent / "checksums.sha256").write_text(checks, encoding="utf-8")
        self.manager.write_log(f"同源文件资源获取完成: {dest.parent} 成功 {sum(1 for r in records if r.get('ok'))}/{len(records)}；只下载不执行")
        return {"ok": any(r.get("ok") for r in records), "output_dir": str(dest.parent), "folder": str(dest), "manifest": str(dest.parent / "manifest.json"), "checksums": str(dest.parent / "checksums.sha256"), "records": records, "success": sum(1 for r in records if r.get("ok")), "failed": sum(1 for r in records if not r.get("ok"))}
