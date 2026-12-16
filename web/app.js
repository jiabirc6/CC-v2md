const urlInput = document.getElementById("urlInput");
const submitForm = document.getElementById("submitForm");
const submitBtn = document.getElementById("submitBtn");
const formError = document.getElementById("formError");
const progressCard = document.getElementById("progressCard");
const progressStatus = document.getElementById("progressStatus");
const progressStage = document.getElementById("progressStage");
const progressBar = document.getElementById("progressBar");
const resultCard = document.getElementById("resultCard");
const resultTitle = document.getElementById("resultTitle");
const resultMeta = document.getElementById("resultMeta");
const markdownPreview = document.getElementById("markdownPreview");
const markdownSource = document.getElementById("markdownSource");
const toggleViewBtn = document.getElementById("toggleViewBtn");
const copyBtn = document.getElementById("copyBtn");
const downloadBtn = document.getElementById("downloadBtn");
const exportBtn = document.getElementById("exportBtn");
const resummarizeBtn = document.getElementById("resummarizeBtn");
const historyList = document.getElementById("historyList");
const refreshHistoryBtn = document.getElementById("refreshHistoryBtn");
const healthBadge = document.getElementById("healthBadge");

let currentTask = null;
let showingSource = false;
let canExport = false;

const STAGE_WIDTH = {
  pending: "15%",
  extracting: "35%",
  transcribing: "65%",
  summarizing: "85%",
  completed: "100%",
  partial: "100%",
  failed: "100%",
};

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    canExport = Boolean(data.export_dir);
    healthBadge.textContent = data.ffmpeg ? "环境就绪" : "缺少 ffmpeg";
    healthBadge.className = data.ffmpeg ? "text-xs text-emerald-400" : "text-xs text-amber-400";
  } catch {
    healthBadge.textContent = "后端离线";
  }
}

async function loadHistory() {
  const res = await fetch("/api/tasks");
  const items = await res.json();
  historyList.innerHTML = items.length
    ? ""
    : '<p class="text-xs text-slate-500">暂无记录</p>';

  for (const item of items) {
    const row = document.createElement("div");
    row.className = "p-2.5 rounded-lg bg-slate-950 border border-slate-800 hover:border-slate-700 cursor-pointer flex items-center justify-between gap-2";

    const info = document.createElement("div");
    info.className = "min-w-0 flex-1";
    const titleEl = document.createElement("div");
    titleEl.className = "text-xs font-medium text-slate-200 truncate";
    titleEl.textContent = item.title || item.url;
    const metaEl = document.createElement("div");
    metaEl.className = "text-[11px] text-slate-500 mt-0.5";
    metaEl.textContent = `${item.platform} · ${item.status}`;
    info.append(titleEl, metaEl);
    info.onclick = () => openTask(item.id);

    const delBtn = document.createElement("button");
    delBtn.className = "text-xs text-slate-500 hover:text-rose-400 px-1";
    delBtn.title = "删除";
    delBtn.textContent = "✕";
    delBtn.onclick = async (e) => {
      e.stopPropagation();
      await fetch(`/api/tasks/${item.id}`, { method: "DELETE" });
      loadHistory();
    };

    row.append(info, delBtn);
    historyList.appendChild(row);
  }
}

async function openTask(taskId) {
  const res = await fetch(`/api/tasks/${taskId}`);
  if (!res.ok) return;
  const task = await res.json();
  renderTask(task);
}

function renderTask(task) {
  currentTask = task;
  if (!task.markdown) {
    resultCard.classList.add("hidden");
    if (task.status === "failed" && task.error_message) {
      formError.textContent = `任务失败：${task.error_message}`;
    }
    return;
  }
  resultCard.classList.remove("hidden");
  resultTitle.textContent = task.title || "未命名视频";
  resultMeta.textContent = `${task.author || "未知作者"} · ${task.platform} · ${task.status}`;
  markdownSource.textContent = task.markdown;
  markdownPreview.innerHTML = marked.parse(task.markdown);
  exportBtn.classList.toggle("hidden", !canExport);
  resummarizeBtn.classList.toggle("hidden", task.status !== "partial");
}

function listenTask(taskId) {
  progressCard.classList.remove("hidden");
  progressBar.className = "h-full bg-indigo-500 transition-all duration-300";
  const es = new EventSource(`/api/tasks/${taskId}/events`);
  es.onmessage = async (event) => {
    const data = JSON.parse(event.data);
    progressStatus.textContent = data.status;
    progressStage.textContent = data.message;
    progressBar.style.width = STAGE_WIDTH[data.status] || "50%";
    if (data.status === "failed") {
      progressBar.className = "h-full bg-rose-500 transition-all duration-300";
    }
    if (data.done) {
      es.close();
      submitBtn.disabled = false;
      await openTask(taskId);
      await loadHistory();
    }
  };
  es.onerror = () => {
    es.close();
    submitBtn.disabled = false;
  };
}

submitForm.onsubmit = async (e) => {
  e.preventDefault();
  formError.textContent = "";
  const input = urlInput.value.trim();
  if (!input) {
    formError.textContent = "请输入视频链接或分享口令";
    return;
  }
  submitBtn.disabled = true;
  try {
    const res = await fetch("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input }),
    });
    const data = await res.json();
    if (!res.ok) {
      formError.textContent = data.detail || "提交失败";
      submitBtn.disabled = false;
      return;
    }
    urlInput.value = "";
    listenTask(data.id);
    loadHistory();
  } catch {
    formError.textContent = "网络请求失败";
    submitBtn.disabled = false;
  }
};

toggleViewBtn.onclick = () => {
  showingSource = !showingSource;
  markdownPreview.classList.toggle("hidden", showingSource);
  markdownSource.classList.toggle("hidden", !showingSource);
  toggleViewBtn.textContent = showingSource ? "查看渲染" : "查看源码";
};

copyBtn.onclick = async () => {
  if (!currentTask?.markdown) return;
  await navigator.clipboard.writeText(currentTask.markdown);
  copyBtn.textContent = "已复制";
  setTimeout(() => (copyBtn.textContent = "复制 MD"), 1500);
};

downloadBtn.onclick = () => {
  if (!currentTask?.markdown) return;
  const blob = new Blob([currentTask.markdown], { type: "text/markdown;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${currentTask.title || currentTask.id}.md`;
  a.click();
};

exportBtn.onclick = async () => {
  if (!currentTask) return;
  const res = await fetch(`/api/tasks/${currentTask.id}/export`, { method: "POST" });
  const data = await res.json();
  alert(res.ok ? `已导出至：${data.exported_path}` : data.detail);
};

resummarizeBtn.onclick = async () => {
  if (!currentTask) return;
  resummarizeBtn.disabled = true;
  const res = await fetch(`/api/tasks/${currentTask.id}/resummarize`, { method: "POST" });
  resummarizeBtn.disabled = false;
  if (res.ok) {
    renderTask(await res.json());
    loadHistory();
  }
};

refreshHistoryBtn.onclick = loadHistory;
checkHealth();
loadHistory();
