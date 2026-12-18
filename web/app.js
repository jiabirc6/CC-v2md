import { mountLandscape } from "/static/plum-engine.js";

const htmlEl = document.documentElement;
const plumCanvas = document.getElementById("plumCanvas");
const sealBreezeBtn = document.getElementById("sealBreezeBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const authGate = document.getElementById("authGate");
const authForm = document.getElementById("authForm");
const authPasswordInput = document.getElementById("authPasswordInput");
const authError = document.getElementById("authError");
const mainWorkspace = document.getElementById("mainWorkspace");

const urlInput = document.getElementById("urlInput");
const pasteBtn = document.getElementById("pasteBtn");
const submitForm = document.getElementById("submitForm");
const submitBtn = document.getElementById("submitBtn");
const videoOnlyBtn = document.getElementById("videoOnlyBtn");
const formError = document.getElementById("formError");
const styleGroup = document.getElementById("styleGroup");

const progressCard = document.getElementById("progressCard");
const progressStage = document.getElementById("progressStage");
const progressTimer = document.getElementById("progressTimer");
const progressBar = document.getElementById("progressBar");
const stepIndicators = document.getElementById("stepIndicators");

const videoPreviewCard = document.getElementById("videoPreviewCard");
const videoPlatformBadge = document.getElementById("videoPlatformBadge");
const videoCardTitle = document.getElementById("videoCardTitle");
const videoCardMeta = document.getElementById("videoCardMeta");
const videoQualitySelect = document.getElementById("videoQualitySelect");
const loadVideoBtn = document.getElementById("loadVideoBtn");
const downloadVideoBtn = document.getElementById("downloadVideoBtn");
const transcribeFromVideoBtn = document.getElementById("transcribeFromVideoBtn");
const videoError = document.getElementById("videoError");
const videoPlayerWrap = document.getElementById("videoPlayerWrap");
const videoPlayer = document.getElementById("videoPlayer");

const resultCard = document.getElementById("resultCard");
const resultTitle = document.getElementById("resultTitle");
const resultBadges = document.getElementById("resultBadges");
const markdownPreview = document.getElementById("markdownPreview");
const markdownSource = document.getElementById("markdownSource");
const toggleViewBtn = document.getElementById("toggleViewBtn");
const copyBtn = document.getElementById("copyBtn");
const downloadBtn = document.getElementById("downloadBtn");
const exportBtn = document.getElementById("exportBtn");
const resummarizeStyle = document.getElementById("resummarizeStyle");
const resummarizeBtn = document.getElementById("resummarizeBtn");

const historyList = document.getElementById("historyList");
const historySearch = document.getElementById("historySearch");
const platformFilters = document.getElementById("platformFilters");
const refreshHistoryBtn = document.getElementById("refreshHistoryBtn");
const healthBadge = document.getElementById("healthBadge");

let plumInstance = null;
let currentTask = null;
let selectedStyle = "standard";
let activePlatformFilter = "all";
let allHistoryItems = [];
let showingSource = false;
let canExport = false;
let timerInterval = null;
let timerStart = 0;
let videoPlatforms = new Set(["douyin", "x"]);
let defaultVideoQuality = "720p";
let videoExpanded = false;
let videoLoading = false;
let loadedVideoKey = "";

const STAGE_WIDTH = {
  pending: "15%",
  extracting: "30%",
  transcribing: "65%",
  summarizing: "88%",
  completed: "100%",
  partial: "100%",
  failed: "100%",
};

const PLATFORM_LABELS = {
  douyin: { label: "抖音", cls: "bg-rose-500/15 text-rose-600 dark:text-rose-400" },
  youtube: { label: "YouTube", cls: "bg-red-500/15 text-red-600 dark:text-red-400" },
  x: { label: "X", cls: "bg-sky-500/15 text-sky-600 dark:text-sky-400" },
  bilibili: { label: "B站", cls: "bg-pink-500/15 text-pink-600 dark:text-pink-400" },
  generic: { label: "网页", cls: "bg-stone-500/15 text-stone-600 dark:text-stone-400" },
};

function readDimBoxes() {
  const origin = plumCanvas.getBoundingClientRect();
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const boxes = [];
  for (const el of document.querySelectorAll("[data-ink-dim]")) {
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1 || r.bottom <= 0 || r.top >= vh || r.right <= 0 || r.left >= vw) {
      continue;
    }
    boxes.push({
      left: r.left - origin.left,
      top: r.top - origin.top,
      right: r.right - origin.left,
      bottom: r.bottom - origin.top,
    });
  }
  return boxes;
}

