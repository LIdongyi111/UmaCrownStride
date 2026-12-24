/**
 * CrownStride「AI 与训练」大白话调参台独立控制器
 * 涵盖：历史脑子切换器 / 9 项思考参数 + 抽屉 / 5 维独立倍率保底扣分 + 3 色独立奖励
 *     / 5 套内置流派 + 自定义配方库 / 大白话实时打分试算器 / 3 档训练 + 11 项进阶抽屉 + 4 步进度条
 */
(function () {
  const STAT_META = [
    { name: "速度", cls: "text-sky-700 bg-sky-50 border-sky-200" },
    { name: "耐力", cls: "text-rose-700 bg-rose-50 border-rose-200" },
    { name: "力量", cls: "text-amber-800 bg-amber-50 border-amber-200" },
    { name: "根性", cls: "text-pink-700 bg-pink-50 border-pink-200" },
    { name: "智力", cls: "text-emerald-700 bg-emerald-50 border-emerald-200" },
  ];

  const BUILTIN_PRESETS = [
    {
      id: "vanilla",
      name: "⚖️ 官方均衡冲分",
      desc: "全默认 1.0，各项均衡，不设偏科",
      weights: {
        fiveStatusWeight: [1.0, 1.0, 1.0, 1.0, 1.0],
        fiveStatusTarget: [0, 0, 0, 0, 0],
        fiveStatusBelowTargetPenalty: [0.0, 0.0, 0.0, 0.0, 0.0],
        skillScoreScale: 1.0,
        ptScoreRateOverride: -1.0,
        uafAllWinBonus: 0.0,
        uafWinPerColorBonus: [0.0, 0.0, 0.0],
      },
    },
    {
      id: "long_stamina",
      name: "🏃 长距离保耐力",
      desc: "耐力倍率 1.35 + 保底 1200 + 缺耐强扣分",
      weights: {
        fiveStatusWeight: [1.05, 1.35, 1.0, 0.9, 1.0],
        fiveStatusTarget: [1600, 1200, 1100, 900, 1100],
        fiveStatusBelowTargetPenalty: [1.0, 3.5, 0.5, 0.0, 0.5],
        skillScoreScale: 1.05,
        ptScoreRateOverride: -1.0,
        uafAllWinBonus: 300.0,
        uafWinPerColorBonus: [0.0, 0.0, 0.0],
      },
    },
    {
      id: "sprint_mile",
      name: "⚡ 短/英冲速智",
      desc: "速度 1.25 / 智力 1.2 / 少点耐力",
      weights: {
        fiveStatusWeight: [1.25, 0.7, 1.15, 1.0, 1.2],
        fiveStatusTarget: [1700, 600, 1200, 1100, 1300],
        fiveStatusBelowTargetPenalty: [2.0, 0.0, 1.0, 0.0, 1.5],
        skillScoreScale: 1.0,
        ptScoreRateOverride: -1.0,
        uafAllWinBonus: 200.0,
        uafWinPerColorBonus: [0.0, 0.0, 0.0],
      },
    },
    {
      id: "skill_pt",
      name: "📚 技能流 / 猛攒 Pt",
      desc: "技能倍率 1.35 + Pt 折算 2.5，多吃灵光与技能点",
      weights: {
        fiveStatusWeight: [0.95, 0.95, 0.95, 0.95, 1.05],
        fiveStatusTarget: [0, 0, 0, 0, 0],
        fiveStatusBelowTargetPenalty: [0.0, 0.0, 0.0, 0.0, 0.0],
        skillScoreScale: 1.35,
        ptScoreRateOverride: 2.5,
        uafAllWinBonus: 300.0,
        uafWinPerColorBonus: [0.0, 0.0, 0.0],
      },
    },
    {
      id: "uaf_grandslam",
      name: "🏆 U.A.F. 大会满贯",
      desc: "全胜额外 +800 / 三色每胜场 +120，力保 15/15",
      weights: {
        fiveStatusWeight: [1.0, 1.0, 1.0, 1.0, 1.0],
        fiveStatusTarget: [0, 0, 0, 0, 0],
        fiveStatusBelowTargetPenalty: [0.0, 0.0, 0.0, 0.0, 0.0],
        skillScoreScale: 1.0,
        ptScoreRateOverride: -1.0,
        uafAllWinBonus: 800.0,
        uafWinPerColorBonus: [120.0, 120.0, 120.0],
      },
    },
  ];

  const SIM_CASES = {
    balanced: { stats: [1600, 1100, 1250, 1200, 1200], pt: 3000, wins: 15, allWin: true },
    low_sta: { stats: [1650, 820, 1280, 1150, 1220], pt: 2800, wins: 14, allWin: false },
    high_pt: { stats: [1520, 1080, 1180, 1120, 1260], pt: 3800, wins: 15, allWin: true },
  };

  const MODEL_DEFAULT_PARAMS = {
    ems: [1, 64, 1, 128, 128],
    tf: [3, 256, 4, 2],
    res: [3, 256],
    tl: [256],
  };

  const TRAIN_TIERS = {
    smoke: {
      label: "开始 1 分钟快速体检（不覆盖脑子）",
      max_files: 2,
      samples_per_file: 16,
      threads: 2,
      search_n: 32,
      full_prob: 0.25,
      steps: 4,
      batchsize: 16,
      deploy: false,
      verify_engine: true,
      new_weights: true,
    },
    quick: {
      label: "开始轻量微调训练并自动换装",
      max_files: 4,
      samples_per_file: 128,
      threads: 6,
      search_n: 256,
      full_prob: 1.0,
      steps: 300,
      batchsize: 128,
      deploy: true,
      verify_engine: true,
      new_weights: true,
    },
    full: {
      label: "开始深度正式训练并自动换装",
      max_files: 16,
      samples_per_file: 256,
      threads: 6,
      search_n: 256,
      full_prob: 1.0,
      card_rand_type: 2,
      modeltype: "ems",
      steps: 2000,
      batchsize: 256,
      deploy: true,
      verify_engine: true,
      new_weights: true,
    },
    overnight_tf: {
      label: "开始通宵专精大强脑训练 (tf · 固定卡组)",
      max_files: 48,
      samples_per_file: 256,
      threads: 6,
      search_n: 256,
      full_prob: 1.0,
      card_rand_type: 0,
      modeltype: "tf",
      steps: 6000,
      batchsize: 256,
      deploy: true,
      verify_engine: true,
      new_weights: true,
    },
  };

  let aiConfig = {
    radicalFactor: 3,
    searchSingleMax: 5000,
    maxDepth: 16,
    searchTotalMax: 0,
    searchCpuct: 1.0,
    eventStrength: 20,
    threadNum: 4,
    batchSize: 256,
    searchGroupSize: 1024,
    communicationMode: "localfile",
  };

  let weightConfig = JSON.parse(JSON.stringify(BUILTIN_PRESETS[0].weights));
  let skillConfig = {
    enabled: true,
    buy_at_end: true,
    dry_run: false,
    mid_career_enabled: false,
    mid_career_turns: [12, 36, 60],
    mid_career_before_race_pt: 600,
    mid_career_min_discount: 20,
    mid_career_reserve_pt: 150,
    max_mid_buys_per_trigger: 3,
    must_buy: [],
    priority_buy: [],
    blacklist: [],
    priority_sort_mode: "cheapest",
    auto_fill_mode: "cheapest_first",
    bundle_lower_for_upper: true,
    filter_by_aptitude: true,
    preferred_distances: [],
    preferred_styles: [],
    min_eval_value_ratio: 0.0,
  };
  let skillCatalog = [];
  let skillCatalogByName = {};
  let skillCatalogLoaded = false;
  let cnCatalogCache = null;
  const fixedDeckState = {
    umaId: 0,
    umaStars: 5,
    cards: [
      { id: 0, lb: 4 },
      { id: 0, lb: 4 },
      { id: 0, lb: 4 },
      { id: 0, lb: 4 },
      { id: 0, lb: 4 },
      { id: 0, lb: 4 },
    ],
    blue: [18, 0, 0, 0, 0],
  };
  const FP_CARD_ALIASES = {
    "鸣声雷动": "大鸣大放 大鸣 速大鸣 耐大鸣 duramente",
    "万籁争鸣": "耐万籁 万籁 sounds of earth",
    "黄金巨匠": "根巨匠 根黄金 巨匠 orfevre",
    "都留岐凉花": "凉花 友人凉花 ryoka",
    "神鹰": "速神鹰 酱鹰",
    "曼城茶座": "智茶座 茶座 咖啡",
    "目白麦昆": "智麦昆 麦昆",
    "北部玄驹": "小北 北黑 速北黑 根小北",
    "超级小海湾": "小溪 小海湾 耐小海湾",
    "美妙姿势": "美妙 智美妙",
    "佐岳鸣": "佐岳五月 佐岳",
    "目白拉莫娜": "目白高峰 高峰",
  };
  const skFilterState = { rarity: "", cat: "", dist: "", style: "" };
  let customPresets = [];
  let modelsList = [];
  let datasetsList = [];
  let selectedTier = "quick";
  let wired = false;

  function byId(id) {
    return document.getElementById(id);
  }

  function replaceClick(id, fn) {
    const el = byId(id);
    if (!el || !el.parentNode) return null;
    const clone = el.cloneNode(true);
    el.parentNode.replaceChild(clone, el);
    clone.addEventListener("click", fn);
    return clone;
  }

  function approxStatScore(v) {
    // 贴近马娘最终评分曲线（高属性边际递增，1200≈3841，1600≈5850）
    const x = Math.max(0, Math.min(2000, Number(v) || 0));
    if (x <= 1200) {
      return 0.0022 * x * x + 0.56 * x;
    }
    const base1200 = 0.0022 * 1200 * 1200 + 0.56 * 1200;
    const over = x - 1200;
    return base1200 + over * 4.75 + 0.0006 * over * over;
  }

  function renderAiConfigUI() {
    const isFast = Number(aiConfig.maxDepth) !== 78;
    const btnFast = byId("btnDepthFast");
    const btnDirect = byId("btnDepthDirect");
    if (btnFast && btnDirect) {
      btnFast.className = `p-3 rounded-xl text-left transition ${isFast ? "border-2 border-emerald-500 bg-emerald-50/60" : "border border-slate-200 bg-white hover:border-emerald-300"}`;
      btnDirect.className = `p-3 rounded-xl text-left transition ${!isFast ? "border-2 border-amber-500 bg-amber-50/70" : "border border-slate-200 bg-white hover:border-amber-300"}`;
    }
    const badge = byId("aiDepthBadge");
    if (badge) badge.textContent = `maxDepth = ${aiConfig.maxDepth}`;

    const setVal = (id, val) => {
      const el = byId(id);
      if (el) el.value = val;
    };
    setVal("aiRadicalFactor", aiConfig.radicalFactor);
    setVal("aiRadicalFactorNum", aiConfig.radicalFactor);
    setVal("aiSearchSingleMax", Math.min(20000, Number(aiConfig.searchSingleMax) || 5000));
    setVal("aiSearchSingleMaxNum", aiConfig.searchSingleMax);
    setVal("aiSearchTotalMax", aiConfig.searchTotalMax ?? 0);
    setVal("aiSearchCpuct", aiConfig.searchCpuct ?? 1.0);
    setVal("aiEventStrength", aiConfig.eventStrength ?? 20);
    setVal("aiThreadNum", aiConfig.threadNum ?? 4);
    setVal("aiBatchSize", aiConfig.batchSize ?? 256);
    setVal("aiSearchGroupSize", aiConfig.searchGroupSize ?? 1024);
  }

  function renderFiveStatGrid() {
    const grid = byId("aiFiveStatWeightsGrid");
    if (!grid) return;
    grid.innerHTML = STAT_META.map((m, i) => `
      <div class="px-2.5 py-1.5 rounded-lg bg-slate-50 border border-slate-200/80 grid grid-cols-12 items-center gap-1.5">
        <span class="col-span-2 text-center text-[11px] font-bold px-1 py-0.5 rounded border ${m.cls}">${m.name}</span>
        <div class="col-span-4 flex items-center gap-1.5" title="重要性倍率（默认 1.0，调高更爱练该项）">
          <input data-w-range="${i}" type="range" min="0" max="3" step="0.05" value="${weightConfig.fiveStatusWeight[i]}" class="w-full accent-indigo-600" />
          <input data-w-num="${i}" type="number" min="0" max="5" step="0.05" value="${weightConfig.fiveStatusWeight[i]}" class="w-13 text-right font-mono font-bold bg-white border border-slate-300 rounded px-1 py-0.5 text-[11px]" />
        </div>
        <div class="col-span-3 flex items-center justify-end gap-1" title="最低保底目标值（填 0 表示不设下限）">
          <span class="text-[10px] text-slate-500">保底</span>
          <input data-w-target="${i}" type="number" min="0" max="2500" step="50" value="${weightConfig.fiveStatusTarget[i]}" class="w-15 text-right font-mono font-bold bg-white border border-slate-300 rounded px-1 py-0.5 text-[11px]" />
        </div>
        <div class="col-span-3 flex items-center justify-end gap-1" title="低于保底目标时，每少 1 点扣多少分">
          <span class="text-[10px] text-slate-500">扣分</span>
          <input data-w-pen="${i}" type="number" min="0" max="50" step="0.5" value="${weightConfig.fiveStatusBelowTargetPenalty[i]}" class="w-13 text-right font-mono font-bold bg-white border border-rose-200 text-rose-700 rounded px-1 py-0.5 text-[11px]" />
        </div>
      </div>
    `).join("");

    grid.querySelectorAll("[data-w-range]").forEach((el) => {
      el.addEventListener("input", () => {
        const idx = Number(el.dataset.wRange);
        const val = Number(el.value);
        weightConfig.fiveStatusWeight[idx] = val;
        const num = grid.querySelector(`[data-w-num="${idx}"]`);
        if (num) num.value = val;
        updateScoreSimulator();
      });
    });
    grid.querySelectorAll("[data-w-num]").forEach((el) => {
      el.addEventListener("input", () => {
        const idx = Number(el.dataset.wNum);
        const val = Math.max(0, Math.min(5, Number(el.value) || 0));
        weightConfig.fiveStatusWeight[idx] = val;
        const rng = grid.querySelector(`[data-w-range="${idx}"]`);
        if (rng) rng.value = Math.min(3, val);
        updateScoreSimulator();
      });
    });
    grid.querySelectorAll("[data-w-target]").forEach((el) => {
      el.addEventListener("input", () => {
        const idx = Number(el.dataset.wTarget);
        weightConfig.fiveStatusTarget[idx] = Math.max(0, Math.min(2500, Math.round(Number(el.value) || 0)));
        updateScoreSimulator();
      });
    });
    grid.querySelectorAll("[data-w-pen]").forEach((el) => {
      el.addEventListener("input", () => {
        const idx = Number(el.dataset.wPen);
        weightConfig.fiveStatusBelowTargetPenalty[idx] = Math.max(0, Math.min(50, Number(el.value) || 0));
        updateScoreSimulator();
      });
    });
  }

  function renderWeightControlsUI() {
    renderFiveStatGrid();
    const setVal = (id, val) => {
      const el = byId(id);
      if (el) el.value = val;
    };
    setVal("aiSkillScoreScale", Math.min(3, Number(weightConfig.skillScoreScale ?? 1.0)));
    setVal("aiSkillScoreScaleNum", weightConfig.skillScoreScale ?? 1.0);
    setVal("aiPtScoreRateOverride", weightConfig.ptScoreRateOverride ?? -1.0);
    setVal("aiUafAllWinBonus", weightConfig.uafAllWinBonus ?? 0);
    const col = weightConfig.uafWinPerColorBonus || [0, 0, 0];
    setVal("aiUafColorBlue", col[0] ?? 0);
    setVal("aiUafColorRed", col[1] ?? 0);
    setVal("aiUafColorYellow", col[2] ?? 0);
    updateScoreSimulator();
  }

  function updateScoreSimulator() {
    const out = byId("simScoreSummary");
    if (!out) return;
    const stats = [0, 1, 2, 3, 4].map((i) => Number(byId(`simStat${i}`)?.value) || 0);
    const pt = Number(byId("simSkillPt")?.value) || 0;
    const wins = Math.max(0, Math.min(15, Number(byId("simUafWins")?.value) || 0));
    const allWin = Boolean(byId("simUafAllWin")?.checked);

    let baseStat = 0;
    let newStat = 0;
    let penTotal = 0;
    for (let i = 0; i < 5; i++) {
      const s = approxStatScore(stats[i]);
      baseStat += s;
      newStat += s * Number(weightConfig.fiveStatusWeight[i] ?? 1.0);
      const tgt = Number(weightConfig.fiveStatusTarget[i] || 0);
      const pen = Number(weightConfig.fiveStatusBelowTargetPenalty[i] || 0);
      if (tgt > 0 && pen > 0 && stats[i] < tgt) {
        penTotal += (tgt - stats[i]) * pen;
      }
    }

    const baseSkill = 2.0 * pt;
    const ptRate = Number(weightConfig.ptScoreRateOverride) > 0 ? Number(weightConfig.ptScoreRateOverride) : 2.0;
    const newSkill = ptRate * pt * Number(weightConfig.skillScoreScale ?? 1.0);

    const col = weightConfig.uafWinPerColorBonus || [0, 0, 0];
    const avgColBonus = (Number(col[0] || 0) + Number(col[1] || 0) + Number(col[2] || 0)) / 3.0;
    const uafExtra = (allWin ? Number(weightConfig.uafAllWinBonus || 0) : 0) + wins * avgColBonus;

    const baseTotal = Math.round(baseStat + baseSkill);
    const newTotal = Math.round(newStat - penTotal + newSkill + uafExtra);
    const delta = newTotal - baseTotal;
    const deltaText = delta > 0 ? `+${delta.toLocaleString()}` : delta.toLocaleString();

    // 生成一句大白话倾向总结
    const hints = [];
    for (let i = 0; i < 5; i++) {
      if (weightConfig.fiveStatusWeight[i] >= 1.15) hints.push(`多冲${STAT_META[i].name}`);
      if (weightConfig.fiveStatusTarget[i] > 0 && weightConfig.fiveStatusBelowTargetPenalty[i] > 0) {
        hints.push(`死守${STAT_META[i].name}≥${weightConfig.fiveStatusTarget[i]}`);
      }
    }
    if (weightConfig.skillScoreScale > 1.1 || weightConfig.ptScoreRateOverride > 2.1) hints.push("多攒技能 Pt");
    if (weightConfig.uafAllWinBonus > 0 || col.some((x) => Number(x) > 0)) hints.push("更看重 U.A.F. 胜场");
    const summaryLine = hints.length ? `当前偏好：${hints.join(" · ")}` : "当前偏好：与官方原版完全一致";

    out.innerHTML = `
      <div class="space-y-0.5">
        <div class="text-slate-300">原版默认估算：<strong class="font-mono text-white">${baseTotal.toLocaleString()}</strong> 分　→　新权重估算：<strong class="font-mono text-amber-300">${newTotal.toLocaleString()}</strong> 分
          <span class="ml-1.5 px-1.5 py-0.5 rounded font-mono font-bold ${delta > 0 ? "bg-emerald-500/20 text-emerald-300" : delta < 0 ? "bg-rose-500/20 text-rose-300" : "bg-slate-700 text-slate-300"}">${deltaText}</span>
        </div>
        <div class="text-[11px] text-slate-400">
          ${penTotal > 0 ? `⚠️ 本局触发未达保底扣分 <strong class="text-rose-300">-${Math.round(penTotal)}</strong> 分 · ` : ""}
          ${uafExtra !== 0 ? `🏆 U.A.F. 额外奖分 <strong class="text-emerald-300">${uafExtra > 0 ? "+" : ""}${Math.round(uafExtra)}</strong> · ` : ""}
          <span class="text-amber-200">${escapeHtml(summaryLine)}</span>
        </div>
      </div>
    `;
  }

  function renderWeightPresets() {
    const bar = byId("builtinWeightPresetsBar");
    if (bar) {
      bar.innerHTML = BUILTIN_PRESETS.map(
        (p) => `
        <button data-apply-builtin="${p.id}" type="button" title="${escapeHtml(p.desc)}" class="px-3 py-1.5 rounded-xl bg-white hover:bg-amber-100/80 border border-amber-200 text-slate-800 text-[11px] font-bold transition shadow-sm">
          ${escapeHtml(p.name)}
        </button>
      `
      ).join("");
      bar.querySelectorAll("[data-apply-builtin]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const preset = BUILTIN_PRESETS.find((x) => x.id === btn.dataset.applyBuiltin);
          if (!preset) return;
          weightConfig = JSON.parse(JSON.stringify(preset.weights));
          renderWeightControlsUI();
          showToast(`已套用「${preset.name}」，记得点右上角「保存并立即生效」`);
        });
      });
    }

    const cbar = byId("customWeightPresetsBar");
    if (!cbar) return;
    if (!customPresets.length) {
      cbar.classList.add("hidden");
      return;
    }
    cbar.classList.remove("hidden");
    cbar.innerHTML =
      `<span class="text-[11px] font-bold text-slate-600">我的配方：</span>` +
      customPresets
        .map(
          (p) => `
        <span class="inline-flex items-center rounded-lg bg-white border border-indigo-200 overflow-hidden">
          <button data-apply-custom="${escapeHtml(p.name)}" type="button" class="px-2.5 py-1 hover:bg-indigo-50 text-indigo-900 text-[11px] font-semibold">${escapeHtml(p.name)}</button>
          <button data-del-custom="${escapeHtml(p.name)}" type="button" title="删除配方" class="px-1.5 py-1 hover:bg-rose-50 text-slate-400 hover:text-rose-600 text-[11px]">×</button>
        </span>
      `
        )
        .join("");

    cbar.querySelectorAll("[data-apply-custom]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = customPresets.find((x) => x.name === btn.dataset.applyCustom);
        if (!p || !p.weights) return;
        weightConfig = normalizeWeightConfig(p.weights);
        renderWeightControlsUI();
        let extra = "";
        if (p.skill_config && typeof p.skill_config === "object") {
          skillConfig = normalizeSkillConfig(p.skill_config);
          renderSkillConfigUI();
          extra = "（含绑定的点技能清单）";
        }
        showToast(`已载入配方「${p.name}」${extra}，点「保存并立即生效」即可写入引擎`);
      });
    });
    cbar.querySelectorAll("[data-del-custom]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await window.CrownApi.post("/api/ai/presets/delete", { name: btn.dataset.delCustom });
          customPresets = res.presets || [];
          renderWeightPresets();
          showToast(`已删除配方「${btn.dataset.delCustom}」`);
        } catch (err) {
          showToast(`删除失败：${err.message}`);
        }
      });
    });
  }

  function renderModelLibrary() {
    const box = byId("aiModelLibraryList");
    if (!box) return;
    if (!modelsList.length) {
      box.innerHTML = `<div class="p-3 rounded-xl bg-slate-50 text-slate-400 text-center text-[11px]">暂无历史模型，练完第一个脑子会自动出现在这里。</div>`;
      return;
    }
    box.innerHTML = modelsList
      .map(
        (m) => `
      <div class="p-2.5 rounded-xl border ${m.is_active ? "border-emerald-400 bg-emerald-50/50" : "border-slate-200 bg-white"} flex items-center justify-between gap-2">
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-1.5">
            <span class="font-bold text-slate-900 truncate">${escapeHtml(m.label)}</span>
            ${m.is_active ? '<span class="px-1.5 py-0.5 rounded bg-emerald-600 text-white text-[9.5px] font-bold shrink-0">正在使用</span>' : ""}
          </div>
          <div class="text-[10.5px] text-slate-500 font-mono truncate">${escapeHtml(m.name)} · ${m.size_mb} MB · ${escapeHtml(m.mtime)}</div>
        </div>
        <div class="flex items-center gap-1 shrink-0">
          ${m.is_active ? "" : `<button data-activate-model="${escapeHtml(m.path)}" type="button" class="px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-[11px] font-bold transition">换上</button>`}
          ${m.deletable ? `<button data-delete-model="${escapeHtml(m.name)}" type="button" class="px-2 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 text-[11px] font-semibold transition">删</button>` : ""}
        </div>
      </div>
    `
      )
      .join("");

    box.querySelectorAll("[data-activate-model]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await window.CrownApi.post("/api/ai/model/activate", { path: btn.dataset.activateModel });
          hydrate(res.ai);
          showToast("已成功换上选中的 AI 脑子！");
        } catch (err) {
          showToast(`切换失败：${err.message}`);
        }
      });
    });

    box.querySelectorAll("[data-delete-model]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await window.CrownApi.post("/api/ai/model/delete", { filename: btn.dataset.deleteModel });
          hydrate(res.ai);
          showToast(`已删除模型 ${btn.dataset.deleteModel}`);
        } catch (err) {
          showToast(`删除失败：${err.message}`);
        }
      });
    });
  }

  function renderDatasetsSelect() {
    const sel = byId("trainDataSource");
    if (!sel) return;
    const prev = sel.value;
    sel.innerHTML =
      `<option value="">全新自博弈（按当前权重现跑 AI 自我对练）</option>` +
      datasetsList
        .map(
          (d) =>
            `<option value="${escapeHtml(d.path)}">复用已有题库：${escapeHtml(d.name)}（${d.files} 文件 · ${d.size_mb} MB）</option>`
        )
        .join("");
    if (prev && datasetsList.some((d) => d.path === prev)) sel.value = prev;
  }

  function parseLeadingId(raw) {
    const m = String(raw || "").trim().match(/(\d{5,6})/);
    return m ? Number(m[1]) : 0;
  }

  function formatCatalogLabel(id, list) {
    const n = Number(id) || 0;
    if (!n) return "点击选择";
    const hit = Array.isArray(list) ? list.find((x) => Number(x.id) === n) : null;
    if (!hit) return String(n);
    return hit.full_name ? `${hit.full_name} (${n})` : `${hit.name} (${n})`;
  }

  let fixedPickerMode = "uma"; // "uma" | "card"
  let fixedPickerSlot = 0;
  let fixedPickerCardType = "";
  let fixedPickerOnPick = null;
  let fixedPickerCurrentId = null;

  async function ensureCnCatalogForFixedDeck() {
    if (cnCatalogCache && (cnCatalogCache.umas.length || cnCatalogCache.cards.length)) return cnCatalogCache;
    if (!window.CrownApi) return null;
    try {
      const res = await window.CrownApi.get("/api/catalog");
      cnCatalogCache = { umas: res?.umas || [], cards: res?.cards || [] };
      renderFixedDeckUI();
    } catch (_e) {
      cnCatalogCache = null;
    }
    return cnCatalogCache;
  }

  function renderFixedPickerList() {
    const box = byId("fixedPickerList");
    const cnt = byId("fixedPickerCount");
    if (!box) return;
    if (!cnCatalogCache) {
      box.innerHTML = `<div class="p-6 text-center text-[11px] text-slate-400">正在加载马娘与协助卡目录…</div>`;
      return;
    }
    const q = (byId("fixedPickerSearch")?.value || "").trim().toLowerCase();
    const isUma = fixedPickerMode === "uma";
    const rawList = isUma ? cnCatalogCache.umas : cnCatalogCache.cards;
    const curId = fixedPickerCurrentId !== null
      ? Number(fixedPickerCurrentId)
      : (isUma ? Number(fixedDeckState.umaId) : Number(fixedDeckState.cards[fixedPickerSlot]?.id || 0));

    const matched = [];
    for (let i = 0; i < rawList.length; i++) {
      const it = rawList[i];
      if (!isUma && fixedPickerCardType) {
        const tp = String(it.type || "").toLowerCase();
        if (tp !== fixedPickerCardType) continue;
      }
      if (q) {
        const extraAlias = FP_CARD_ALIASES[it.name] || "";
        const hay = `${it.id || ""} ${it.name || ""} ${it.title || ""} ${it.full_name || ""} ${it.type_cn || ""} ${it.rarity || ""} ${extraAlias}`.toLowerCase();
        if (!hay.includes(q)) continue;
      }
      matched.push(it);
    }

    if (cnt) cnt.textContent = `共 ${matched.length} 项`;
    if (!matched.length) {
      box.innerHTML = `<div class="p-6 text-center text-[11px] text-slate-400">没有匹配结果，换个关键词试试。</div>`;
      return;
    }

    box.innerHTML = matched
      .map((it) => {
        const idNum = Number(it.id);
        const active = idNum === curId;
        const imgUrl = window.CrownApi
          ? window.CrownApi.staticAssetUrl(isUma ? `/api/assets/uma/${it.id}` : `/api/assets/card/${it.id}`)
          : "";
        const sub = isUma
          ? `ID ${it.id} · ${it.stars || 3}★`
          : `${it.rarity || "SSR"} · ${it.type_cn || it.type || ""} · ID ${it.id}`;
        const label = it.full_name || it.name || String(it.id);
        return `
          <button data-fp-pick="${escapeHtml(String(it.id))}" type="button" class="w-full px-3.5 py-2 text-left flex items-center justify-between gap-2.5 transition ${active ? "bg-indigo-50" : "hover:bg-white"}">
            <img src="${escapeHtml(imgUrl)}" alt="" loading="lazy" style="width:${isUma ? 36 : 34}px;height:${isUma ? 36 : 44}px;" class="rounded-md object-cover border border-slate-200 bg-slate-100 shrink-0" />
            <div class="min-w-0 flex-1">
              <div class="font-bold text-slate-900 text-[12px] truncate">${escapeHtml(label)}</div>
              <div class="text-[10.5px] text-slate-500 font-mono">${escapeHtml(sub)}</div>
            </div>
            <span class="px-2 py-0.5 rounded text-[10.5px] font-bold shrink-0 ${active ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700"}">${active ? "当前已选" : "选择"}</span>
          </button>
        `;
      })
      .join("");

    box.querySelectorAll("[data-fp-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const picked = Number(btn.dataset.fpPick) || 0;
        if (picked > 0) {
          if (typeof fixedPickerOnPick === "function") {
            fixedPickerOnPick(picked);
          } else {
            if (isUma) fixedDeckState.umaId = picked;
            else fixedDeckState.cards[fixedPickerSlot].id = picked;
            renderFixedDeckUI();
          }
        }
        closeFixedPicker();
      });
    });
  }

  async function openFixedPicker(mode, slotIdx = 0, opts = null) {
    fixedPickerMode = mode;
    fixedPickerSlot = slotIdx;
    fixedPickerCardType = "";
    fixedPickerOnPick = opts && typeof opts.onPick === "function" ? opts.onPick : null;
    fixedPickerCurrentId = opts && opts.currentId !== undefined ? Number(opts.currentId) : null;
    const modal = byId("fixedDeckPickerModal");
    if (!modal) return;
    const title = byId("fixedPickerTitle");
    if (title) title.textContent = mode === "uma" ? "🐎 选择育成马娘（159 位）" : `🃏 选择${slotIdx === 5 ? "借卡（第 6 格）" : `第 ${slotIdx + 1} 张支援卡`}（362 张）`;
    const fbar = byId("fixedPickerCardFilterBar");
    if (fbar) {
      fbar.classList.toggle("hidden", mode === "uma");
      fbar.querySelectorAll("[data-fp-type]").forEach((b) => {
        b.classList.toggle("sk-chip-active", (b.getAttribute("data-fp-type") || "") === "");
      });
    }
    const sinp = byId("fixedPickerSearch");
    if (sinp) sinp.value = "";
    modal.classList.remove("hidden");
    document.body.style.overflow = "hidden";
    await ensureCnCatalogForFixedDeck();
    renderFixedPickerList();
    const list = byId("fixedPickerList");
    if (list) list.scrollTop = 0;
    setTimeout(() => sinp?.focus(), 20);
  }

  function closeFixedPicker() {
    byId("fixedDeckPickerModal")?.classList.add("hidden");
    document.body.style.overflow = "";
    fixedPickerOnPick = null;
    fixedPickerCurrentId = null;
  }

  function renderFixedDeckUI() {
    const uLbl = byId("trainFixedUmaLabel");
    if (uLbl) uLbl.textContent = formatCatalogLabel(fixedDeckState.umaId, cnCatalogCache?.umas);
    const uStar = byId("trainFixedUmaStars");
    if (uStar) uStar.value = String(fixedDeckState.umaStars || 5);
    for (let i = 0; i < 5; i++) {
      const bEl = byId(`trainFixedBlue${i}`);
      if (bEl) bEl.value = String(fixedDeckState.blue[i] ?? 0);
    }
    const grid = byId("trainFixedCardsGrid");
    if (!grid) return;
    grid.innerHTML = fixedDeckState.cards
      .map(
        (c, i) => `
      <div class="p-2 rounded-lg bg-white border border-indigo-200/80 flex items-center gap-1.5">
        <span class="text-[10px] font-mono font-bold text-indigo-700 shrink-0">${i === 5 ? "借" : `卡${i + 1}`}</span>
        <button data-fixed-card-pick="${i}" type="button" class="flex-1 min-w-0 px-2 py-1 rounded border border-slate-300 bg-slate-50 hover:bg-indigo-50 text-left text-[11px] font-semibold text-slate-800 truncate transition" title="${escapeHtml(formatCatalogLabel(c.id, cnCatalogCache?.cards))}">
          ${escapeHtml(formatCatalogLabel(c.id, cnCatalogCache?.cards))}
        </button>
        <select data-fixed-lb="${i}" class="px-1 py-1 rounded border border-slate-300 bg-slate-50 text-[10.5px] font-bold shrink-0">
          ${[4, 3, 2, 1, 0].map((lv) => `<option value="${lv}" ${Number(c.lb) === lv ? "selected" : ""}>${lv}破</option>`).join("")}
        </select>
      </div>
    `
      )
      .join("");

    grid.querySelectorAll("[data-fixed-card-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openFixedPicker("card", Number(btn.dataset.fixedCardPick));
      });
    });
    grid.querySelectorAll("[data-fixed-lb]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const idx = Number(sel.dataset.fixedLb);
        fixedDeckState.cards[idx].lb = Math.max(0, Math.min(4, Number(sel.value) || 0));
      });
    });
  }

  function syncFixedDeckVisibility() {
    const box = byId("trainFixedDeckBox");
    if (!box) return;
    const isFixed = Number(byId("trainCardRandType")?.value ?? 2) === 0;
    box.classList.toggle("hidden", !isFixed);
    if (isFixed) {
      renderFixedDeckUI();
      ensureCnCatalogForFixedDeck();
    }
  }

  async function syncFixedDeckFromHome() {
    try {
      await ensureCnCatalogForFixedDeck();
      const boot = await window.CrownApi.get("/api/bootstrap");
      const ui = boot?.uiState || {};
      const profiles = Array.isArray(ui.profiles) ? ui.profiles : [];
      const prof = profiles.find((p) => p && p.id === ui.activeProfileId) || profiles[0];
      if (!prof) {
        showToast("未找到首页当前配置，请先在首页选好马娘与配卡");
        return;
      }
      const umaId = parseLeadingId(prof.umaId);
      if (umaId > 0) fixedDeckState.umaId = umaId;
      const slot = String(prof.activeDeckSlot || 1);
      const preset = (prof.deckPresets && (prof.deckPresets[slot] || prof.deckPresets[Number(slot)])) || null;
      const cards = Array.isArray(preset?.cards) ? preset.cards : [];
      let syncedCards = 0;
      for (let i = 0; i < 6; i++) {
        const cid = parseLeadingId(cards[i]?.cardId);
        if (cid > 0) {
          fixedDeckState.cards[i].id = cid;
          syncedCards++;
        }
      }
      renderFixedDeckUI();
      showToast(`已同步首页马娘 (${fixedDeckState.umaId}) 与 ${syncedCards} 张支援卡！`);
    } catch (err) {
      showToast(`同步失败：${err.message}`);
    }
  }

  function applyTrainTier(tierKey) {
    selectedTier = tierKey;
    const cfg = TRAIN_TIERS[tierKey] || TRAIN_TIERS.quick;
    document.querySelectorAll("[data-train-tier]").forEach((btn) => {
      const active = btn.dataset.trainTier === tierKey;
      btn.className = active
        ? "text-left p-3 rounded-xl border-2 border-rose-500 bg-rose-50/60 transition space-y-1 shadow-sm"
        : "text-left p-3 rounded-xl border border-slate-200 bg-slate-50/70 hover:border-slate-300 transition space-y-1";
    });
    const setVal = (id, v) => {
      const el = byId(id);
      if (el) el.value = v;
    };
    const setChk = (id, v) => {
      const el = byId(id);
      if (el) el.checked = Boolean(v);
    };
    setVal("trainMaxFiles", cfg.max_files);
    setVal("trainSamplesPerFile", cfg.samples_per_file);
    setVal("trainThreads", cfg.threads);
    setVal("trainSearchN", cfg.search_n);
    setVal("trainFullProb", cfg.full_prob);
    setVal("trainCardRandType", cfg.card_rand_type ?? 2);
    setVal("trainModelType", cfg.modeltype || "ems");
    setVal("trainSteps", cfg.steps);
    setVal("trainBatchSize", cfg.batchsize);
    setChk("trainDeploy", cfg.deploy);
    setChk("trainVerifyEngine", cfg.verify_engine);
    setChk("trainNewWeights", cfg.new_weights);
    const lbl = byId("btnStartTrainingLabel");
    if (lbl) lbl.textContent = cfg.label;
    syncFixedDeckVisibility();
  }

  function collectTrainPayload(forceSmoke = false) {
    const mode = forceSmoke ? "smoke" : selectedTier === "smoke" ? "smoke" : "selfplay";
    const modeltype = byId("trainModelType")?.value || "ems";
    const card_rand_type = Number(byId("trainCardRandType")?.value ?? 2);
    const payload = {
      mode,
      savename: (byId("trainSaveName")?.value || "").trim(),
      data_dir: mode === "smoke" ? "" : (byId("trainDataSource")?.value || "").trim(),
      threads: Number(byId("trainThreads")?.value) || 6,
      max_files: Number(byId("trainMaxFiles")?.value) || 4,
      samples_per_file: Number(byId("trainSamplesPerFile")?.value) || 128,
      search_n: Number(byId("trainSearchN")?.value) || 256,
      max_depth_full_prob: Number(byId("trainFullProb")?.value ?? 1.0),
      card_rand_type,
      modeltype,
      modelparam: MODEL_DEFAULT_PARAMS[modeltype] || MODEL_DEFAULT_PARAMS.ems,
      steps: Number(byId("trainSteps")?.value) || 300,
      batchsize: Number(byId("trainBatchSize")?.value) || 128,
      lrscale: Number(byId("trainLrScale")?.value ?? 1.0),
      wdscale: Number(byId("trainWdScale")?.value ?? 1.0),
      gpu: Number(byId("trainGpu")?.value ?? 0),
      new_weights: Boolean(byId("trainNewWeights")?.checked),
      deploy: Boolean(byId("trainDeploy")?.checked),
      verify_engine: Boolean(byId("trainVerifyEngine")?.checked),
    };
    if (mode !== "smoke" && !payload.data_dir && card_rand_type === 0) {
      fixedDeckState.umaStars = Math.max(1, Math.min(5, Number(byId("trainFixedUmaStars")?.value) || 5));
      for (let i = 0; i < 5; i++) {
        fixedDeckState.blue[i] = Math.max(0, Math.min(18, Math.round(Number(byId(`trainFixedBlue${i}`)?.value) || 0)));
      }
      payload.fixed_uma_id = fixedDeckState.umaId;
      payload.fixed_uma_stars = fixedDeckState.umaStars;
      payload.fixed_cards = fixedDeckState.cards.map((c) => Number(c.id) * 10 + Math.max(0, Math.min(4, Number(c.lb) || 0)));
      payload.fixed_blue = [...fixedDeckState.blue];
    }
    return payload;
  }

  function buildTrainCliPreview() {
    const p = collectTrainPayload(false);
    if (p.mode === "smoke") return "python tools/train_pipeline.py --smoke";
    const parts = ["python tools/train_pipeline.py"];
    if (p.data_dir) {
      parts.push(`--data "${p.data_dir}"`);
    } else {
      parts.push(
        "--selfplay",
        `--threads ${p.threads}`,
        `--max-files ${p.max_files}`,
        `--samples-per-file ${p.samples_per_file}`,
        `--search-n ${p.search_n}`,
        `--max-depth-full-prob ${p.max_depth_full_prob}`,
        `--card-rand-type ${p.card_rand_type}`
      );
      if (p.card_rand_type === 0 && p.fixed_uma_id) {
        parts.push(`--fixed-uma-id ${p.fixed_uma_id}`, `--fixed-uma-stars ${p.fixed_uma_stars || 5}`);
        if (Array.isArray(p.fixed_cards) && p.fixed_cards.length === 6) {
          parts.push(`--fixed-cards ${p.fixed_cards.join(" ")}`);
        }
        if (Array.isArray(p.fixed_blue) && p.fixed_blue.length === 5) {
          parts.push(`--fixed-blue ${p.fixed_blue.join(" ")}`);
        }
      }
    }
    parts.push(
      `--modeltype ${p.modeltype}`,
      `--steps ${p.steps}`,
      `--batchsize ${p.batchsize}`,
      `--lrscale ${p.lrscale}`,
      `--wdscale ${p.wdscale}`,
      `--gpu ${p.gpu}`
    );
    if (p.savename) parts.push(`--savename ${p.savename}`);
    if (p.new_weights) parts.push("--new");
    if (p.deploy) parts.push("--deploy");
    if (p.verify_engine) parts.push("--verify-engine");
    return parts.join(" ");
  }

  function updateTrainState(job) {
    if (!job) return;
    const running = job.status === "running";
    const stage = Number(job.stage || 0);
    const dot = byId("trainStatusDot");
    const lbl = byId("trainStatusLabel");
    const btnMain = byId("btnStartTrainingNow");
    const btnSmoke = byId("btnRunTrainSmoke");
    const btnStop = byId("btnStopTrain");
    const rawLog = byId("trainLiveLog");

    if (btnMain) btnMain.disabled = running;
    if (btnSmoke) btnSmoke.disabled = running;
    if (btnStop) btnStop.disabled = !running;
    if (running && rawLog) rawLog.classList.remove("hidden");

    if (dot) {
      dot.className = `w-2.5 h-2.5 rounded-full ${
        running ? "bg-amber-400 animate-pulse" : job.status === "done" ? "bg-emerald-400" : job.status === "failed" ? "bg-rose-500" : "bg-slate-500"
      }`;
    }
    const tabDot = byId("aiTrainTabDot");
    if (tabDot) tabDot.classList.toggle("hidden", !running);
    if (lbl) {
      if (running) lbl.textContent = `训练进行中（第 ${Math.max(1, stage)}/4 步）：${job.stage_label || "正在执行…"}`;
      else if (job.status === "done") lbl.textContent = "✅ 训练、导出与体检全部完成！新脑子已加入上方模型库。";
      else if (job.status === "failed") lbl.textContent = `❌ 训练提前结束（退出码 ${job.returncode}），可展开下方日志查看原因。`;
      else lbl.textContent = "等待启动训练（选好上方档位点击开始即可）";
    }

    document.querySelectorAll("[data-train-step]").forEach((card) => {
      const n = Number(card.dataset.trainStep);
      if (job.status === "done" || (running && n < stage)) {
        card.className = "p-2 rounded-lg bg-emerald-900/50 border border-emerald-500/70 text-emerald-200";
      } else if (running && n === stage) {
        card.className = "p-2 rounded-lg bg-amber-900/50 border border-amber-400 text-amber-100 ring-1 ring-amber-400/60";
      } else if (job.status === "failed" && n === stage) {
        card.className = "p-2 rounded-lg bg-rose-900/50 border border-rose-500 text-rose-200";
      } else {
        card.className = "p-2 rounded-lg bg-slate-800 border border-slate-700 text-slate-400";
      }
    });

    if (window.crownDesktop) {
      window.crownDesktop.syncState({ trainStatus: job.status || "idle" });
    }
  }

  function normalizeWeightConfig(raw) {
    const w = raw || {};
    const fsw = Array.isArray(w.fiveStatusWeight) && w.fiveStatusWeight.length === 5 ? w.fiveStatusWeight.map(Number) : [1, 1, 1, 1, 1];
    const fst = Array.isArray(w.fiveStatusTarget) && w.fiveStatusTarget.length === 5 ? w.fiveStatusTarget.map((x) => Math.round(Number(x) || 0)) : [0, 0, 0, 0, 0];
    const fsp = Array.isArray(w.fiveStatusBelowTargetPenalty) && w.fiveStatusBelowTargetPenalty.length === 5 ? w.fiveStatusBelowTargetPenalty.map(Number) : [0, 0, 0, 0, 0];
    const col = Array.isArray(w.uafWinPerColorBonus) && w.uafWinPerColorBonus.length === 3 ? w.uafWinPerColorBonus.map(Number) : [0, 0, 0];
    return {
      fiveStatusWeight: fsw,
      fiveStatusTarget: fst,
      fiveStatusBelowTargetPenalty: fsp,
      skillScoreScale: Number(w.skillScoreScale ?? 1.0),
      ptScoreRateOverride: Number(w.ptScoreRateOverride ?? -1.0),
      uafAllWinBonus: Number(w.uafAllWinBonus ?? 0.0),
      uafWinPerColorBonus: col,
    };
  }

  function hydrate(ai) {
    if (!ai) return;
    const prof = ai.profile || {};
    const isCustom = prof.name !== "official";

    const btnCustom = byId("btnEngineCustom");
    const btnOfficial = byId("btnEngineOfficial");
    if (btnCustom && btnOfficial) {
      btnCustom.className = `text-left p-3 rounded-xl transition space-y-1 ${isCustom ? "border-2 border-indigo-500 bg-indigo-50/50" : "border border-slate-200 bg-white hover:border-slate-300"}`;
      btnOfficial.className = `text-left p-3 rounded-xl transition space-y-1 ${!isCustom ? "border-2 border-indigo-500 bg-indigo-50/50" : "border border-slate-200 bg-white hover:border-slate-300"}`;
    }
    const badge = byId("aiEngineBadge");
    if (badge) badge.textContent = isCustom ? "custom" : "official";
    const mp = byId("aiModelPath");
    if (mp) mp.textContent = prof.model_path || "runtime/umaai_bin/db/model.onnx";
    const ms = byId("aiModelSize");
    if (ms) ms.textContent = prof.model_exists ? `${prof.model_size_mb} MB（本地已就绪）` : "未检测到 model.onnx";

    aiConfig = { ...aiConfig, ...(ai.aiConfig || {}) };
    weightConfig = normalizeWeightConfig(ai.weightConfig);
    if (ai.skillConfig && typeof ai.skillConfig === "object") {
      skillConfig = normalizeSkillConfig(ai.skillConfig);
    }
    modelsList = Array.isArray(ai.models) ? ai.models : [];
    datasetsList = Array.isArray(ai.datasets) ? ai.datasets : [];
    customPresets = Array.isArray(ai.weightPresets) ? ai.weightPresets : [];

    renderAiConfigUI();
    renderWeightControlsUI();
    renderWeightPresets();
    renderSkillConfigUI();
    loadSkillCatalogOnce();
    renderModelLibrary();
    renderDatasetsSelect();
    wireEventsOnce();
  }

  function normalizeSkillConfig(raw) {
    const s = raw || {};
    const uniq = (arr) => [...new Set((Array.isArray(arr) ? arr : []).map((x) => String(x || "").trim()).filter(Boolean))];
    const bl = uniq(s.blacklist);
    const blSet = new Set(bl);
    const must = uniq(s.must_buy).filter((x) => !blSet.has(x));
    const mustSet = new Set(must);
    const prio = uniq(s.priority_buy).filter((x) => !blSet.has(x) && !mustSet.has(x));
    const turns = Array.isArray(s.mid_career_turns)
      ? s.mid_career_turns.map((n) => Math.round(Number(n))).filter((n) => n >= 1 && n <= 77)
      : [12, 36, 60];
    return {
      enabled: s.enabled !== false,
      buy_at_end: s.buy_at_end !== false,
      dry_run: Boolean(s.dry_run),
      mid_career_enabled: Boolean(s.mid_career_enabled),
      mid_career_turns: turns.length ? turns : [12, 36, 60],
      mid_career_before_race_pt: Math.max(0, Math.round(Number(s.mid_career_before_race_pt ?? 600) || 0)),
      mid_career_min_discount: Math.max(0, Math.min(40, Math.round(Number(s.mid_career_min_discount ?? 20) || 0))),
      mid_career_reserve_pt: Math.max(0, Math.round(Number(s.mid_career_reserve_pt ?? 150) || 0)),
      max_mid_buys_per_trigger: Math.max(1, Math.min(20, Math.round(Number(s.max_mid_buys_per_trigger ?? 3) || 3))),
      must_buy: must,
      priority_buy: prio,
      blacklist: bl,
      priority_sort_mode: ["manual", "cheapest", "value"].includes(s.priority_sort_mode) ? s.priority_sort_mode : "cheapest",
      auto_fill_mode: ["value_per_pt", "cheapest_first", "none"].includes(s.auto_fill_mode) ? s.auto_fill_mode : "cheapest_first",
      bundle_lower_for_upper: s.bundle_lower_for_upper !== false,
      filter_by_aptitude: s.filter_by_aptitude !== false,
      preferred_distances: Array.isArray(s.preferred_distances) ? s.preferred_distances : [],
      preferred_styles: Array.isArray(s.preferred_styles) ? s.preferred_styles : [],
      min_eval_value_ratio: Number(s.min_eval_value_ratio ?? 0) || 0,
    };
  }

  async function loadSkillCatalogOnce() {
    if (skillCatalogLoaded || !window.CrownApi) return;
    skillCatalogLoaded = true;
    try {
      const res = await window.CrownApi.get("/api/skills/catalog");
      skillCatalog = Array.isArray(res?.skills) ? res.skills : [];
      skillCatalogByName = {};
      skillCatalog.forEach((sk) => {
        if (sk && sk.name) skillCatalogByName[sk.name] = sk;
      });
      const badge = byId("skCatalogCountBadge");
      if (badge) badge.textContent = `(${skillCatalog.length})`;
      renderSkillSearchResults();
      renderSkillListsUI();
    } catch (_err) {
      skillCatalogLoaded = false;
      const badge = byId("skCatalogCountBadge");
      if (badge) badge.textContent = "技能库加载失败";
    }
  }

  const SK_RARITY_LABEL = { gold: "金", normal: "白", inherited: "继承", evolved: "进化", unique: "固有", story: "剧情" };
  const SK_RARITY_CLS = {
    gold: "bg-amber-100 text-amber-800 border-amber-300",
    normal: "bg-slate-100 text-slate-700 border-slate-300",
    inherited: "bg-emerald-100 text-emerald-800 border-emerald-300",
    evolved: "bg-fuchsia-100 text-fuchsia-800 border-fuchsia-300",
    unique: "bg-sky-100 text-sky-800 border-sky-300",
  };
  const SK_TYPE_LABEL = {
    speed: "速度",
    acceleration: "加速",
    recovery: "回复",
    green: "绿技",
    lane: "切换跑道",
    debuff: "妨害",
  };
  const SK_DIST_LABEL = { any: "通用", short: "短", mile: "英", middle: "中", long: "长" };
  const SK_STYLE_LABEL = { any: "通用", leader: "逃", front: "先", betweener: "差", chaser: "追" };

  function addSkillToTier(name, tier) {
    if (!name) return;
    skillConfig.must_buy = skillConfig.must_buy.filter((x) => x !== name);
    skillConfig.priority_buy = skillConfig.priority_buy.filter((x) => x !== name);
    skillConfig.blacklist = skillConfig.blacklist.filter((x) => x !== name);
    if (tier === "must") skillConfig.must_buy.push(name);
    else if (tier === "priority") skillConfig.priority_buy.push(name);
    else if (tier === "blacklist") skillConfig.blacklist.push(name);
    renderSkillListsUI();
    renderSkillSearchResults();
  }

  function renderSkillSearchResults() {
    const box = byId("skSearchResults");
    const cntEl = byId("skResultCount");
    if (!box) return;
    if (!skillCatalog.length) {
      if (cntEl) cntEl.textContent = "";
      box.innerHTML = `<div class="p-4 text-center text-[11px] text-slate-400">正在加载 BWiki 简中技能库…</div>`;
      return;
    }
    const q = (byId("skSearchInput")?.value || "").trim().toLowerCase();
    const { rarity: rar, cat, dist, style: sty } = skFilterState;

    const matched = [];
    let totalMatched = 0;
    for (let i = 0; i < skillCatalog.length; i++) {
      const s = skillCatalog[i];
      if (rar && s.rarity !== rar) continue;
      if (cat) {
        const cats = Array.isArray(s.categories) && s.categories.length ? s.categories : [s.type];
        if (!cats.includes(cat)) continue;
      }
      if (dist) {
        const dList = Array.isArray(s.distance) && s.distance.length ? s.distance : ["any"];
        if (dist === "any") {
          if (!dList.includes("any")) continue;
        } else if (!dList.includes(dist)) {
          continue;
        }
      }
      if (sty) {
        const stList = Array.isArray(s.style) && s.style.length ? s.style : ["any"];
        if (sty === "any") {
          if (!stList.includes("any")) continue;
        } else if (!stList.includes(sty)) {
          continue;
        }
      }
      if (q) {
        const hay = `${s.name || ""} ${(s.aliases || []).join(" ")} ${s.desc || ""}`.toLowerCase();
        if (!hay.includes(q)) continue;
      }
      totalMatched++;
      if (matched.length < 150) matched.push(s);
    }

    if (cntEl) {
      cntEl.textContent = totalMatched > matched.length ? `共命中 ${totalMatched} 个（显示前 ${matched.length} 个）` : `共命中 ${totalMatched} 个`;
    }

    if (!matched.length) {
      box.innerHTML = `<div class="p-6 text-center text-[11px] text-slate-400">没有匹配的技能，换个关键词或点「全部」清空筛选试试。</div>`;
      return;
    }

    const mustSet = new Set(skillConfig.must_buy);
    const prioSet = new Set(skillConfig.priority_buy);
    const blSet = new Set(skillConfig.blacklist);

    box.innerHTML =
      matched
        .map((s) => {
          const rCls = SK_RARITY_CLS[s.rarity] || SK_RARITY_CLS.normal;
          const rLbl = SK_RARITY_LABEL[s.rarity] || s.rarity;
          const cats = Array.isArray(s.categories) && s.categories.length ? s.categories : [s.type];
          const tLbl = cats.map((c) => SK_TYPE_LABEL[c] || c).join("/");
          const condTags = [
            ...(s.distance || []).filter((d) => d !== "any").map((d) => SK_DIST_LABEL[d] || d),
            ...(s.style || []).filter((st) => st !== "any").map((st) => SK_STYLE_LABEL[st] || st),
          ].join("/");
          const lowerHint = Array.isArray(s.lower) && s.lower.length ? ` · 前置:${s.lower.join("/")}` : "";
          const inMust = mustSet.has(s.name);
          const inPrio = prioSet.has(s.name);
          const inBl = blSet.has(s.name);
          return `
            <div class="px-3.5 py-2 flex items-center justify-between gap-2 hover:bg-white transition">
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="px-1.5 py-0.5 rounded border text-[9.5px] font-bold ${rCls}">${escapeHtml(rLbl)}</span>
                  <span class="font-bold text-slate-900 text-[12px]">${escapeHtml(s.name)}</span>
                  <span class="text-[10.5px] text-slate-500">${escapeHtml(tLbl)}${condTags ? ` · ${escapeHtml(condTags)}` : ""}</span>
                  <span class="text-[10.5px] font-mono text-indigo-700 font-semibold">${s.base_cost > 0 ? `${s.base_cost}Pt` : "免费/固有"} · ${s.eval_score || 0}分</span>
                  ${lowerHint ? `<span class="text-[10px] text-amber-700">${escapeHtml(lowerHint)}</span>` : ""}
                </div>
                ${s.desc ? `<div class="text-[10.5px] text-slate-500 truncate mt-0.5" title="${escapeHtml(s.desc)}">${escapeHtml(s.desc)}</div>` : ""}
              </div>
              <div class="flex items-center gap-1 shrink-0">
                <button data-sk-add="must" data-sk-name="${escapeHtml(s.name)}" type="button" class="px-2 py-0.5 rounded text-[10.5px] font-bold border transition ${inMust ? "bg-rose-600 text-white border-rose-600" : "bg-rose-50 hover:bg-rose-100 text-rose-700 border-rose-200"}">${inMust ? "已必点" : "+必点"}</button>
                <button data-sk-add="priority" data-sk-name="${escapeHtml(s.name)}" type="button" class="px-2 py-0.5 rounded text-[10.5px] font-bold border transition ${inPrio ? "bg-amber-500 text-white border-amber-500" : "bg-amber-50 hover:bg-amber-100 text-amber-800 border-amber-200"}">${inPrio ? "已优先" : "+优先"}</button>
                <button data-sk-add="blacklist" data-sk-name="${escapeHtml(s.name)}" type="button" class="px-2 py-0.5 rounded text-[10.5px] font-bold border transition ${inBl ? "bg-slate-700 text-white border-slate-700" : "bg-slate-100 hover:bg-slate-200 text-slate-700 border-slate-300"}">${inBl ? "已拉黑" : "黑名单"}</button>
              </div>
            </div>
          `;
        })
        .join("") +
      (totalMatched > matched.length
        ? `<div class="p-3 text-center text-[11px] text-slate-500 bg-white">还有 ${totalMatched - matched.length} 个技能未展开，输入关键词或点上方分类/距离/跑法即可精准定位。</div>`
        : "");

    box.querySelectorAll("[data-sk-add]").forEach((btn) => {
      btn.addEventListener("click", () => {
        addSkillToTier(btn.dataset.skName, btn.dataset.skAdd);
      });
    });
  }

  function renderSkillListsUI() {
    const renderPills = (listId, countId, key, pillCls) => {
      const box = byId(listId);
      const cnt = byId(countId);
      const arr = skillConfig[key] || [];
      if (cnt) cnt.textContent = String(arr.length);
      if (!box) return;
      if (!arr.length) {
        box.innerHTML = `<span class="text-[10.5px] text-slate-400">空</span>`;
        return;
      }
      box.innerHTML = arr
        .map((nm, idx) => {
          const meta = skillCatalogByName[nm];
          const costTag = meta && meta.base_cost > 0 ? ` ${meta.base_cost}` : "";
          return `
            <span class="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md border text-[10.5px] font-semibold ${pillCls}" title="${escapeHtml(nm)}${costTag ? ` (${costTag.trim()}Pt)` : ""}">
              <span class="font-mono text-[9.5px] opacity-60">${idx + 1}.</span>
              <span class="max-w-[110px] truncate">${escapeHtml(nm)}</span>
              <button data-sk-move="${key}" data-sk-idx="${idx}" data-sk-dir="-1" type="button" class="px-0.5 opacity-55 hover:opacity-100" title="前移">‹</button>
              <button data-sk-move="${key}" data-sk-idx="${idx}" data-sk-dir="1" type="button" class="px-0.5 opacity-55 hover:opacity-100" title="后移">›</button>
              <button data-sk-del="${key}" data-sk-idx="${idx}" type="button" class="px-0.5 opacity-55 hover:text-rose-700 hover:opacity-100" title="移除">×</button>
            </span>
          `;
        })
        .join("");

      box.querySelectorAll("[data-sk-move]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const k = btn.dataset.skMove;
          const idx = Number(btn.dataset.skIdx);
          const dir = Number(btn.dataset.skDir);
          const list = skillConfig[k];
          const to = idx + dir;
          if (!Array.isArray(list) || to < 0 || to >= list.length) return;
          const [it] = list.splice(idx, 1);
          list.splice(to, 0, it);
          renderSkillListsUI();
        });
      });
      box.querySelectorAll("[data-sk-del]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const k = btn.dataset.skDel;
          const idx = Number(btn.dataset.skIdx);
          skillConfig[k].splice(idx, 1);
          renderSkillListsUI();
          renderSkillSearchResults();
        });
      });
    };

    renderPills("skMustList", "skMustCount", "must_buy", "bg-rose-50 border-rose-200 text-rose-900");
    renderPills("skPrioList", "skPrioCount", "priority_buy", "bg-amber-50 border-amber-200 text-amber-900");

    const blBox = byId("skBlackList");
    const blCnt = byId("skBlackCount");
    const bl = skillConfig.blacklist || [];
    if (blCnt) blCnt.textContent = String(bl.length);
    if (blBox) {
      if (!bl.length) {
        blBox.innerHTML = `<span class="text-[10.5px] text-slate-400">空</span>`;
      } else {
        blBox.innerHTML = bl
          .map(
            (nm, idx) => `
          <span class="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md bg-slate-100 border border-slate-300 text-[10.5px] font-semibold text-slate-700">
            <span class="max-w-[110px] truncate">${escapeHtml(nm)}</span>
            <button data-sk-del-bl="${idx}" type="button" class="text-slate-400 hover:text-rose-600">×</button>
          </span>
        `
          )
          .join("");
        blBox.querySelectorAll("[data-sk-del-bl]").forEach((btn) => {
          btn.addEventListener("click", () => {
            skillConfig.blacklist.splice(Number(btn.dataset.skDelBl), 1);
            renderSkillListsUI();
            renderSkillSearchResults();
          });
        });
      }
    }
    const mc = byId("skModalCounts");
    if (mc) mc.textContent = `必点 ${skillConfig.must_buy.length} · 优先 ${skillConfig.priority_buy.length} · 黑名单 ${skillConfig.blacklist.length}`;
  }

  function renderSkillConfigUI() {
    const setChk = (id, v) => { const el = byId(id); if (el) el.checked = Boolean(v); };
    const setVal = (id, v) => { const el = byId(id); if (el) el.value = v; };
    setChk("skEnabled", skillConfig.enabled);
    setChk("skBuyAtEnd", skillConfig.buy_at_end);
    setChk("skDryRun", skillConfig.dry_run);
    setChk("skMidEnabled", skillConfig.mid_career_enabled);
    setVal("skMidTurns", (skillConfig.mid_career_turns || [12, 36, 60]).join(", "));
    setVal("skMidBeforeRacePt", skillConfig.mid_career_before_race_pt ?? 600);
    setVal("skMidMinDiscount", skillConfig.mid_career_min_discount ?? 20);
    setVal("skMidReservePt", skillConfig.mid_career_reserve_pt ?? 150);
    setVal("skPrioSortMode", skillConfig.priority_sort_mode || "cheapest");
    setVal("skAutoFillMode", skillConfig.auto_fill_mode || "cheapest_first");
    setChk("skBundleLower", skillConfig.bundle_lower_for_upper);
    setChk("skFilterApt", skillConfig.filter_by_aptitude);
    const distSet = new Set(skillConfig.preferred_distances || []);
    document.querySelectorAll("input[data-sk-dist]").forEach((el) => {
      el.checked = distSet.has(el.dataset.skDist);
    });
    const styleSet = new Set(skillConfig.preferred_styles || []);
    document.querySelectorAll("input[data-sk-style]").forEach((el) => {
      el.checked = styleSet.has(el.dataset.skStyle);
    });
    const midBox = byId("skMidBox");
    if (midBox) midBox.classList.toggle("hidden", !skillConfig.mid_career_enabled);
    renderSkillListsUI();
  }

  function collectSkillConfigFromUI() {
    const turnsRaw = (byId("skMidTurns")?.value || "")
      .replace(/，/g, ",")
      .split(",")
      .map((x) => Math.round(Number(x.trim())))
      .filter((n) => n >= 1 && n <= 77);
    const preferred_distances = Array.from(document.querySelectorAll("input[data-sk-dist]"))
      .filter((el) => el.checked && el.dataset.skDist)
      .map((el) => el.dataset.skDist);
    const preferred_styles = Array.from(document.querySelectorAll("input[data-sk-style]"))
      .filter((el) => el.checked && el.dataset.skStyle)
      .map((el) => el.dataset.skStyle);
    skillConfig = normalizeSkillConfig({
      ...skillConfig,
      enabled: Boolean(byId("skEnabled")?.checked),
      buy_at_end: Boolean(byId("skBuyAtEnd")?.checked),
      dry_run: Boolean(byId("skDryRun")?.checked),
      mid_career_enabled: Boolean(byId("skMidEnabled")?.checked),
      mid_career_turns: turnsRaw.length ? turnsRaw : [12, 36, 60],
      mid_career_before_race_pt: Number(byId("skMidBeforeRacePt")?.value) || 0,
      mid_career_min_discount: Number(byId("skMidMinDiscount")?.value) || 0,
      mid_career_reserve_pt: Number(byId("skMidReservePt")?.value) || 0,
      priority_sort_mode: byId("skPrioSortMode")?.value || "cheapest",
      auto_fill_mode: byId("skAutoFillMode")?.value || "cheapest_first",
      bundle_lower_for_upper: Boolean(byId("skBundleLower")?.checked),
      filter_by_aptitude: Boolean(byId("skFilterApt")?.checked),
      preferred_distances,
      preferred_styles,
    });
    return skillConfig;
  }

  function wireEventsOnce() {
    if (wired) return;
    wired = true;

    // 引擎切换
    replaceClick("btnEngineCustom", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/profile", { mode: "custom" });
        hydrate(res.ai);
        showToast("已切换为自编译本地版（支持热调权重与换脑子）");
      } catch (err) {
        showToast(`切换失败：${err.message}`);
      }
    });
    replaceClick("btnEngineOfficial", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/profile", { mode: "official" });
        hydrate(res.ai);
        showToast("已切换为官方原版基准引擎");
      } catch (err) {
        showToast(`切换失败：${err.message}`);
      }
    });
    replaceClick("btnRefreshModels", async () => {
      try {
        const res = await window.CrownApi.get("/api/ai/status");
        hydrate(res.ai);
        showToast("已刷新本地模型库");
      } catch (err) {
        showToast(`刷新失败：${err.message}`);
      }
    });

    // 思考方式：16 vs 78
    replaceClick("btnDepthFast", () => {
      aiConfig.maxDepth = 16;
      renderAiConfigUI();
      showToast("已选极速直觉模式 (16)，点「保存到引擎」生效");
    });
    replaceClick("btnDepthDirect", () => {
      aiConfig.maxDepth = 78;
      renderAiConfigUI();
      showToast("已选改权重直生效模式 (78)，点「保存到引擎」生效");
    });

    // 思考参数滑块与输入框
    const bindNum = (id, key, isFloat = false, mirrorId = null) => {
      const el = byId(id);
      if (!el) return;
      el.addEventListener("input", () => {
        const v = isFloat ? Number(el.value) : Math.round(Number(el.value));
        if (!Number.isNaN(v)) {
          aiConfig[key] = v;
          if (mirrorId && byId(mirrorId)) byId(mirrorId).value = v;
        }
      });
    };
    bindNum("aiRadicalFactor", "radicalFactor", true, "aiRadicalFactorNum");
    bindNum("aiRadicalFactorNum", "radicalFactor", true, "aiRadicalFactor");
    bindNum("aiSearchSingleMax", "searchSingleMax", false, "aiSearchSingleMaxNum");
    bindNum("aiSearchSingleMaxNum", "searchSingleMax", false, "aiSearchSingleMax");
    bindNum("aiSearchTotalMax", "searchTotalMax", false);
    bindNum("aiSearchCpuct", "searchCpuct", true);
    bindNum("aiEventStrength", "eventStrength", false);
    bindNum("aiThreadNum", "threadNum", false);
    bindNum("aiBatchSize", "batchSize", false);
    bindNum("aiSearchGroupSize", "searchGroupSize", false);

    // 折叠抽屉
    replaceClick("btnToggleAdvSearch", () => {
      const box = byId("advSearchDrawer");
      const ch = byId("advSearchChevron");
      if (!box) return;
      const hidden = box.classList.toggle("hidden");
      if (ch) ch.textContent = hidden ? "展开 ▾" : "收起 ▴";
    });
    replaceClick("btnToggleAdvTrain", () => {
      const box = byId("advTrainDrawer");
      const ch = byId("advTrainChevron");
      if (!box) return;
      const hidden = box.classList.toggle("hidden");
      if (ch) ch.textContent = hidden ? "展开 ▾" : "收起 ▴";
    });

    // 保存 / 复制 / 导出 aiConfig
    replaceClick("btnSaveAiConfig", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/config", aiConfig);
        aiConfig = { ...aiConfig, ...res.aiConfig };
        renderAiConfigUI();
        showToast(`思考参数已保存（maxDepth=${aiConfig.maxDepth}）`);
      } catch (err) {
        showToast(`保存失败：${err.message}`);
      }
    });
    replaceClick("btnCopyAiConfig", () => copyText(JSON.stringify(aiConfig, null, 2), "已复制 aiConfig.json"));
    replaceClick("btnExportAiConfig", () => {
      downloadTextFile("aiConfig.json", JSON.stringify(aiConfig, null, 2), "application/json");
      showToast("已导出 aiConfig.json");
    });

    // 技能与 UAF 三色独立奖励输入
    const bindWeight = (id, fn) => {
      const el = byId(id);
      if (el) el.addEventListener("input", () => { fn(el.value); updateScoreSimulator(); });
    };
    bindWeight("aiSkillScoreScale", (v) => {
      weightConfig.skillScoreScale = Number(v);
      if (byId("aiSkillScoreScaleNum")) byId("aiSkillScoreScaleNum").value = v;
    });
    bindWeight("aiSkillScoreScaleNum", (v) => {
      weightConfig.skillScoreScale = Math.max(0, Math.min(5, Number(v) || 0));
      if (byId("aiSkillScoreScale")) byId("aiSkillScoreScale").value = Math.min(3, weightConfig.skillScoreScale);
    });
    bindWeight("aiPtScoreRateOverride", (v) => {
      const n = Number(v);
      weightConfig.ptScoreRateOverride = Number.isNaN(n) || n <= 0 ? -1.0 : n;
    });
    bindWeight("aiUafAllWinBonus", (v) => { weightConfig.uafAllWinBonus = Number(v) || 0; });
    bindWeight("aiUafColorBlue", (v) => { weightConfig.uafWinPerColorBonus[0] = Number(v) || 0; });
    bindWeight("aiUafColorRed", (v) => { weightConfig.uafWinPerColorBonus[1] = Number(v) || 0; });
    bindWeight("aiUafColorYellow", (v) => { weightConfig.uafWinPerColorBonus[2] = Number(v) || 0; });

    // 保存 / 重置 / 复制 / 导出 weightConfig + 点技能策略 + 存为自定义配方
    replaceClick("btnSaveWeightConfig", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/weights", weightConfig);
        weightConfig = normalizeWeightConfig(res.weightConfig);
        const skRes = await window.CrownApi.post("/api/ai/skill-config", collectSkillConfigFromUI());
        skillConfig = normalizeSkillConfig(skRes.skillConfig);
        renderWeightControlsUI();
        renderSkillConfigUI();
        showToast("打分权重与点技能策略已全部写入生效！");
      } catch (err) {
        showToast(`保存失败：${err.message}`);
      }
    });
    replaceClick("btnSaveSkillConfig", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/skill-config", collectSkillConfigFromUI());
        skillConfig = normalizeSkillConfig(res.skillConfig);
        renderSkillConfigUI();
        showToast("自动点技能策略已保存生效！");
      } catch (err) {
        showToast(`保存点技能策略失败：${err.message}`);
      }
    });
    replaceClick("btnResetSkillConfig", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/skill-config/reset", {});
        skillConfig = normalizeSkillConfig(res.skillConfig);
        renderSkillConfigUI();
        renderSkillSearchResults();
        showToast("已清空点技能清单并还原默认设置");
      } catch (err) {
        showToast(`重置失败：${err.message}`);
      }
    });
    replaceClick("btnSimSkillPlan", async () => {
      const cfg = collectSkillConfigFromUI();
      const box = byId("skSimResult");
      // 构造一份贴近真实毕业局的样例技能表（优先把用户已配的必点/优先/黑名单及前置放进去，再补常见技能）
      const sampleNames = new Set([...cfg.must_buy, ...cfg.priority_buy, ...cfg.blacklist]);
      [...sampleNames].forEach((nm) => {
        const meta = skillCatalogByName[nm];
        if (meta && Array.isArray(meta.lower)) meta.lower.forEach((l) => sampleNames.add(l));
      });
      for (const s of skillCatalog) {
        if (sampleNames.size >= 14) break;
        if (s.base_cost > 0 && (s.rarity === "gold" || s.rarity === "normal")) sampleNames.add(s.name);
      }
      const rows = [...sampleNames].map((nm, i) => {
        const meta = skillCatalogByName[nm];
        const disc = i % 3 === 0 ? 30 : i % 2 === 0 ? 20 : 10;
        const base = meta && meta.base_cost > 0 ? meta.base_cost : 160;
        return { name: nm, cost: Math.max(50, Math.round(base * (1 - disc / 100))), discount_pct: disc, acquired: false };
      });
      try {
        const res = await window.CrownApi.post("/api/ai/skill-config/simulate", {
          available_pt: Number(byId("simSkillPt")?.value) || 2000,
          phase: "final",
          rows,
          skill_config: cfg,
        });
        if (box) {
          box.textContent = (res?.plan?.summary_lines || ["试算完成（无输出）"]).join("\n");
          box.classList.remove("hidden");
        }
      } catch (err) {
        showToast(`试算失败：${err.message}`);
      }
    });
    const skSearchInp = byId("skSearchInput");
    if (skSearchInp) {
      skSearchInp.addEventListener("input", renderSkillSearchResults);
    }
    const bindChipBar = (barId, attrName, stateKey, activeCls) => {
      const bar = byId(barId);
      if (!bar) return;
      bar.querySelectorAll(`[data-${attrName}]`).forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = btn.getAttribute(`data-${attrName}`) || "";
          skFilterState[stateKey] = val;
          bar.querySelectorAll(`[data-${attrName}]`).forEach((b) => {
            b.classList.toggle(activeCls, (b.getAttribute(`data-${attrName}`) || "") === val);
          });
          renderSkillSearchResults();
          const list = byId("skSearchResults");
          if (list) list.scrollTop = 0;
        });
      });
    };
    bindChipBar("skRarityBar", "sk-rarity", "rarity", "sk-chip-active");
    bindChipBar("skCatBar", "sk-cat", "cat", "sk-chip-active");
    bindChipBar("skDistBar", "sk-dist", "dist", "sk-chip-dist-active");
    bindChipBar("skStyleBar", "sk-style", "style", "sk-chip-style-active");
    const midChk = byId("skMidEnabled");
    if (midChk) {
      midChk.addEventListener("change", () => {
        skillConfig.mid_career_enabled = Boolean(midChk.checked);
        byId("skMidBox")?.classList.toggle("hidden", !midChk.checked);
      });
    }

    // 顶部 4 个子标签切换（权重与点技能 / 引擎与思考 / 训练专属脑子 / 模型测分）
    const switchAiSubtab = (target) => {
      ["weights", "engine", "train", "bench"].forEach((k) => {
        byId(`aiSubtab-${k}`)?.classList.toggle("hidden", k !== target);
      });
      document.querySelectorAll("[data-ai-subtab]").forEach((btn) => {
        const active = btn.dataset.aiSubtab === target;
        btn.className = active
          ? "px-3.5 py-1.5 rounded-xl text-xs font-extrabold transition bg-slate-900 text-white shadow-sm inline-flex items-center gap-1.5"
          : "px-3.5 py-1.5 rounded-xl text-xs font-bold transition bg-slate-100 hover:bg-slate-200 text-slate-700 inline-flex items-center gap-1.5";
      });
      if (target === "bench" && window.CrownBenchPanel && typeof window.CrownBenchPanel.onSubtabShow === "function") {
        window.CrownBenchPanel.onSubtabShow();
      }
    };
    document.querySelectorAll("[data-ai-subtab]").forEach((btn) => {
      btn.addEventListener("click", () => switchAiSubtab(btn.dataset.aiSubtab));
    });
    switchAiSubtab("weights");

    // 30秒导览 & 实时打分试算器折叠开关
    replaceClick("btnToggleAiGuide", () => {
      byId("aiGuideDrawer")?.classList.toggle("hidden");
    });
    replaceClick("btnToggleScoreSim", () => {
      const d = byId("scoreSimDrawer");
      const ch = byId("scoreSimChevron");
      if (!d) return;
      const open = d.classList.toggle("hidden") === false;
      if (ch) ch.textContent = open ? "收起 ▴" : "展开 ▾";
    });

    // 技能库弹窗开关（点按钮打开，锁定背景滚动，点完成/遮罩/ESC关闭）
    const modal = byId("skillPickerModal");
    const openSkillModal = () => {
      if (!modal) return;
      modal.classList.remove("hidden");
      document.body.style.overflow = "hidden";
      loadSkillCatalogOnce();
      renderSkillSearchResults();
      const list = byId("skSearchResults");
      if (list) list.scrollTop = 0;
      setTimeout(() => byId("skSearchInput")?.focus(), 20);
    };
    const closeSkillModal = () => {
      modal?.classList.add("hidden");
      document.body.style.overflow = "";
    };
    replaceClick("btnOpenSkillPicker", openSkillModal);
    replaceClick("btnCloseSkillPicker", closeSkillModal);
    if (modal) {
      modal.addEventListener("click", (ev) => {
        if (ev.target === modal) closeSkillModal();
      });
      document.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape" && !modal.classList.contains("hidden")) closeSkillModal();
      });
    }
    replaceClick("btnResetWeights", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/weights/reset", {});
        weightConfig = normalizeWeightConfig(res.weightConfig);
        renderWeightControlsUI();
        showToast("已还原为官方全默认权重");
      } catch (err) {
        showToast(`重置失败：${err.message}`);
      }
    });
    replaceClick("btnCopyWeightConfig", () => copyText(JSON.stringify(weightConfig, null, 2), "已复制 weightConfig.json"));
    replaceClick("btnExportWeightConfig", () => {
      downloadTextFile("weightConfig.json", JSON.stringify(weightConfig, null, 2), "application/json");
      showToast("已导出 weightConfig.json");
    });
    replaceClick("btnSaveWeightPreset", async () => {
      const inp = byId("inputNewPresetName");
      const name = (inp?.value || "").trim();
      if (!name) {
        showToast("请先给你的配方起个名字");
        return;
      }
      try {
        const skCfg = collectSkillConfigFromUI();
        const res = await window.CrownApi.post("/api/ai/presets", {
          name,
          weights: weightConfig,
          skill_config: skCfg,
        });
        customPresets = res.presets || [];
        if (res.weightConfig) weightConfig = normalizeWeightConfig(res.weightConfig);
        if (res.skillConfig) skillConfig = normalizeSkillConfig(res.skillConfig);
        if (inp) inp.value = "";
        renderWeightPresets();
        showToast(`已保存配方「${name}」（权重 + 点技能清单已同步写入生效）`);
      } catch (err) {
        showToast(`保存配方失败：${err.message}`);
      }
    });

    // 打分试算器输入与样例切换
    ["simStat0", "simStat1", "simStat2", "simStat3", "simStat4", "simSkillPt", "simUafWins", "simUafAllWin"].forEach((id) => {
      const el = byId(id);
      if (el) el.addEventListener("input", updateScoreSimulator);
      if (el && el.type === "checkbox") el.addEventListener("change", updateScoreSimulator);
    });
    document.querySelectorAll("[data-sim-case]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const c = SIM_CASES[btn.dataset.simCase];
        if (!c) return;
        c.stats.forEach((v, i) => { if (byId(`simStat${i}`)) byId(`simStat${i}`).value = v; });
        if (byId("simSkillPt")) byId("simSkillPt").value = c.pt;
        if (byId("simUafWins")) byId("simUafWins").value = c.wins;
        if (byId("simUafAllWin")) byId("simUafAllWin").checked = c.allWin;
        updateScoreSimulator();
      });
    });

    // 训练 4 档选择 + 固定卡组控件 + 启动 + 冒烟 + 中止 + 展开日志 + 复制命令
    document.querySelectorAll("[data-train-tier]").forEach((btn) => {
      btn.addEventListener("click", () => applyTrainTier(btn.dataset.trainTier));
    });
    const cardRandSel = byId("trainCardRandType");
    if (cardRandSel) cardRandSel.addEventListener("change", syncFixedDeckVisibility);
    replaceClick("btnSyncFixedFromHome", syncFixedDeckFromHome);
    replaceClick("btnPickFixedUma", () => openFixedPicker("uma", 0));
    replaceClick("btnCloseFixedPicker", closeFixedPicker);
    const fpModal = byId("fixedDeckPickerModal");
    if (fpModal) {
      fpModal.addEventListener("click", (ev) => {
        if (ev.target === fpModal) closeFixedPicker();
      });
      document.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape" && !fpModal.classList.contains("hidden")) closeFixedPicker();
      });
    }
    const fpSearch = byId("fixedPickerSearch");
    if (fpSearch) fpSearch.addEventListener("input", renderFixedPickerList);
    const fpBar = byId("fixedPickerCardFilterBar");
    if (fpBar) {
      fpBar.querySelectorAll("[data-fp-type]").forEach((btn) => {
        btn.addEventListener("click", () => {
          fixedPickerCardType = btn.getAttribute("data-fp-type") || "";
          fpBar.querySelectorAll("[data-fp-type]").forEach((b) => {
            b.classList.toggle("sk-chip-active", (b.getAttribute("data-fp-type") || "") === fixedPickerCardType);
          });
          renderFixedPickerList();
          const list = byId("fixedPickerList");
          if (list) list.scrollTop = 0;
        });
      });
    }
    const blueBar = byId("trainBluePresetBar");
    if (blueBar) {
      blueBar.querySelectorAll("[data-blue-preset]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const vals = String(btn.dataset.bluePreset || "")
            .split(",")
            .map((x) => Math.max(0, Math.min(18, Number(x) || 0)));
          if (vals.length === 5) {
            fixedDeckState.blue = vals;
            for (let i = 0; i < 5; i++) {
              const el = byId(`trainFixedBlue${i}`);
              if (el) el.value = String(vals[i]);
            }
          }
        });
      });
    }
    applyTrainTier("quick");

    replaceClick("btnStartTrainingNow", async () => {
      const payload = collectTrainPayload(false);
      if (payload.mode !== "smoke" && !payload.data_dir && payload.card_rand_type === 0) {
        const badCards = !Array.isArray(payload.fixed_cards) || payload.fixed_cards.length !== 6 || payload.fixed_cards.some((x) => !x || x < 100000);
        if (!payload.fixed_uma_id || badCards) {
          showToast("固定卡组模式下请先选好 1 位马娘和全部 6 张支援卡！");
          return;
        }
      }
      const pre = byId("trainLiveLog");
      if (pre) {
        pre.textContent = "[desktop] 正在同步当前打分权重并启动本地训练流水线…\n";
        pre.classList.remove("hidden");
      }
      try {
        // 防呆：开练前自动把界面上调好的最新权重落盘，避免拿旧默认权重白练
        await window.CrownApi.post("/api/ai/weights", weightConfig);
        const res = await window.CrownApi.post("/api/ai/train/start", payload);
        updateTrainState(res.job);
        showToast("已同步当前权重并启动训练流水线！");
      } catch (err) {
        showToast(`启动训练失败：${err.message}`);
      }
    });

    replaceClick("btnRunTrainSmoke", async () => {
      const pre = byId("trainLiveLog");
      if (pre) {
        pre.textContent = "[desktop] 正在启动 1 分钟快速体检冒烟 (--smoke)…\n";
        pre.classList.remove("hidden");
      }
      try {
        const res = await window.CrownApi.post("/api/ai/train/start", collectTrainPayload(true));
        updateTrainState(res.job);
        showToast("已启动 1 分钟快速体检");
      } catch (err) {
        showToast(`启动失败：${err.message}`);
      }
    });

    replaceClick("btnStopTrain", async () => {
      await window.CrownApi.post("/api/ai/train/stop", {}).catch(() => {});
      showToast("已发送中止训练信号");
    });

    replaceClick("btnToggleTrainRawLog", () => {
      byId("trainLiveLog")?.classList.toggle("hidden");
    });

    replaceClick("btnCopyTrainCmd", () => {
      copyText(buildTrainCliPreview(), "已复制当前训练命令");
    });

    window.lucide && lucide.createIcons();
  }

  window.CrownAiPanel = {
    hydrate,
    updateTrainState,
    openFixedPicker,
    ensureCnCatalog: ensureCnCatalogForFixedDeck,
    getCnCatalog: () => cnCatalogCache,
    formatCatalogLabel,
    parseLeadingId,
    getModels: () => modelsList.slice(),
    getWeightConfig: () => JSON.parse(JSON.stringify(weightConfig)),
    getAiConfig: () => JSON.parse(JSON.stringify(aiConfig)),
  };
})();
