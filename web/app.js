import { mountLandscape } from "/static/plum-engine.js";

const htmlEl = document.documentElement;
const plumCanvas = document.getElementById("plumCanvas");
const sealBreezeBtn = document.getElementById("sealBreezeBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const authGate = document.getElementById("authGate");
const authTitle = document.getElementById("authTitle");
const authSubtitle = document.getElementById("authSubtitle");
const authTabLogin = document.getElementById("authTabLogin");
const authTabRegister = document.getElementById("authTabRegister");
const bootstrapNotice = document.getElementById("bootstrapNotice");
const authForm = document.getElementById("authForm");
const authUsernameInput = document.getElementById("authUsernameInput");
const authPasswordInput = document.getElementById("authPasswordInput");
const authInviteInput = document.getElementById("authInviteInput");
const authCaptchaRow = document.getElementById("authCaptchaRow");
const authCaptchaInput = document.getElementById("authCaptchaInput");
const authCaptchaImg = document.getElementById("authCaptchaImg");
const authSubmitBtn = document.getElementById("authSubmitBtn");
const authError = document.getElementById("authError");
const mainWorkspace = document.getElementById("mainWorkspace");

const userBar = document.getElementById("userBar");
const userNameBadge = document.getElementById("userNameBadge");
const openSettingsBtn = document.getElementById("openSettingsBtn");
const settingsDot = document.getElementById("settingsDot");
const openGuideBtn = document.getElementById("openGuideBtn");
const openAdminBtn = document.getElementById("openAdminBtn");
const logoutBtn = document.getElementById("logoutBtn");
const apiSetupBanner = document.getElementById("apiSetupBanner");
const apiSetupBannerText = document.getElementById("apiSetupBannerText");
const bannerConfigBtn = document.getElementById("bannerConfigBtn");

const settingsModal = document.getElementById("settingsModal");
const closeSettingsBtn = document.getElementById("closeSettingsBtn");
const cancelSettingsBtn = document.getElementById("cancelSettingsBtn");
const serverDefaultRow = document.getElementById("serverDefaultRow");
const useServerDefaultChk = document.getElementById("useServerDefaultChk");
const customConfigFields = document.getElementById("customConfigFields");
const providerModeGroup = document.getElementById("providerModeGroup");
const providerModeHint = document.getElementById("providerModeHint");
const llmBaseUrlInput = document.getElementById("llmBaseUrlInput");
const llmModelInput = document.getElementById("llmModelInput");
const llmApiKeyInput = document.getElementById("llmApiKeyInput");
const llmKeyStatus = document.getElementById("llmKeyStatus");
const clearLlmKeyBtn = document.getElementById("clearLlmKeyBtn");
const asrConfigSection = document.getElementById("asrConfigSection");
const asrBaseUrlInput = document.getElementById("asrBaseUrlInput");
const asrModelInput = document.getElementById("asrModelInput");
const asrApiKeyInput = document.getElementById("asrApiKeyInput");
const asrKeyStatus = document.getElementById("asrKeyStatus");
const clearAsrKeyBtn = document.getElementById("clearAsrKeyBtn");
const settingsMessage = document.getElementById("settingsMessage");
const testSettingsBtn = document.getElementById("testSettingsBtn");
const saveSettingsBtn = document.getElementById("saveSettingsBtn");

const adminModal = document.getElementById("adminModal");
const closeAdminBtn = document.getElementById("closeAdminBtn");
const adminCreateUserForm = document.getElementById("adminCreateUserForm");
const adminNewUsername = document.getElementById("adminNewUsername");
const adminNewPassword = document.getElementById("adminNewPassword");
const adminNewRole = document.getElementById("adminNewRole");
const adminMessage = document.getElementById("adminMessage");
const adminUserList = document.getElementById("adminUserList");
const regModeBadge = document.getElementById("regModeBadge");
const toggleRegModeBtn = document.getElementById("toggleRegModeBtn");
const generateInviteBtn = document.getElementById("generateInviteBtn");
const inviteCodeList = document.getElementById("inviteCodeList");

const guideModal = document.getElementById("guideModal");
const closeGuideBtn = document.getElementById("closeGuideBtn");
const guideFooterConfirm = document.getElementById("guideFooterConfirm");
const guideFooterReadonly = document.getElementById("guideFooterReadonly");
const guideAgreeChk = document.getElementById("guideAgreeChk");
const guideConfirmBtn = document.getElementById("guideConfirmBtn");
const guideAcceptedTime = document.getElementById("guideAcceptedTime");
const guideOkBtn = document.getElementById("guideOkBtn");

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
let currentUser = null;
let authMode = "login";
let needsBootstrap = false;
let inviteRequired = true;
let selectedProviderMode = "gemini";
let pendingClearLlmKey = false;
let pendingClearAsrKey = false;
let currentCaptchaId = "";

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

async function loadCaptcha() {
  try {
    const res = await fetch(`/api/auth/captcha?t=${Date.now()}`);
    if (!res.ok) return;
    const data = await res.json();
    currentCaptchaId = data.captcha_id || "";
    authCaptchaImg.innerHTML = data.svg || "";
    authCaptchaInput.value = "";
  } catch {
    // ignore transient network error
  }
}

authCaptchaImg.onclick = loadCaptcha;

function setAuthMode(mode) {
  authMode = mode;
  authError.textContent = "";
  const isReg = mode === "register";
  authTabLogin.classList.toggle("active", !isReg);
  authTabRegister.classList.toggle("active", isReg);
  authSubmitBtn.textContent = isReg ? (needsBootstrap ? "创建管理员并进入" : "注册并进入") : "登录进入";
  authPasswordInput.setAttribute("autocomplete", isReg ? "new-password" : "current-password");
  authPasswordInput.setAttribute(
    "placeholder",
    isReg ? "密码（至少 8 位，含大小写字母）" : "密码"
  );
  bootstrapNotice.classList.toggle("hidden", !(isReg && needsBootstrap));
  authInviteInput.classList.toggle("hidden", !(isReg && inviteRequired));
  authCaptchaRow.classList.toggle("hidden", !isReg);
  if (isReg) {
    loadCaptcha();
  }
  if (isReg && needsBootstrap) {
    authTitle.textContent = "初始化管理员账号";
    authSubtitle.textContent = "系统尚无用户，首次注册自动成为管理员";
  } else if (isReg) {
    authTitle.textContent = "欢迎使用 cc-v2md";
    authSubtitle.textContent = inviteRequired
      ? "使用邀请码创建你的专属账号"
      : "自由注册已开启，创建你的专属账号";
  } else {
    authTitle.textContent = "欢迎使用 cc-v2md";
    authSubtitle.textContent = "登录后管理专属转录记录与个人 API Key";
  }
}

authTabLogin.onclick = () => setAuthMode("login");
authTabRegister.onclick = () => setAuthMode("register");

function syncUserUi() {
  if (!currentUser) {
    userBar.classList.add("hidden");
    apiSetupBanner.classList.add("hidden");
    authGate.classList.remove("hidden");
    mainWorkspace.classList.add("hidden");
    return;
  }
  authGate.classList.add("hidden");
  mainWorkspace.classList.remove("hidden");
  userBar.classList.remove("hidden");
  userNameBadge.textContent = currentUser.role === "admin"
    ? `${currentUser.username} · 管`
    : currentUser.username;
  openAdminBtn.classList.toggle("hidden", currentUser.role !== "admin");
  const unconfigured = !currentUser.configured;
  settingsDot.classList.toggle("hidden", !unconfigured);
  apiSetupBanner.classList.toggle("hidden", !unconfigured);
  if (unconfigured) {
    const remaining = Number(currentUser.free_quota_remaining || 0);
    const limit = Number(currentUser.free_quota_limit || 3);
    const hasTrial = Boolean(currentUser.has_server_default) && remaining > 0;
    if (hasTrial) {
      apiSetupBanner.style.borderColor = "color-mix(in srgb, var(--jade) 42%, transparent)";
      apiSetupBannerText.textContent = `🎁 你当前有 ${remaining} / ${limit} 次免费试用转录额度，无需配置 Key 即可直接体验；配置自己的 API Key 后可无限使用。`;
      bannerConfigBtn.textContent = "配置 Key";
    } else {
      apiSetupBanner.style.borderColor = "color-mix(in srgb, var(--marker) 38%, transparent)";
      apiSetupBannerText.textContent = currentUser.has_server_default && limit > 0
        ? `🔑 ${limit} 次免费试用额度已用完，当前仅可使用「仅获取视频」。请配置你自己的 API Key 继续转录。`
        : "🔑 你尚未配置自己的 API Key，当前仅可使用「仅获取视频」。配置后即可开启文字转录与 AI 总结。";
      bannerConfigBtn.textContent = "立即配置";
    }
  }
  if (!currentUser.disclaimer_accepted) {
    openGuideModal(true);
  }
}

function openGuideModal(forceConfirm = false) {
  const mustAccept = forceConfirm || !currentUser?.disclaimer_accepted;
  closeGuideBtn.classList.toggle("hidden", mustAccept);
  guideFooterConfirm.classList.toggle("hidden", !mustAccept);
  guideFooterReadonly.classList.toggle("hidden", mustAccept);
  if (mustAccept) {
    guideAgreeChk.checked = false;
    guideConfirmBtn.disabled = true;
  } else {
    const ts = currentUser?.disclaimer_accepted_at
      ? currentUser.disclaimer_accepted_at.replace("T", " ")
      : "";
    guideAcceptedTime.textContent = ts ? `你已于 ${ts} 确认同意免责协议` : "你已确认同意免责协议";
  }
  guideModal.classList.remove("hidden");
}

function closeGuideModal() {
  if (!currentUser?.disclaimer_accepted) return;
  guideModal.classList.add("hidden");
}

openGuideBtn.onclick = () => openGuideModal(false);
closeGuideBtn.onclick = closeGuideModal;
guideOkBtn.onclick = closeGuideModal;
guideAgreeChk.onchange = () => {
  guideConfirmBtn.disabled = !guideAgreeChk.checked;
};
guideConfirmBtn.onclick = async () => {
  if (!guideAgreeChk.checked) return;
  guideConfirmBtn.disabled = true;
  try {
    const res = await fetch("/api/auth/accept-disclaimer", { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      if (data.user) currentUser = data.user;
      guideModal.classList.add("hidden");
      syncUserUi();
    }
  } finally {
    guideConfirmBtn.disabled = !guideAgreeChk.checked;
  }
};

async function refreshCurrentUser() {
  try {
    const res = await fetch("/api/auth/me");
    if (!res.ok) return;
    currentUser = await res.json();
    syncUserUi();
  } catch {
    // ignore transient error
  }
}

function setProviderMode(mode) {
  selectedProviderMode = mode === "api" ? "api" : "gemini";
  providerModeGroup.querySelectorAll(".style-pill").forEach((b) => {
    b.classList.toggle("active", b.dataset.provider === selectedProviderMode);
  });
  const isApi = selectedProviderMode === "api";
  asrConfigSection.classList.toggle("hidden", !isApi);
  providerModeHint.textContent = isApi
    ? "LLM 用于笔记总结（如 DeepSeek / OpenAI / 中转站），ASR 用于音频听写（如硅基流动 SenseVoiceSmall / Groq Whisper）。"
    : "只需填写一个 Google Gemini API Key，即可同时完成音频听写与 AI 笔记总结。";
  if (!isApi && !llmBaseUrlInput.value.trim()) {
    llmBaseUrlInput.value = "https://generativelanguage.googleapis.com/v1beta/openai";
  }
  if (!isApi && !llmModelInput.value.trim()) {
    llmModelInput.value = "gemini-2.5-flash";
  }
}

providerModeGroup.querySelectorAll(".style-pill").forEach((btn) => {
  btn.onclick = () => setProviderMode(btn.dataset.provider);
});

useServerDefaultChk.onchange = () => {
  customConfigFields.classList.toggle("opacity-45", useServerDefaultChk.checked);
  customConfigFields.classList.toggle("pointer-events-none", useServerDefaultChk.checked);
};

async function openSettingsModal() {
  settingsMessage.textContent = "";
  llmApiKeyInput.value = "";
  asrApiKeyInput.value = "";
  pendingClearLlmKey = false;
  pendingClearAsrKey = false;
  settingsModal.classList.remove("hidden");

  const res = await fetch("/api/user/settings");
  if (!res.ok) {
    settingsMessage.style.color = "var(--marker)";
    settingsMessage.textContent = "加载配置失败，请重试";
    return;
  }
  const s = await res.json();
  serverDefaultRow.classList.toggle("hidden", !s.can_use_server_default);
  useServerDefaultChk.checked = Boolean(s.use_server_default);
  customConfigFields.classList.toggle("opacity-45", useServerDefaultChk.checked);
  customConfigFields.classList.toggle("pointer-events-none", useServerDefaultChk.checked);

  llmBaseUrlInput.value = s.llm_base_url || "";
  llmModelInput.value = s.llm_model || "";
  asrBaseUrlInput.value = s.asr_base_url || "";
  asrModelInput.value = s.asr_model || "";

  llmKeyStatus.textContent = s.has_llm_api_key
    ? `当前已保存：${s.llm_api_key_masked}（留空保持不变）`
    : "尚未配置 LLM / Gemini API Key";
  clearLlmKeyBtn.classList.toggle("hidden", !s.has_llm_api_key);

  asrKeyStatus.textContent = s.has_asr_api_key
    ? `当前已保存：${s.asr_api_key_masked}（留空保持不变）`
    : "尚未配置 ASR API Key";
  clearAsrKeyBtn.classList.toggle("hidden", !s.has_asr_api_key);

  setProviderMode(s.asr_provider || "gemini");
}

function closeSettingsModal() {
  settingsModal.classList.add("hidden");
}

openSettingsBtn.onclick = openSettingsModal;
bannerConfigBtn.onclick = openSettingsModal;
closeSettingsBtn.onclick = closeSettingsModal;
cancelSettingsBtn.onclick = closeSettingsModal;

clearLlmKeyBtn.onclick = () => {
  pendingClearLlmKey = true;
  llmApiKeyInput.value = "";
  llmKeyStatus.textContent = "保存后将清除已存 LLM Key";
  clearLlmKeyBtn.classList.add("hidden");
};

clearAsrKeyBtn.onclick = () => {
  pendingClearAsrKey = true;
  asrApiKeyInput.value = "";
  asrKeyStatus.textContent = "保存后将清除已存 ASR Key";
  clearAsrKeyBtn.classList.add("hidden");
};

function readSettingsPayload() {
  return {
    asr_provider: selectedProviderMode,
    llm_base_url: llmBaseUrlInput.value.trim(),
    llm_model: llmModelInput.value.trim(),
    llm_api_key: llmApiKeyInput.value.trim(),
    asr_base_url: asrBaseUrlInput.value.trim(),
    asr_model: asrModelInput.value.trim(),
    asr_api_key: asrApiKeyInput.value.trim(),
    clear_llm_key: pendingClearLlmKey,
    clear_asr_key: pendingClearAsrKey,
    use_server_default: useServerDefaultChk.checked,
  };
}

testSettingsBtn.onclick = async () => {
  testSettingsBtn.disabled = true;
  settingsMessage.style.color = "var(--muted-fg)";
  settingsMessage.textContent = "正在测试连接...";
  try {
    const res = await fetch("/api/user/settings/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readSettingsPayload()),
    });
    const data = await res.json();
    if (!res.ok) {
      settingsMessage.style.color = "var(--marker)";
      settingsMessage.textContent = data.detail || "测试失败";
      return;
    }
    settingsMessage.style.color = "var(--jade)";
    settingsMessage.textContent = data.message || "连接成功！";
  } catch {
    settingsMessage.style.color = "var(--marker)";
    settingsMessage.textContent = "网络请求失败";
  } finally {
    testSettingsBtn.disabled = false;
  }
};

saveSettingsBtn.onclick = async () => {
  saveSettingsBtn.disabled = true;
  settingsMessage.style.color = "var(--muted-fg)";
  settingsMessage.textContent = "保存中...";
  try {
    const res = await fetch("/api/user/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readSettingsPayload()),
    });
    const data = await res.json();
    if (!res.ok) {
      settingsMessage.style.color = "var(--marker)";
      settingsMessage.textContent = data.detail || "保存失败";
      return;
    }
    if (currentUser) {
      currentUser.configured = Boolean(data.configured);
      syncUserUi();
    }
    settingsMessage.style.color = "var(--jade)";
    settingsMessage.textContent = data.configured ? "保存成功，现在可以开始转录了！" : "已保存（仍需填写 API Key 才可文字转录）";
    setTimeout(closeSettingsModal, 700);
  } catch {
    settingsMessage.style.color = "var(--marker)";
    settingsMessage.textContent = "网络请求失败";
  } finally {
    saveSettingsBtn.disabled = false;
  }
};

