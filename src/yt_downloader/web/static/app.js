const state = { source: null };
const $ = (id) => document.getElementById(id);

function fmtDuration(sec) {
  if (!sec || sec <= 0) return "Short";
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function fmtViews(n) {
  if (!n) return "0";
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
  return String(n);
}

function fmtBytes(bytes) {
  if (!bytes) return "0.0 MB";
  const units = ["B", "KB", "MB", "GB"];
  let idx = 0, val = bytes;
  while (val >= 1024 && idx < units.length - 1) { val /= 1024; idx++; }
  return `${val.toFixed(1)} ${units[idx]}`;
}

async function parseUrl() {
  const url = $("urlInput").value.trim();
  const errEl = $("parseError");
  errEl.classList.add("hidden");
  if (!url) return;

  $("parseBtn").disabled = true;
  $("parseBtn").textContent = "解析中...";
  try {
    const topVal = $("topInput").value.trim();
    const res = await fetch("/api/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        tab: $("tabSelect").value,
        sort_by: $("sortSelect").value,
        top: topVal ? Number(topVal) : null,
        proxy: $("proxyInput").value.trim(),
        cookies_from_browser: $("browserCookieSelect").value,
        cookies_file: $("cookiesFileInput").value.trim(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "解析失败");
    state.source = data;
    renderSource(data);
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  } finally {
    $("parseBtn").disabled = false;
    $("parseBtn").textContent = "解析链接";
  }
}

function renderSource(src) {
  $("sourceCard").classList.remove("hidden");
  $("srcTitle").textContent = src.title;
  $("srcMeta").textContent = `类型: ${src.kind} · 共 ${src.total} 个视频 (已按当前排序规则排列)`;

  const listEl = $("itemList");
  listEl.innerHTML = "";
  for (const it of src.items) {
    const row = document.createElement("label");
    row.className = "item-row";
    row.innerHTML = `
      <input type="checkbox" class="item-check" data-index="${it.index}" checked />
      <span class="item-idx">${String(it.index).padStart(2, "0")}</span>
      <span class="item-tag ${it.kind === "short" ? "short" : ""}">${it.kind === "short" ? "Short" : "Video"}</span>
      <span class="item-title" title="${it.title}">${it.title}</span>
      <span class="item-views">${fmtViews(it.view_count)} 次</span>
      <span class="item-dur">${fmtDuration(it.duration)}</span>
    `;
    listEl.appendChild(row);
  }
}

function selectTop(n) {
  document.querySelectorAll(".item-check").forEach((el) => {
    el.checked = Number(el.dataset.index) <= n;
  });
}

async function startDownload() {
  if (!state.source) return;
  const checked = new Set(Array.from(document.querySelectorAll(".item-check:checked")).map((el) => Number(el.dataset.index)));
  const items = state.source.items.filter((it) => checked.has(it.index));
  if (!items.length) { alert("请至少勾选一个视频"); return; }

  const res = await fetch("/api/downloads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source_url: state.source.source_url,
      source_title: state.source.title,
      source_kind: state.source.kind,
      source_total: state.source.total,
      items,
      output_dir: $("outputDirInput").value.trim() || "./downloads",
      quality: $("qualitySelect").value,
      fmt: $("formatSelect").value,
      subs: $("subsSelect").value,
      concurrency: Number($("concurrencySelect").value),
      subfolder: $("subfolderCheck").checked,
      overwrite: $("overwriteCheck").checked,
      proxy: $("proxyInput").value.trim(),
      cookies_from_browser: $("browserCookieSelect").value,
      cookies_file: $("cookiesFileInput").value.trim(),
    }),
  });
  if (!res.ok) { const err = await res.json(); alert(err.detail || "创建任务失败"); return; }
  await refreshTasks();
}