function initPlumBackground() {
  if (!plumCanvas) return;
  const isDark = htmlEl.classList.contains("dark");
  const isCoarse = window.matchMedia("(pointer: coarse), (max-width: 639px)").matches;
  plumInstance = mountLandscape(plumCanvas, {
    theme: isDark ? "dark" : "light",
    density: "medium",
    fps: 30,
    maxDpr: () => (isCoarse ? 1 : 2),
    getDimBoxes: readDimBoxes,
  });

  let raf = 0;
  const remeasure = () => {
    if (!raf) {
      raf = requestAnimationFrame(() => {
        raf = 0;
        plumInstance?.measure();
      });
    }
  };
  window.addEventListener("scroll", remeasure, { passive: true });
  window.addEventListener("resize", remeasure, { passive: true });
  if (typeof ResizeObserver !== "undefined" && document.body) {
    new ResizeObserver(remeasure).observe(document.body);
  }
}

function initTheme() {
  const saved = localStorage.getItem("cc_v2md_theme") || "light";
  htmlEl.classList.toggle("dark", saved === "dark");
  themeToggleBtn.textContent = saved === "dark" ? "☀️" : "🌙";
}

themeToggleBtn.onclick = () => {
  const isDark = !htmlEl.classList.contains("dark");
  htmlEl.classList.toggle("dark", isDark);
  localStorage.setItem("cc_v2md_theme", isDark ? "dark" : "light");
  themeToggleBtn.textContent = isDark ? "☀️" : "🌙";
  plumInstance?.setTheme(isDark, 420);
};

sealBreezeBtn.onclick = () => {
  const rect = sealBreezeBtn.getBoundingClientRect();
  plumInstance?.breeze({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }, 1.2);
};

styleGroup.querySelectorAll(".style-pill").forEach((btn) => {
  btn.onclick = () => {
    selectedStyle = btn.dataset.style;
    styleGroup.querySelectorAll(".style-pill").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
  };
});

platformFilters.querySelectorAll(".filter-pill").forEach((btn) => {
  btn.onclick = () => {
    activePlatformFilter = btn.dataset.platform;
    platformFilters.querySelectorAll(".filter-pill").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    renderHistoryList();
  };
});

historySearch.oninput = renderHistoryList;

function stripFrontmatterAndMetaLine(md) {
  let body = md.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n+/, "");
  body = body.replace(/^# .+\r?\n+/, "");
  body = body.replace(/^- \*\*作者\*\*:[\s\S]*?\r?\n- \*\*原链接\*\*:.*\r?\n+/, "");
  return body.trim();
}

function parseFrontmatter(md) {
  const m = md.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return {};
  const meta = {};
  for (const line of m[1].split(/\r?\n/)) {
    const idx = line.indexOf(":");
    if (idx > 0) {
      const k = line.slice(0, idx).trim();
      const v = line.slice(idx + 1).trim().replace(/^"|"$/g, "");
      meta[k] = v;
    }
  }
  return meta;
}

