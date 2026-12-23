"""Map raw crawler/engine failures to short user-facing error codes.

The UI renders a short localized sentence for each code and keeps the raw
technical text in the task/app log.
"""

from __future__ import annotations


def classify_error(message: str = "", *, status_code: int | None = None) -> str:
    text = (message or "").lower()
    if status_code is not None:
        text += f" status={status_code}"
    if "full_mode_required" in text or "full mode" in text and "required" in text:
        return "full_mode_required"
    if "expert_mode_required" in text or "expert mode is required" in text:
        return "expert_mode_required"
    if "resume_cache_incomplete" in text:
        return "resume_cache_incomplete"
    if "integrity_incomplete" in text:
        return "integrity_incomplete"
    if "integrity_failed" in text or "integrity self-check failed" in text:
        return "integrity_failed"
    if "mirror_requires_html_styled" in text:
        return "mirror_mode_invalid"
    if any(token in text for token in ("no space left", "not enough space", "disk full", "disk_full", "insufficient free space", "errno 28", "winerror 112")):
        return "disk_full"
    if any(token in text for token in ("filename or extension is too long", "filename too long", "path too long", "max_path", "winerror 206", "errno 36")):
        return "path_too_long"
    if any(token in text for token in ("permission denied", "access is denied", "winerror 5", "errno 13", "operation not permitted")):
        return "permission_denied"
    if any(token in text for token in ("badzipfile", "zip_error", "zip integrity", "zip failed", "zip stream")):
        return "zip_error"
    if any(token in text for token in ("out_of_memory", "memoryerror", "out of memory", "cannot allocate memory")):
        return "out_of_memory"
    if any(token in text for token in ("packaging_failed", "packaging failed", "export failed", "export contract", "staging write")):
        return "packaging_failed"
    if any(token in text for token in ("resource_download_failed", "resource download")):
        return "resource_download_failed"
    if "external_engine_path_required" in text or "external engine path" in text:
        return "external_missing"
    if "browser_path_required" in text or "browser_missing" in text or "browser not found" in text:
        return "browser_missing"
    if "browser_render" in text or "browser render" in text:
        return "browser_failed"
    if "unsupported crawl engine" in text or "unsupported external engine" in text:
        return "engine_invalid"
    if "invalid" in text and ("url" in text or "网址" in text) or "must be an absolute http" in text or "invalid_url" in text:
        return "invalid_url"
    if any(token in text for token in ("private", "loopback", "unsafe", "non-public", "内网", "private address", "link-local", "reserved")):
        return "private_address"
    if any(token in text for token in ("address_resolution", "dns", "getaddrinfo", "name or service not known", "nodename nor servname")):
        return "dns"
    if any(token in text for token in ("timeout", "timed out", "超时")):
        return "timeout"
    if any(token in text for token in ("ssl", "tls", "certificate", "证书")):
        return "tls"
    if "robots" in text and any(token in text for token in ("disallowed", "denied", "禁止", "start_disallowed")):
        return "robots_denied"
    if "robots" in text and any(token in text for token in ("unavailable", "获取失败", "failed", "404")):
        return "robots_unavailable"
    if any(token in text for token in ("captcha", "waf", "cloudflare", "challenge", "验证码", "人机")):
        return "captcha_waf"
    if any(token in text for token in ("paywall", "subscribe", "login", "sign in", "登录", "付费墙")):
        return "login_paywall"
    if any(token in text for token in ("429", "rate_limited", "rate limited", "too many requests", "限流")):
        return "rate_limited"
    if any(token in text for token in ("503", "service unavailable")):
        return "service_unavailable"
    if any(token in text for token in ("403", "forbidden")):
        return "forbidden"
    if any(token in text for token in ("non_html", "non-html", "not html", "no html pages", "content-type", "content type")):
        return "non_html"
    if "redirect" in text and any(token in text for token in ("scope", "out of scope", "越界")):
        return "redirect_out_of_scope"
    if any(token in text for token in ("javascript", "needs_js", "需要 js", "render")):
        return "needs_js"
    if "excluded" in text and "url" in text:
        return "invalid_url"
    return "generic"


def short_user_message(code: str) -> str:
    """English fallback sentence used in logs/API when no UI translation is available."""

    return {
        "full_mode_required": "This option requires enabling the full/experimental mode with risk confirmation.",
        "expert_mode_required": "This option requires enabling the expert/self-responsibility mode with the separate risk confirmation.",
        "resume_cache_incomplete": "Local staging is incomplete; only a fresh restart is possible. No pretend resume was performed.",
        "integrity_failed": "Local integrity self-check failed: missing/empty local resources, non-relative local paths or zero-byte files. The archive was not published.",
        "integrity_incomplete": "The archive was generated but the integrity report still lists missing/external resources; the task is not marked successful. Inspect the missing list and report.",
        "mirror_mode_invalid": "Host-directory mirror mode requires full/expert mode and styled HTML output.",
        "packaging_failed": "The local packaging step failed. The raw reason is in the log; the crawl itself may have succeeded.",
        "path_too_long": "A local path or filename is too long. The staging details are in the log.",
        "permission_denied": "Windows denied access to a local output/staging path.",
        "disk_full": "The local disk has insufficient free space for the archive.",
        "zip_error": "The ZIP stream or CRC failed. No incomplete archive was published.",
        "out_of_memory": "The process ran out of memory while building the local archive.",
        "resource_download_failed": "One or more optional resources failed to download; the task continued with a failure list.",
        "external_missing": "External engine path is missing or invalid.",
        "browser_missing": "Browser executable path is missing or invalid.",
        "browser_failed": "The headless browser could not render this public page.",
        "engine_invalid": "Unsupported crawl engine configuration.",
        "invalid_url": "The URL is invalid. Use a public http(s) address.",
        "private_address": "Private, loopback or unsafe addresses are not allowed.",
        "dns": "DNS lookup failed. Check the domain or network.",
        "timeout": "The site timed out. Try again or raise the timeout.",
        "tls": "TLS/certificate error while connecting.",
        "robots_denied": "robots.txt disallows this page.",
        "robots_unavailable": "robots.txt could not be fetched, so the crawl was stopped safely.",
        "captcha_waf": "The site may require a CAPTCHA/login or block automated access (WAF). The app will not bypass it.",
        "login_paywall": "The page may require login or a paid subscription; this is not bypassed.",
        "rate_limited": "The site is rate limiting requests (429). Try again later.",
        "service_unavailable": "The site returned 503 Service Unavailable.",
        "forbidden": "The site returned 403 Forbidden.",
        "non_html": "No usable HTML page was returned.",
        "redirect_out_of_scope": "The redirect goes outside the allowed same-origin scope.",
        "needs_js": "The page may need JavaScript rendering; enable the experimental browser engine in full mode.",
        "generic": "The operation failed. See the log for details.",
    }.get(code, "The operation failed. See the log for details.")