// --- Admin Modal ---
let currentRegMode = "invite";

function renderRegistrationState(data) {
  currentRegMode = data.mode === "open" ? "open" : "invite";
  const isOpen = currentRegMode === "open";
  regModeBadge.textContent = isOpen ? "自由注册（开放中）" : "邀请码注册";
  regModeBadge.className = isOpen
    ? "px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
    : "px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/15 text-amber-700 dark:text-amber-400";
  toggleRegModeBtn.textContent = isOpen ? "切换为邀请码注册" : "切换为自由注册";

  const codes = data.invite_codes || [];
  if (!codes.length) {
    inviteCodeList.innerHTML = `<p class="text-[11px] py-1" style="color: var(--muted-fg);">${
      data.env_invite_configured
        ? "当前仅配置了 .env 固定邀请码，可点击右上角一键生成一次性邀请码。"
        : "暂无邀请码，点击右上角「+ 一键生成邀请码」。"
    }</p>`;
    return;
  }
  inviteCodeList.innerHTML = "";
  for (const item of codes) {
    const row = document.createElement("div");
    row.className = "flex flex-wrap items-center justify-between gap-2 px-2.5 py-1.5 rounded-md text-xs";
    row.style.background = "var(--card)";
    row.style.border = "1px solid var(--border)";

    const left = document.createElement("div");
    left.className = "flex flex-wrap items-center gap-2";
    const codeEl = document.createElement("code");
    codeEl.className = "font-mono-ink font-semibold text-xs";
    codeEl.textContent = item.code;
    const isAvailable = Boolean(item.is_active) && !item.used_by;
    const st = document.createElement("span");
    st.className = isAvailable
      ? "px-1.5 py-0.5 rounded text-[10px] bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
      : "px-1.5 py-0.5 rounded text-[10px] ink-badge";
    st.textContent = isAvailable ? "可使用" : `已使用 · ${item.used_by || ""}`;
    left.append(codeEl, st);

    const right = document.createElement("div");
    right.className = "flex items-center gap-1.5";
    if (isAvailable) {
      const copyInviteBtn = document.createElement("button");
      copyInviteBtn.type = "button";
      copyInviteBtn.className = "btn-secondary px-2 py-0.5 text-[11px]";
      copyInviteBtn.textContent = "复制";
      copyInviteBtn.onclick = async () => {
        try {
          await navigator.clipboard.writeText(item.code);
          copyInviteBtn.textContent = "已复制";
          setTimeout(() => (copyInviteBtn.textContent = "复制"), 1400);
        } catch {
          prompt("请手动复制邀请码：", item.code);
        }
      };
      right.appendChild(copyInviteBtn);
    }
    const delInviteBtn = document.createElement("button");
    delInviteBtn.type = "button";
    delInviteBtn.className = "text-xs px-1.5 hover:opacity-75";
    delInviteBtn.style.color = "var(--muted-fg)";
    delInviteBtn.title = "删除邀请码";
    delInviteBtn.textContent = "✕";
    delInviteBtn.onclick = async () => {
      const r = await fetch(`/api/admin/invites/${encodeURIComponent(item.code)}`, { method: "DELETE" });
      if (r.ok) loadAdminRegistration();
    };
    right.appendChild(delInviteBtn);

    row.append(left, right);
    inviteCodeList.appendChild(row);
  }
}

