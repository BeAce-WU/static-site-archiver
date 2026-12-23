/* v0.9.1：左侧只放一级大分类 → 主区首页/分区工具图标卡片页 → 点卡片弹独立工具小窗。 */
(function () {
  "use strict";
  let caps = null;
  let capsKey = "";
  let activeTool = null;
  let activeZone = "home";
  let booted = false;
  let toastTimer = null;
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined && text !== null) n.textContent = text; return n; };
  const LOCK_HINT = "需在设置开启满血/专家模式后解锁";
  const CATEGORY_ICONS = { web_archive: "globe", resource_fetch: "download", clean_convert: "eraser", pack_hash: "package", external_tools: "wrench", expert_user: "puzzle", settings_hub: "settings" };
  const TOOL_ICONS = { web_archive: "book-open-text", clean_reader: "file-text", convert_formats: "file-output", pack_zip: "folder-archive", hash_verify: "fingerprint", file_downloader: "file-down", wget_engine: "terminal", httrack_engine: "copy", browser_render: "app-window", settings_hub: "settings" };

  function toast(message, isError) {
    const node = $("toast"); if (!node) return;
    node.textContent = message;
    node.className = "toast" + (isError ? " error" : "");
    node.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { node.hidden = true; }, 3500);
  }
  function modeLabel(mode) { return mode === "expert" ? "专家" : mode === "full" ? "满血" : "标准"; }
  function icon(name) {
    const node = el("span", "ssa-icon");
    node.setAttribute("aria-hidden", "true");
    node.style.setProperty("--ssa-icon", 'url("assets/tool-icons/' + name + '.svg")');
    return node;
  }
  function iconForTool(tool) {
    if (tool.kind === "user_tool") return "wrench";
    if (tool.kind === "user_tool_form") return "command";
    return TOOL_ICONS[tool.id] || (tool.category === "expert_user" ? "puzzle" : "package");
  }
  function currentTool(toolId) { return (caps && caps.tools ? caps.tools : []).find((item) => item.id === toolId) || null; }
  function optionLocks(toolId) {
    if (!caps) return null;
    const tool = currentTool(toolId); if (!tool) return null;
    const gate = {};
    (tool.advanced_options || []).forEach((opt) => { gate[opt.key] = Boolean(opt.locked); });
    return gate;
  }
  function optionLocked(tool, key) {
    const opt = (tool && tool.advanced_options ? tool.advanced_options : []).find((item) => item.key === key);
    return !opt || Boolean(opt.locked);
  }

  async function refresh() {
    try {
      const next = await window.pywebview.api.get_toolbox();
      if (!next || !next.ok) { toast("工具箱加载失败", true); return; }
      const key = JSON.stringify({
        mode: next.mode,
        categories: (next.categories || []).map((c) => c.id),
        tools: (next.tools || []).map((t) => [t.id, t.category, t.kind, t.locked, t.available, t.missing_hint, (t.advanced_options || []).map((o) => [o.key, o.locked])]),
        settings: next.current_settings || {},
        out: next.default_output_dir || "",
      });
      const changed = key !== capsKey;
      caps = next; capsKey = key;
      if (!changed) return;
      if (activeZone !== "home" && !(caps.categories || []).some((cat) => cat.id === activeZone)) activeZone = "home";
      renderSidebar();
      if (activeTool) {
        const fresh = currentTool(activeTool.id);
        if (!fresh) {
          if ($("toolDialog") && $("toolDialog").open) closeToolDialog();
        } else {
          activeTool = fresh;
          if ($("toolDialog") && $("toolDialog").open && (fresh.engine === "external" || fresh.engine === "browser")) syncExternalDialog(fresh);
        }
      }
      showActiveView();
      // 让归档窗口（app.js）按最新能力映射重新应用高级区门控。
      window.dispatchEvent(new CustomEvent("ssa-capabilities-changed"));
    } catch (_e) { toast("工具箱加载失败", true); }
  }

  function renderSidebar() {
    const nav = $("toolboxNav"); if (!nav || !caps) return;
    nav.replaceChildren();
    const addCategory = (id, name, iconName) => {
      const btn = el("button", "toolbox-main-cat"); btn.type = "button"; btn.dataset.category = id;
      if (id === activeZone) { btn.classList.add("active"); btn.setAttribute("aria-current", "page"); }
      btn.appendChild(icon(iconName));
      btn.appendChild(el("span", "toolbox-main-cat-label", name));
      btn.addEventListener("click", () => selectCategory(id));
      nav.appendChild(btn);
    };
    addCategory("home", "首页 / 任务中心", "archive");
    (caps.categories || []).forEach((cat) => addCategory(cat.id, cat.name, CATEGORY_ICONS[cat.id] || "package"));
    const hint = $("toolboxModeHint"); if (hint) hint.textContent = "当前模式：" + modeLabel((caps && caps.mode) || "standard");
  }
  function selectCategory(id) {
    if (id === "settings_hub") {
      if (window.__ssaApp && window.__ssaApp.openSettings) window.__ssaApp.openSettings();
      return;
    }
    if (id !== "home" && !(caps && (caps.categories || []).some((cat) => cat.id === id))) return;
    activeZone = id;
    renderSidebar();
    showActiveView();
  }
  function showActiveView() {
    const home = $("homeView"), zone = $("zoneView");
    if (!home || !zone) return;
    if (activeZone === "home") {
      home.hidden = false; zone.hidden = true;
      const grid = $("zoneToolGrid"); if (grid) grid.replaceChildren();
      const title = $("zoneTitle"); if (title) title.textContent = "";
      const hint = $("zoneHint"); if (hint) hint.textContent = "";
      return;
    }
    home.hidden = true; zone.hidden = false;
    renderZonePage();
  }
  function makeToolCard(tool) {
    const card = el("button", "tool-card"); card.type = "button"; card.dataset.toolId = tool.id;
    card.appendChild(icon(iconForTool(tool)));
    const text = el("span", "tool-card-text");
    text.appendChild(el("span", "tool-card-name", tool.name || ""));
    const description = tool.description || (tool.kind === "user_tool" ? (tool.risk_note || "用户自加工具；仅专家模式显式运行并确认风险，由用户自担责任。") : "");
    text.appendChild(el("span", "tool-card-desc", description));
    card.appendChild(text);
    card.addEventListener("click", () => {
      if (tool.id === "__add_user_tool") beginToolDialog(tool); else openTool(tool.id);
    });
    return card;
  }
  function renderZonePage() {
    const grid = $("zoneToolGrid"), title = $("zoneTitle"), hint = $("zoneHint"); if (!grid || !caps) return;
    const category = (caps.categories || []).find((cat) => cat.id === activeZone);
    if (!category) { activeZone = "home"; renderSidebar(); showActiveView(); return; }
    if (title) title.textContent = category.name;
    if (hint) hint.textContent = activeZone === "expert_user" ? "专家扩展 / 用户工具仅专家模式可见；点击图标卡片打开独立小窗，用户自加工具由用户自备并自担责任。" : "点击工具图标卡片打开独立小窗；基础参数默认可用，高级选项在小窗高级区按模式解锁。";
    grid.replaceChildren();
    if (activeZone === "expert_user") {
      grid.appendChild(makeToolCard({ id: "__add_user_tool", kind: "user_tool_form", name: "添加用户工具…", description: "保存本机已安装/已授权的 exe 或脚本；不自动下载、不自动执行。", category: "expert_user" }));
    }
    (caps.tools || []).filter((tool) => tool.category === activeZone).forEach((tool) => grid.appendChild(makeToolCard(tool)));
  }

  function openTool(toolId) {
    const tool = currentTool(toolId);
    if (!tool) { toast("工具未加载，请稍后重试", true); return; }
    if (tool.category === "expert_user" && !(caps && caps.expert_mode_enabled)) return;
    if (tool.kind === "settings") {
      if (window.__ssaApp && window.__ssaApp.openSettings) window.__ssaApp.openSettings();
      return;
    }
    activeTool = tool;
    const isArchiveWindow = tool.kind === "archive" && tool.engine !== "external" && tool.engine !== "browser";
    if (isArchiveWindow) {
      try { window.__ssaApp.openNewTask(tool); } catch (_e) { toast("打开归档窗口失败", true); activeTool = null; }
      return;
    }
    beginToolDialog(tool);
  }
  function beginToolDialog(tool) {
    activeTool = tool;
    renderToolDialog(tool);
    const dlg = $("toolDialog");
    if (dlg && !dlg.open) dlg.showModal();
  }
  function openToolDialog() { const dlg = $("toolDialog"); if (dlg && !dlg.open) dlg.showModal(); }
  function closeToolDialog() { const dlg = $("toolDialog"); if (dlg && dlg.open) dlg.close(); activeTool = null; }

  function renderToolDialog(tool) {
    const title = $("toolDialogTitle"), body = $("toolDialogBody"); if (!title || !body) return;
    title.replaceChildren(icon(iconForTool(tool)), document.createTextNode(tool.name || ""));
    body.replaceChildren();
    if (tool.description) body.appendChild(el("p", "hint", tool.description));
    if (tool.kind === "file_download") renderFileDownload(body, tool);
    else if (tool.kind === "hash_verify") renderHashVerify(body, tool);
    else if (tool.kind === "user_tool_form") renderUserToolForm(body);
    else if (tool.kind === "user_tool") renderUserTool(body, tool);
    else if (tool.kind === "archive" && (tool.engine === "external" || tool.engine === "browser")) renderExternalTool(body, tool);
    else body.appendChild(el("p", "hint", "此工具暂无独立小窗口。"));
  }

  function field(labelText, input) {
    const label = el("label", "field"); label.appendChild(el("span", "", labelText)); label.appendChild(input); return label;
  }

  /* ------------------------------------------------------------ 同源文件资源获取 */
  function renderFileDownload(body, tool) {
    body.appendChild(el("p", "hint", "只允许同一来源主机（同源）直链；外域不下载；输出到独立目录的 files/ 或 downloads/，生成 manifest.json 与 checksums.sha256。只下载不执行。此工具为同步调用，不持久化、不占任务队列/断点缓存。"));
    const urls = document.createElement("textarea"); urls.id = "toolDownloadUrls"; urls.rows = 4; urls.placeholder = "每行一个同源文件 URL（zip/7z/rar/iso/pdf/msi/exe/tar/gz/apk 等）";
    body.appendChild(field("文件 URL（每行一个，仅同源）", urls));
    const grid = el("div", "tool-grid");
    const folder = el("select"); folder.id = "toolDownloadFolder"; ["files", "downloads"].forEach((v) => { const o = document.createElement("option"); o.value = v; o.textContent = v; folder.appendChild(o); });
    const name = el("input"); name.type = "text"; name.id = "toolDownloadName"; name.placeholder = "任务名（可空）"; name.autocomplete = "off";
    const out = el("input"); out.type = "text"; out.id = "toolDownloadOut"; out.value = caps.default_output_dir || ""; out.placeholder = "输出目录"; out.autocomplete = "off";
    grid.appendChild(field("保存到子目录", folder)); grid.appendChild(field("任务名", name));
    body.appendChild(grid); body.appendChild(field("输出目录", out));
    const actions = el("div", "tool-actions");
    const go = el("button", "btn primary", "开始同源文件下载"); go.type = "button"; go.id = "toolDownloadStart";
    actions.appendChild(go); body.appendChild(actions);
    const result = document.createElement("pre"); result.className = "tool-result"; result.id = "toolDownloadResult"; result.hidden = true; body.appendChild(result);
    go.addEventListener("click", async () => {
      go.disabled = true; result.hidden = false; result.textContent = "下载中（同源，只下载不执行）...";
      try {
        const r = await window.pywebview.api.toolbox_download({ urls: urls.value, folder: folder.value, name: name.value.trim(), output_dir: out.value.trim() });
        result.textContent = JSON.stringify(r, null, 2);
        toast(r && r.ok ? "同源文件下载完成" : "下载未完成，请查看结果", !(r && r.ok));
      } catch (e) { result.textContent = String(e); toast("下载调用失败", true); }
      go.disabled = false;
    });
  }

  /* ------------------------------------------------------------ 哈希 / 清单校验（复用现有 API） */
  function renderHashVerify(body, tool) {
    body.appendChild(el("p", "hint", "选择主任务列表中已归档的任务，输入期望的 SHA-256（64 位十六进制）做本地指纹校验；复用现有 verify_task_hash 与任务详情校验能力。"));
    const tasks = (window.__ssaApp && window.__ssaApp.state && window.__ssaApp.state.tasks ? window.__ssaApp.state.tasks : []).filter((t) => t.status === "completed" || (t.sha256 && !["running", "paused", "queued"].includes(t.status)));
    const select = document.createElement("select"); select.id = "hashToolTask";
    if (!tasks.length) { const o = document.createElement("option"); o.value = ""; o.textContent = "— 暂无已完成/可校验任务 —"; select.appendChild(o); }
    tasks.forEach((t) => { const o = document.createElement("option"); o.value = t.id; o.textContent = (t.name || t.id) + (t.sha256 ? "" : "（哈希待计算）"); select.appendChild(o); });
    const expected = document.createElement("input"); expected.type = "text"; expected.id = "hashToolExpected"; expected.maxLength = 64; expected.spellcheck = false; expected.placeholder = "输入期望的 SHA-256（64 位十六进制）";
    const fillExpected = () => { const task = tasks.find((t) => t.id === select.value); if (task && task.expected_sha256) expected.value = task.expected_sha256; };
    select.addEventListener("change", fillExpected); fillExpected();
    body.appendChild(field("选择任务", select)); body.appendChild(field("期望的 SHA-256", expected));
    const actions = el("div", "tool-actions"); const verify = el("button", "btn primary", "校验哈希"); verify.type = "button"; verify.id = "hashToolVerify"; actions.appendChild(verify); body.appendChild(actions);
    const result = document.createElement("pre"); result.className = "tool-result"; result.id = "hashToolResult"; result.hidden = true; body.appendChild(result);
    verify.addEventListener("click", async () => {
      const taskId = select.value, value = expected.value.trim().toLowerCase();
      result.hidden = false;
      if (!taskId) { result.textContent = "暂无已完成/可校验任务；请先在主工作区完成归档。"; return; }
      if (!/^[0-9a-f]{64}$/.test(value)) { result.textContent = "请输入 64 位 SHA-256 十六进制值。"; return; }
      verify.disabled = true; result.textContent = "校验中...";
      try {
        const r = await window.pywebview.api.verify_task_hash(taskId, value);
        if (!r || !r.ok) result.textContent = "校验失败：" + ((r && r.error_code) || "unknown_error");
        else if (r.pending) result.textContent = "该任务文件哈希仍在计算，请稍后在任务详情查看结果。";
        else result.textContent = r.match ? "校验通过：SHA-256 一致。" : "校验未通过：SHA-256 不一致。";
        toast(r && r.ok && (r.match || r.pending) ? "哈希校验已返回结果" : "哈希校验未通过或失败", Boolean(r && r.ok && r.match === false));
        if (window.__ssaApp && window.__ssaApp.refresh) window.__ssaApp.refresh();
      } catch (e) { result.textContent = "校验失败：" + String(e); }
      verify.disabled = false;
    });
  }

  /* ------------------------------------------------------------ 外部工具（基础路径可填；执行在高级区） */
  function renderExternalTool(body, tool) {
    const st = caps.current_settings || {};
    const isBrowser = tool.engine === "browser";
    const pathInput = document.createElement("input"); pathInput.type = "text"; pathInput.id = "toolExternalPath"; pathInput.autocomplete = "off";
    pathInput.value = isBrowser ? (st.browser_path || "") : (st.external_engine_path || "");
    pathInput.placeholder = isBrowser ? "Edge/Chrome 可执行文件绝对路径" : "wget / HTTrack 可执行文件绝对路径";
    body.appendChild(field(isBrowser ? "浏览器可执行文件路径（基础配置）" : "外部引擎可执行文件路径（基础配置）", pathInput));
    const actions = el("div", "tool-actions");
    const save = el("button", "btn", "保存基础路径（不执行）"); save.type = "button"; save.id = "toolExternalSave"; actions.appendChild(save); body.appendChild(actions);
    body.appendChild(el("p", "hint", "外部工具由用户自行安装/授权，本软件不捆绑、不自动下载；基础路径可先在标准模式填写保存。"));
    const status = el("p", "hint"); status.id = "toolExternalStatus"; body.appendChild(status);
    const adv = el("div", "tool-advanced"); adv.id = "toolExternalAdvanced";
    const head = el("div", "tool-advanced-head"); head.appendChild(el("strong", "", "高级选项"));
    const lockHint = el("p", "hint locked", LOCK_HINT); lockHint.id = "toolExternalLockHint"; head.appendChild(lockHint); adv.appendChild(head);
    const advBody = el("div", "tool-advanced-body");
    const run = el("button", "btn primary", "打开归档任务并执行此工具"); run.type = "button"; run.id = "toolExternalRun"; advBody.appendChild(run);
    const runHint = el("p", "hint"); runHint.id = "toolExternalRunHint"; advBody.appendChild(runHint); adv.appendChild(advBody); body.appendChild(adv);
    syncExternalDialog(tool);
    save.addEventListener("click", async () => {
      const patch = isBrowser ? { browser_path: pathInput.value.trim() } : { external_engine_path: pathInput.value.trim() };
      save.disabled = true;
      try { const r = await window.pywebview.api.save_settings(patch); toast(r && r.ok ? "基础路径已保存" : "保存失败", !(r && r.ok)); if (r && r.ok) await refresh(); } catch (_e) { toast("保存失败", true); }
      save.disabled = false;
    });
    run.addEventListener("click", async () => {
      const fresh = currentTool(tool.id) || tool;
      if (optionLocked(fresh, "execute")) { toast(LOCK_HINT, true); return; }
      if (fresh.available === false) { toast(fresh.missing_hint || "请先填写并保存外部工具路径", true); return; }
      const patch = { crawl_engine: fresh.engine }; if (fresh.external_engine) patch.external_engine = fresh.external_engine;
      run.disabled = true;
      try {
        const r = await window.pywebview.api.save_settings(patch);
        if (!r || !r.ok) { toast("切换外部引擎失败", true); return; }
        await refresh();
        closeToolDialog();
        if (window.__ssaApp && window.__ssaApp.openNewTask) window.__ssaApp.openNewTask();
        toast("已选中外部引擎，请在归档窗口扫描并执行");
      } catch (_e) { toast("切换外部引擎失败", true); }
      run.disabled = false;
    });
  }
  function syncExternalDialog(tool) {
    const current = currentTool(tool.id) || tool;
    const locked = optionLocked(current, "execute");
    const run = $("toolExternalRun"), lockHint = $("toolExternalLockHint"), status = $("toolExternalStatus"), runHint = $("toolExternalRunHint");
    if (run) run.disabled = locked || current.available === false;
    if (lockHint) { lockHint.hidden = !locked; lockHint.textContent = LOCK_HINT; }
    if (status) status.textContent = locked ? "当前为" + modeLabel(caps.mode) + "模式；基础路径可填写保存，外部执行需在设置开启满血/专家模式后解锁。" : (current.available === false ? (current.missing_hint || "请先填写并保存外部工具路径。") : "满血已解锁：可保存路径并打开归档窗口执行。");
    if (runHint) runHint.textContent = locked ? "执行按钮已锁定；解锁后才会启用。" : (current.available === false ? "路径未配置/未检测到，请先填写并保存基础路径。" : "将在网页归档小窗口中扫描、确认并执行；本软件不自动下载外部工具。");
  }

  /* ------------------------------------------------------------ 专家用户工具（仅专家显示） */
  function renderUserToolForm(body) {
    body.appendChild(el("p", "hint", "专家扩展：仅专家模式显示。填写本机已安装/已授权的 exe 或脚本路径和参数模板（支持 {input}/{output}）；保存不会执行，运行必须单独点击并确认风险。不自动下载任何未知工具。"));
    const name = document.createElement("input"); name.type = "text"; name.id = "userToolName"; name.autocomplete = "off";
    const exe = document.createElement("input"); exe.type = "text"; exe.id = "userToolExe"; exe.autocomplete = "off"; exe.placeholder = "绝对路径，例如 D:\\tools\\mytool.exe";
    const args = document.createElement("input"); args.type = "text"; args.id = "userToolArgs"; args.autocomplete = "off"; args.placeholder = "空格分隔，可用 {input} {output}";
    const input = document.createElement("input"); input.type = "text"; input.id = "userToolInput"; input.autocomplete = "off";
    const output = document.createElement("input"); output.type = "text"; output.id = "userToolOutput"; output.autocomplete = "off"; output.value = caps.default_output_dir || "";
    body.appendChild(field("工具名称", name)); body.appendChild(field("本地 exe/脚本绝对路径", exe)); body.appendChild(field("参数模板（空格分隔，可用 {input} {output}）", args));
    body.appendChild(field("输入路径/URL", input)); body.appendChild(field("输出目录", output));
    const actions = el("div", "tool-actions"); const save = el("button", "btn primary", "保存为用户工具（不执行）"); save.type = "button"; save.id = "userToolSave"; actions.appendChild(save); body.appendChild(actions);
    const result = el("pre", "tool-result"); result.id = "userToolFormResult"; result.hidden = true; body.appendChild(result);
    save.addEventListener("click", async () => {
      save.disabled = true; result.hidden = false; result.textContent = "保存中...";
      try {
        const r = await window.pywebview.api.toolbox_save_user_tool({ name: name.value.trim(), executable: exe.value.trim(), args_template: args.value.trim(), input_path: input.value.trim(), output_path: output.value.trim() });
        if (r && r.ok) { toast("用户工具已保存（未执行）"); result.textContent = "已保存：" + ((r.tool && r.tool.name) || name.value.trim()); await refresh(); closeToolDialog(); }
        else { result.textContent = "保存失败：" + ((r && r.error_code) || "invalid_input"); toast("保存失败", true); }
      } catch (e) { result.textContent = String(e); toast("保存失败", true); }
      save.disabled = false;
    });
  }
  function renderUserTool(body, tool) {
    if (tool.description) body.appendChild(el("p", "hint", tool.description));
    body.appendChild(el("p", "hint", tool.risk_note || "用户自行提供/安装/授权的外部工具；作者不提供、不背书、不默认分发；仅专家模式显式调用；不自动联网下载、不静默运行。使用后果与法律责任由用户自担。"));
    const input = document.createElement("input"); input.type = "text"; input.id = "userToolRunInput"; input.autocomplete = "off"; input.placeholder = "输入路径/URL（传给 {input}）";
    const out = document.createElement("input"); out.type = "text"; out.id = "userToolRunOut"; out.autocomplete = "off"; out.value = caps.default_output_dir || "";
    body.appendChild(field("输入（传给 {input}）", input)); body.appendChild(field("输出目录", out));
    const confirm = el("label", "check-row"); const cb = document.createElement("input"); cb.type = "checkbox"; cb.id = "userToolRunConfirm"; confirm.appendChild(cb); confirm.appendChild(el("span", "", "我已确认风险，显式调用此用户提供工具")); body.appendChild(confirm);
    const actions = el("div", "tool-actions"); const run = el("button", "btn primary", "显式运行此用户工具"); run.type = "button"; run.id = "userToolRunStart"; actions.appendChild(run); body.appendChild(actions);
    const result = el("pre", "tool-result"); result.id = "userToolRunResult"; result.hidden = true; body.appendChild(result);
    run.addEventListener("click", async () => {
      run.disabled = true; result.hidden = false; result.textContent = "运行中...";
      try {
        const r = await window.pywebview.api.toolbox_run_user_tool({ id: tool.id, input: input.value, output_dir: out.value.trim(), confirm_risk: cb.checked });
        result.textContent = JSON.stringify(r, null, 2);
        toast(r && r.ok ? "用户工具执行完成" : "用户工具执行未成功", !(r && r.ok));
      } catch (e) { result.textContent = String(e); toast("用户工具调用失败", true); }
      run.disabled = false;
    });
  }

  function bootToolbox() {
    if (booted || !window.pywebview || !window.pywebview.api || !$("toolboxNav")) return;
    booted = true;
    refresh();
    window.addEventListener("focus", refresh);
    window.addEventListener("ssa-settings-changed", () => { refresh(); });
    const toolDlg = $("toolDialog"); if (toolDlg) toolDlg.addEventListener("close", () => { activeTool = null; });
    const newTask = $("newTaskModal"); if (newTask) newTask.addEventListener("close", () => { if (activeTool && activeTool.kind === "archive") activeTool = null; });
    setInterval(() => {
      const focus = document.activeElement;
      const editing = focus && focus.closest && focus.closest("#toolDialog, #newTaskModal, #settingsModal, #confirmModal, #expertConfirmModal");
      if (!editing) refresh();
    }, 3000);
  }
  window.__ssaToolbox = { refresh, optionLocks, get caps() { return caps; }, get activeZone() { return activeZone; } };
  window.addEventListener("pywebviewready", bootToolbox); document.addEventListener("pywebviewready", bootToolbox); setInterval(bootToolbox, 300);
})();