function startTimer() {
  stopTimer();
  timerStart = Date.now();
  progressTimer.textContent = "00:00";
  timerInterval = setInterval(() => {
    const secs = Math.floor((Date.now() - timerStart) / 1000);
    const m = String(Math.floor(secs / 60)).padStart(2, "0");
    const s = String(secs % 60).padStart(2, "0");
    progressTimer.textContent = `${m}:${s}`;
  }, 1000);
}

function stopTimer() {
  if (timerInterval) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
}

function updateStepIndicators(status, message) {
  const steps = Array.from(stepIndicators.querySelectorAll(".step-item"));
  const order = { extracting: 0, transcribing: 1, summarizing: 3, completed: 4, partial: 4, failed: -1 };
  let activeIdx = order[status] ?? 0;
  if (status === "transcribing" && message.includes("语音转写")) activeIdx = 2;
  steps.forEach((el, idx) => {
    el.classList.remove("active", "done");
    if (activeIdx >= 4 || idx < activeIdx) el.classList.add("done");
    else if (idx === activeIdx) el.classList.add("active");
  });
}

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    canExport = Boolean(data.export_dir);
    if (Array.isArray(data.video_platforms)) {
      videoPlatforms = new Set(data.video_platforms);
    }
    if (data.default_video_quality) {
      defaultVideoQuality = data.default_video_quality;
      videoQualitySelect.value = defaultVideoQuality;
    }
    healthBadge.textContent = data.ffmpeg ? "环境就绪" : "缺少 ffmpeg";
    healthBadge.className = data.ffmpeg
      ? "text-xs px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
      : "text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-400";

    if (data.auth_required && !data.authenticated) {
      authGate.classList.remove("hidden");
      mainWorkspace.classList.add("hidden");
      return false;
    }
    authGate.classList.add("hidden");
    mainWorkspace.classList.remove("hidden");
    return true;
  } catch {
    healthBadge.textContent = "后端离线";
    return false;
  }
}