async function refreshTasks() {
  try {
    const res = await fetch("/api/downloads");
    const data = await res.json();
    const tasks = data.tasks || [];
    let doneCnt = 0, totalSpeed = 0, totalBytes = 0;
    for (const t of tasks) {
      if (t.stage === "done" || t.stage === "skipped") doneCnt++;
      if (t.stage === "downloading") totalSpeed += t.speed_bps || 0;
      totalBytes += t.downloaded_bytes || 0;
    }
    $("statTotal").textContent = String(tasks.length);
    $("statDone").textContent = String(doneCnt);
    $("statSpeed").textContent = `${(totalSpeed / (1024 * 1024)).toFixed(1)} MB/s`;
    $("statBytes").textContent = fmtBytes(totalBytes);

    const listEl = $("taskList");
    if (!tasks.length) { listEl.innerHTML = '<p class="empty-hint">暂无下载任务</p>'; return; }
    const labels = { queued: "排队中", fetching: "解析流", downloading: "下载中", muxing: "FFmpeg 混流", done: "已完成", skipped: "已跳过", failed: "失败", cancelled: "已取消" };
    listEl.innerHTML = "";
    for (const t of tasks) {
      const card = document.createElement("div");
      card.className = "task-card";
      const pct = Math.min(100, Math.max(0, t.percent || 0)).toFixed(1);
      const active = !["done", "skipped", "failed", "cancelled"].includes(t.stage);
      const spd = t.speed_bps && active ? ` · ${(t.speed_bps / (1024 * 1024)).toFixed(2)} MB/s` : "";
      const sz = t.total_bytes ? ` (${fmtBytes(t.downloaded_bytes)} / ${fmtBytes(t.total_bytes)})` : "";
      const locate = (t.stage === "done" || t.stage === "skipped") && t.output_path;
      card.innerHTML = `
        <div class="task-top">
          <div>
            <div class="task-title">${String(t.item_index).padStart(2, "0")}. ${t.title}</div>
            <div class="task-meta">${labels[t.stage] || t.stage} · ${pct}%${sz}${spd}${t.quality_label ? " · " + t.quality_label : ""}${t.subtitles_note ? " · " + t.subtitles_note : ""}${t.error ? " · " + t.error : ""}</div>
          </div>
          <div style="display:flex;gap:8px;">
            ${locate ? `<button class="btn btn-ghost btn-sm" data-locate="${t.task_id}">定位文件</button>` : ""}
            ${active ? `<button class="btn btn-ghost btn-sm" data-cancel="${t.task_id}">取消</button>` : ""}
          </div>
        </div>
        <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
      `;
      const cBtn = card.querySelector("[data-cancel]");
      if (cBtn) cBtn.addEventListener("click", async () => { await fetch(`/api/downloads/${t.task_id}/cancel`, { method: "POST" }); await refreshTasks(); });
      const lBtn = card.querySelector("[data-locate]");
      if (lBtn) lBtn.addEventListener("click", async () => { await fetch("/api/system/open-folder", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: t.output_path, select_file: true }) }); });
      listEl.appendChild(card);
    }
  } catch (err) { console.error(err); }
}

$("parseBtn").addEventListener("click", parseUrl);
$("urlInput").addEventListener("keydown", (e) => { if (e.key === "Enter") parseUrl(); });
$("selectAllBtn").addEventListener("click", () => document.querySelectorAll(".item-check").forEach((el) => (el.checked = true)));
$("deselectAllBtn").addEventListener("click", () => document.querySelectorAll(".item-check").forEach((el) => (el.checked = false)));
$("selectTop10Btn").addEventListener("click", () => selectTop(10));
$("selectTop20Btn").addEventListener("click", () => selectTop(20));
$("pickFolderBtn").addEventListener("click", async () => { const r = await fetch("/api/system/pick-folder", { method: "POST" }); const d = await r.json(); if (d.path) $("outputDirInput").value = d.path; });
$("openFolderBtn").addEventListener("click", async () => { await fetch("/api/system/open-folder", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: $("outputDirInput").value.trim() || "./downloads", select_file: false }) }); });
$("downloadBtn").addEventListener("click", startDownload);
$("clearFinishedBtn").addEventListener("click", async () => { await fetch("/api/downloads/finished", { method: "DELETE" }); await refreshTasks(); });
refreshTasks();
setInterval(refreshTasks, 700);
