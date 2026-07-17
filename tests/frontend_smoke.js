const fs = require("fs");
const vm = require("vm");

const tabContent = { innerHTML: "" };
const context = {
  console,
  document: {
    documentElement: { dataset: { theme: "ink" } },
    querySelector: (selector) => selector === "#tabContent" ? tabContent : {},
    querySelectorAll: () => [],
  },
  window: { location: { reload() {} }, localStorage: { setItem() {} } },
};

let source = fs.readFileSync("static/app.js", "utf8");
source = source.replace(/\n\$\("#newNovelButton"\)[\s\S]*$/, "\n");
source += `
  state.modelSettings = {
    provider: "openai_compatible",
    base_url: "https://example.com/v1",
    default_model: "writer-model",
    feature_models: { writer: "writer-model" },
  };
  renderModelSettings();
`;

vm.runInNewContext(source, context);

if (!tabContent.innerHTML.includes("API Base URL") || !tabContent.innerHTML.includes("writer-model")) {
  throw new Error("模型配置页没有正确渲染");
}

source = "";
vm.runInNewContext(`
  state.novel = {
    title: "试写", status: "构思中", premise: "未来来信", story_outline: "追查来信来源",
    volume_outline: "第一阶段验证来信", planned_ending: "切断循环", style_guide: "克制",
    writing_rules: "第三人称限知", forbidden_patterns: "禁止解释谜底", adult_mode: true,
    adult_prompt: "成熟关系必须影响人物后续选择", chapters: [], characters: [],
    genre_guidance: { research_note: "只抽象结构功能", research_sources: [{ name: "公开分类", url: "https://example.com" }], modules: [{ name: "同人 / 衍生 / 二次创作", reader_promise: ["原作偏转产生新因果"], style_profile: ["不复述原作"], innovation_patterns: ["推演蝴蝶效应"], references: ["公开衍生分类"] }] },
    craft_guidance: { strategy: "按任务加载", modules: [{ name: "角色弧光", used_for: "总纲与章节规划", description: "用选择和代价推进变化" }] },
    story_diagnostics: { chapter_count: 2, environment_opening_count: 2, issues: [{ category: "时间线冲突", between: "第1章 → 第2章", message: "抵达早于发车", evidence: ["六点发车", "五点抵达"] }] }
  };
  renderOverview();
`, context);
if (!tabContent.innerHTML.includes("作者全书大纲") || !tabContent.innerHTML.includes("AI 重新整理资料") || !tabContent.innerHTML.includes("禁止解释谜底") || !tabContent.innerHTML.includes("AI 写作技法库") || !tabContent.innerHTML.includes("角色弧光") || !tabContent.innerHTML.includes("连续性与本地文风诊断") || !tabContent.innerHTML.includes("抵达早于发车") || !tabContent.innerHTML.includes("成人模式") || !tabContent.innerHTML.includes("成熟关系必须影响人物后续选择") || !tabContent.innerHTML.includes("自动匹配文风") || !tabContent.innerHTML.includes("推演蝴蝶效应")) {
  throw new Error("创作总纲页没有正确渲染");
}

vm.runInNewContext(`renderChapters();`, context);
if (!tabContent.innerHTML.includes("批量写多章")) {
  throw new Error("章节页没有批量写作入口");
}

vm.runInNewContext(`
  state.novels = [{ id: 1, title: "试写", genre: "悬疑", status: "构思中", chapter_count: 2, character_count: 1 }];
  renderNovelManagement();
`, context);
if (!tabContent.innerHTML.includes("小说管理") || !tabContent.innerHTML.includes("删除") || !tabContent.innerHTML.includes("2 章")) {
  throw new Error("小说管理页没有正确渲染");
}

console.log("frontend-render-ok");