async function loadAdminRegistration() {
  const res = await fetch("/api/admin/registration");
  if (!res.ok) return;
  renderRegistrationState(await res.json());
}

toggleRegModeBtn.onclick = async () => {
  const nextMode = currentRegMode === "open" ? "invite" : "open";
  toggleRegModeBtn.disabled = true;
  try {
    const res = await fetch("/api/admin/registration", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: nextMode }),
    });
    const data = await res.json();
    if (!res.ok) {
      adminMessage.style.color = "var(--marker)";
      adminMessage.textContent = data.detail || "切换失败";
      return;
    }
    renderRegistrationState(data);
    adminMessage.style.color = "var(--jade)";
    adminMessage.textContent = nextMode === "open" ? "已切换为「自由注册」，任何人均可直接注册" : "已切换为「邀请码注册」";
  } finally {
    toggleRegModeBtn.disabled = false;
  }
};

generateInviteBtn.onclick = async () => {
  generateInviteBtn.disabled = true;
  try {
    const res = await fetch("/api/admin/invites", { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
      adminMessage.style.color = "var(--marker)";
      adminMessage.textContent = data.detail || "生成邀请码失败";
      return;
    }
    try {
      await navigator.clipboard.writeText(data.code);
      adminMessage.style.color = "var(--jade)";
      adminMessage.textContent = `已生成并复制邀请码：${data.code}`;
    } catch {
      adminMessage.style.color = "var(--jade)";
      adminMessage.textContent = `已生成邀请码：${data.code}`;
    }
    await loadAdminRegistration();
  } finally {
    generateInviteBtn.disabled = false;
  }
};

async function loadAdminUsers() {
  const res = await fetch("/api/admin/users");
  if (!res.ok) {
    adminMessage.style.color = "var(--marker)";
    adminMessage.textContent = "获取用户列表失败";
    return;
  }
  const users = await res.json();
  adminUserList.innerHTML = "";
  for (const u of users) {
    const row = document.createElement("div");
    row.className = "history-item flex flex-wrap items-center justify-between gap-2";

    const info = document.createElement("div");
    info.className = "min-w-0 flex-1";
    const nameLine = document.createElement("div");
    nameLine.className = "flex flex-wrap items-center gap-1.5 text-xs font-semibold";
    nameLine.textContent = u.username;

    const roleBadge = document.createElement("span");
    roleBadge.className = "px-1.5 py-0.5 rounded text-[10px] font-medium " +
      (u.role === "admin" ? "bg-rose-500/15 text-rose-600 dark:text-rose-400" : "ink-badge");
    roleBadge.textContent = u.role === "admin" ? "管理员" : "普通用户";

    const statusBadge = document.createElement("span");
    statusBadge.className = "px-1.5 py-0.5 rounded text-[10px] font-medium " +
      (u.is_active ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400" : "bg-amber-500/15 text-amber-700 dark:text-amber-400");
    statusBadge.textContent = u.is_active ? "正常" : "已停用";
    nameLine.append(roleBadge, statusBadge);

    const meta = document.createElement("div");
    meta.className = "text-[11px] mt-0.5";
    meta.style.color = "var(--muted-fg)";
    meta.textContent = u.role === "admin"
      ? `任务数：${u.task_count} · 最近登录：${u.last_login_at ? u.last_login_at.replace("T", " ") : "从未"}`
      : `任务数：${u.task_count} · 试用：${u.free_quota_used ?? 0}/${u.free_quota_limit ?? 3} · 最近登录：${u.last_login_at ? u.last_login_at.replace("T", " ") : "从未"}`;
    info.append(nameLine, meta);

    const actions = document.createElement("div");
    actions.className = "flex items-center gap-1.5";

    const resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className = "btn-secondary px-2 py-1 text-[11px]";
    resetBtn.textContent = "重置密码";
    resetBtn.onclick = async () => {
      const pw = prompt(`为用户「${u.username}」输入新密码（至少 6 位）：`);
      if (!pw) return;
      const r = await fetch(`/api/admin/users/${u.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ new_password: pw }),
      });
      const d = await r.json();
      adminMessage.style.color = r.ok ? "var(--jade)" : "var(--marker)";
      adminMessage.textContent = r.ok ? `已重置「${u.username}」的密码` : (d.detail || "重置失败");
    };
    actions.appendChild(resetBtn);

    if (currentUser && u.id !== currentUser.id) {
      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "btn-secondary px-2 py-1 text-[11px]";
      toggleBtn.textContent = u.is_active ? "停用" : "启用";
      toggleBtn.onclick = async () => {
        const r = await fetch(`/api/admin/users/${u.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ is_active: !u.is_active }),
        });
        const d = await r.json();
        adminMessage.style.color = r.ok ? "var(--jade)" : "var(--marker)";
        adminMessage.textContent = r.ok ? `已${u.is_active ? "停用" : "启用"}「${u.username}」` : (d.detail || "操作失败");
        if (r.ok) loadAdminUsers();
      };
      actions.appendChild(toggleBtn);
    }

    row.append(info, actions);
    adminUserList.appendChild(row);
  }
}

