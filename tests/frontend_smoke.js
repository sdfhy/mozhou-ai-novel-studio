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
if (!/function reviseDialog\(\)[\s\S]*?onSubmit:\s*async\s*\(data\)\s*=>\s*\{\s*await saveChapter\(true\);[\s\S]*?\/ai\/revise/.test(source)) {
  throw new Error("AI 返修前没有先保存作者刚编辑的章节内容");
}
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
    writing_rules: "第三人称限知", forbidden_patterns: "禁止解释谜底", outline_mode: "blueprint", adult_mode: true,
    adult_prompt: "成熟关系必须影响人物后续选择",
    chapters: [{ id: 1, number: 1, title: "误差", goal: "只核对数据，禁止制造其他冲突", outline: "沈观保留异常数据", content: "", summary: "", status: "草稿" }],
    characters: [],
    outline_segments: [{ id: 1, start_chapter: 1, end_chapter: 10, title: "验证来信", entry_state: "只知道来信存在", exit_state: "确认信件来自未来但不知道寄信人", alignment_notes: "推进总纲第一阶段验证", outline: "第十章才确认寄信机制", reveal_plan: "1-3｜验证纸张与邮戳", forbidden_reveals: "不确认寄信人", priority: 0 }],
    genre_guidance: { research_note: "只抽象结构功能", research_sources: [{ name: "公开分类", url: "https://example.com" }], modules: [{ name: "同人 / 衍生 / 二次创作", reader_promise: ["原作偏转产生新因果"], style_profile: ["不复述原作"], innovation_patterns: ["推演蝴蝶效应"], references: ["公开衍生分类"] }] },
    craft_guidance: { strategy: "按任务加载", modules: [{ name: "角色弧光", used_for: "总纲与章节规划", description: "用选择和代价推进变化" }] },
    story_diagnostics: { chapter_count: 2, environment_opening_count: 2, issues: [{ category: "时间线冲突", between: "第1章 → 第2章", message: "抵达早于发车", evidence: ["六点发车", "五点抵达"] }] },
    timeline_diagnostics: {
      chapter_count: 1, hard_issue_count: 0, issue_count: 0, status: "时间线暂未发现冲突", note: "现实层与书中层分别检测。",
      issues: [], outline: { node_count: 1, tagged_node_count: 1, missing_time_chapters: [] },
      chapters: [{ chapter_number: 1, title: "误差", has_content: false, layers: [], outline_time: { start: "第一日清晨", end: "第一日上午", elapsed: "约两个时辰" } }]
    }
  };
  renderOverview();
`, context);
if (!tabContent.innerHTML.includes("作者全书总纲") || !tabContent.innerHTML.includes("AI 重新整理资料") || !tabContent.innerHTML.includes("禁止解释谜底") || !tabContent.innerHTML.includes("AI 写作技法库") || !tabContent.innerHTML.includes("角色弧光") || !tabContent.innerHTML.includes("连续性与本地文风诊断") || !tabContent.innerHTML.includes("抵达早于发车") || !tabContent.innerHTML.includes("成人模式") || !tabContent.innerHTML.includes("成熟关系必须影响人物后续选择") || !tabContent.innerHTML.includes("自动匹配文风") || !tabContent.innerHTML.includes("推演蝴蝶效应") || !tabContent.innerHTML.includes("总纲不会直接进入正文主笔上下文") || !tabContent.innerHTML.includes("作者全局最高写法要求") || !tabContent.innerHTML.includes("明确禁令不会被通用冲突")) {
  throw new Error("创作总纲页没有正确渲染");
}

vm.runInNewContext(`renderDetailedOutlines();`, context);
if (!tabContent.innerHTML.includes("细化大纲与信息防火墙") || !tabContent.innerHTML.includes("AI 根据总纲细化") || !tabContent.innerHTML.includes("验证来信") || !tabContent.innerHTML.includes("区间结束必须达到") || !tabContent.innerHTML.includes("区间蓝图 · 仅作者后台") || !tabContent.innerHTML.includes("蓝图模式")) {
  throw new Error("细化大纲页没有正确渲染");
}

vm.runInNewContext(`renderTimeline();`, context);
if (!tabContent.innerHTML.includes("独立时间线检测") || !tabContent.innerHTML.includes("时间线暂未发现冲突") || !tabContent.innerHTML.includes("第一日清晨")) {
  throw new Error("时间线检测页没有正确渲染");
}

vm.runInNewContext(`state.chapterId = 1; renderChapters();`, context);
if (!tabContent.innerHTML.includes("批量写多章") || !tabContent.innerHTML.includes("按我的意见改稿") || !tabContent.innerHTML.includes("删除并回退") || !tabContent.innerHTML.includes("本章最高优先") || !tabContent.innerHTML.includes("在未写部分自由设计") || !tabContent.innerHTML.includes("没有可执行细纲时可整体自由设计冲突与钩子") || !tabContent.innerHTML.includes("任何明确禁令始终生效")) {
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
