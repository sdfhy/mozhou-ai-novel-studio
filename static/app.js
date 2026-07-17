const state = {
  novels: [], novel: null, chapterId: null, tab: "chapters", health: null,
  dialogSubmit: null, review: null, versions: [], memoryQuery: "", memoryStatus: "全部",
  modelSettings: null, availableModels: [],
};

const $ = (selector) => document.querySelector(selector);
const esc = (value = "") => String(value).replace(/[&<>'"]/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
})[char]);

function applyTheme(theme) {
  const selected = theme === "paper" ? "paper" : "ink";
  if (document.documentElement?.dataset) document.documentElement.dataset.theme = selected;
  try { window.localStorage?.setItem("mozhou-theme", selected); } catch (_) {}
  const button = $("#themeToggle");
  if (button) button.textContent = selected === "ink" ? "☀ 切换暖纸" : "☾ 切换墨夜";
}

function toggleTheme() {
  const current = document.documentElement?.dataset?.theme || "ink";
  applyTheme(current === "ink" ? "paper" : "ink");
}

async function api(path, options = {}) {
  const config = { ...options, headers: { ...(options.headers || {}) } };
  if (options.body && typeof options.body !== "string") {
    config.body = JSON.stringify(options.body);
    config.headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, config);
  if (!response.ok) {
    let message = `请求失败（${response.status}）`;
    try { message = (await response.json()).detail || message; } catch (_) {}
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function toast(message, error = false) {
  const node = $("#toast");
  node.textContent = message;
  node.className = `toast show${error ? " error" : ""}`;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => node.className = "toast", 3200);
}

function loading(show, text = "正在创作…") {
  $("#loadingText").textContent = text;
  $("#loading").classList.toggle("hidden", !show);
}

function model() {
  return null;
}

async function init() {
  applyTheme(document.documentElement?.dataset?.theme || "ink");
  document.addEventListener("click", onClick);
  document.addEventListener("input", onGlobalInput);
  document.addEventListener("change", onGlobalChange);
  $("#tabs").addEventListener("click", onTab);
  $("#dialogForm").addEventListener("submit", onDialogSubmit);
  try {
    [state.health, state.modelSettings] = await Promise.all([
      api("/api/health"), api("/api/settings/model"),
    ]);
    setApiStatus(state.health.model_configured, state.health.provider);
    renderModelSummary();
    if (state.health.model_configured) loadModels().catch(() => {});
    await loadNovels();
  } catch (error) { toast(error.message, true); setApiStatus(false, "", "服务连接失败"); }
}

function setApiStatus(ready, provider = "", override = "") {
  $("#apiDot").className = `status-dot ${ready ? "ready" : "error"}`;
  const name = provider === "openai_compatible" ? "中转 API" : "Gemini 官方 API";
  $("#apiStatus").textContent = override || (ready ? `${name} 已配置` : `${name} 未配置`);
}

async function loadModels() {
  const data = await api("/api/models");
  state.availableModels = data.models;
  return data.models;
}

function renderModelSummary() {
  const settings = state.modelSettings;
  if (!settings) return;
  const provider = settings.provider === "openai_compatible" ? "中转 API" : "Gemini 官方";
  const adult = Boolean(state.novel?.adult_mode);
  const writer = adult
    ? (settings.feature_models?.adult_writer || settings.feature_models?.writer || settings.default_model)
    : (settings.feature_models?.writer || settings.default_model);
  $("#modelSummary").textContent = `${provider} · ${adult ? "成人主笔" : "主笔"} ${writer || "未选择"}`;
}

function openModelSettingsView() {
  state.tab = "models";
  if (!state.novel) {
    $("#emptyState").classList.add("hidden");
    $("#workspace").classList.remove("hidden");
    $("#novelTitle").textContent = "模型与 API";
    $("#novelGenre").textContent = "本地设置";
    $("#editNovelButton").classList.add("hidden");
    document.querySelectorAll("#tabs button").forEach((button) => button.classList.toggle("hidden", button.dataset.tab !== "models"));
  }
  renderTab();
}

function openNovelManagementView() {
  state.tab = "manage";
  if (!state.novel) {
    $("#emptyState").classList.add("hidden");
    $("#workspace").classList.remove("hidden");
    $("#novelTitle").textContent = "小说管理";
    $("#novelGenre").textContent = "本地小说库";
    $("#editNovelButton").classList.add("hidden");
    document.querySelectorAll("#tabs button").forEach((button) => button.classList.toggle("hidden", button.dataset.tab !== "manage"));
  }
  renderTab();
}

async function loadNovels(preferredId = null) {
  state.novels = await api("/api/novels");
  renderNovelList();
  if (!state.novels.length) {
    state.novel = null;
    $("#emptyState").classList.remove("hidden");
    $("#workspace").classList.add("hidden");
    return;
  }
  const id = preferredId || state.novel?.id || state.novels[0].id;
  await selectNovel(id);
}

async function selectNovel(id) {
  const previousChapterId = state.chapterId;
  state.novel = await api(`/api/novels/${id}`);
  const chapterExists = state.novel.chapters.some((item) => item.id === state.chapterId);
  state.chapterId = chapterExists ? state.chapterId : state.novel.chapters.at(-1)?.id || null;
  if (state.chapterId !== previousChapterId) { state.review = null; state.versions = []; }
  if (state.chapterId) await loadChapterMeta();
  $("#emptyState").classList.add("hidden");
  $("#workspace").classList.remove("hidden");
  $("#novelTitle").textContent = state.novel.title;
  $("#novelGenre").textContent = `${state.novel.genre || "未设置类型"} · ${state.novel.adult_mode ? "成人模式" : "普通模式"}`;
  $("#editNovelButton").classList.remove("hidden");
  document.querySelectorAll("#tabs button").forEach((button) => button.classList.remove("hidden"));
  renderNovelList();
  renderModelSummary();
  renderTab();
}

function renderNovelList() {
  $("#novelList").innerHTML = state.novels.map((item) => `
    <button class="novel-item ${state.novel?.id === item.id ? "active" : ""}" data-action="select-novel" data-id="${item.id}">
      <strong>${esc(item.title)}</strong><span>${item.chapter_count} 章 · ${item.character_count} 位人物 · ${item.adult_mode ? "成人" : "普通"}</span>
    </button>`).join("");
}

function renderTab() {
  document.querySelectorAll("#tabs button").forEach((button) => button.classList.toggle("active", button.dataset.tab === state.tab));
  const renderers = { chapters: renderChapters, characters: renderCharacters, world: renderWorld, memory: renderMemory, models: renderModelSettings, overview: renderOverview, manage: renderNovelManagement };
  const renderer = renderers[state.tab];
  if (!renderer) return;
  try {
    renderer();
  } catch (error) {
    $("#tabContent").innerHTML = `<div class="render-error"><strong>这一页没有正常显示</strong><p>${esc(error.message)}</p><button class="button primary" data-action="reload-page">重新加载页面</button></div>`;
    throw error;
  }
}

function currentChapter() { return state.novel?.chapters.find((item) => item.id === state.chapterId); }

async function loadChapterMeta() {
  if (!state.chapterId) { state.review = null; state.versions = []; return; }
  try {
    [state.review, state.versions] = await Promise.all([
      api(`/api/chapters/${state.chapterId}/review`),
      api(`/api/chapters/${state.chapterId}/versions`),
    ]);
  } catch (_) { state.review = null; state.versions = []; }
}

function renderChapters() {
  const chapters = state.novel.chapters;
  const chapter = currentChapter();
  $("#tabContent").innerHTML = `
    <div class="chapter-workspace">
      <aside class="chapter-rail">
        <div class="rail-head"><strong>目录</strong><button class="icon-button" data-action="new-blank-chapter" title="新建空白章">＋</button></div>
        <div class="chapter-list">${chapters.length ? chapters.map((item) => `
          <button class="chapter-item ${item.id === state.chapterId ? "active" : ""}" data-action="select-chapter" data-id="${item.id}">
            <span>第 ${item.number} 章 · ${esc(item.status)}</span><strong>${esc(item.title || "未命名章节")}</strong>
          </button>`).join("") : `<div class="empty-mini">还没有章节。先让剧情导演规划第一章，或者创建空白章。</div>`}</div>
      </aside>
      <section class="editor">${chapter ? chapterEditor(chapter) : chapterWelcome()}</section>
    </div>`;
}

function chapterWelcome() {
  return `<div class="empty-state" style="min-height:55vh">
    <div class="empty-ink" style="font-size:70px">章</div><h1>写下第一章</h1>
    <p>告诉 AI 这一章大概怎么写，其余工作由它自动完成。</p>
    <div class="actions"><button class="button primary" data-action="plan-next">写下一章</button><button class="button ghost" data-action="batch-write">批量写多章</button></div>
  </div>`;
}

function chapterEditor(chapter) {
  const count = chapter.content.replace(/\s/g, "").length;
  return `
    <div class="editor-toolbar">
      <div class="chapter-heading"><span class="chapter-number">第 ${chapter.number} 章</span>
        <input class="title-input" id="chapterTitle" value="${esc(chapter.title)}" placeholder="章节标题" />
      </div>
      <div class="actions">
        <label class="target-control"><input id="targetWords" type="number" min="500" max="10000" value="3000" /><span> 字</span></label>
        <button class="button ghost" data-action="save-chapter">保存</button>
        <button class="button ghost" data-action="show-versions">版本 ${state.versions.length || ""}</button>
        <button class="button secondary" data-action="generate-chapter">生成正文</button>
        <button class="button ghost" data-action="batch-write">批量写多章</button>
        <button class="button primary" data-action="plan-next">写下一章</button>
      </div>
    </div>
    <div class="editor-grid">
      <div class="stack">
        <div class="panel"><div class="panel-head"><strong>作者目标</strong></div>
          <textarea id="chapterGoal" class="goal-area" placeholder="这章必须推进什么？">${esc(chapter.goal)}</textarea></div>
        <div class="panel"><div class="panel-head"><strong>章节方案</strong><span>普通话版 · 专业校验留在后台</span></div>
          <textarea id="chapterOutline" class="outline-area" placeholder="先填写提纲，或使用剧情导演规划下一章。">${esc(chapter.outline)}</textarea></div>
      </div>
      <div class="stack">
        <div class="panel"><div class="panel-head"><strong>正文</strong><span>${count.toLocaleString()} 字</span></div>
          <textarea id="chapterContent" class="content-area" placeholder="正文会出现在这里，也可以从头手写。">${esc(chapter.content)}</textarea></div>
        <div class="panel"><div class="panel-head"><strong>连续性记忆</strong><button class="button small" data-action="summarize-chapter">AI 整理记忆</button></div>
          <textarea id="chapterSummary" class="summary-area" placeholder="完成本章后生成摘要，下一章会自动读取。">${esc(chapter.summary)}</textarea></div>
        ${reviewPanel()}
      </div>
    </div>`;
}

function reviewPanel() {
  if (!state.review) return `<div class="panel review-panel"><div class="panel-head"><strong>编辑审稿</strong><button class="button small" data-action="review-chapter">AI 审稿</button></div>
    <div class="review-empty">从人物一致性、时间线、逻辑、节奏、语言和章末钩子六个方向检查本章。</div></div>`;
  const review = state.review;
  const issues = review.issues || [];
  const passed = Boolean(review.passed) || issues.length === 0;
  return `<div class="panel review-panel">
    <div class="panel-head"><div class="score-line"><strong>交付验收</strong><span class="review-status ${passed ? "passed" : "needs-work"}">${passed ? "可以通过" : "需要返修"}</span><span class="score ${review.overall_score >= 80 ? "good" : review.overall_score >= 60 ? "mid" : "low"}">${review.overall_score} 分</span></div>
      <div class="actions"><button class="button small" data-action="review-chapter">重新验收</button>${passed ? "" : `<button class="button small primary" data-action="revise-chapter">按硬伤返修</button>`}</div></div>
    <div class="review-body"><p class="verdict">${esc(review.verdict)}</p>
      ${issues.length ? `<div class="issue-list">${issues.map((item) => `<article class="issue"><span class="severity severity-${esc(item.severity)}">${esc(item.severity)}</span><strong>${esc(item.category)}</strong><p>${esc(item.evidence)}</p><p class="suggestion">修复：${esc(item.suggestion)}</p></article>`).join("")}</div>` : `<p class="review-empty">达到可用初稿标准，没有必须返修的问题。</p>`}
    </div></div>`;
}

function renderCharacters() {
  $("#tabContent").innerHTML = `
    <div class="section-head"><div><h2>人物档案</h2><p>不仅记录身份，还要规定说话方式与行为边界。</p></div>
      <button class="button primary" data-action="new-character">＋ 添加人物</button></div>
    <div class="card-grid">${state.novel.characters.length ? state.novel.characters.map((item) => `
      <article class="card"><div class="card-top"><div><h3>${esc(item.name)}</h3><span class="tag">${esc(item.role || "角色")}</span></div>
        <div class="card-actions"><button class="icon-button" data-action="edit-character" data-id="${item.id}">✎</button><button class="icon-button" data-action="delete-character" data-id="${item.id}">×</button></div></div>
        <p>${esc(item.profile || "尚未填写人物档案")}</p>
        ${item.behavior_rules ? `<p><strong>行为边界：</strong>${esc(item.behavior_rules)}</p>` : ""}
      </article>`).join("") : `<div class="empty-mini">还没有人物。主角的行为边界越明确，长篇越不容易写崩。</div>`}</div>`;
}

function renderWorld() {
  $("#tabContent").innerHTML = `
    <div class="section-head"><div><h2>世界规则</h2><p>锁定的规则会作为硬约束传给剧情导演与主笔。</p></div>
      <button class="button primary" data-action="new-world">＋ 添加规则</button></div>
    <div class="card-grid">${state.novel.world_entries.length ? state.novel.world_entries.map((item) => `
      <article class="card"><div class="card-top"><div><h3>${esc(item.title)}</h3><span class="tag ${item.is_locked ? "locked" : ""}">${esc(item.category)}${item.is_locked ? " · 已锁定" : ""}</span></div>
        <div class="card-actions"><button class="icon-button" data-action="edit-world" data-id="${item.id}">✎</button><button class="icon-button" data-action="delete-world" data-id="${item.id}">×</button></div></div>
        <p>${esc(item.content || "尚未填写具体规则")}</p></article>`).join("") : `<div class="empty-mini">还没有世界规则。先记录能力边界、时间规则或绝对不能违反的设定。</div>`}</div>`;
}

function renderMemory() {
  const memories = state.novel.memory_items || [];
  const activeCount = memories.filter((item) => item.status === "有效").length;
  const unresolved = memories.filter((item) => ["伏笔", "秘密", "承诺", "任务"].includes(item.kind) && item.status === "有效").length;
  const hardFacts = memories.filter((item) => ["时间", "期限", "行程", "地点", "数量", "状态", "伤势", "持有物"].includes(item.kind) && item.status === "有效").length;
  $("#tabContent").innerHTML = `
    <div class="section-head"><div><h2>长期记忆</h2><p>规划和写作会按章节目标召回相关事实，而不是把整本书全部塞给模型。</p></div>
      <button class="button primary" data-action="new-memory">＋ 手动记录</button></div>
    <div class="memory-stats"><div><strong>${memories.length}</strong><span>事实卡片</span></div><div><strong>${activeCount}</strong><span>当前有效</span></div><div><strong>${hardFacts}</strong><span>硬连续性事实</span></div><div><strong>${unresolved}</strong><span>未决伏笔 / 任务</span></div></div>
    <div class="memory-filters"><input id="memorySearch" value="${esc(state.memoryQuery)}" placeholder="搜索人物、地点、伏笔或事实…" /><select id="memoryStatus"><option ${state.memoryStatus === "全部" ? "selected" : ""}>全部</option><option ${state.memoryStatus === "有效" ? "selected" : ""}>有效</option><option ${state.memoryStatus === "已解决" ? "selected" : ""}>已解决</option></select></div>
    <div class="memory-list" id="memoryCards">${memoryCards(memories)}</div>`;
}

function memoryCards(memories = state.novel.memory_items || []) {
  const query = state.memoryQuery.trim().toLowerCase();
  const visible = memories.filter((item) => {
    if (state.memoryStatus !== "全部" && item.status !== state.memoryStatus) return false;
    if (!query) return true;
    return [item.kind, item.title, item.content, ...(item.entities || [])].join(" ").toLowerCase().includes(query);
  });
  return visible.length ? visible.map((item) => `
      <article class="memory-card ${item.status !== "有效" ? "resolved" : ""}">
        <div class="memory-side"><span class="memory-kind">${esc(item.kind)}</span><span class="importance">${"●".repeat(item.importance)}${"○".repeat(5 - item.importance)}</span></div>
        <div class="memory-main"><div class="memory-title"><h3>${esc(item.title)}</h3><span>${item.source_chapter_number ? `第 ${item.source_chapter_number} 章` : "手动记录"} · ${esc(item.status)}</span></div>
          <p>${esc(item.content)}</p>${item.entities?.length ? `<div class="entity-line">${item.entities.map((name) => `<span>${esc(name)}</span>`).join("")}</div>` : ""}</div>
        <div class="card-actions"><button class="icon-button" data-action="edit-memory" data-id="${item.id}">✎</button><button class="icon-button" data-action="delete-memory" data-id="${item.id}">×</button></div>
      </article>`).join("") : `<div class="empty-mini">${memories.length ? "没有符合当前筛选的记忆。" : "完成一章并整理记忆后，这里会自动出现事件、状态、关系和伏笔卡片。"}</div>`;
}

function genreGuidanceCard(guidance = {}) {
  const modules = Array.isArray(guidance.modules) ? guidance.modules : [];
  const sources = Array.isArray(guidance.research_sources) ? guidance.research_sources : [];
  const sourceLinks = sources.length ? `<div class="research-links"><strong>公开研究来源</strong>${sources.map((source) => `<a href="${esc(source.url)}" target="_blank" rel="noreferrer">${esc(source.name)}</a>`).join("")}</div>` : "";
  if (!modules.length) {
    return `<article class="card prose-box wide genre-guide"><div class="genre-guide-head"><h3>AI 题材路由</h3><span>开放题材推断</span></div><p>${esc(guidance.fallback || "将从作者大纲自行推断读者承诺与文风参数，不强套已有类型模板。")}</p>${sourceLinks}</article>`;
  }
  return `<article class="card prose-box wide genre-guide">
    <div class="genre-guide-head"><h3>AI 题材路由</h3><span>${modules.map((item) => esc(item.name)).join(" ＋ ")}</span></div>
    <div class="genre-module-grid">${modules.map((item) => `
      <section><h4>${esc(item.name)}</h4><strong>本题材的读者承诺</strong><ul>${(item.reader_promise || []).map((rule) => `<li>${esc(rule)}</li>`).join("")}</ul>
      <strong>自动匹配文风</strong><ul>${(item.style_profile || []).map((rule) => `<li>${esc(rule)}</li>`).join("") || "<li>根据作者大纲动态确定叙事距离与节奏。</li>"}</ul>
      <strong>融合创新方向</strong><ul>${(item.innovation_patterns || []).map((rule) => `<li>${esc(rule)}</li>`).join("") || "<li>围绕本书人物因果融合，不直接套用热门桥段。</li>"}</ul>
      <strong>结构观察对象</strong><ul>${(item.references || []).map((reference) => `<li>${esc(reference)}</li>`).join("")}</ul></section>`).join("")}</div>
    <small>${esc(guidance.research_note || "这些规则会自动进入大纲整理、章节规划、正文、审稿和改稿；只提炼结构功能，不复制作品内容。")}</small>${sourceLinks}
  </article>`;
}

function craftGuidanceCard(guidance = {}) {
  const modules = Array.isArray(guidance.modules) ? guidance.modules : [];
  return `<article class="card prose-box wide craft-guide">
    <div class="genre-guide-head"><h3>AI 写作技法库</h3><span>按任务调用 · 不逐项套模板</span></div>
    <p>${esc(guidance.strategy || "总纲、章节规划、正文、审稿和改稿分别加载真正需要的技巧。")}</p>
    <div class="craft-module-grid">${modules.map((item) => `
      <section><div><h4>${esc(item.name)}</h4><span>${esc(item.used_for)}</span></div><p>${esc(item.description)}</p></section>`).join("")}</div>
    <small>当前覆盖角色工程、场景转折、视角距离、冲突选择、信息释放、节奏转场、伏笔兑现与句子细节；后续可继续按模块扩展。</small>
  </article>`;
}

function storyDiagnosticsCard(diagnostics = {}) {
  const count = Number(diagnostics.chapter_count || 0);
  const environmentCount = Number(diagnostics.environment_opening_count || 0);
  const issues = Array.isArray(diagnostics.issues) ? diagnostics.issues : [];
  const prose = diagnostics.prose_signals || {};
  const proseCandidates = Array.isArray(prose.candidates) ? prose.candidates : [];
  const markerEntries = Object.entries(prose.marker_counts || {}).slice(0, 10);
  const markerText = markerEntries.length ? markerEntries.map(([word, value]) => `${word}×${value}`).join("、") : "未发现预设高频标记";
  const syntaxEntries = Object.entries(prose.syntax_shape_counts || {}).slice(0, 8);
  const syntaxText = syntaxEntries.length ? syntaxEntries.map(([name, value]) => `${name}×${value}`).join("、") : "未圈出预设句法族";
  const technical = prose.technical_load || {};
  const highConfidenceRedundancy = Number(prose.high_confidence_redundancy_count || 0);
  if (!count) return "";
  return `<article class="card prose-box wide diagnostics-card ${issues.length ? "has-issues" : ""}">
    <div class="genre-guide-head"><h3>连续性与本地文风诊断</h3><span>${issues.length ? `${issues.length} 个明确冲突` : "未发现明确时间冲突"}${highConfidenceRedundancy ? ` · ${highConfidenceRedundancy} 处高置信冗余` : ""}</span></div>
    <div class="diagnostic-summary"><strong>${environmentCount} / ${count}</strong><p>章采用环境 / 时空交代开篇。环境描写本身没有错，但连续高频使用会形成明显模板感。</p></div>
    ${issues.length ? `<div class="diagnostic-issues">${issues.map((item) => `<section><strong>${esc(item.between)} · ${esc(item.category)}</strong><p>${esc(item.message)}</p><ul>${(item.evidence || []).map((line) => `<li>${esc(line)}</li>`).join("")}</ul></section>`).join("")}</div>` : ""}
    <div class="diagnostic-issues"><section><strong>本地文风扫描 · 高置信冗余直接返修，其余只圈候选</strong><p>高频词形：${esc(markerText)}；句法族：${esc(syntaxText)}；显性比喻 ${Number(prose.simile_count || 0)} 次；短段 ${Number(prose.short_paragraph_count || 0)} / ${Number(prose.paragraph_count || 0)}。</p><p>专业负担：数字与单位 ${Number(technical.number_unit_count || 0)} 处，英文缩写 ${Number(technical.english_acronym_count || 0)} 处，术语密集段 ${Number(technical.dense_paragraph_count || 0)} 段。</p>${proseCandidates.length ? `<ul>${proseCandidates.slice(0, 8).map((item) => `<li>第${esc(item.chapter_number)}章 · ${esc(item.category)}：${esc(item.evidence)}</li>`).join("")}</ul>` : ""}</section></div>
    <small>单个词、对照句或专业名词不是错误。只有它缺少前因、越过证据、重复同一结构，或让读者先懂术语才能理解剧情时才要求返修；生成下一章会读取上一章结尾和硬连续性事实。</small>
  </article>`;
}

function renderOverview() {
  const novel = state.novel;
  const total = novel.chapters.reduce((sum, item) => sum + item.content.replace(/\s/g, "").length, 0);
  $("#tabContent").innerHTML = `
    <div class="section-head"><div><h2>作者大纲与 AI 资料</h2><p>你负责全书大纲；AI 自动维护人物、规则、章节任务、正文规范和连续性。</p></div><div class="actions">
      <button class="button danger" data-action="delete-novel">删除作品</button><button class="button ghost" data-action="edit-generated-settings">查看 / 修正 AI 资料</button><button class="button secondary" data-action="generate-story-outline">AI 重新整理资料</button><button class="button primary" data-action="edit-novel">编辑作者大纲</button></div></div>
    <div class="overview-grid outline-grid">
      <article class="card prose-box"><h3>AI 提炼的核心卖点</h3><p>${esc(novel.premise || "等待 AI 从作者大纲中提炼")}</p></article>
      <article class="card prose-box"><h3>预定结局</h3><p>${esc(novel.planned_ending || "尚未填写")}</p></article>
      <article class="card prose-box wide author-outline"><h3>作者全书大纲（最高依据）</h3><p>${esc(novel.story_outline || "尚未填写")}</p></article>
      <article class="card prose-box wide mode-card ${novel.adult_mode ? "adult" : ""}"><div class="genre-guide-head"><h3>作品模式</h3><span>${novel.adult_mode ? "成人模式" : "普通模式"}</span></div>
        <p>${novel.adult_mode ? esc(novel.adult_prompt || "未填写额外成人写作要求；按作者大纲和章节方向调用成人主笔。") : "使用普通正文主笔；与成人模式遵守相同的固定亲密关系边界。"}</p>
        <small>修改位置：点击右上角“编辑作者大纲”。成人主笔模型在“模型与 API”中选择。</small></article>
      ${genreGuidanceCard(novel.genre_guidance)}
      ${craftGuidanceCard(novel.craft_guidance)}
      ${storyDiagnosticsCard(novel.story_diagnostics)}
      <article class="card prose-box wide"><h3>分卷 / 阶段推进</h3><p>${esc(novel.volume_outline || "尚未填写")}</p></article>
      <article class="card prose-box"><h3>正文执行规范</h3><p>${esc(novel.writing_rules || novel.style_guide || "尚未填写")}</p></article>
      <article class="card prose-box"><h3>禁止写法</h3><p>${esc(novel.forbidden_patterns || "尚未填写")}</p></article>
    </div><div class="stat-line">${novel.status} · ${novel.chapters.length} 章 · 约 ${total.toLocaleString()} 字 · ${novel.characters.length} 位人物</div>`;
}

function renderNovelManagement() {
  const items = state.novels || [];
  $("#tabContent").innerHTML = `
    <div class="section-head"><div><h2>小说管理</h2><p>在这里打开、编辑或删除本地作品。删除会同时移除该书的章节、人物、规则和记忆。</p></div><button class="button primary" data-action="new-novel">＋ 新建作品</button></div>
    <div class="manage-list">${items.length ? items.map((item) => `
      <article class="manage-novel ${state.novel?.id === item.id ? "active" : ""}">
        <div><div class="manage-title"><h3>${esc(item.title)}</h3><span>${esc(item.genre || "未设置类型")}</span></div>
          <p>${esc(item.status)} · ${item.chapter_count} 章 · ${item.character_count} 位人物 · ${item.adult_mode ? "成人模式" : "普通模式"}</p></div>
        <div class="actions"><button class="button ghost small" data-action="manage-open-novel" data-id="${item.id}">打开</button><button class="button secondary small" data-action="manage-edit-novel" data-id="${item.id}">编辑</button><button class="button danger small" data-action="delete-novel" data-id="${item.id}">删除</button></div>
      </article>`).join("") : `<div class="empty-mini">还没有作品。点击“新建作品”开始。</div>`}</div>`;
}

function modelSelect(name, label, value, description) {
  return `<div class="model-role"><div><label for="${name}">${label}</label><p>${description}</p></div>
    <input id="${name}" list="modelCatalog" value="${esc(value || "")}" placeholder="输入或选择模型 ID" /></div>`;
}

function renderModelSettings() {
  const settings = state.modelSettings || { provider: "openai_compatible", base_url: "", default_model: "", feature_models: {} };
  const features = settings.feature_models || {};
  const availableModels = Array.isArray(state.availableModels) ? state.availableModels : [];
  const options = availableModels.map((item) => `<option value="${esc(item)}"></option>`).join("");
  $("#tabContent").innerHTML = `
    <div class="section-head"><div><h2>模型与 API</h2><p>同一个中转 API 下，可以让不同模型分别负责规划、写作、记忆和审稿。</p></div>
      <div class="actions"><button class="button ghost" data-action="save-model-settings">保存配置</button><button class="button primary" data-action="save-and-load-models">保存并读取模型</button></div></div>
    <datalist id="modelCatalog">${options}</datalist>
    <div class="settings-layout">
      <section class="settings-card"><div class="settings-card-head"><div><span class="step-number">01</span><h3>接入服务</h3></div><span class="secure-note">仅保存在本机</span></div>
        <div class="field"><label>接口类型</label><select id="providerSelect"><option value="openai_compatible" ${settings.provider === "openai_compatible" ? "selected" : ""}>OpenAI 兼容中转 API</option><option value="gemini" ${settings.provider === "gemini" ? "selected" : ""}>Gemini 官方 API</option></select></div>
        <div class="field"><label>API Base URL</label><input id="baseUrlInput" value="${esc(settings.base_url || "")}" placeholder="https://example.com/v1" /></div>
        <div class="field"><label>API Key</label><input id="apiKeyInput" type="password" autocomplete="new-password" placeholder="${settings.api_key_configured ? `已保存 ${esc(settings.api_key_hint)}；留空保持不变` : "粘贴 API Key"}" /></div>
        <div class="field"><label>默认模型</label><input id="defaultModelInput" list="modelCatalog" value="${esc(settings.default_model || "")}" placeholder="先填一个模型 ID" /></div>
        <div class="connection-state ${settings.configured ? "ready" : ""}"><span></span>${settings.configured ? "接口配置已保存" : "尚未完成接口配置"}${availableModels.length ? ` · 已读取 ${availableModels.length} 个模型` : ""}</div>
      </section>
      <section class="settings-card"><div class="settings-card-head"><div><span class="step-number">02</span><h3>功能分工</h3></div><span class="secure-note">留空时使用默认模型</span></div>
        <div class="model-role-list">
          ${modelSelect("plannerModel", "剧情导演", features.planner, "负责因果、节拍、伏笔和章节结构，适合推理较强的模型。")}
          ${modelSelect("writerModel", "正文主笔", features.writer, "负责实际正文、人物语气和情绪，适合文笔与长输出较强的模型。")}
          ${modelSelect("adultWriterModel", "成人模式主笔 / 改稿", features.adult_writer, "只在小说选择成人模式时调用；从中转站模型列表选择，留空则使用默认模型。")}
          ${modelSelect("memoryModel", "记忆编辑", features.memory, "负责摘要和事实卡片，可选择更快、更便宜的模型。")}
          ${modelSelect("reviewerModel", "审稿编辑", features.reviewer, "负责找出 OOC、逻辑、时间线和节奏问题，适合判断稳定的模型。")}
          ${modelSelect("reviserModel", "改稿作者", features.reviser, "根据审稿报告重写正文，通常可与正文主笔使用同一模型。")}
        </div>
      </section>
    </div>
    <div class="settings-tip"><strong>建议：</strong>先用强模型负责剧情导演、正文主笔和改稿；便宜快速的模型负责记忆整理。选择框会显示中转站 /models 返回的模型，也允许手动输入。</div>`;
}

function field(name, label, value = "", type = "input", placeholder = "") {
  const control = type === "textarea"
    ? `<textarea name="${name}" placeholder="${esc(placeholder)}">${esc(value)}</textarea>`
    : `<input name="${name}" type="${type}" value="${esc(value)}" placeholder="${esc(placeholder)}" ${type === "number" ? 'min="1"' : ""} />`;
  return `<div class="field"><label>${label}</label>${control}</div>`;
}

function openDialog({ eyebrow = "", title, submit = "保存", fields, onSubmit }) {
  $("#dialogEyebrow").textContent = eyebrow;
  $("#dialogTitle").textContent = title;
  $("#dialogSubmit").textContent = submit;
  $("#dialogFields").innerHTML = fields;
  state.dialogSubmit = onSubmit;
  $("#formDialog").showModal();
  $("#dialogFields input, #dialogFields textarea")?.focus();
}

async function onDialogSubmit(event) {
  event.preventDefault();
  if (!state.dialogSubmit) return;
  const data = Object.fromEntries(new FormData(event.currentTarget));
  try {
    await state.dialogSubmit(data);
    $("#formDialog").close();
  } catch (error) { toast(error.message, true); }
}

function novelDialog(novel = null) {
  openDialog({ eyebrow: "作者只负责两件事之一", title: novel ? "编辑作者全书大纲" : "粘贴你的全书大纲", submit: "保存并让 AI 整理资料",
    fields: field("title", "书名", novel?.title, "input", "暂定名也可以") +
      `<div class="field two">${field("genre", "类型", novel?.genre, "input", "如：都市悬疑")}${field("status", "状态", novel?.status || "构思中", "input")}</div>` +
      `<div class="adult-mode-choice"><div><strong>选择这本书的创作模式</strong><small>两种模式遵守完全相同的固定边界；成人模式只负责切换模型和加载补充要求。</small></div>
        <label><input type="radio" name="adult_mode" value="false" ${!novel?.adult_mode ? "checked" : ""}/><span><b>普通模式</b><em>使用正文主笔模型</em></span></label>
        <label><input type="radio" name="adult_mode" value="true" ${novel?.adult_mode ? "checked" : ""}/><span><b>成人模式</b><em>使用成人主笔模型，按大纲选择性启用补充要求</em></span></label>
      </div>` +
      field("story_outline", "作者全书大纲", novel?.story_outline || novel?.premise, "textarea", "写清主线、关键转折和你想要的结局。人物档案、世界规则和分卷结构交给 AI 整理。") +
      field("style_guide", "额外文风偏好（可选）", novel?.style_guide, "textarea", "只写你特别在意的感觉；不填也可以。") +
      field("adult_prompt", "成人模式补充要求（仅成人模式调用）", novel?.adult_prompt, "textarea", "填写本书在成熟关系、情绪、视角和叙事节奏方面的额外要求。不会覆盖所有作品固定边界。"),
    onSubmit: async (data) => {
      if (!data.title.trim()) throw new Error("书名不能为空");
      if (!data.story_outline.trim()) throw new Error("请先填写作者全书大纲");
      const body = {
        title: data.title, genre: data.genre, status: data.status, story_outline: data.story_outline,
        adult_mode: data.adult_mode === "true", adult_prompt: data.adult_prompt,
        style_guide: data.style_guide, premise: novel?.premise || "", volume_outline: novel?.volume_outline || "",
        planned_ending: novel?.planned_ending || "", writing_rules: novel?.writing_rules || "",
        forbidden_patterns: novel?.forbidden_patterns || "",
      };
      const result = novel ? await api(`/api/novels/${novel.id}`, { method: "PUT", body }) : await api("/api/novels", { method: "POST", body });
      await loadNovels(result.id);
      loading(true, "AI 正在从作者大纲整理人物、世界规则和创作规范…");
      let warning = "";
      try { await api(`/api/novels/${result.id}/ai/outline`, { method: "POST", body: { instruction: "忠实整理作者大纲，不改变主线和结局。", model: model() } }); }
      catch (error) { warning = error.message; }
      finally { loading(false); }
      await selectNovel(result.id); state.tab = "overview"; renderTab();
      toast(warning ? `作者大纲已保存；AI资料整理失败：${warning}` : "作者大纲已保存，AI资料已经自动整理", Boolean(warning));
    },
  });
}

function generatedSettingsDialog() {
  const novel = state.novel;
  openDialog({ eyebrow: "AI 自动维护，可人工纠偏", title: "修正 AI 整理的作品资料", submit: "保存修正", fields:
    field("premise", "核心卖点", novel.premise, "textarea") +
    field("volume_outline", "分卷 / 阶段推进", novel.volume_outline, "textarea") +
    field("planned_ending", "AI 整理的结局落点", novel.planned_ending, "textarea") +
    field("writing_rules", "正文执行规范", novel.writing_rules, "textarea") +
    field("forbidden_patterns", "禁止写法", novel.forbidden_patterns, "textarea"),
    onSubmit: async (data) => {
      const body = {
        title: novel.title, genre: novel.genre, status: novel.status, story_outline: novel.story_outline,
        style_guide: novel.style_guide, adult_mode: Boolean(novel.adult_mode), adult_prompt: novel.adult_prompt || "", ...data,
      };
      await api(`/api/novels/${novel.id}`, { method: "PUT", body });
      await selectNovel(novel.id); state.tab = "overview"; renderTab(); toast("AI作品资料已修正");
    },
  });
}

function characterDialog(item = null) {
  openDialog({ eyebrow: "角色约束", title: item ? `编辑 ${item.name}` : "添加人物", fields:
    `<div class="field two">${field("name", "姓名", item?.name)}${field("role", "角色定位", item?.role, "input", "主角 / 对手 / 导师")}</div>` +
    field("profile", "人物档案", item?.profile, "textarea", "年龄、外貌、背景、欲望、恐惧、当前状态") +
    field("voice", "说话方式", item?.voice, "textarea", "句式、口头禅、措辞倾向、不会怎么说") +
    field("behavior_rules", "行为边界", item?.behavior_rules, "textarea", "危险时先做什么？绝不会做什么？") +
    field("arc", "人物弧线", item?.arc, "textarea", "起点、变化方向与终点"),
    onSubmit: async (data) => {
      if (!data.name.trim()) throw new Error("人物姓名不能为空");
      await api(item ? `/api/characters/${item.id}` : `/api/novels/${state.novel.id}/characters`, { method: item ? "PUT" : "POST", body: data });
      await selectNovel(state.novel.id); toast("人物档案已保存");
    },
  });
}

function worldDialog(item = null) {
  openDialog({ eyebrow: "设定约束", title: item ? `编辑 ${item.title}` : "添加世界规则", fields:
    `<div class="field two">${field("title", "规则名称", item?.title)}${field("category", "分类", item?.category || "世界规则", "input", "能力体系 / 地点 / 组织")}</div>` +
    field("content", "具体内容", item?.content, "textarea", "写清有效条件、代价、边界与例外") +
    `<label class="check-field"><input name="is_locked" type="checkbox" ${item?.is_locked !== 0 ? "checked" : ""}/> 设为硬规则，生成时必须遵守</label>`,
    onSubmit: async (data) => {
      if (!data.title.trim()) throw new Error("规则名称不能为空");
      data.is_locked = data.is_locked === "on";
      await api(item ? `/api/world/${item.id}` : `/api/novels/${state.novel.id}/world`, { method: item ? "PUT" : "POST", body: data });
      await selectNovel(state.novel.id); toast("世界规则已保存");
    },
  });
}

function memoryDialog(item = null) {
  openDialog({ eyebrow: "长期记忆", title: item ? `编辑 ${item.title}` : "手动记录事实", fields:
    `<div class="field two">${field("title", "标题", item?.title)}${field("kind", "类型", item?.kind || "事件", "input", "事件 / 状态 / 伏笔 / 关系")}</div>` +
    field("content", "原子事实", item?.content, "textarea", "一张卡只写一个确定事实，说明人物、时间、地点和当前结果") +
    field("entities", "相关实体", item?.entities?.join("、") || "", "input", "人物、地点、组织或物品，用顿号分隔") +
    `<div class="field two">${field("importance", "重要度（1-5）", item?.importance || 3, "number")}${field("status", "状态", item?.status || "有效", "input", "有效 / 已解决")}</div>`,
    onSubmit: async (data) => {
      if (!data.title.trim()) throw new Error("记忆标题不能为空");
      data.entities = data.entities.split(/[、,，]/).map((x) => x.trim()).filter(Boolean);
      data.importance = Number(data.importance);
      await api(item ? `/api/memories/${item.id}` : `/api/novels/${state.novel.id}/memories`, { method: item ? "PUT" : "POST", body: data });
      await selectNovel(state.novel.id); toast("长期记忆已保存");
    },
  });
}

function planDialog() {
  openDialog({ eyebrow: "作者只负责两件事之二", title: `第 ${Math.max(0, ...state.novel.chapters.map((c) => c.number)) + 1} 章大概怎么写`, submit: "交给 AI 完成本章", fields:
    `<div class="review-brief"><strong>你只需要给方向</strong><p>不用写任务拆解、场景节拍、人物状态或世界规则。AI 会自动规划、写正文、概括、更新资料并验收。</p></div>` +
    field("goal", "这一章大概怎么写", "", "textarea", "例如：主角第一次进入禁区，在寻找出口时发现队友隐瞒身份；两人暂时不能翻脸，结尾出现规则异变。") +
    field("target_words", "目标字数", "3000", "number") +
    `<label class="check-field"><input name="auto_review" type="checkbox" checked/> 自动验收；发现硬伤时自动返修一次</label>`,
    onSubmit: async (data) => {
      if (!data.goal.trim()) throw new Error("请写下这一章大概怎么写");
      $("#formDialog").close();
      try {
        const result = await runChapterPipeline(data.goal, Number(data.target_words), data.auto_review === "on");
        state.tab = "chapters"; await selectNovel(state.novel.id);
        const passed = !result.finalReview || Boolean(result.finalReview.passed) || !(result.finalReview.issues || []).length;
        toast(result.chapter.summary_warning ? "正文已完成，但资料整理需要稍后重试" : result.wasRevised ? (passed ? "本章已自动返修并通过验收" : "本章已返修一次，仍有硬伤请你决定") : (passed ? "本章正文、概括和资料更新已全部完成" : "正文已完成，验收发现硬伤"), Boolean(result.chapter.summary_warning || !passed));
      } catch (error) {
        if (state.chapterId) { state.tab = "chapters"; await selectNovel(state.novel.id); }
        throw error;
      } finally { loading(false); }
    },
  });
}

async function runChapterPipeline(goal, targetWords, autoReview = false, stage = (message) => loading(true, message)) {
  stage("AI 正在把你的想法拆成可执行章节任务…");
  let chapter = await api(`/api/novels/${state.novel.id}/ai/plan`, {
    method: "POST", body: { goal, target_words: targetWords, model: model() },
  });
  state.chapterId = chapter.id;
  stage("正文主笔正在写作；完成后会自动概括并更新人物与规则…");
  chapter = await api(`/api/chapters/${chapter.id}/ai/generate`, {
    method: "POST", body: { target_words: targetWords, model: model(), auto_summarize: true },
  });
  let finalReview = null;
  let wasRevised = false;
  if (autoReview) {
    stage("交付编辑正在验收正文，只检查必须返修的硬伤…");
    finalReview = await api(`/api/chapters/${chapter.id}/ai/review`, { method: "POST", body: { model: model() } });
    const passed = Boolean(finalReview.passed) || !(finalReview.issues || []).length;
    if (!passed) {
      stage("发现明确硬伤，AI 正在自动返修一次并重新整理记忆…");
      chapter = await api(`/api/chapters/${chapter.id}/ai/revise`, {
        method: "POST",
        body: {
          instruction: "只修复验收报告列出的硬伤，不做无关的风格改写，不改变作者给出的本章方向。",
          model: model(), auto_summarize: true,
        },
      });
      wasRevised = true;
      stage("返修完成，正在进行最后一次交付验收…");
      finalReview = await api(`/api/chapters/${chapter.id}/ai/review`, { method: "POST", body: { model: model() } });
    }
  }
  return { chapter, finalReview, wasRevised };
}

function parseBatchGoals(value) {
  return String(value || "").split(/\r?\n/)
    .map((line) => line.replace(/^\s*(?:第?\s*\d+\s*章?\s*[.．、:：\-—]?\s*)/, "").trim())
    .filter(Boolean);
}

function batchWriteDialog() {
  const latest = [...state.novel.chapters].sort((a, b) => a.number - b.number).at(-1);
  if (latest?.outline?.trim() && !latest?.content?.trim()) throw new Error(`第 ${latest.number} 章已经规划但正文为空，请先完成或删除该章再批量写作`);
  if (latest?.content?.trim() && !latest?.summary?.trim()) throw new Error(`第 ${latest.number} 章还没有连续性记忆，请先点击“AI 整理记忆”再批量写作`);
  const firstNumber = Math.max(0, ...state.novel.chapters.map((chapter) => chapter.number)) + 1;
  openDialog({
    eyebrow: "连续创作队列",
    title: `从第 ${firstNumber} 章开始批量写作`,
    submit: "开始按顺序生成",
    fields:
      `<div class="review-brief"><strong>每行对应一章</strong><p>墨舟会严格按顺序完成“规划 → 正文 → 连续性记忆”，上一章整理成功后才开始下一章。中途失败会立即停止，已经完成的章节不会丢失。</p></div>` +
      field("goals", "各章大概怎么写（2—8行）", "", "textarea", "例如：\n主角进入旧车站，在失物招领处发现自己的遗照\n他追查照片来源，与值班员交换一个秘密\n末班车到站，失踪队友从车上下来却不认识他") +
      field("target_words", "每章目标字数", "3000", "number") +
      `<label class="check-field"><input name="auto_review" type="checkbox"/> 每章自动验收；发现硬伤时自动返修一次</label>` +
      `<small class="cost-note">调用提示：不验收约3次模型调用/章；验收通过约4次/章；若触发返修和复验，最多约7次/章。为控制按次费用，批量验收默认关闭。</small>`,
    onSubmit: async (data) => {
      const goals = parseBatchGoals(data.goals);
      if (goals.length < 2) throw new Error("请至少填写两行章节方向");
      if (goals.length > 8) throw new Error("一次最多生成8章，避免长时间无人检查导致方向偏移");
      const targetWords = Number(data.target_words);
      if (!Number.isFinite(targetWords) || targetWords < 500 || targetWords > 10000) throw new Error("每章目标字数应在500到10000之间");
      const autoReview = data.auto_review === "on";
      $("#formDialog").close();
      let completed = 0;
      let currentNumber = firstNumber;
      try {
        for (let index = 0; index < goals.length; index += 1) {
          currentNumber = firstNumber + index;
          const prefix = `批量写作 ${index + 1}/${goals.length} · 第 ${currentNumber} 章`;
          const result = await runChapterPipeline(
            goals[index], targetWords, autoReview,
            (message) => loading(true, `${prefix}\n${message}`),
          );
          completed += 1;
          if (result.chapter.summary_warning) {
            throw new Error(`第 ${currentNumber} 章正文已保存，但连续性记忆整理失败；为避免后续吃书，批量任务已经停止`);
          }
          const passed = !result.finalReview || Boolean(result.finalReview.passed) || !(result.finalReview.issues || []).length;
          if (autoReview && !passed) {
            throw new Error(`第 ${currentNumber} 章自动返修后仍未通过验收；请作者决定后再继续`);
          }
        }
        state.tab = "chapters";
        await selectNovel(state.novel.id);
        toast(`批量写作完成：已生成 ${completed} 章`);
      } catch (error) {
        state.tab = "chapters";
        await selectNovel(state.novel.id);
        toast(`已完成 ${completed}/${goals.length} 章；第 ${currentNumber} 章停止：${error.message}`, true);
      } finally { loading(false); }
    },
  });
}

function outlineDialog() {
  openDialog({ eyebrow: "AI 后台资料员", title: "重新整理整部作品资料", submit: "开始整理", fields:
    `<div class="review-brief"><strong>自动生成和补全</strong><p>核心卖点、分卷推进、结局落点、正文规范、禁止写法、人物档案和世界规则。作者全书大纲不会被改写。</p></div>` +
    field("instruction", "补充要求（可选）", "", "textarea", "例如：人物档案不要增加大纲外的主角；规则只整理已经明确或主线必需的内容。"),
    onSubmit: async (data) => {
      $("#formDialog").close(); loading(true, "AI 正在从作者大纲整理人物、世界规则和创作规范…");
      try {
        await api(`/api/novels/${state.novel.id}/ai/outline`, { method: "POST", body: { instruction: data.instruction, model: model() } });
        state.tab = "overview"; await selectNovel(state.novel.id); toast("作品资料已自动整理，人物与世界规则也已更新");
      } finally { loading(false); }
    },
  });
}

function reviseDialog() {
  openDialog({ eyebrow: "AI 改稿", title: `返修第 ${currentChapter().number} 章`, submit: "开始返修", fields:
    `<div class="review-brief"><strong>审稿任务书</strong><p>${esc(state.review?.rewrite_brief || "按审稿报告修复本章问题")}</p></div>` +
    field("instruction", "作者补充要求（可选）", "", "textarea", "例如：保留开头的雨夜场景；不要削弱女主的主动性。"),
    onSubmit: async (data) => {
      $("#formDialog").close(); loading(true, "改稿作者正在返修，原正文已自动留存版本…");
      try {
        const chapter = await api(`/api/chapters/${state.chapterId}/ai/revise`, { method: "POST", body: { instruction: data.instruction, model: model(), auto_summarize: true } });
        await selectNovel(state.novel.id);
        toast(chapter.summary_warning ? "返修稿已保存；记忆整理可稍后重试" : "返修完成，记忆已同步更新", Boolean(chapter.summary_warning));
      } finally { loading(false); }
    },
  });
}

function versionsDialog() {
  const rows = state.versions.length ? state.versions.map((item) => `<div class="version-row"><div><strong>${esc(item.label)}</strong><span>${esc(item.created_at)} · ${item.content_length.toLocaleString()} 字 · ${esc(item.status)}</span></div><button type="button" class="button small" data-action="restore-version" data-id="${item.id}">恢复</button></div>`).join("") : `<p class="empty-mini">还没有历史版本。重新生成或AI返修前会自动备份。</p>`;
  openDialog({ eyebrow: "安全网", title: "章节历史版本", submit: "关闭", fields: `<div class="version-list">${rows}</div>`, onSubmit: async () => {} });
}

async function saveChapter(silent = false) {
  const chapter = currentChapter();
  if (!chapter) return;
  const payload = {
    number: chapter.number, title: $("#chapterTitle").value.trim(), goal: $("#chapterGoal").value,
    outline: $("#chapterOutline").value, content: $("#chapterContent").value,
    summary: $("#chapterSummary").value, status: chapter.status,
  };
  const updated = await api(`/api/chapters/${chapter.id}`, { method: "PUT", body: payload });
  Object.assign(chapter, updated);
  if (!silent) toast(updated.memory_stale ? "正文已保存；旧记忆已清除，请重新整理本章记忆" : "章节已保存", Boolean(updated.memory_stale));
}

async function onClick(event) {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const action = button.dataset.action;
  const id = Number(button.dataset.id);
  try {
    if (action === "new-novel") novelDialog();
    else if (action === "close-dialog") $("#formDialog").close();
    else if (action === "select-novel") await selectNovel(id);
    else if (action === "edit-novel") novelDialog(state.novel);
    else if (action === "open-novel-management") openNovelManagementView();
    else if (action === "toggle-theme") toggleTheme();
    else if (action === "manage-open-novel") { state.tab = "chapters"; await selectNovel(id); }
    else if (action === "manage-edit-novel") { if (state.novel?.id !== id) await selectNovel(id); novelDialog(state.novel); }
    else if (action === "new-character") characterDialog();
    else if (action === "edit-character") characterDialog(state.novel.characters.find((x) => x.id === id));
    else if (action === "new-world") worldDialog();
    else if (action === "edit-world") worldDialog(state.novel.world_entries.find((x) => x.id === id));
    else if (action === "select-chapter") { state.chapterId = id; await loadChapterMeta(); renderChapters(); }
    else if (action === "plan-next") planDialog();
    else if (action === "batch-write") batchWriteDialog();
    else if (action === "save-chapter") await saveChapter();
    else if (action === "new-blank-chapter") await newBlankChapter();
    else if (action === "generate-chapter") await generateChapter();
    else if (action === "summarize-chapter") await summarizeChapter();
    else if (action === "review-chapter") await reviewChapter();
    else if (action === "revise-chapter") reviseDialog();
    else if (action === "show-versions") versionsDialog();
    else if (action === "restore-version") await restoreVersion(id);
    else if (action === "new-memory") memoryDialog();
    else if (action === "edit-memory") memoryDialog(state.novel.memory_items.find((x) => x.id === id));
    else if (action === "open-model-settings") openModelSettingsView();
    else if (action === "generate-story-outline") outlineDialog();
    else if (action === "edit-generated-settings") generatedSettingsDialog();
    else if (action === "reload-page") window.location.reload();
    else if (action === "save-model-settings") await saveModelSettings(false);
    else if (action === "save-and-load-models") await saveModelSettings(true);
    else if (action.startsWith("delete-")) await deleteItem(action, id);
  } catch (error) { loading(false); toast(error.message, true); }
}

function onTab(event) {
  const button = event.target.closest("[data-tab]");
  if (!button) return;
  state.tab = button.dataset.tab; renderTab();
}

function onGlobalInput(event) {
  if (event.target.id !== "memorySearch") return;
  state.memoryQuery = event.target.value;
  $("#memoryCards").innerHTML = memoryCards();
}

function onGlobalChange(event) {
  if (event.target.id !== "memoryStatus") return;
  state.memoryStatus = event.target.value;
  $("#memoryCards").innerHTML = memoryCards();
}

function collectModelSettings() {
  const defaultModel = $("#defaultModelInput").value.trim();
  return {
    provider: $("#providerSelect").value,
    base_url: $("#baseUrlInput").value.trim(),
    api_key: $("#apiKeyInput").value.trim(),
    default_model: defaultModel,
    feature_models: {
      planner: $("#plannerModel").value.trim() || defaultModel,
      writer: $("#writerModel").value.trim() || defaultModel,
      adult_writer: $("#adultWriterModel").value.trim() || defaultModel,
      memory: $("#memoryModel").value.trim() || defaultModel,
      reviewer: $("#reviewerModel").value.trim() || defaultModel,
      reviser: $("#reviserModel").value.trim() || defaultModel,
    },
  };
}

async function saveModelSettings(refreshModels) {
  const payload = collectModelSettings();
  loading(true, refreshModels ? "正在保存并读取中转站模型列表…" : "正在保存模型配置…");
  try {
    state.modelSettings = await api("/api/settings/model", { method: "PUT", body: payload });
    state.health = await api("/api/health");
    setApiStatus(state.health.model_configured, state.health.provider);
    renderModelSummary();
    let modelError = null;
    if (refreshModels) {
      try { await loadModels(); } catch (error) { modelError = error; }
    }
    renderModelSettings();
    if (modelError) throw modelError;
    toast(refreshModels ? `配置已保存，读取到 ${state.availableModels.length} 个模型` : "模型配置已保存");
  } finally { loading(false); }
}

async function newBlankChapter() {
  const number = Math.max(0, ...state.novel.chapters.map((item) => item.number)) + 1;
  const chapter = await api(`/api/novels/${state.novel.id}/chapters`, { method: "POST", body: { number, title: "", goal: "", outline: "", content: "", summary: "", status: "草稿" } });
  state.chapterId = chapter.id; await selectNovel(state.novel.id); toast(`已创建第 ${number} 章`);
}

async function generateChapter() {
  await saveChapter(true);
  const words = Number($("#targetWords").value || 3000);
  loading(true, "主笔正在生成正文，这可能需要一两分钟…");
  try {
    const chapter = await api(`/api/chapters/${state.chapterId}/ai/generate`, { method: "POST", body: { target_words: words, model: model(), auto_summarize: true } });
    await selectNovel(state.novel.id);
    const note = chapter.summary_warning ? "；正文已保存，但记忆整理失败，可稍后重试" : "；连续性记忆已自动整理";
    toast(`正文已生成，约 ${chapter.content.replace(/\s/g, "").length} 字${note}`, Boolean(chapter.summary_warning));
  } finally { loading(false); }
}

async function summarizeChapter() {
  await saveChapter(true); loading(true, "连续性编辑正在提取事实记忆…");
  try {
    await api(`/api/chapters/${state.chapterId}/ai/summarize`, { method: "POST", body: { model: model() } });
    await selectNovel(state.novel.id); toast("本章记忆已整理，后续章节会自动读取");
  } finally { loading(false); }
}

async function reviewChapter() {
  await saveChapter(true); loading(true, "编辑正在检查人物、一致性、逻辑与节奏…");
  try {
    state.review = await api(`/api/chapters/${state.chapterId}/ai/review`, { method: "POST", body: { model: model() } });
    renderChapters(); toast(`审稿完成：${state.review.overall_score} 分`);
  } finally { loading(false); }
}

async function restoreVersion(id) {
  if (!confirm("确定恢复这个版本吗？当前正文也会先自动备份。")) return;
  await api(`/api/chapters/${state.chapterId}/versions/restore`, { method: "POST", body: { version_id: id } });
  $("#formDialog").close();
  await selectNovel(state.novel.id); toast("历史版本已恢复，请重新整理本章记忆");
}

async function deleteItem(action, id) {
  const labels = { "delete-character": "这个人物", "delete-world": "这条规则", "delete-memory": "这条长期记忆", "delete-novel": "整部作品及其所有章节" };
  const targetNovelId = action === "delete-novel" ? (id || state.novel?.id) : null;
  const targetNovel = action === "delete-novel" ? state.novels.find((item) => item.id === targetNovelId) : null;
  const targetLabel = action === "delete-novel" && targetNovel ? `《${targetNovel.title}》及其所有章节` : labels[action];
  if (!confirm(`确定删除${targetLabel}吗？此操作无法撤销。`)) return;
  if (action === "delete-character") await api(`/api/characters/${id}`, { method: "DELETE" });
  if (action === "delete-world") await api(`/api/world/${id}`, { method: "DELETE" });
  if (action === "delete-memory") await api(`/api/memories/${id}`, { method: "DELETE" });
  if (action === "delete-novel") await api(`/api/novels/${targetNovelId}`, { method: "DELETE" });
  if (action === "delete-novel") {
    if (state.novel?.id === targetNovelId) state.novel = null;
    await loadNovels();
    if (state.novels.length) { state.tab = "manage"; renderTab(); }
  } else await selectNovel(state.novel.id);
  toast("已删除");
}

$("#newNovelButton").addEventListener("click", () => novelDialog());
init();