openAdminBtn.onclick = () => {
  adminMessage.textContent = "";
  adminModal.classList.remove("hidden");
  loadAdminRegistration();
  loadAdminUsers();
};
closeAdminBtn.onclick = () => adminModal.classList.add("hidden");

adminCreateUserForm.onsubmit = async (e) => {
  e.preventDefault();
  adminMessage.textContent = "";
  const username = adminNewUsername.value.trim();
  const password = adminNewPassword.value;
  const role = adminNewRole.value;
  const res = await fetch("/api/admin/users", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password, role }),
  });
  const data = await res.json();
  if (!res.ok) {
    adminMessage.style.color = "var(--marker)";
    adminMessage.textContent = data.detail || "创建失败";
    return;
  }
  adminNewUsername.value = "";
  adminNewPassword.value = "";
  adminMessage.style.color = "var(--jade)";
  adminMessage.textContent = `已创建用户「${data.username}」`;
  loadAdminUsers();
};

logoutBtn.onclick = async () => {
  await fetch("/api/auth/logout", { method: "POST" });
  currentUser = null;
  currentTask = null;
  allHistoryItems = [];
  historyList.innerHTML = "";
  resetVideoPlayer();
  videoPreviewCard.classList.add("hidden");
  resultCard.classList.add("hidden");
  progressCard.classList.add("hidden");
  setAuthMode("login");
  syncUserUi();
};

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    canExport = Boolean(data.export_dir);
    needsBootstrap = Boolean(data.needs_bootstrap);
    inviteRequired = Boolean(data.invite_required);
    if (Array.isArray(data.video_platforms)) {
      videoPlatforms = new Set(data.video_platforms);
    }
    if (data.default_video_quality) {
      defaultVideoQuality = data.default_video_quality;
      videoQualitySelect.value = defaultVideoQuality;
    }
    healthBadge.textContent = data.ffmpeg ? "环境就绪" : "缺少 ffmpeg";
    healthBadge.className = data.ffmpeg
      ? "hidden sm:inline-block text-xs px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
      : "hidden sm:inline-block text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-400";

    currentUser = data.authenticated ? data.user : null;
    if (!currentUser) {
      setAuthMode(needsBootstrap ? "register" : "login");
    }
    syncUserUi();
    return Boolean(currentUser);
  } catch {
    healthBadge.textContent = "后端离线";
    return false;
  }
}

