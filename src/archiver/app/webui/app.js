(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const LANG_NAMES = [["zh-CN","简体中文"],["zh-TW","繁體中文"],["en-US","English"],["ja-JP","日本語"],["ko-KR","한국어"],["fr-FR","Français"],["de-DE","Deutsch"],["es-ES","Español"],["ru-RU","Русский"]];
  const THEMES = ["default","light","dark","starry"];
  const FILTERS = ["all","queue","running","unfinished","completed","failed"];
  const state = { settings: {}, tasks: [], counts: {}, defaultOutputDir: "", filter: "all", page: 1, selectedId: null, busy: false, initialized: false, lastSig: "", sidebarCollapsed: false, activeTaskToolId: "web_archive", activeTaskPresetName: null, archiveGate: null, confirmResolve: null, lastStatuses: {}, detailsTaskId: null, lastStyleMode: null, scanId: null, scanning: false, scanTimer: null, scanPayload: null, pendingToken: null, candidatePages: [], candidateResources: [] };
  let pollTimer = null;
  let toastTimer = null;

  function t(key, vars) {
    const pack = window.I18N[state.settings.language] || window.I18N["zh-CN"];
    let value = pack[key];
    if (value === undefined) value = window.I18N["en-US"][key] || key;
    if (vars) for (const k of Object.keys(vars)) value = value.replace("{" + k + "}", String(vars[k]));
    return value;
  }
  function el(tag, cls, text) { const node = document.createElement(tag); if (cls) node.className = cls; if (text !== undefined && text !== null) node.textContent = text; return node; }
  function fmtBytes(n) { n = Number(n) || 0; if (n >= 1048576) return (n / 1048576).toFixed(1) + " MB"; if (n >= 1024) return (n / 1024).toFixed(1) + " KB"; return n + " B"; }
  function fmtSeconds(n) { n = Number(n) || 0; return n >= 60 ? (n / 60).toFixed(1) + " min" : n.toFixed(1) + " s"; }
  function errorLabel(code) { const value = t("error." + (code || "generic")); return value === "error." + (code || "generic") ? t("error.generic") : value; }
  function toast(message, isError) { const node = $("toast"); node.textContent = message; node.className = "toast" + (isError ? " error" : ""); node.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { node.hidden = true; }, 3500); }
  function openDialog(id) { const node = $(id); if (node && !node.open) node.showModal(); }
  function closeDialog(id) { const node = $(id); if (node && node.open) node.close(); }
  function showInfo(title, body) { $("infoTitle").textContent = title; $("infoBody").textContent = body; openDialog("infoModal"); }

  function applyVisual() {
    const s = state.settings;
    document.body.className = "theme-" + (THEMES.includes(s.theme) ? s.theme : "default") + (s.holiday_accent ? " holiday-accent" : "") + (s.reduce_motion ? " reduce-motion" : "") + (s.dynamic_background && !s.reduce_motion ? " dynamic-bg" : "") + (s.sidebar_position === "right" ? " sidebar-right" : "");
    const oldSidebar = $("sidebar"); if (oldSidebar) oldSidebar.classList.toggle("collapsed", state.sidebarCollapsed);
  }
  function setStaticText() {
    document.documentElement.lang = state.settings.language || "zh-CN";
    document.querySelectorAll("[data-i18n]").forEach((node) => { node.textContent = t(node.getAttribute("data-i18n")); });
    $("versionBadge").textContent = "v" + (window.__ssaVersion || "0.9.1");
    buildMenus();
    renderAll(true);
  }
  function buildMenus() {
    const tasks = $("menuTasks"); tasks.replaceChildren();
    const taskItems = [["button.newTaskMenu", () => openNewTask()], ["button.start", () => bulkStart()], ["button.pause", () => bulkAction("pause")], ["button.resume", () => bulkAction("resume")], ["button.stopAll", () => stopAll()], ["actions.delete+filter.completed", () => deleteBulk("completed")], ["actions.delete+filter.failed", () => deleteBulk("missing")], ["settings.openLog", () => openGlobalLog()]];
    taskItems.forEach(([key, fn]) => { let label; if (key === "actions.delete+filter.completed") label = t("actions.delete") + " " + t("filter.completed"); else if (key === "actions.delete+filter.failed") label = t("actions.delete") + " " + t("filter.failed"); else label = t(key); const b = el("button", "", label); b.addEventListener("click", () => { closeMenus(); fn(); }); tasks.appendChild(b); });
    const settings = $("menuSettings"); settings.replaceChildren();
    let b = el("button", "", t("settings.title")); b.addEventListener("click", () => { closeMenus(); openSettings(); }); settings.appendChild(b);
    const help = $("menuHelp"); help.replaceChildren();
    [["help.title", () => showInfo(t("help.title"), t("help.body"))], ["settings.extensionHelpTitle", () => showInfo(t("settings.extensionHelpTitle"), t("settings.extensionHelp"))]].forEach(([key, fn]) => { const btn = el("button", "", t(key)); btn.addEventListener("click", () => { closeMenus(); fn(); }); help.appendChild(btn); });
    const lang = $("menuLanguage"); lang.replaceChildren();
    LANG_NAMES.forEach(([code, name]) => { const btn = el("button", code === state.settings.language ? "current" : "", name); btn.addEventListener("click", async () => { closeMenus(); await saveSettings({ language: code }); }); lang.appendChild(btn); });
    const theme = $("menuTheme"); theme.replaceChildren();
    THEMES.forEach((code) => { const btn = el("button", code === state.settings.theme ? "current" : "", t("theme." + code)); btn.addEventListener("click", async () => { closeMenus(); await saveSettings({ theme: code }); }); theme.appendChild(btn); });
    const about = $("menuAbout"); about.replaceChildren();
    b = el("button", "", t("menu.about")); b.addEventListener("click", () => { closeMenus(); showInfo(t("about.title"), t("about.body")); }); about.appendChild(b);
  }
  function closeMenus() { document.querySelectorAll(".menu-wrap.open").forEach((node) => node.classList.remove("open")); }

  function displayStatusKey(task) {
    const s = task.status;
    if (s === "running") {
      if (task.phase === "wait") return "wait";
      if (task.phase === "clean") return "cleaning";
      if (task.phase === "export") return "exporting";
      if (task.phase === "hash") return "hashing";
      if (task.phase === "assets") return "assets";
      return "crawling";
    }
    if (s === "pending_scan") return "pendingScan";
    if (s === "scanning") return "scanning";
    if (s === "scanned") return "scanned";
    return s;
  }
  function statusLabel(taskOrStatus) { const key = typeof taskOrStatus === "string" ? taskOrStatus : displayStatusKey(taskOrStatus); return t("status." + key); }
  function phaseText(phase) {
    let code = phase || "crawl";
    if (code === "scan_wait" || code === "pending_scan") code = "wait";
    const key = "phase." + code; const value = t(key);
    return value === key ? t("phase.crawl") : value;
  }
  function canStartTask(task) { return ["queued", "stopped", "failed"].includes(task.status); }
  function taskProgressText(task) {
    if (task.status === "completed") return t("progress.done");
    if (task.status === "paused") return t("progress.pausedSession");
    if (task.status === "queued") return t("progress.queued");
    if (task.status === "stopped" && task.phase === "interrupted") return t("progress.interrupted");
    if (task.status !== "running") return "";
    let label = phaseText(task.phase);
    if (task.phase === "clean" || task.phase === "hash" || task.phase === "crawl") {
      if (task.total > 0) label += " " + Math.min(task.current, task.total) + "/" + task.total;
    } else if (task.phase === "assets") {
      label += task.current > 0 ? " " + task.current : "";
    }
    return label;
  }
  function formatLabel(task) { const c = task.content_format === "markdown" ? "markdown" : task.content_format; return t("format." + c) + " · " + t("container." + task.container); }
  function filteredTasks() {
    return state.tasks.filter((task) => {
      if (state.filter === "all") return true;
      if (state.filter === "queue") return task.status === "queued";
      if (state.filter === "running") return task.status === "running";
      if (state.filter === "unfinished") return ["paused", "stopped", "queued"].includes(task.status);
      if (state.filter === "completed") return task.status === "completed";
      if (state.filter === "failed") return task.status === "failed" || task.status === "missing";
      return true;
    });
  }
  function pageData() {
    const all = filteredTasks();
    const s = state.settings;
    const size = s.pagination_enabled ? Math.max(5, Number(s.pagination_size) || 20) : Math.max(1, all.length);
    const pages = Math.max(1, Math.ceil(all.length / size));
    if (state.page > pages) state.page = pages;
    if (state.page < 1) state.page = 1;
    return { all, size, pages, items: all.slice((state.page - 1) * size, state.page * size) };
  }
  function updateCounts() {
    const c = state.counts;
    for (const key of FILTERS) { const node = $("count-" + key); if (node) node.textContent = String(c[key] || 0); }
    document.querySelectorAll(".stat-chip").forEach((node) => node.classList.toggle("active", node.dataset.filter === state.filter));
    const list = $("categoryList");
    if (list) {
      list.replaceChildren();
      FILTERS.forEach((key) => { const btn = el("button", key === state.filter ? "active" : ""); btn.appendChild(el("span", "label", t("filter." + key))); btn.appendChild(el("span", "count", String(c[key] || 0))); btn.addEventListener("click", () => { state.filter = key; state.page = 1; renderAll(true); }); list.appendChild(btn); });
    }
    const catLabel = document.querySelector(".sidebar-head span"); if (catLabel) catLabel.textContent = t("sidebar.categories");
    const running = state.tasks.find((task) => task.status === "running") || state.tasks.find((task) => task.status === "paused");
    const runningInfo = running ? t("status.current") + ": " + running.name + " · " + taskProgressText(running) + " · " + running.percent + "%" + (running.current_url ? " · " + running.current_url : "") : "";
    $("currentProgress").textContent = runningInfo;
    $("currentProgress").title = runningInfo;
    const summary = ["all","queue","running","unfinished","completed","failed"].map((k) => t("filter." + k) + " " + (c[k] || 0)).join(" · ");
    $("statusCounts").textContent = summary;
    const pagerInfo = $("pagerInfo"); if (pagerInfo) pagerInfo.textContent = state.settings.pagination_enabled ? t("settings.pageSize") + ": " + state.settings.pagination_size : "";
  }
  function rowActions(task) {
    const s = task.status; const acts = [];
    if (canStartTask(task)) acts.push(["start", t("actions.start"), "start_task", ""]);
    if (s === "running") acts.push(["pause", t("actions.pause"), "pause_task", ""]);
    if (s === "paused") acts.push(["resume", t("actions.resume"), "resume_task", ""]);
    if (["running","paused","queued"].includes(s)) acts.push(["stop", t("actions.stop"), "stop_task", "danger"]);
    if (s === "completed" || s === "missing") acts.push(["open", t("actions.open"), "open_result", ""]);
    if (s === "completed") acts.push(["hash", t("actions.hashCheck"), "", "hash"]);
    if (!["running","paused"].includes(s)) acts.push(["delete", t("actions.delete"), "delete_task", "danger"]);
    acts.push(["details", t("actions.details"), "", ""]);
    return acts;
  }
  function renderTasks(force) {
    const pd = pageData();
    $("emptyState").hidden = pd.all.length > 0;
    const tbody = $("taskList"); tbody.replaceChildren();
    pd.items.forEach((task) => {
      const tr = el("tr", task.id === state.selectedId ? "selected" : ""); tr.dataset.id = task.id;
      const addCell = (text) => { const td = el("td", "", text); tr.appendChild(td); return td; };
      addCell(task.source_url); addCell(task.name); addCell(task.output_dir); addCell(formatLabel(task)); addCell(fmtBytes(task.size_bytes));
      const progressTd = addCell(task.percent + "%");
      const progressInfo = taskProgressText(task);
      if (progressInfo) { const detail = el("div", "progress-detail", progressInfo); progressTd.appendChild(detail); if (task.current_url && task.status === "running") progressTd.title = task.current_url; }
      const statusTd = el("td"); const badge = el("span", "status-badge status-" + displayStatusKey(task), statusLabel(task)); statusTd.appendChild(badge);
      if (task.hash_match === false) statusTd.appendChild(el("span", "hash-badge bad", "SHA-256"));
      else if (task.hash_match === true) statusTd.appendChild(el("span", "hash-badge", "SHA-256 ✓"));
      tr.appendChild(statusTd);
      const actionTd = el("td"); const box = el("div", "row-actions");
      rowActions(task).forEach(([kind, label, method, cls]) => {
        const btn = el("button", "link-btn " + cls, label);
        btn.addEventListener("click", async (event) => { event.stopPropagation(); if (kind === "details") showDetails(task.id); else if (kind === "hash") showDetails(task.id, true); else await runTaskMethod(method, task.id, kind); });
        box.appendChild(btn);
      });
      actionTd.appendChild(box); tr.appendChild(actionTd);
      tr.addEventListener("click", () => { state.selectedId = task.id; renderTasks(true); });
      tr.addEventListener("dblclick", () => showDetails(task.id));
      tr.addEventListener("contextmenu", (event) => { event.preventDefault(); event.stopPropagation(); state.selectedId = task.id; renderTasks(true); showContextMenu(event.clientX, event.clientY, task.id); });
      tbody.appendChild(tr);
    });
    const pager = $("pager"); pager.replaceChildren();
    if (state.settings.pagination_enabled && pd.pages > 1) {
      const prev = el("button", "", t("pagination.prev")); prev.disabled = state.page <= 1; prev.addEventListener("click", () => { state.page -= 1; renderAll(true); }); pager.appendChild(prev);
      for (let p = 1; p <= pd.pages; p += 1) { const b = el("button", p === state.page ? "active" : "", String(p)); b.addEventListener("click", () => { state.page = p; renderAll(true); }); pager.appendChild(b); }
      const next = el("button", "", t("pagination.next")); next.disabled = state.page >= pd.pages; next.addEventListener("click", () => { state.page += 1; renderAll(true); }); pager.appendChild(next);
    }
  }
  function renderAll(force) {
    if (!state.initialized) return;
    applyVisual(); updateCounts();
    const sig = JSON.stringify([state.tasks, state.filter, state.page, state.settings.pagination_enabled, state.settings.pagination_size, state.settings.language]);
    if (force || sig !== state.lastSig) { state.lastSig = sig; renderTasks(true); }
  }

  async function refreshState(force) {
    if (!window.pywebview || !window.pywebview.api) return;
    try {
      const data = await window.pywebview.api.get_state();
      if (!data) return;
      const previousLanguage = state.settings.language;
      state.settings = data.settings; state.tasks = data.tasks; state.counts = data.counts; state.defaultOutputDir = data.defaultOutputDir; window.__ssaVersion = data.appVersion;
      const newLast = {};
      state.tasks.forEach((task) => {
        const old = state.lastStatuses[task.id];
        if (old !== task.status) {
          if (task.status === "completed") {
            if (task.hash_match === true) toast(t("toast.hashMatch"));
            else if (task.hash_match === false) toast(t("toast.hashMismatch"), true);
            else toast(t("status.completed"));
            if (task.expected_sha256 || task.hash_match === false) setTimeout(() => showDetails(task.id), 250);
          } else if (task.status === "failed" || task.status === "missing") toast(task.status === "missing" ? t("status.missing") : errorLabel(task.error_code), true);
        }
        newLast[task.id] = task.status;
      });
      state.lastStatuses = newLast;
      if (state.selectedId && !state.tasks.some((task) => task.id === state.selectedId)) state.selectedId = null;
      if (state.initialized && previousLanguage && previousLanguage !== state.settings.language) setStaticText();
      renderAll(Boolean(force));
      if ($("detailsModal").open && state.detailsTaskId) {
        const detailTask = state.tasks.find((task) => task.id === state.detailsTaskId);
        if (detailTask && detailTask.status === "running" && detailTask.phase === "hash") showDetails(state.detailsTaskId);
      }
    } catch (error) { /* poll errors are transient; details go to app log */ }
  }
  async function saveSettings(patch, fromDialog) {
    try {
      const result = await window.pywebview.api.save_settings(patch);
      if (!result || !result.ok) { toast(t("toast.settingsFailed"), true); return false; }
      state.settings = result.settings; state.defaultOutputDir = result.defaultOutputDir || state.defaultOutputDir;
      state.lastSig = ""; if (!fromDialog) { setStaticText(); } else { applyVisual(); renderAll(true); }
      if (!fromDialog) toast(t("toast.saved"));
      window.dispatchEvent(new CustomEvent("ssa-settings-changed", { detail: { settings: result.settings } }));
      return true;
    } catch (error) { toast(t("toast.settingsFailed"), true); return false; }
  }
  async function runTaskMethod(method, id, kind) {
    if (method === "delete_task") {
      const ok = await confirmAction(t("confirm.deleteTask")); if (!ok) return;
    }
    try {
      const result = await window.pywebview.api[method](id);
      if (!result || result.ok === false) { toast(t("toast.openFailed"), true); return; }
      if (kind === "pause") toast(t("toast.paused"));
      else if (kind === "resume") toast(t("toast.resumed"));
      else if (kind === "stop") toast(t("toast.stopped"));
      else if (kind === "delete") toast(t("toast.deleted"));
      else if (kind === "start") toast(t("toast.started"));
      else if (kind === "scan") toast(t("toast.scanStarted"));
      else if (kind === "cancelScan") toast(t("toast.scanCancelled"));
      await refreshState(true);
    } catch (error) { toast(t("toast.openFailed"), true); }
  }
  async function repackageLocal(id) {
    try {
      const result = await window.pywebview.api.repackage_task(id);
      if (!result || !result.ok) { toast(errorLabel(result && result.error_code), true); return; }
      toast(t("toast.repackageQueued")); await refreshState(true);
    } catch (_error) { toast(t("toast.openFailed"), true); }
  }

  async function replenishResources(id) {
    try {
      const result = await window.pywebview.api.replenish_resources(id);
      if (!result || !result.ok) { toast(errorLabel(result && result.error_code), true); return; }
      toast(t("toast.replenishQueued")); await refreshState(true);
    } catch (_error) { toast(t("toast.openFailed"), true); }
  }

  function showContextMenu(x, y, id) {
    const task = state.tasks.find((item) => item.id === id); if (!task) return;
    const menu = $("contextMenu"); menu.replaceChildren();
    const add = (key, fn, enabled) => { const btn = el("button", "", key); btn.disabled = enabled === false; btn.addEventListener("click", () => { menu.hidden = true; fn(); }); menu.appendChild(btn); };
    add(t("actions.open"), () => runTaskMethod("open_result", id, "open"), Boolean(task.result_path));
    add(t("actions.openFolder"), async () => { await window.pywebview.api.open_containing(id); }, true);
    if (task.status === "paused") add(t("actions.resume"), () => runTaskMethod("resume_task", id, "resume"), true);
    else add(t("actions.pause"), () => runTaskMethod("pause_task", id, "pause"), task.status === "running");
    add(t("actions.stop"), () => runTaskMethod("stop_task", id, "stop"), ["running","paused","queued"].includes(task.status));
    if (["failed","stopped"].includes(task.status)) add(t("actions.retry"), () => runTaskMethod("start_task", id, "start"), true);
    if (task.cache_ready) add(t("actions.repackage"), () => repackageLocal(id), true);
    if (task.cache_ready && task.archive_mode === "mirror") add(t("actions.replenish"), () => replenishResources(id), !["running","paused"].includes(task.status));
    add(t("actions.delete"), () => runTaskMethod("delete_task", id, "delete"), !["running","paused"].includes(task.status));
    add(t("actions.logs"), () => showLogs(id), true);
    add(t("actions.hashCheck"), () => showDetails(id, true), task.status === "completed");
    menu.style.left = Math.min(x, window.innerWidth - 235) + "px"; menu.style.top = Math.min(y, window.innerHeight - 300) + "px"; menu.hidden = false;
  }
  function hideContextMenu() { $("contextMenu").hidden = true; }

  function cancelScanSession() {
    if (state.scanTimer) { clearTimeout(state.scanTimer); state.scanTimer = null; }
    if (state.scanId) { const id = state.scanId; state.scanId = null; try { window.pywebview.api.cancel_scan(id); } catch (_error) {} }
    state.scanning = false; state.pendingToken = null; state.scanPayload = null;
  }
  function resetScanUi() {
    cancelScanSession();
    state.candidatePages = []; state.candidateResources = [];
    $("scanEntryView").hidden = false; $("scanResultView").hidden = true; $("scanProgress").hidden = true;
    $("scanTaskBtn").hidden = false; $("scanTaskBtn").disabled = false;
    $("createStartBtn").hidden = true; $("createOnlyBtn").hidden = true;
    $("createStartBtn").disabled = false; $("createOnlyBtn").disabled = false;
    $("pageCandidates").replaceChildren(); $("resourceCandidates").replaceChildren();
    $("pageCandidateSummary").textContent = ""; $("resourceCandidateSummary").textContent = "";
    $("scanResultUrl").textContent = ""; $("estimatePages").textContent = ""; $("estimateSize").textContent = ""; $("estimateTime").textContent = ""; $("scanRangeSummary").textContent = "";
  }
  const ARCHIVE_ADVANCED_IDS = { mirror: "mirrorMode", path_prefix: "pathPrefix", max_depth: "maxDepth", max_pages: "maxPages", interval: "interval", page_concurrency: "pageConcurrency", resource_concurrency: "resourceConcurrency", keep_images: "keepImages", keep_fonts: "keepFonts", relax_whole_site: "relaxWholeSite", ignore_robots: "ignoreRobotsTask" };
  function fallbackArchiveGate() {
    const s = state.settings || {};
    const full = Boolean(s.full_mode_enabled || s.expert_mode_enabled);
    const expert = Boolean(s.expert_mode_enabled);
    const gate = {};
    Object.keys(ARCHIVE_ADVANCED_IDS).forEach((key) => { gate[key] = (key === "relax_whole_site" || key === "ignore_robots") ? !expert : !full; });
    return gate;
  }
  function applyArchiveGates(toolId) {
    toolId = toolId || "web_archive";
    state.activeTaskToolId = toolId;
    const titleNode = $("newTaskTitle"); if (titleNode) titleNode.textContent = state.activeTaskPresetName || t("dialog.newTask");
    let gate = null;
    try { gate = window.__ssaToolbox && window.__ssaToolbox.optionLocks ? window.__ssaToolbox.optionLocks(toolId) : null; } catch (_error) { gate = null; }
    state.archiveGate = gate || fallbackArchiveGate();
    Object.keys(ARCHIVE_ADVANCED_IDS).forEach((key) => {
      if (key === "mirror") return; // 镜像还受内容格式/样式联动约束
      const node = $(ARCHIVE_ADVANCED_IDS[key]); if (!node) return;
      const locked = state.archiveGate[key] !== false;
      node.disabled = locked;
      if (locked && node.type === "checkbox") {
        if (key === "keep_images" || key === "keep_fonts") node.checked = state.settings[key] !== false;
        else node.checked = false;
      }
    });
    const ignore = $("ignoreRobotsTask");
    if (ignore && !ignore.disabled) ignore.checked = Boolean(state.settings && state.settings.ignore_robots);
    const hint = $("archiveAdvancedHint");
    if (hint) { hint.hidden = !Object.keys(state.archiveGate).some((key) => state.archiveGate[key] !== false); hint.textContent = "需在设置开启满血/专家模式后解锁"; }
    updateMirrorState();
  }
  function openNewTask(tool) {
    resetScanUi();
    state.busy = false;
    const presetTool = tool && typeof tool === "object" && tool.id ? tool : null;
    const preset = presetTool && presetTool.preset ? presetTool.preset : null;
    $("advancedDetails").open = false; $("taskUrl").value = ""; $("taskName").value = ""; $("pathPrefix").value = ""; $("relaxWholeSite").checked = false;
    const s = state.settings;
    $("outputDir").value = state.defaultOutputDir || s.default_output_dir || "";
    $("container").value = preset && preset.container ? preset.container : (s.output_format === "folder" ? "folder" : "zip");
    $("contentFormat").value = (preset && preset.content_format) || s.default_content_format || "html";
    const modeDepth = s.expert_mode_enabled ? 512 : (s.full_mode_enabled ? 256 : 32); $("maxDepth").value = (s.max_depth && s.max_depth !== 2 && s.max_depth !== 32) ? s.max_depth : modeDepth; $("maxPages").value = s.max_pages || 100; $("interval").value = s.request_interval_seconds || 1.5;
    $("pageConcurrency").value = s.page_concurrency || 1; $("resourceConcurrency").value = s.resource_concurrency || 4;
    $("keepImages").checked = s.keep_images !== false; $("keepFonts").checked = s.keep_fonts !== false;
    const limits = taskLimits();
    $("interval").min = String(limits.interval); $("maxDepth").max = String(limits.depth); $("maxPages").max = String(limits.pages); $("pageConcurrency").max = String(limits.page); $("resourceConcurrency").max = String(limits.resource);
    state.lastStyleMode = null;
    $("styleMode").value = preset ? (preset.preserve_style !== false ? "complete" : "reader") : (s.preserve_style !== false ? "complete" : "reader");
    $("mirrorMode").checked = false;
    state.activeTaskPresetName = presetTool ? presetTool.name : null;
    applyArchiveGates(presetTool ? presetTool.id : "web_archive");
    updateStyleState();
    openDialog("newTaskModal"); setTimeout(() => $("taskUrl").focus(), 50);
  }
  function updateStyleState() {
    const html = $("contentFormat").value === "html";
    if (!html) { if ($("styleMode").value !== "reader") { state.lastStyleMode = $("styleMode").value; $("styleMode").value = "reader"; } }
    else if (state.lastStyleMode) { $("styleMode").value = state.lastStyleMode; state.lastStyleMode = null; }
    $("styleMode").disabled = !html;
    updateMirrorState();
  }
  function updateMirrorState() {
    const mirror = $("mirrorMode"), hint = $("mirrorModeHint");
    if (!mirror) return;
    const locked = !state.archiveGate || state.archiveGate.mirror !== false;
    const formatOk = $("contentFormat").value === "html" && $("styleMode").value === "complete";
    mirror.disabled = locked || !formatOk;
    if (mirror.disabled) mirror.checked = false;
    if (hint) { hint.hidden = !mirror.disabled; hint.textContent = !mirror.disabled ? "" : (locked ? "需在设置开启满血/专家模式后解锁" : "完整离线镜像仅适用于 HTML + 完整离线样式"); }
  }
  function collectTaskPayload() {
    const url = $("taskUrl").value.trim(); if (!/^https?:\/\//i.test(url)) return null;
    const depth = Number($("maxDepth").value), pages = Number($("maxPages").value), interval = Number($("interval").value);
    const pageConcurrency = Number($("pageConcurrency").value), resourceConcurrency = Number($("resourceConcurrency").value);
    const limits = taskLimits();
    if (!Number.isInteger(depth) || depth < 0 || depth > limits.depth || !Number.isInteger(pages) || pages < 1 || pages > limits.pages || !Number.isFinite(interval) || interval < limits.interval) return null;
    if (!Number.isInteger(pageConcurrency) || pageConcurrency < 1 || pageConcurrency > limits.page || !Number.isInteger(resourceConcurrency) || resourceConcurrency < 1 || resourceConcurrency > limits.resource) return null;
    return { url, name: $("taskName").value.trim(), output_dir: $("outputDir").value.trim(), container: $("container").value, content_format: $("contentFormat").value, path_prefix: $("pathPrefix").value.trim(), relax_to_whole_site: $("relaxWholeSite").checked, max_depth: depth, max_pages: pages, interval, page_concurrency: pageConcurrency, resource_concurrency: resourceConcurrency, keep_images: $("keepImages").checked, keep_fonts: $("keepFonts").checked, preserve_style: $("styleMode").value === "complete" && $("contentFormat").value === "html", expected_sha256: "", archive_mode: $("mirrorMode") && $("mirrorMode").checked ? "mirror" : "clean" };
  }
  function candidateKindLabel(group, kind) {
    if (group === "page") return t("candidate.page");
    const key = "candidate.kind." + kind; const value = t(key);
    return value === key ? t("candidate.resource") : value;
  }
  function renderCandidateList(boxId, items, group) {
    const box = $(boxId); box.replaceChildren();
    if (!items.length) { box.appendChild(el("p", "hint candidate-empty", t(group === "page" ? "candidate.noPages" : "candidate.noResources"))); return; }
    items.forEach((item, index) => {
      const row = el("label", "candidate-item");
      const check = document.createElement("input"); check.type = "checkbox"; check.checked = true; check.dataset.url = item.url; check.dataset.group = group;
      const isStart = group === "page" && ((state.scanPayload && item.url === state.scanPayload.url) || (index === 0 && item.sampled));
      if (isStart) { check.disabled = true; check.dataset.start = "1"; check.checked = true; }
      check.addEventListener("change", updateCandidateSummary);
      row.appendChild(check);
      row.appendChild(el("span", "candidate-kind", candidateKindLabel(group, item.kind)));
      const text = el("span", "candidate-text");
      if (item.title) text.appendChild(el("span", "candidate-title", item.title));
      text.appendChild(el("span", "candidate-url", item.url));
      row.appendChild(text); box.appendChild(row);
    });
  }
  function updateCandidateSummary() {
    [["pageCandidates", "pageCandidateSummary", "toggleAllPages"], ["resourceCandidates", "resourceCandidateSummary", "toggleAllResources"]].forEach(([boxId, summaryId, toggleId]) => {
      const boxes = Array.from($(boxId).querySelectorAll("input[type=checkbox]"));
      const checked = boxes.filter((box) => box.checked).length;
      $(summaryId).textContent = t("candidate.selected", { n: checked, total: boxes.length });
      const toggle = $(toggleId); if (toggle) { const toggleable = boxes.filter((box) => !box.disabled); toggle.disabled = toggleable.length === 0; toggle.textContent = t(toggleable.length && toggleable.every((box) => box.checked) ? "candidate.none" : "candidate.all"); }
    });
  }
  function toggleCandidates(boxId) {
    const boxes = Array.from($(boxId).querySelectorAll("input[type=checkbox]")).filter((box) => !box.disabled);
    const target = !boxes.every((box) => box.checked);
    boxes.forEach((box) => { box.checked = target; });
    updateCandidateSummary();
  }
  function renderCandidates(result) {
    state.candidatePages = result.candidate_pages || []; state.candidateResources = result.candidate_resources || [];
    renderCandidateList("pageCandidates", state.candidatePages, "page");
    renderCandidateList("resourceCandidates", state.candidateResources, "resource");
    updateCandidateSummary();
  }
  function updateScanProgress(status) {
    const label = phaseText(status.phase === "wait" ? "wait" : "scan");
    const progress = status.total > 0 ? " " + Math.min(status.current, status.total) + "/" + status.total : "";
    $("scanStatusText").textContent = label + "…" + progress + (status.url ? " · " + status.url : "");
  }
  async function pollScan(scanId) {
    if (state.scanId !== scanId) return;
    let status = null;
    try { status = await window.pywebview.api.get_scan_state(scanId); } catch (_error) { status = null; }
    if (state.scanId !== scanId) return;
    if (!status || !status.ok) { state.scanning = false; state.scanId = null; $("scanProgress").hidden = true; $("scanTaskBtn").disabled = false; toast(errorLabel(status && status.error_code), true); return; }
    if (status.status === "running") { updateScanProgress(status); state.scanTimer = setTimeout(() => pollScan(scanId), 250); return; }
    state.scanning = false; state.scanTimer = null;
    if (status.status === "cancelled") { state.scanId = null; $("scanProgress").hidden = true; $("scanTaskBtn").disabled = false; return; }
    if (status.status === "error") { state.scanId = null; $("scanProgress").hidden = true; $("scanTaskBtn").disabled = false; toast(errorLabel(status.error_code), true); return; }
    const result = status.result || {}; state.scanId = null; state.pendingToken = result.token || scanId;
    $("scanResultUrl").textContent = (state.scanPayload && state.scanPayload.url) || "";
    $("estimatePages").textContent = result.pages_low + "–" + result.pages_high + " (" + result.pages_estimated + ")";
    $("estimateSize").textContent = fmtBytes(result.bytes_low) + "–" + fmtBytes(result.bytes_high);
    $("estimateTime").textContent = fmtSeconds(result.seconds_low) + "–" + fmtSeconds(result.seconds_high);
    $("scanRangeSummary").textContent = t("scan.rangeSummary", { prefix: result.effective_path_prefix || t("details.autoPrefix"), depth: result.max_depth, pages: result.max_pages });
    renderCandidates(result);
    $("scanProgress").hidden = true; $("scanEntryView").hidden = true; $("scanResultView").hidden = false;
    $("scanTaskBtn").hidden = true; $("createStartBtn").hidden = false; $("createOnlyBtn").hidden = false;
    $("createStartBtn").disabled = false; $("createOnlyBtn").disabled = false;
    toast(t("toast.prescanDone"));
  }
  async function startScanFromDialog() {
    if (state.busy || state.scanning) return;
    const url = $("taskUrl").value.trim();
    if (!/^https?:\/\//i.test(url)) { toast(t("toast.scanFailed"), true); return; }
    const payload = collectTaskPayload(); if (!payload) { toast(t("toast.scanFailed"), true); return; }
    cancelScanSession();
    state.scanPayload = payload; state.busy = true;
    $("scanTaskBtn").disabled = true; $("scanProgress").hidden = false; $("scanStatusText").textContent = t("phase.scan") + "…";
    toast(t("toast.scanning"));
    try {
      const started = await window.pywebview.api.start_prescan(payload);
      if (!started || !started.ok) {
        state.busy = false; state.scanning = false; state.scanId = null; $("scanProgress").hidden = true; $("scanTaskBtn").disabled = false;
        toast(errorLabel(started && started.error_code), true); return;
      }
      state.busy = false; state.scanning = true; state.scanId = started.scan_id;
      pollScan(started.scan_id);
    } catch (error) { state.busy = false; state.scanning = false; state.scanId = null; $("scanProgress").hidden = true; $("scanTaskBtn").disabled = false; toast(t("toast.scanFailed"), true); }
  }
  async function confirmScan(autoStart) {
    if (state.busy) return;
    if (!state.pendingToken) { toast(t("toast.scanFirst"), true); return; }
    const payload = collectTaskPayload(); if (!payload) { toast(t("toast.createFailed"), true); return; }
    const selection = {
      pages: Array.from($("pageCandidates").querySelectorAll("input[type=checkbox]:checked")).map((box) => box.dataset.url),
      resources: Array.from($("resourceCandidates").querySelectorAll("input[type=checkbox]:checked")).map((box) => box.dataset.url),
    };
    state.busy = true; $("createStartBtn").disabled = true; $("createOnlyBtn").disabled = true;
    try {
      const result = await window.pywebview.api.confirm_task(state.pendingToken, selection, payload, autoStart);
      if (!result || !result.ok) { toast(t("toast.createFailed"), true); if (result && result.error === "estimate_expired") resetScanUi(); return; }
      state.pendingToken = null; state.scanPayload = null;
      closeDialog("newTaskModal");
      toast(t(autoStart ? "toast.started" : "toast.taskQueued"));
      state.lastStatuses[result.task.id] = result.task.status;
      await refreshState(true);
    } catch (error) { toast(t("toast.createFailed"), true); }
    finally { state.busy = false; $("createStartBtn").disabled = false; $("createOnlyBtn").disabled = false; }
  }
  function cancelScanAndClose() {
    cancelScanSession(); closeDialog("newTaskModal");
  }
  async function browseInto(inputId) { const result = await window.pywebview.api.choose_folder($(inputId).value || ""); if (result && result.ok && result.path) $(inputId).value = result.path; else if (!result || !result.ok) toast(t("toast.chooseFolderFailed"), true); }
  function fillSelect(select, entries) { select.replaceChildren(); entries.forEach(([value, label]) => { const o = el("option", "", label); o.value = value; select.appendChild(o); }); }
  function openSettings() {
    const s = state.settings;
    fillSelect($("setLanguage"), LANG_NAMES); $("setLanguage").value = s.language;
    fillSelect($("setTheme"), THEMES.map((code) => [code, t("theme." + code)])); $("setTheme").value = s.theme;
    $("setHoliday").checked = Boolean(s.holiday_accent); $("setDynamic").checked = s.dynamic_background !== false; $("setReduce").checked = Boolean(s.reduce_motion);
    $("setSidebar").value = s.sidebar_position || "left"; $("setPagination").checked = Boolean(s.pagination_enabled); $("setPageSize").value = s.pagination_size || 20;
    $("setDefaultDir").value = s.default_output_dir || state.defaultOutputDir; $("setDepth").value = s.max_depth; $("setPages").value = s.max_pages; $("setInterval").value = s.request_interval_seconds;
    $("setPageConcurrency").value = s.page_concurrency || 1; $("setResourceConcurrency").value = s.resource_concurrency || 4;
    $("setKeepImages").checked = s.keep_images !== false; $("setKeepFonts").checked = s.keep_fonts !== false;
    $("setFullMode").checked = Boolean(s.full_mode_enabled);
    $("setExpertMode").checked = Boolean(s.expert_mode_enabled);
    $("setCrawlEngine").value = s.crawl_engine || "static";
    $("setExternalEngine").value = s.external_engine || "wget";
    $("setExternalPath").value = s.external_engine_path || "";
    $("setExternalOutputMode").value = s.external_output_mode || "process";
    $("setBrowserPath").value = s.browser_path || "";
    $("setIgnoreRobots").checked = Boolean(s.ignore_robots);
    $("engineDetectStatus").textContent = "";
    updateFullModeUi();
    $("setTray").checked = s.close_to_tray !== false; $("setBrowser").checked = Boolean(s.browser_integration); $("setPairing").value = s.pairing_token || "";
    openDialog("settingsModal");
  }
  function taskLimits() {
    if (state.settings.expert_mode_enabled) return { interval: 0.02, depth: 512, pages: 2000000, page: 64, resource: 128 };
    if (state.settings.full_mode_enabled) return { interval: 0.05, depth: 256, pages: 1000000, page: 32, resource: 64 };
    return { interval: 1.5, depth: 32, pages: 100000, page: 8, resource: 16 };
  }
  function updateFullModeUi() {
    const full = $("setFullMode").checked;
    if (!full) $("setExpertMode").checked = false;
    const expert = full && $("setExpertMode").checked;
    const engine = $("setCrawlEngine").value;
    $("setCrawlEngine").disabled = !full;
    $("setExpertMode").disabled = !full;
    $("setExternalOutputMode").disabled = !full || engine !== "external";
    $("setExternalEngine").disabled = !full || engine !== "external";
    $("setExternalPath").disabled = !full || engine !== "external";
    $("detectExternalBtn").disabled = !full || engine !== "external";
    $("setBrowserPath").disabled = !full || engine !== "browser";
    $("detectBrowserBtn").disabled = !full || engine !== "browser";
    $("setIgnoreRobots").disabled = !expert;
    if (!expert) $("setIgnoreRobots").checked = false;
    const limits = expert ? { interval: 0.02, depth: 512, pages: 2000000, page: 64, resource: 128 } : (full ? { interval: 0.05, depth: 256, pages: 1000000, page: 32, resource: 64 } : { interval: 1.5, depth: 32, pages: 100000, page: 8, resource: 16 });
    $("setInterval").min = String(limits.interval); $("setDepth").max = String(limits.depth); $("setPages").max = String(limits.pages); $("setPageConcurrency").max = String(limits.page); $("setResourceConcurrency").max = String(limits.resource);
    const clamp = (id, min, max) => { const input = $(id); const value = Number(input.value); if (!Number.isFinite(value) || value < min || value > max) input.value = String(Math.min(max, Math.max(min, Number.isFinite(value) ? value : min))); };
    clamp("setInterval", limits.interval, 3600); clamp("setDepth", 0, limits.depth); clamp("setPages", 1, limits.pages); clamp("setPageConcurrency", 1, limits.page); clamp("setResourceConcurrency", 1, limits.resource);
    if (!full) $("setCrawlEngine").value = "static";
  }
  async function saveDialogSettings() {
    const full = $("setFullMode").checked;
    const expert = full && $("setExpertMode").checked;
    const patch = { language: $("setLanguage").value, theme: $("setTheme").value, holiday_accent: $("setHoliday").checked, dynamic_background: $("setDynamic").checked, reduce_motion: $("setReduce").checked, sidebar_position: $("setSidebar").value, pagination_enabled: $("setPagination").checked, pagination_size: Number($("setPageSize").value), default_output_dir: $("setDefaultDir").value.trim(), max_depth: Number($("setDepth").value), max_pages: Number($("setPages").value), request_interval_seconds: Number($("setInterval").value), page_concurrency: Number($("setPageConcurrency").value), resource_concurrency: Number($("setResourceConcurrency").value), keep_images: $("setKeepImages").checked, keep_fonts: $("setKeepFonts").checked, full_mode_enabled: full, expert_mode_enabled: expert, crawl_engine: full ? $("setCrawlEngine").value : "static", external_engine: $("setExternalEngine").value, external_engine_path: $("setExternalPath").value.trim(), external_output_mode: $("setExternalOutputMode").value, browser_path: $("setBrowserPath").value.trim(), ignore_robots: expert && $("setIgnoreRobots").checked, close_to_tray: $("setTray").checked, browser_integration: $("setBrowser").checked };
    if (full && patch.crawl_engine === "external" && !patch.external_engine_path) { toast(errorLabel("external_missing"), true); return; }
    if (full && patch.crawl_engine === "browser" && !patch.browser_path) { toast(errorLabel("browser_missing"), true); return; }
    if (!expert && full && (patch.crawl_engine !== "static" || patch.request_interval_seconds < 1.5 || patch.page_concurrency > 1 || patch.resource_concurrency > 4)) {
      if (!(await confirmAction(t("confirm.fullMode")))) return;
    }
    const ok = await saveSettings(patch, true); if (ok) { closeDialog("settingsModal"); setStaticText(); toast(t("toast.saved")); }
  }
  function confirmAction(message) {
    return new Promise((resolve) => {
      if (state.confirmResolve) state.confirmResolve(false);
      state.confirmResolve = resolve; $("confirmMessage").textContent = message; openDialog("confirmModal");
    });
  }
  function finishConfirm(value) { const resolve = state.confirmResolve; state.confirmResolve = null; closeDialog("confirmModal"); if (resolve) resolve(value); }
  function confirmExpertMode() {
    return new Promise((resolve) => {
      if (state.expertResolve) state.expertResolve(false);
      state.expertResolve = resolve;
      showExpertStep(1);
      openDialog("expertConfirmModal");
    });
  }
  function showExpertStep(step) {
    state.expertStep = step;
    $("expertStep1").hidden = step !== 1; $("expertStep2").hidden = step !== 2; $("expertStep3").hidden = step !== 3;
    $("expertConfirmCheck").checked = false;
    const ok = $("expertConfirmOk");
    const key = step === 1 ? "expertConfirm.continue" : (step === 2 ? "expertConfirm.acknowledge" : "expertConfirm.ok");
    ok.setAttribute("data-i18n", key); ok.textContent = t(key); ok.disabled = step === 3;
  }
  function finishExpertConfirm(value) { const resolve = state.expertResolve; state.expertResolve = null; closeDialog("expertConfirmModal"); if (resolve) resolve(value); }
  async function bulkAction(action) {
    const task = state.tasks.find((item) => item.id === state.selectedId); if (!task) { toast(t("toast.noSelection")); return; }
    if (action === "start" && !canStartTask(task)) { toast(t("toast.scanFirst"), true); return; }
    if (action === "pause" && task.status !== "running") { toast(t("toast.noSelection")); return; }
    if (action === "resume" && task.status !== "paused") { toast(t("toast.noSelection")); return; }
    await runTaskMethod(action + "_task", task.id, action);
  }
  async function bulkStart() {
    if (state.selectedId) { await bulkAction("start"); return; }
    const ready = state.tasks.filter(canStartTask);
    if (!ready.length) { toast(t("toast.scanFirst"), true); return; }
    for (const task of ready) await window.pywebview.api.start_task(task.id);
    toast(t("toast.started")); await refreshState(true);
  }
  async function stopAll() { const result = await window.pywebview.api.stop_all(); toast(t("toast.stoppedAll")); await refreshState(true); }
  async function deleteBulk(kind) {
    const message = kind === "completed" ? t("confirm.deleteCompleted") : t("confirm.deleteMissing"); if (!(await confirmAction(message))) return;
    const result = kind === "completed" ? await window.pywebview.api.delete_completed() : await window.pywebview.api.delete_missing();
    toast(t("toast.deletedCount", { n: result.removed || 0 })); await refreshState(true);
  }
  async function openGlobalLog() { await window.pywebview.api.open_log_file(); }
  async function openOutput() { const id = state.selectedId || ""; const result = await window.pywebview.api.open_output_dir(id); if (!result || !result.ok) toast(t("toast.openFailed"), true); }
  async function showLogs(id) {
    try { const result = await window.pywebview.api.get_task_logs(id); $("logsContent").textContent = (result.lines && result.lines.length) ? result.lines.join("\n") : t("logs.empty"); openDialog("logsModal"); } catch (error) { toast(t("toast.openFailed"), true); }
  }
  async function copyToClipboard(text, message) {
    try { const result = await window.pywebview.api.copy_text(String(text || "")); if (result && result.ok) { toast(message || t("toast.copied")); return true; } } catch (_error) {}
    toast(t("toast.openFailed"), true); return false;
  }
  async function showDetails(id, focusHash) {
    const task = state.tasks.find((item) => item.id === id); if (!task) return;
    state.detailsTaskId = id;
    const body = $("detailsBody"); body.replaceChildren();
    const dl = el("dl", "details-grid");
    const rows = [[t("details.source"), task.source_url],[t("details.output"), task.result_path || task.output_dir],[t("details.status"), statusLabel(task)],[t("details.format"), formatLabel(task)],[t("details.size"), fmtBytes(task.size_bytes)]];
    if (task.status === "completed") rows.push([t("details.sha256"), task.sha256 || t("details.noHash")]);
    if (task.crawl_engine && task.crawl_engine !== "static") rows.push([t("details.engine"), task.crawl_engine + (task.ignore_robots ? " · " + t("settings.ignoreRobots") : "")]);
    rows.forEach(([label, value]) => { dl.appendChild(el("dt", "", label)); const dd = el("dd", "", value); if (label === t("details.sha256")) dd.style.fontFamily = "Consolas, monospace"; dl.appendChild(dd); });
    body.appendChild(dl);
    if (task.error_code || task.error) {
      body.appendChild(el("p", "hint hash-bad", errorLabel(task.error_code) + (task.staging_path ? " · " + t("details.stagingKept") : "")));
      const errorActions = el("div", "hash-verify");
      const logsButton = el("button", "btn", t("actions.logs")); logsButton.addEventListener("click", () => showLogs(id)); errorActions.appendChild(logsButton);
      if (["failed","stopped"].includes(task.status)) {
        const retryButton = el("button", "btn primary", t("actions.retry")); retryButton.addEventListener("click", () => runTaskMethod("start_task", id, "start")); errorActions.appendChild(retryButton);
      }
      body.appendChild(errorActions);
    }
    if (task.cache_ready) {
      const localActions = el("div", "hash-verify");
      const repackageButton = el("button", "btn", t("actions.repackage")); repackageButton.addEventListener("click", () => repackageLocal(id));
      localActions.appendChild(repackageButton);
      body.appendChild(localActions);
    }
    const downloaded = task.asset_downloaded || [], skipped = task.asset_skipped || [], failed = task.asset_failed || [];
    if (downloaded.length || skipped.length || failed.length) {
      body.appendChild(el("p", "hint", t("details.assetsSummary", { downloaded: downloaded.length, skipped: skipped.length, failed: failed.length })));
      [["details.assetsSkippedList", skipped], ["details.assetsFailedList", failed]].forEach(([labelKey, list]) => {
        if (!list.length) return;
        const box = document.createElement("details"); box.appendChild(el("summary", "", t(labelKey, { n: list.length })));
        const pre = el("pre", "logs", list.join("\n")); pre.style.maxHeight = "180px"; box.appendChild(pre); body.appendChild(box);
      });
    }
    const integrity = task.integrity_report || {};
    if (task.archive_mode === "mirror" || Object.keys(integrity).length) {
      const c = integrity.counts || {};
      body.appendChild(el("p", "hint", t("details.integritySummary", {
        mode: task.archive_mode === "mirror" ? t("details.archiveModeMirror") : t("details.archiveModeClean"),
        pages: task.pages || 0, html: c.html || 0, css: c.css || 0, images: c.images || 0,
        fonts: c.fonts || 0, js: c.js || 0, other: c.other || 0,
        downloaded: fmtBytes(integrity.downloaded_bytes || 0), generated: fmtBytes(integrity.generated_bytes || task.size_bytes || 0),
        missing: (integrity.missing_resources || []).length, skipped: (integrity.skipped_resources || []).length,
        integrity: task.integrity_ok === false ? t("details.integrityFailed") : t("details.integrityOk"),
      })));
      const missingList = integrity.missing_resources || [], skippedReport = integrity.skipped_resources || [], errorsReport = integrity.integrity_errors || [];
      const statusCounts = integrity.resource_status_counts;
      if (statusCounts) body.appendChild(el("p", "hint", t("details.resourceStatusSummary", {
        success: statusCounts.success || 0, retryable: statusCounts.retryable_failed || 0, unavailable: statusCounts.unavailable || 0,
        tracker: statusCounts.tracker_skipped || 0, placeholder: statusCounts.placeholder_skipped || 0,
        otherFailed: statusCounts.other_failed || 0, external: statusCounts.external_uncollected || 0,
      })));
      [["details.integrityMissingList", missingList], ["details.integritySkippedList", skippedReport], ["details.integrityErrorList", errorsReport]].forEach(([labelKey, list]) => {
        if (!list.length) return;
        const box = document.createElement("details"); box.appendChild(el("summary", "", t(labelKey, { n: list.length })));
        const pre = el("pre", "logs", list.slice(0, 200).join("\n")); pre.style.maxHeight = "180px"; box.appendChild(pre); body.appendChild(box);
      });
    }
    if (task.path_prefix || task.max_depth !== undefined) body.appendChild(el("p", "hint", t("details.rangeSummary", { prefix: task.path_prefix || t("details.autoPrefix"), depth: task.max_depth, pages: task.max_pages })));
    const linkReports = task.link_reports || [];
    if (linkReports.length) {
      const total = {};
      ["found", "accepted", "out_of_scope", "depth_limited", "duplicate", "excluded", "robots_blocked", "max_pages_limited", "static_resource"].forEach((key) => { total[key] = linkReports.reduce((sum, item) => sum + Number(item[key] || 0), 0); });
      body.appendChild(el("p", "hint", t("details.linkReportSummary", { pages: linkReports.length, found: total.found, accepted: total.accepted, depth: total.depth_limited, outside: total.out_of_scope, visited: total.duplicate, robots: total.robots_blocked, excluded: total.excluded, staticRes: total.static_resource, maxPages: total.max_pages_limited })));
    }
    const progressInfo = taskProgressText(task);
    if (progressInfo) body.appendChild(el("p", "hint", progressInfo));
    if (task.status === "completed") {
      const hashSection = el("div", "hash-section"); hashSection.id = "hashSection";
      hashSection.appendChild(el("h3", "", t("hash.title")));
      const overall = el("div", "hash-overall");
      overall.appendChild(el("span", "hash-label", t("hash.overall")));
      overall.appendChild(el("code", "hash-code", task.sha256 || t("hash.notReady")));
      const copyOverall = el("button", "btn", t("button.copyHash"));
      copyOverall.addEventListener("click", () => { if (task.sha256) copyToClipboard(task.sha256, t("toast.hashCopied")); });
      overall.appendChild(copyOverall); hashSection.appendChild(overall);
      const verifyRow = el("div", "hash-verify");
      hashSection.appendChild(el("p", "hint", t("hash.localNote")));
      const input = document.createElement("input"); input.id = "hashExpected"; input.type = "text"; input.className = "hash-input"; input.maxLength = 64; input.spellcheck = false; input.placeholder = t("hash.expectedPlaceholder"); input.value = task.expected_sha256 || "";
      verifyRow.appendChild(input);
      const verifyButton = el("button", "btn primary", t("button.verify")); verifyButton.id = "verifyHashBtn"; verifyRow.appendChild(verifyButton);
      const verdict = el("span", "hash-verdict"); verdict.id = "hashVerdict";
      if (task.expected_sha256) { verdict.textContent = task.hash_match ? t("hash.pass") : t("hash.fail"); verdict.className = "hash-verdict " + (task.hash_match ? "hash-ok" : "hash-bad"); }
      verifyRow.appendChild(verdict); hashSection.appendChild(verifyRow);
      verifyButton.addEventListener("click", async () => {
        const value = input.value.trim().toLowerCase();
        if (!/^[0-9a-f]{64}$/.test(value)) { verdict.textContent = t("hash.invalid"); verdict.className = "hash-verdict hash-bad"; return; }
        verifyButton.disabled = true;
        try {
          const result = await window.pywebview.api.verify_task_hash(task.id, value);
          if (!result || !result.ok) { verdict.textContent = t("hash.invalid"); verdict.className = "hash-verdict hash-bad"; }
          else if (result.pending) { verdict.textContent = t("hash.notReady"); verdict.className = "hash-verdict"; toast(t("toast.rehashStarted")); setTimeout(() => showDetails(task.id, true), 1200); }
          else { await refreshState(true); await showDetails(task.id, true); toast(result.match ? t("toast.hashPass") : t("toast.hashFail"), !result.match); }
        } catch (_error) { verdict.textContent = t("hash.fail"); verdict.className = "hash-verdict hash-bad"; }
        finally { verifyButton.disabled = false; }
      });
      const copyAll = el("button", "btn", t("hash.copyAll"));
      copyAll.addEventListener("click", () => { const lines = ["# " + t("hash.overall") + ": " + (task.sha256 || "")].concat((task.files || []).map((f) => (f.sha256 || "") + "  " + f.path)); copyToClipboard(lines.join("\n"), t("toast.hashCopied")); });
      hashSection.appendChild(copyAll);
      hashSection.appendChild(el("h4", "", t("hash.files")));
      if (task.files && task.files.length) {
        const list = el("div", "hash-file-list");
        task.files.forEach((f) => {
          const row = el("div", "hash-file-row");
          row.appendChild(el("span", "hash-file-path", f.path));
          row.appendChild(el("span", "hash-file-size", fmtBytes(f.size)));
          row.appendChild(el("code", "hash-file-sha", f.sha256 || t("hash.notReady")));
          const copyOne = el("button", "link-btn", t("hash.copy")); copyOne.disabled = !f.sha256;
          copyOne.addEventListener("click", () => copyToClipboard(f.sha256 || "", t("toast.hashCopied")));
          row.appendChild(copyOne); list.appendChild(row);
        });
        hashSection.appendChild(list);
      } else hashSection.appendChild(el("p", "hint", t("details.noFiles")));
      body.appendChild(hashSection);
      if (task.files && task.files.length && task.files.some((f) => !f.sha256)) {
        window.pywebview.api.rehash_task(task.id).then((result) => { if (result && result.ok) toast(t("toast.rehashStarted")); }).catch(() => {});
      }
    }
    openDialog("detailsModal");
    if (focusHash) setTimeout(() => { const section = $("hashSection"); if (section) section.scrollIntoView({ block: "start" }); }, 0);
  }

  function wire() {
    document.querySelectorAll(".menu-btn").forEach((btn) => btn.addEventListener("click", (event) => { event.stopPropagation(); const wrap = btn.parentElement; const was = wrap.classList.contains("open"); closeMenus(); if (!was) wrap.classList.add("open"); }));
    document.addEventListener("click", () => { closeMenus(); hideContextMenu(); });
    document.querySelectorAll(".modal").forEach((dialog) => dialog.addEventListener("click", (event) => { if (event.target === dialog) { if (dialog.id === "confirmModal") finishConfirm(false); else if (dialog.id === "expertConfirmModal") finishExpertConfirm(false); else dialog.close(); } }));
    document.querySelectorAll(".close-dialog").forEach((btn) => btn.addEventListener("click", () => { const id = btn.dataset.close; if (id === "confirmModal") finishConfirm(false); else if (id === "expertConfirmModal") finishExpertConfirm(false); else closeDialog(id); }));
    $("expertConfirmCheck").addEventListener("change", () => { $("expertConfirmOk").disabled = !$("expertConfirmCheck").checked; });
    $("expertConfirmOk").addEventListener("click", () => {
      const step = Number(state.expertStep || 1);
      if (step < 3) { showExpertStep(step + 1); return; }
      if ($("expertConfirmCheck").checked) finishExpertConfirm(true);
    });
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") { hideContextMenu(); closeMenus(); } });
    $("confirmOk").addEventListener("click", () => finishConfirm(true)); $("confirmCancel").addEventListener("click", () => finishConfirm(false));
    document.querySelectorAll(".stat-chip").forEach((chip) => chip.addEventListener("click", () => { state.filter = chip.dataset.filter; state.page = 1; renderAll(true); }));
    $("newTaskBtn").addEventListener("click", () => openNewTask());
    $("startBtn").addEventListener("click", bulkStart); $("pauseBtn").addEventListener("click", () => bulkAction("pause")); $("resumeBtn").addEventListener("click", () => bulkAction("resume")); $("stopAllBtn").addEventListener("click", stopAll); $("openOutputBtn").addEventListener("click", openOutput);
    $("browseOutputBtn").addEventListener("click", () => browseInto("outputDir")); $("setBrowseDir").addEventListener("click", () => browseInto("setDefaultDir"));
    $("scanTaskBtn").addEventListener("click", startScanFromDialog);
    $("createStartBtn").addEventListener("click", () => confirmScan(true));
    $("createOnlyBtn").addEventListener("click", () => confirmScan(false));
    $("cancelTaskBtn").addEventListener("click", cancelScanAndClose);
    $("toggleAllPages").addEventListener("click", () => toggleCandidates("pageCandidates"));
    $("toggleAllResources").addEventListener("click", () => toggleCandidates("resourceCandidates"));
    $("newTaskModal").addEventListener("close", resetScanUi);
    window.addEventListener("ssa-settings-changed", () => { if ($("newTaskModal").open) applyArchiveGates(state.activeTaskToolId || "web_archive"); });
    window.addEventListener("ssa-capabilities-changed", () => { if ($("newTaskModal").open) applyArchiveGates(state.activeTaskToolId || "web_archive"); });
    $("ignoreRobotsTask").addEventListener("change", async () => {
      const node = $("ignoreRobotsTask");
      if (!state.archiveGate || state.archiveGate.ignore_robots !== false) { node.checked = false; return; }
      const turningOn = node.checked;
      if (!(await confirmAction(t(turningOn ? "confirm.enableIgnoreRobots" : "confirm.disableIgnoreRobots")))) { node.checked = !turningOn; return; }
      if (!(await saveSettings({ ignore_robots: turningOn }))) node.checked = Boolean(state.settings.ignore_robots);
    });
    $("contentFormat").addEventListener("change", updateStyleState);
    $("advancedDetails").addEventListener("toggle", () => { /* native details keeps footer fixed */ });
    $("settingsBtnDummy") && $("settingsBtnDummy").addEventListener("click", openSettings);
    $("saveSettingsBtn").addEventListener("click", saveDialogSettings);
    $("setFullMode").addEventListener("change", async () => {
      if ($("setFullMode").checked) {
        if (!(await confirmAction(t("confirm.fullMode")))) $("setFullMode").checked = false;
      } else if ($("setExpertMode").checked) {
        if (!(await confirmAction(t("confirm.disableExpert")))) $("setFullMode").checked = true;
      }
      updateFullModeUi();
    });
    $("setExpertMode").addEventListener("change", async () => {
      if ($("setExpertMode").checked) {
        const wasFull = $("setFullMode").checked;
        $("setFullMode").checked = true;
        const accepted = await confirmExpertMode();
        if (!accepted) { $("setExpertMode").checked = false; if (!wasFull) $("setFullMode").checked = false; }
      } else {
        if (!(await confirmAction(t("confirm.disableExpert")))) {
          $("setExpertMode").checked = true;
        } else {
          $("setIgnoreRobots").checked = false;
        }
      }
      updateFullModeUi();
    });
    $("setIgnoreRobots").addEventListener("change", async () => {
      const turningOn = $("setIgnoreRobots").checked;
      if (!(await confirmAction(t(turningOn ? "confirm.enableIgnoreRobots" : "confirm.disableIgnoreRobots")))) {
        $("setIgnoreRobots").checked = !turningOn;
      }
    });
    $("setCrawlEngine").addEventListener("change", updateFullModeUi);
    $("detectExternalBtn").addEventListener("click", async () => {
      const result = await window.pywebview.api.detect_engines();
      if (result && result.ok) {
        const kind = $("setExternalEngine").value; const path = result[kind] || "";
        if (path) { $("setExternalPath").value = path; $("engineDetectStatus").textContent = t("toast.engineDetected", { path: path }); }
        else { const info = (result.external || []).find((item) => item.name === kind); $("engineDetectStatus").textContent = t("toast.engineNotFound", { name: kind }) + (info && info.install_hint ? " " + info.install_hint : ""); }
      }
    });
    $("detectBrowserBtn").addEventListener("click", async () => {
      const result = await window.pywebview.api.detect_engines();
      if (result && result.ok) {
        const path = result.edge || result.chrome || "";
        if (path) { $("setBrowserPath").value = path; $("engineDetectStatus").textContent = t("toast.engineDetected", { path: path }); }
        else { const info = (result.external || []).find((item) => item.name === "edge") || (result.external || []).find((item) => item.name === "chrome"); $("engineDetectStatus").textContent = t("toast.engineNotFound", { name: "Edge/Chrome" }) + (info && info.install_hint ? " " + info.install_hint : ""); }
      }
    });
    $("setTheme").addEventListener("change", () => { document.body.className = "theme-" + $("setTheme").value + ($("setHoliday").checked ? " holiday-accent" : "") + ($("setReduce").checked ? " reduce-motion" : ""); });
    $("setLanguage").addEventListener("change", () => { state.settings.language = $("setLanguage").value; setStaticText(); fillSelect($("setTheme"), THEMES.map((code) => [code, t("theme." + code)])); $("setTheme").value = state.settings.theme || "default"; openSettingsValuesAfterLanguage(); });
    $("copyPairing").addEventListener("click", async () => { const ok = await window.pywebview.api.copy_text($("setPairing").value); toast(t(ok && ok.ok ? "toast.copied" : "toast.openFailed"), !(ok && ok.ok)); });
    $("refreshPairing").addEventListener("click", async () => { const result = await window.pywebview.api.refresh_pairing(); if (result && result.ok) { $("setPairing").value = result.token; state.settings.pairing_token = result.token; toast(t("toast.copied")); } });
    $("openLogBtn").addEventListener("click", openGlobalLog);
    $("aboutBtn").addEventListener("click", () => { closeDialog("settingsModal"); showInfo(t("about.title"), t("about.body")); });
    $("resetSettingsBtn").addEventListener("click", async () => {
      if (!(await confirmAction(t("confirm.restoreDefaults")))) return;
      const result = await window.pywebview.api.restore_default_settings();
      if (result && result.ok) {
        state.settings = result.settings; state.defaultOutputDir = result.defaultOutputDir || state.defaultOutputDir;
        state.lastSig = ""; closeDialog("settingsModal"); await refreshState(true); setStaticText(); toast(t("toast.restored"));
        window.dispatchEvent(new CustomEvent("ssa-settings-changed", { detail: { settings: result.settings } }));
      } else toast(t("toast.settingsFailed"), true);
    });
    $("clearCacheBtn").addEventListener("click", async () => {
      if (!(await confirmAction(t("confirm.clearCache")))) return;
      const result = await window.pywebview.api.clear_cache();
      if (result && result.ok) toast(t("toast.cacheCleared", { n: result.removed || 0 })); else toast(t("toast.openFailed"), true);
    });
    $("settingsModal").addEventListener("close", () => { if (state.settings) { applyVisual(); } });
  }
  function openSettingsValuesAfterLanguage() {
    const s = state.settings; $("setHoliday").checked = Boolean(s.holiday_accent); $("setDynamic").checked = s.dynamic_background !== false; $("setReduce").checked = Boolean(s.reduce_motion); $("setSidebar").value = s.sidebar_position || "left"; $("setPagination").checked = Boolean(s.pagination_enabled); $("setPageSize").value = s.pagination_size || 20; $("setDefaultDir").value = s.default_output_dir || state.defaultOutputDir; $("setDepth").value = s.max_depth; $("setPages").value = s.max_pages; $("setInterval").value = s.request_interval_seconds; $("setPageConcurrency").value = s.page_concurrency || 1; $("setResourceConcurrency").value = s.resource_concurrency || 4; $("setKeepImages").checked = s.keep_images !== false; $("setKeepFonts").checked = s.keep_fonts !== false; $("setFullMode").checked = Boolean(s.full_mode_enabled); $("setExpertMode").checked = Boolean(s.expert_mode_enabled); $("setCrawlEngine").value = s.crawl_engine || "static"; $("setExternalEngine").value = s.external_engine || "wget"; $("setExternalPath").value = s.external_engine_path || ""; $("setExternalOutputMode").value = s.external_output_mode || "process"; $("setBrowserPath").value = s.browser_path || ""; $("setIgnoreRobots").checked = Boolean(s.ignore_robots); updateFullModeUi(); $("setTray").checked = s.close_to_tray !== false; $("setBrowser").checked = Boolean(s.browser_integration); $("setPairing").value = s.pairing_token || "";
  }

  async function boot() {
    setStaticText(); wire();
    state.initialized = true;
    refreshState(true).catch(function (error) { try { window.pywebview.api.report_js_error("initial_state: " + String(error)); } catch (_error) {} });
    setStaticText(); renderAll(true);
    setTimeout(function () { if (state.initialized) { setStaticText(); renderAll(true); } }, 250);
    document.body.dataset.ready = "true"; window.__ssaReady = true;
    window.__ssaApp = { get state() { return state; }, refresh: () => refreshState(true), openNewTask, openSettings, setLanguage: (code) => saveSettings({ language: code }), setTheme: (theme) => saveSettings({ theme }), setFilter: (filter) => { state.filter = filter; state.page = 1; renderAll(true); }, showDetails, showHelp: () => showInfo(t("help.title"), t("help.body")) };
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(() => {
      if (document.hidden) return;
      if (document.querySelector('[data-i18n="menu.tasks"]').textContent !== t("menu.tasks")) setStaticText();
      refreshState(false);
    }, 500);
    for (let attempt = 0; attempt < 40; attempt += 1) {
      try { const ack = await window.pywebview.api.ui_ready(); if (ack && ack.ok) break; } catch (error) { /* bridge may still be starting; retry */ }
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
  }
  let bootStarted = false;
  function maybeBoot() {
    if (bootStarted || !window.pywebview || !window.pywebview.api) return;
    bootStarted = true;
    boot().catch(function (error) {
      const message = "BOOT_ERROR: " + String(error && error.stack || error);
      window.__ssaBootError = message;
      try { window.pywebview.api.report_js_error(message); } catch (_error) {}
      const box = document.createElement("pre");
      box.id = "bootError"; box.textContent = message; box.style.cssText = "position:fixed;left:20px;bottom:80px;z-index:999;color:red;white-space:pre-wrap";
      document.body.appendChild(box);
    });
  }
  window.addEventListener("pywebviewready", maybeBoot);
  document.addEventListener("pywebviewready", maybeBoot);
  setInterval(maybeBoot, 150);
  maybeBoot();
})();
