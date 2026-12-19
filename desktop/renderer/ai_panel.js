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
      steps: 2000,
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
      <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 grid grid-cols-12 items-center gap-2">
        <span class="col-span-2 text-center text-[11px] font-bold px-1.5 py-1 rounded border ${m.cls}">${m.name}</span>
        <div class="col-span-4 flex items-center gap-1.5" title="重要性倍率（默认 1.0，调高更爱练该项）">
          <input data-w-range="${i}" type="range" min="0" max="3" step="0.05" value="${weightConfig.fiveStatusWeight[i]}" class="w-full accent-indigo-600" />
          <input data-w-num="${i}" type="number" min="0" max="5" step="0.05" value="${weightConfig.fiveStatusWeight[i]}" class="w-14 text-right font-mono font-bold bg-white border border-slate-300 rounded px-1 py-0.5 text-[11px]" />
        </div>
        <div class="col-span-3 flex items-center justify-end gap-1" title="最低保底目标值（填 0 表示不设下限）">
          <span class="text-[10px] text-slate-500">保底</span>
          <input data-w-target="${i}" type="number" min="0" max="2500" step="50" value="${weightConfig.fiveStatusTarget[i]}" class="w-16 text-right font-mono font-bold bg-white border border-slate-300 rounded px-1 py-0.5 text-[11px]" />
        </div>
        <div class="col-span-3 flex items-center justify-end gap-1" title="低于保底目标时，每少 1 点扣多少分">
          <span class="text-[10px] text-slate-500">扣分</span>
          <input data-w-pen="${i}" type="number" min="0" max="50" step="0.5" value="${weightConfig.fiveStatusBelowTargetPenalty[i]}" class="w-14 text-right font-mono font-bold bg-white border border-rose-200 text-rose-700 rounded px-1 py-0.5 text-[11px]" />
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
        showToast(`已载入配方「${p.name}」，点「保存并立即生效」即可写入引擎`);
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

  function applyTrainTier(tierKey) {
    selectedTier = tierKey;
    const cfg = TRAIN_TIERS[tierKey] || TRAIN_TIERS.quick;
    document.querySelectorAll("[data-train-tier]").forEach((btn) => {
      const active = btn.dataset.trainTier === tierKey;
      btn.className = active
        ? "text-left p-3.5 rounded-xl border-2 border-rose-500 bg-rose-50/60 transition space-y-1 shadow-sm"
        : "text-left p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:border-slate-300 transition space-y-1";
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
    setVal("trainSteps", cfg.steps);
    setVal("trainBatchSize", cfg.batchsize);
    setChk("trainDeploy", cfg.deploy);
    setChk("trainVerifyEngine", cfg.verify_engine);
    setChk("trainNewWeights", cfg.new_weights);
    const lbl = byId("btnStartTrainingLabel");
    if (lbl) lbl.textContent = cfg.label;
  }

  function collectTrainPayload(forceSmoke = false) {
    const mode = forceSmoke ? "smoke" : selectedTier === "smoke" ? "smoke" : "selfplay";
    const modeltype = byId("trainModelType")?.value || "ems";
    return {
      mode,
      savename: (byId("trainSaveName")?.value || "").trim(),
      data_dir: mode === "smoke" ? "" : (byId("trainDataSource")?.value || "").trim(),
      threads: Number(byId("trainThreads")?.value) || 6,
      max_files: Number(byId("trainMaxFiles")?.value) || 4,
      samples_per_file: Number(byId("trainSamplesPerFile")?.value) || 128,
      search_n: Number(byId("trainSearchN")?.value) || 256,
      max_depth_full_prob: Number(byId("trainFullProb")?.value ?? 1.0),
      card_rand_type: Number(byId("trainCardRandType")?.value ?? 2),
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
    modelsList = Array.isArray(ai.models) ? ai.models : [];
    datasetsList = Array.isArray(ai.datasets) ? ai.datasets : [];
    customPresets = Array.isArray(ai.weightPresets) ? ai.weightPresets : [];

    renderAiConfigUI();
    renderWeightControlsUI();
    renderWeightPresets();
    renderModelLibrary();
    renderDatasetsSelect();
    wireEventsOnce();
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

    // 保存 / 重置 / 复制 / 导出 weightConfig + 存为自定义配方
    replaceClick("btnSaveWeightConfig", async () => {
      try {
        const res = await window.CrownApi.post("/api/ai/weights", weightConfig);
        weightConfig = normalizeWeightConfig(res.weightConfig);
        renderWeightControlsUI();
        showToast("打分权重已写入 weightConfig.json！（maxDepth=78 时免重训立刻生效）");
      } catch (err) {
        showToast(`保存权重失败：${err.message}`);
      }
    });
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
        const res = await window.CrownApi.post("/api/ai/presets", { name, weights: weightConfig });
        customPresets = res.presets || [];
        if (inp) inp.value = "";
        renderWeightPresets();
        showToast(`已保存自定义配方「${name}」`);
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

    // 训练 3 档选择 + 启动 + 冒烟 + 中止 + 展开日志 + 复制命令
    document.querySelectorAll("[data-train-tier]").forEach((btn) => {
      btn.addEventListener("click", () => applyTrainTier(btn.dataset.trainTier));
    });
    applyTrainTier("quick");

    replaceClick("btnStartTrainingNow", async () => {
      const pre = byId("trainLiveLog");
      if (pre) {
        pre.textContent = "[desktop] 正在启动本地训练流水线…\n";
        pre.classList.remove("hidden");
      }
      try {
        const res = await window.CrownApi.post("/api/ai/train/start", collectTrainPayload(false));
        updateTrainState(res.job);
        showToast("训练流水线已启动，进度条会实时更新！");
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
    getWeightConfig: () => JSON.parse(JSON.stringify(weightConfig)),
    getAiConfig: () => JSON.parse(JSON.stringify(aiConfig)),
  };
})();