authForm.onsubmit = async (e) => {
  e.preventDefault();
  authError.textContent = "";
  const username = authUsernameInput.value.trim();
  const password = authPasswordInput.value;
  const invite_code = authInviteInput.value.trim();
  const isReg = authMode === "register";
  if (isReg) {
    if (password.length < 8 || !/[A-Z]/.test(password) || !/[a-z]/.test(password)) {
      authError.textContent = "密码须至少 8 位，且同时包含大写字母和小写字母";
      return;
    }
    if (!authCaptchaInput.value.trim()) {
      authError.textContent = "请输入图形验证码";
      return;
    }
  }
  const endpoint = isReg ? "/api/auth/register" : "/api/auth/login";
  const payload = isReg
    ? {
        username,
        password,
        invite_code,
        captcha_id: currentCaptchaId,
        captcha_code: authCaptchaInput.value.trim(),
      }
    : { username, password };

  authSubmitBtn.disabled = true;
  try {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      authError.textContent = data.detail || (isReg ? "注册失败" : "登录失败");
      if (isReg) loadCaptcha();
      return;
    }
    authPasswordInput.value = "";
    authInviteInput.value = "";
    authCaptchaInput.value = "";
    await checkHealth();
    await loadHistory();
    checkUrlQueryParam();
  } catch {
    authError.textContent = "网络请求失败，请重试";
  } finally {
    authSubmitBtn.disabled = false;
  }
};

async function loadHistory() {
  const res = await fetch("/api/tasks");
  if (res.status === 401) {
    currentUser = null;
    syncUserUi();
    return;
  }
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
      await refreshCurrentUser();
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
    refreshCurrentUser();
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
    refreshCurrentUser();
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
    refreshCurrentUser();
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