authForm.onsubmit = async (e) => {
  e.preventDefault();
  authError.textContent = "";
  const password = authPasswordInput.value;
  const res = await fetch("/api/auth", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
  if (!res.ok) {
    authError.textContent = "口令错误，请重试";
    return;
  }
  authPasswordInput.value = "";
  await checkHealth();
  await loadHistory();
  checkUrlQueryParam();
};

async function loadHistory() {
  const res = await fetch("/api/tasks");
  if (!res.ok) return;
  allHistoryItems = await res.json();
  renderHistoryList();
  plumInstance?.measure();
}

function renderHistoryList() {
  const query = historySearch.value.trim().toLowerCase();
  const filtered = allHistoryItems.filter((item) => {
    if (activePlatformFilter !== "all" && item.platform !== activePlatformFilter) return false;
    if (!query) return true;
    return (
      (item.title || "").toLowerCase().includes(query) ||
      (item.url || "").toLowerCase().includes(query)
    );
  });

  historyList.innerHTML = filtered.length
    ? ""
    : '<p class="text-xs py-2 text-center" style="color: var(--muted-fg);">暂无匹配记录</p>';

  for (const item of filtered) {
    const row = document.createElement("div");
    row.className = "history-item cursor-pointer flex items-center justify-between gap-2";

    const info = document.createElement("div");
    info.className = "min-w-0 flex-1";
    const titleEl = document.createElement("div");
    titleEl.className = "text-xs font-medium truncate";
    titleEl.textContent = item.title || item.url;
    const metaEl = document.createElement("div");
    metaEl.className = "text-[11px] mt-0.5";
    metaEl.style.color = "var(--muted-fg)";
    const pLabel = PLATFORM_LABELS[item.platform]?.label || item.platform;
    const statusLabel = item.status === "video_only" ? "仅视频" : item.status;
    metaEl.textContent = `${pLabel} · ${statusLabel}`;
    info.append(titleEl, metaEl);
    info.onclick = () => openTask(item.id);

    const delBtn = document.createElement("button");
    delBtn.className = "text-xs px-1 hover:opacity-75";
    delBtn.style.color = "var(--muted-fg)";
    delBtn.title = "删除";
    delBtn.textContent = "✕";
    delBtn.onclick = async (e) => {
      e.stopPropagation();
      await fetch(`/api/tasks/${item.id}`, { method: "DELETE" });
      if (currentTask?.id === item.id) {
        currentTask = null;
        resetVideoPlayer();
        videoPreviewCard.classList.add("hidden");
        resultCard.classList.add("hidden");
      }
      loadHistory();
    };

    row.append(info, delBtn);
    historyList.appendChild(row);
  }
}

async function openTask(taskId) {
  const res = await fetch(`/api/tasks/${taskId}`);
  if (!res.ok) return;
  renderTask(await res.json());
}

function formatFileSize(bytes) {
  if (!bytes || bytes <= 0) return "";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function resetVideoPlayer() {
  videoExpanded = false;
  loadedVideoKey = "";
  videoPlayer.pause();
  videoPlayer.removeAttribute("src");
  videoPlayer.load();
  videoPlayerWrap.classList.add("hidden");
  loadVideoBtn.textContent = "▶ 加载视频";
  videoError.textContent = "";
}

function renderVideoCard(task) {
  if (!task || !videoPlatforms.has(task.platform)) {
    resetVideoPlayer();
    videoPreviewCard.classList.add("hidden");
    return;
  }

  const switchingTask = loadedVideoKey && !loadedVideoKey.startsWith(`${task.id}:`);
  if (switchingTask || !videoExpanded) {
    resetVideoPlayer();
  }

  videoPreviewCard.classList.remove("hidden");
  const pInfo = PLATFORM_LABELS[task.platform] || PLATFORM_LABELS.generic;
  videoPlatformBadge.textContent = pInfo.label;
  videoPlatformBadge.className = `px-2 py-0.5 rounded-full text-[11px] font-medium shrink-0 ${pInfo.cls}`;
  videoCardTitle.textContent = task.title || task.url;

  const preferredQuality = task.video_quality || defaultVideoQuality;
  if (preferredQuality === "720p" || preferredQuality === "1080p") {
    videoQualitySelect.value = preferredQuality;
  }

  const sizeText = formatFileSize(task.video_size);
  if (task.video_path && sizeText) {
    videoCardMeta.textContent = `已缓存 ${task.video_quality || defaultVideoQuality} · ${sizeText} · 点击即可播放或导出`;
  } else {
    videoCardMeta.textContent = "按需加载 · 点击「加载视频」在线观看或直接导出 MP4";
  }

  const canTranscribe = !task.markdown && task.status === "video_only";
  transcribeFromVideoBtn.classList.toggle("hidden", !canTranscribe);
  plumInstance?.measure();
}

async function prepareAndLoadVideo(autoExpand = true) {
  if (!currentTask || videoLoading) return null;
  const quality = videoQualitySelect.value || defaultVideoQuality;
  const key = `${currentTask.id}:${quality}`;

  if (autoExpand && videoExpanded && loadedVideoKey === key) {
    resetVideoPlayer();
    plumInstance?.measure();
    return null;
  }

  videoLoading = true;
  videoError.textContent = "";
  loadVideoBtn.disabled = true;
  downloadVideoBtn.disabled = true;
  loadVideoBtn.textContent = `加载 ${quality} 中...`;

  try {
    const res = await fetch(`/api/tasks/${currentTask.id}/video/prepare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quality }),
    });
    const data = await res.json();
    if (!res.ok) {
      videoError.textContent = data.detail || "视频加载失败";
      loadVideoBtn.textContent = videoExpanded ? "收起视频" : "▶ 加载视频";
      return null;
    }

    if (data.task) {
      currentTask = data.task;
      videoCardTitle.textContent = currentTask.title || currentTask.url;
      const sizeText = formatFileSize(data.size_bytes);
      videoCardMeta.textContent = `已缓存 ${data.quality}${sizeText ? ` · ${sizeText}` : ""} · 可在线播放或导出`;
      loadHistory();
    }

    if (autoExpand) {
      videoExpanded = true;
      loadedVideoKey = key;
      videoPlayer.src = `${data.stream_url}&t=${Date.now()}`;
      videoPlayerWrap.classList.remove("hidden");
      loadVideoBtn.textContent = "收起视频";
      plumInstance?.measure();
    } else {
      loadVideoBtn.textContent = videoExpanded ? "收起视频" : "▶ 加载视频";
    }
    return data;
  } catch {
    videoError.textContent = "网络请求失败，请重试";
    loadVideoBtn.textContent = videoExpanded ? "收起视频" : "▶ 加载视频";
    return null;
  } finally {
    videoLoading = false;
    loadVideoBtn.disabled = false;
    downloadVideoBtn.disabled = false;
  }
}

function renderTask(task) {
  currentTask = task;
  renderVideoCard(task);
  if (!task.markdown) {
    resultCard.classList.add("hidden");
    if (task.status === "failed" && task.error_message) {
      formError.textContent = `任务失败：${task.error_message}`;
    }
    plumInstance?.measure();
    return;
  }

  resultCard.classList.remove("hidden");
  resultTitle.textContent = task.title || "未命名视频";
  resummarizeStyle.value = task.style || "standard";

  const fm = parseFrontmatter(task.markdown);
  const pInfo = PLATFORM_LABELS[task.platform] || PLATFORM_LABELS.generic;
  resultBadges.innerHTML = "";

  const addBadge = (text, cls, inlineStyle = "") => {
    const span = document.createElement("span");
    span.className = `px-2 py-0.5 rounded-full font-medium ${cls}`;
    if (inlineStyle) span.setAttribute("style", inlineStyle);
    span.textContent = text;
    resultBadges.appendChild(span);
  };

  addBadge(pInfo.label, pInfo.cls);
  addBadge(`作者: ${task.author || "未知"}`, "ink-badge");
  if (fm.duration && fm.duration !== "未知") {
    addBadge(`时长: ${fm.duration}`, "ink-badge");
  }
  addBadge(
    task.status,
    task.status === "completed"
      ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
      : "bg-amber-500/15 text-amber-700 dark:text-amber-400"
  );

  const link = document.createElement("a");
  link.href = task.url;
  link.target = "_blank";
  link.rel = "noopener";
  link.className = "hover:underline font-medium";
  link.style.color = "var(--accent-ink)";
  link.textContent = "原视频 ↗";
  resultBadges.appendChild(link);

  markdownSource.textContent = task.markdown;
  markdownPreview.innerHTML = marked.parse(stripFrontmatterAndMetaLine(task.markdown));
  exportBtn.classList.toggle("hidden", !canExport);
  resummarizeBtn.classList.toggle("hidden", !task.transcript);
  plumInstance?.measure();
}

function listenTask(taskId) {
  progressCard.classList.remove("hidden");
  progressBar.style.background = "var(--marker)";
  startTimer();
  const es = new EventSource(`/api/tasks/${taskId}/events`);
  es.onmessage = async (event) => {
    const data = JSON.parse(event.data);
    progressStage.textContent = data.message;
    progressBar.style.width = STAGE_WIDTH[data.status] || "50%";
    updateStepIndicators(data.status, data.message || "");
    if (data.done) {
      es.close();
      stopTimer();
      submitBtn.disabled = false;
      await openTask(taskId);
      await loadHistory();
      plumInstance?.breeze(undefined, 0.8);
    }
  };
  es.onerror = () => {
    es.close();
    stopTimer();
    submitBtn.disabled = false;
  };
}

async function submitVideo(inputText) {
  formError.textContent = "";
  const input = (inputText || "").trim();
  if (!input) {
    formError.textContent = "请输入视频链接或分享口令";
    return;
  }
  submitBtn.disabled = true;
  try {
    const res = await fetch("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input, style: selectedStyle }),
    });
    const data = await res.json();
    if (!res.ok) {
      formError.textContent = data.detail || "提交失败";
      submitBtn.disabled = false;
      return;
    }
    urlInput.value = "";
    currentTask = data;
    renderVideoCard(data);
    listenTask(data.id);
    loadHistory();
  } catch {
    formError.textContent = "网络请求失败";
    submitBtn.disabled = false;
  }
}

async function resolveVideoOnly(inputText) {
  formError.textContent = "";
  const input = (inputText || "").trim();
  if (!input) {
    formError.textContent = "请输入视频链接或分享口令";
    return;
  }
  videoOnlyBtn.disabled = true;
  try {
    const res = await fetch("/api/video/resolve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        input,
        quality: videoQualitySelect.value || defaultVideoQuality,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      formError.textContent = data.detail || "解析视频链接失败";
      return;
    }
    urlInput.value = "";
    progressCard.classList.add("hidden");
    renderTask(data);
    loadHistory();
  } catch {
    formError.textContent = "网络请求失败";
  } finally {
    videoOnlyBtn.disabled = false;
  }
}

submitForm.onsubmit = (e) => {
  e.preventDefault();
  submitVideo(urlInput.value);
};

videoOnlyBtn.onclick = () => {
  resolveVideoOnly(urlInput.value);
};

loadVideoBtn.onclick = () => {
  prepareAndLoadVideo(true);
};

downloadVideoBtn.onclick = async () => {
  if (!currentTask || videoLoading) return;
  const data = await prepareAndLoadVideo(false);
  if (!data?.download_url) return;
  const a = document.createElement("a");
  a.href = data.download_url;
  a.download = "";
  document.body.appendChild(a);
  a.click();
  a.remove();
};

videoQualitySelect.onchange = () => {
  if (videoExpanded && currentTask) {
    prepareAndLoadVideo(true);
  }
};

transcribeFromVideoBtn.onclick = async () => {
  if (!currentTask) return;
  transcribeFromVideoBtn.disabled = true;
  try {
    const res = await fetch(`/api/tasks/${currentTask.id}/transcribe`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ style: selectedStyle }),
    });
    const data = await res.json();
    if (!res.ok) {
      videoError.textContent = data.detail || "启动文字转录失败";
      return;
    }
    transcribeFromVideoBtn.classList.add("hidden");
    listenTask(data.id);
    loadHistory();
  } catch {
    videoError.textContent = "网络请求失败";
  } finally {
    transcribeFromVideoBtn.disabled = false;
  }
};

pasteBtn.onclick = async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      urlInput.value = text;
      submitVideo(text);
    }
  } catch {
    formError.textContent = "浏览器未授权读取剪贴板，请手动粘贴";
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
  copyBtn.textContent = "✅ 已复制";
  setTimeout(() => (copyBtn.textContent = "📋 复制 MD"), 1500);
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
  resummarizeBtn.textContent = "整理中...";
  const res = await fetch(`/api/tasks/${currentTask.id}/resummarize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ style: resummarizeStyle.value }),
  });
  resummarizeBtn.disabled = false;
  resummarizeBtn.textContent = "重新整理";
  if (res.ok) {
    renderTask(await res.json());
    loadHistory();
  }
};

function checkUrlQueryParam() {
  const params = new URLSearchParams(window.location.search);
  const sharedUrl = params.get("url");
  if (sharedUrl) {
    urlInput.value = sharedUrl;
    history.replaceState({}, "", window.location.pathname);
    submitVideo(sharedUrl);
  }
}

refreshHistoryBtn.onclick = loadHistory;
initTheme();
initPlumBackground();
checkHealth().then((ok) => {
  if (ok) {
    loadHistory();
    checkUrlQueryParam();
  }
});
