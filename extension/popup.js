"use strict";

const $ = (id) => document.getElementById(id);
let currentUrl = "";
let estimateId = "";
let pollTimer = null;

function setStatus(text, isError = false) {
  $("status").textContent = text;
  $("status").className = isError ? "error" : "";
}

function formatBytes(n) {
  return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : (n / 1024).toFixed(1) + " KB";
}

function formatSeconds(n) {
  return n >= 60 ? (n / 60).toFixed(1) + " 分钟" : n.toFixed(1) + " 秒";
}

function endpoint(path) {
  return $("apiBase").value.trim().replace(/\/+$/, "") + path;
}

async function request(path, options = {}) {
  const token = $("token").value.trim();
  if (!token) throw new Error("请先填写桌面 App 中显示的配对码");
  let response;
  try {
    response = await fetch(endpoint(path), {
      ...options,
      headers: { "Content-Type": "application/json", "X-Pairing-Token": token, ...(options.headers || {}) },
    });
  } catch (_error) {
    throw new Error("无法连接本地 App，请确认 App 正在运行且已启用浏览器集成");
  }
  let payload = {};
  try { payload = await response.json(); } catch (_error) { /* keep empty */ }
  if (!response.ok || !payload.ok) {
    const code = payload.error || ("HTTP " + response.status);
    if (code === "invalid_pairing_token") throw new Error("配对码不正确");
    if (code === "browser_integration_disabled") throw new Error("本地接口已关闭，服务器明确拒绝了扩展请求（HTTP 403）。请在桌面 App 的设置或菜单中启用浏览器扩展本地接口。");
    throw new Error(String(code));
  }
  return payload;
}

async function saveConnection() {
  await chrome.storage.local.set({ apiBase: $("apiBase").value.trim(), token: $("token").value.trim() });
}

function showEstimate(e) {
  const box = $("estimate");
  box.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = "预扫描估算（尚未开始抓取）";
  box.appendChild(heading);
  const dl = document.createElement("dl");
  const rows = [
    ["预计页数", e.pages_low + " ～ " + e.pages_high + "（估计 " + e.pages_estimated + "）"],
    ["预计体积", formatBytes(e.bytes_low) + " ～ " + formatBytes(e.bytes_high)],
    ["预计耗时", formatSeconds(e.seconds_low) + " ～ " + formatSeconds(e.seconds_high)],
    ["请求间隔", e.request_interval_seconds + " 秒"],
    ["样本页数", String(e.sample_pages)],
  ];
  for (const [name, value] of rows) {
    const dt = document.createElement("dt"); dt.textContent = name;
    const dd = document.createElement("dd"); dd.textContent = value;
    dl.append(dt, dd);
  }
  box.appendChild(dl);
  box.hidden = false;
}

async function scan() {
  clearInterval(pollTimer);
  $("confirm").disabled = true;
  $("scan").disabled = true;
  $("result").hidden = true;
  $("estimate").hidden = true;
  estimateId = "";
  await saveConnection();
  if (!/^https?:\/\//i.test(currentUrl)) {
    setStatus("当前标签页不是可归档的 HTTP(S) 页面", true);
    $("scan").disabled = false;
    return;
  }
  setStatus("正在请求本地 App 抽样预扫描…");
  try {
    const payload = await request("/api/v1/prescan", {
      method: "POST",
      body: JSON.stringify({ url: currentUrl }),
    });
    estimateId = payload.estimate.estimate_id;
    showEstimate(payload.estimate);
    $("confirm").disabled = false;
    setStatus("估算完成。确认后才会开始完整抓取。");
  } catch (error) {
    setStatus(String(error.message || error), true);
  } finally {
    $("scan").disabled = false;
  }
}

async function confirmStart() {
  if (!estimateId) return;
  $("confirm").disabled = true;
  try {
    await request("/api/v1/start", { method: "POST", body: JSON.stringify({ estimate_id: estimateId }) });
    setStatus("后台任务已开始，正在抓取/清洗/导出…");
    await poll();
    pollTimer = setInterval(poll, 800);
  } catch (error) {
    setStatus(String(error.message || error), true);
  }
}

async function poll() {
  try {
    const payload = await request("/api/v1/status");
    const p = payload.progress;
    if (p.status === "running") {
      const names = { crawl: "抓取", clean: "清洗", export: "导出" };
      setStatus((names[p.phase] || p.phase || "处理") + "中 " + (p.current || 0) + (p.total ? "/" + p.total : "") + "…");
    } else if (p.status === "succeeded") {
      clearInterval(pollTimer); pollTimer = null;
      setStatus("归档完成。");
      $("result").textContent = "输出路径：" + p.result_path;
      $("result").hidden = false;
      $("scan").disabled = false;
      $("confirm").disabled = true;
      estimateId = "";
    } else if (p.status === "failed") {
      clearInterval(pollTimer); pollTimer = null;
      setStatus("任务失败：" + p.error, true);
      $("scan").disabled = false;
    }
  } catch (error) {
    clearInterval(pollTimer); pollTimer = null;
    setStatus(String(error.message || error), true);
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  const stored = await chrome.storage.local.get({ apiBase: "http://127.0.0.1:17861", token: "" });
  $("apiBase").value = stored.apiBase;
  $("token").value = stored.token;
  $("apiBase").addEventListener("change", saveConnection);
  $("token").addEventListener("change", saveConnection);
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    currentUrl = (tabs && tabs[0] && tabs[0].url) || "";
    $("currentUrl").value = currentUrl;
    if (!/^https?:\/\//i.test(currentUrl)) {
      setStatus("当前标签页不是可归档的 HTTP(S) 页面", true);
      $("scan").disabled = true;
    }
  });
  $("scan").addEventListener("click", scan);
  $("confirm").addEventListener("click", confirmStart);
});
