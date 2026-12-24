/**
 * CrownStride 「🏆 模型测分」子标签：
 * - A/B 模型选择（直接复用本地脑子库）
 * - 3 档测分预设（极速盲测 / 标准双轮 PK / 深度高精度）+ 进阶参数抽屉
 * - 测试卡组配置（复用固定卡组弹窗 + 一键同步首页马娘与配卡）
 * - 实时 SSE 日志与状态 + 缺 UmaBench.exe 一键编译
 * - 图形化 PK 成绩单 + 五维达标对比 + 一键换上胜出脑子 + 历史报告回看/删除
 */
(function () {
  const STAT_NAMES = ["速", "耐", "力", "根", "智"];
  const STAT_COLORS = ["text-sky-700", "text-rose-700", "text-amber-700", "text-pink-700", "text-emerald-700"];

  const BENCH_TIERS = {
    fast: {
      label: "开始同种子 PK（极速裸脑 1024 局）",
      games_nosearch: 1024,
      games_search: 32,
      skip_search: true,
      depth: 16,
      search_n: 1024,
    },
    standard: {
      label: "开始同种子 PK（裸脑 1024 + 实战 32 局）",
      games_nosearch: 1024,
      games_search: 32,
      skip_search: false,
      depth: 16,
      search_n: 1024,
    },
    deep: {
      label: "开始同种子 PK（裸脑 2048 + 实战 64 局）",
      games_nosearch: 2048,
      games_search: 64,
      skip_search: false,
      depth: 16,
      search_n: 1024,
    },
  };

  let modelsList = [];
  let benchExeExists = true;
  let defaultDeckFromServer = null;
  let selectedTier = "fast";
  let historyList = [];
  let activeReportId = null;
  let activeReport = null;
  let benchJobRunning = false;
  let deckInitialized = false;
  let wired = false;

  const benchDeckState = {
    umaId: 106803,
    umaStars: 3,
    cards: [
      { id: 30188, lb: 4 },
      { id: 30178, lb: 4 },
      { id: 30161, lb: 4 },
      { id: 30173, lb: 4 },
      { id: 30157, lb: 4 },
      { id: 30187, lb: 4 },
    ],
    blue: [2, 2, 2, 0, 0],
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function replaceClick(id, fn) {
    const el = byId(id);
    if (!el) return null;
    const cloned = el.cloneNode(true);
    el.parentNode.replaceChild(cloned, el);
    cloned.addEventListener("click", fn);
    return cloned;
  }

  function esc(s) {
    if (typeof window.escapeHtml === "function") return window.escapeHtml(String(s ?? ""));
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(msg) {
    if (typeof window.showToast === "function") window.showToast(msg);
  }

  function copyStr(text, msg) {
    if (typeof window.copyText === "function") {
      window.copyText(text, msg);
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(text).then(() => toast(msg || "已复制"));
    }
  }

  function splitCardWithLb(raw) {
    const n = Number(raw) || 0;
    if (n >= 100000) {
      return { id: Math.floor(n / 10), lb: Math.max(0, Math.min(4, n % 10)) };
    }
    return { id: n, lb: 4 };
  }

  function applyDeckObj(deck) {
    if (!deck || typeof deck !== "object") return;
    if (Number(deck.umaId) > 0) benchDeckState.umaId = Number(deck.umaId);
    if (Number(deck.umaStars) > 0) benchDeckState.umaStars = Math.max(1, Math.min(5, Number(deck.umaStars)));
    if (Array.isArray(deck.cards) && deck.cards.length === 6) {
      benchDeckState.cards = deck.cards.map((c) => splitCardWithLb(c));
    }
    if (Array.isArray(deck.zhongmaBlue) && deck.zhongmaBlue.length === 5) {
      benchDeckState.blue = deck.zhongmaBlue.map((v) => Math.max(0, Math.min(18, Number(v) || 0)));
    }
  }

  function getCatalog() {
    return window.CrownAiPanel && typeof window.CrownAiPanel.getCnCatalog === "function"
      ? window.CrownAiPanel.getCnCatalog()
      : null;
  }

  function formatLabel(id, list) {
    if (window.CrownAiPanel && typeof window.CrownAiPanel.formatCatalogLabel === "function") {
      return window.CrownAiPanel.formatCatalogLabel(id, list);
    }
    return id ? String(id) : "点击选择";
  }

  function renderBenchDeckUI() {
    const cat = getCatalog();
    const uLbl = byId("benchDeckUmaLabel");
    if (uLbl) uLbl.textContent = formatLabel(benchDeckState.umaId, cat?.umas);
    const uStar = byId("benchDeckUmaStars");
    if (uStar) uStar.value = String(benchDeckState.umaStars || 3);
    for (let i = 0; i < 5; i++) {
      const bEl = byId(`benchBlue${i}`);
      if (bEl) bEl.value = String(benchDeckState.blue[i] ?? 0);
    }
    const grid = byId("benchCardsGrid");
    if (!grid) return;
    grid.innerHTML = benchDeckState.cards
      .map(
        (c, i) => `
      <div class="p-2 rounded-lg bg-white border border-slate-200 flex items-center gap-1.5">
        <span class="text-[10px] font-mono font-bold text-indigo-700 shrink-0">${i === 5 ? "借" : `卡${i + 1}`}</span>
        <button data-bench-card-pick="${i}" type="button" class="flex-1 min-w-0 px-2 py-1 rounded border border-slate-300 bg-slate-50 hover:bg-indigo-50 text-left text-[11px] font-semibold text-slate-800 truncate transition" title="${esc(formatLabel(c.id, cat?.cards))}">
          ${esc(formatLabel(c.id, cat?.cards))}
        </button>
        <select data-bench-card-lb="${i}" class="px-1 py-1 rounded border border-slate-300 bg-slate-50 text-[10.5px] font-bold shrink-0">
          ${[4, 3, 2, 1, 0].map((lv) => `<option value="${lv}" ${Number(c.lb) === lv ? "selected" : ""}>${lv}破</option>`).join("")}
        </select>
      </div>
    `
      )
      .join("");

    grid.querySelectorAll("[data-bench-card-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.benchCardPick);
        if (window.CrownAiPanel && typeof window.CrownAiPanel.openFixedPicker === "function") {
          window.CrownAiPanel.openFixedPicker("card", idx, {
            currentId: benchDeckState.cards[idx]?.id || 0,
            onPick: (pickedId) => {
              benchDeckState.cards[idx].id = pickedId;
              renderBenchDeckUI();
            },
          });
        }
      });
    });

    grid.querySelectorAll("[data-bench-card-lb]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const idx = Number(sel.dataset.benchCardLb);
        benchDeckState.cards[idx].lb = Math.max(0, Math.min(4, Number(sel.value) || 0));
      });
    });
  }

  function renderModelSelects() {
    const selA = byId("benchModelASelect");
    const selB = byId("benchModelBSelect");
    if (!selA || !selB) return;

    const prevA = selA.value;
    const prevB = selB.value;

    if (!modelsList.length) {
      const emptyOpt = `<option value="">（本地脑子库为空，请先检查 runtime/models）</option>`;
      selA.innerHTML = emptyOpt;
      selB.innerHTML = emptyOpt;
      updateModelMeta();
      return;
    }

    const optsHtml = modelsList
      .map((m) => {
        const tag = m.is_active ? " [当前使用]" : "";
        return `<option value="${esc(m.path)}">${esc(m.label || m.name)} (${m.size_mb} MB)${tag}</option>`;
      })
      .join("");

    selA.innerHTML = optsHtml;
    selB.innerHTML = optsHtml;

    const hasPath = (p) => p && modelsList.some((m) => m.path === p);
    if (hasPath(prevA)) {
      selA.value = prevA;
    } else {
      const preferredA = modelsList.find((m) => m.kind === "custom") || modelsList.find((m) => m.is_active) || modelsList[0];
      if (preferredA) selA.value = preferredA.path;
    }

    if (hasPath(prevB)) {
      selB.value = prevB;
    } else {
      const preferredB =
        modelsList.find((m) => m.path !== selA.value && (m.kind === "official" || m.kind === "backup")) ||
        modelsList.find((m) => m.path !== selA.value) ||
        modelsList[0];
      if (preferredB) selB.value = preferredB.path;
    }

    const nameA = byId("benchNameA");
    const nameB = byId("benchNameB");
    if (nameA && !nameA.value.trim()) {
      const mA = modelsList.find((m) => m.path === selA.value);
      if (mA) nameA.value = mA.label || mA.name;
    }
    if (nameB && !nameB.value.trim()) {
      const mB = modelsList.find((m) => m.path === selB.value);
      if (mB) nameB.value = mB.label || mB.name;
    }
    updateModelMeta();
  }

  function updateModelMeta() {
    const selA = byId("benchModelASelect");
    const selB = byId("benchModelBSelect");
    const mA = modelsList.find((m) => m.path === selA?.value);
    const mB = modelsList.find((m) => m.path === selB?.value);
    const metaA = byId("benchModelAMeta");
    const metaB = byId("benchModelBMeta");
    if (metaA) metaA.textContent = mA ? `${mA.size_mb} MB · ${mA.name}` : "";
    if (metaB) metaB.textContent = mB ? `${mB.size_mb} MB · ${mB.name}` : "";
  }

  function applyBenchTier(tierKey) {
    const t = BENCH_TIERS[tierKey] || BENCH_TIERS.fast;
    selectedTier = tierKey;
    const setVal = (id, v) => { const el = byId(id); if (el) el.value = String(v); };
    setVal("benchGamesNosearch", t.games_nosearch);
    setVal("benchGamesSearch", t.games_search);
    setVal("benchDepth", t.depth);
    setVal("benchSearchN", t.search_n);
    const chk = byId("benchSkipSearch");
    if (chk) chk.checked = Boolean(t.skip_search);
    const lbl = byId("btnStartBenchLabel");
    if (lbl) lbl.textContent = t.label;

    document.querySelectorAll("[data-bench-tier]").forEach((btn) => {
      const active = btn.dataset.benchTier === tierKey;
      btn.className = active
        ? "text-left p-3 rounded-xl border-2 border-indigo-500 bg-indigo-50/50 transition space-y-1 shadow-sm"
        : "text-left p-3 rounded-xl border border-slate-200 bg-slate-50/70 hover:border-indigo-300 transition space-y-1";
    });
  }

  function collectBenchPayload() {
    benchDeckState.umaStars = Math.max(1, Math.min(5, Number(byId("benchDeckUmaStars")?.value) || 3));
    for (let i = 0; i < 5; i++) {
      benchDeckState.blue[i] = Math.max(0, Math.min(18, Math.round(Number(byId(`benchBlue${i}`)?.value) || 0)));
    }
    const modelA = byId("benchModelASelect")?.value || "";
    const modelB = byId("benchModelBSelect")?.value || "";
    const mA = modelsList.find((m) => m.path === modelA);
    const mB = modelsList.find((m) => m.path === modelB);
    return {
      model_a: modelA,
      model_b: modelB,
      name_a: (byId("benchNameA")?.value || "").trim() || mA?.label || mA?.name || "模型 A",
      name_b: (byId("benchNameB")?.value || "").trim() || mB?.label || mB?.name || "模型 B",
      games_nosearch: Math.max(1, Math.min(10000, Number(byId("benchGamesNosearch")?.value) || 1024)),
      games_search: Math.max(0, Math.min(512, Number(byId("benchGamesSearch")?.value) || 32)),
      skip_search: Boolean(byId("benchSkipSearch")?.checked),
      depth: Math.max(1, Math.min(78, Number(byId("benchDepth")?.value) || 16)),
      search_n: Math.max(32, Math.min(8192, Number(byId("benchSearchN")?.value) || 1024)),
      thread_num: Math.max(1, Math.min(32, Number(byId("benchThreadNum")?.value) || 4)),
      batch_size: Math.max(16, Math.min(2048, Number(byId("benchBatchSize")?.value) || 256)),
      seed: Number(byId("benchSeed")?.value) || 20261221,
      uma_id: benchDeckState.umaId,
      uma_stars: benchDeckState.umaStars,
      cards: benchDeckState.cards.map((c) => Number(c.id) * 10 + Number(c.lb)),
      blue: benchDeckState.blue.slice(),
    };
  }

  function buildBenchCliPreview() {
    const p = collectBenchPayload();
    const parts = [
      "F:\\UmaAuto\\.venv\\Scripts\\python.exe",
      "tools\\bench_models.py",
      `--model-a "${p.model_a}"`,
      `--model-b "${p.model_b}"`,
      `--name-a "${p.name_a}"`,
      `--name-b "${p.name_b}"`,
      `--games-nosearch ${p.games_nosearch}`,
      `--games-search ${p.games_search}`,
      `--depth ${p.depth}`,
      `--search-n ${p.search_n}`,
      `--thread-num ${p.thread_num}`,
      `--batch-size ${p.batch_size}`,
      `--seed ${p.seed}`,
      `--uma-id ${p.uma_id}`,
      `--uma-stars ${p.uma_stars}`,
      `--cards ${p.cards.join(" ")}`,
      `--blue ${p.blue.join(",")}`,
    ];
    if (p.skip_search || p.games_search <= 0) parts.push("--skip-search");
    return parts.join(" ");
  }

  async function syncBenchDeckFromHome() {
    try {
      if (window.CrownAiPanel?.ensureCnCatalog) await window.CrownAiPanel.ensureCnCatalog();
      const boot = await window.CrownApi.get("/api/bootstrap");
      const ui = boot?.uiState || {};
      const profiles = Array.isArray(ui.profiles) ? ui.profiles : [];
      const prof = profiles.find((p) => p && p.id === ui.activeProfileId) || profiles[0];
      if (!prof) {
        toast("未找到首页当前配置，请先在首页选好马娘与配卡");
        return;
      }
      const parseId = window.CrownAiPanel?.parseLeadingId || ((s) => Number(String(s || "").match(/(\d{5,6})/)?.[1] || 0));
      const umaId = parseId(prof.umaId);
      if (umaId > 0) benchDeckState.umaId = umaId;
      const slot = String(prof.activeDeckSlot || 1);
      const preset = (prof.deckPresets && (prof.deckPresets[slot] || prof.deckPresets[Number(slot)])) || null;
      const cards = Array.isArray(preset?.cards) ? preset.cards : [];
      let synced = 0;
      for (let i = 0; i < 6; i++) {
        const cid = parseId(cards[i]?.cardId);
        if (cid > 0) {
          benchDeckState.cards[i].id = cid;
          synced++;
        }
      }
      renderBenchDeckUI();
      toast(`已同步首页马娘 (${benchDeckState.umaId}) 与 ${synced} 张支援卡到考卷！`);
    } catch (err) {
      toast(`同步失败：${err.message}`);
    }
  }

  function updateBenchState(job) {
    if (!job) return;
    const running = job.status === "running";
    benchJobRunning = running;

    const btnStart = byId("btnStartBench");
    const btnStop = byId("btnStopBench");
    const btnBuild = byId("btnBuildBenchExe");
    const dot = byId("benchStatusDot");
    const lbl = byId("benchStatusLabel");
    const tabDot = byId("aiBenchTabDot");

    if (btnStart) btnStart.disabled = running || !benchExeExists;
    if (btnStop) btnStop.disabled = !running;
    if (btnBuild) btnBuild.disabled = running;
    if (tabDot) tabDot.classList.toggle("hidden", !running);

    if (dot) {
      dot.className = running
        ? "w-2.5 h-2.5 rounded-full bg-indigo-400 animate-pulse"
        : job.status === "done"
        ? "w-2.5 h-2.5 rounded-full bg-emerald-400"
        : job.status === "failed"
        ? "w-2.5 h-2.5 rounded-full bg-rose-400"
        : "w-2.5 h-2.5 rounded-full bg-slate-500";
    }
    if (lbl) {
      if (running) {
        lbl.textContent = job.phase_label || (job.action === "build_bench" ? "正在编译 UmaBench.exe…" : "同种子 PK 测分进行中…");
      } else if (job.status === "done") {
        lbl.textContent = job.phase_label || "任务已完成！";
      } else if (job.status === "failed") {
        lbl.textContent = job.phase_label || `任务已中止或失败 (exit=${job.returncode})`;
      } else {
        lbl.textContent = "等待开始 PK（点上方按钮即可按当前权重开测）";
      }
    }
  }

  function fmtDeltaBadge(a, b, suffix = "", prec = 1, invert = false) {
    const d = Number(a) - Number(b);
    const sign = d >= 0 ? "+" : "";
    const abs = Math.abs(d);
    let cls = "bg-slate-100 text-slate-600";
    let tag = "平";
    if (abs > 1e-6) {
      const aBetter = invert ? d < 0 : d > 0;
      if (aBetter) {
        cls = "bg-indigo-100 text-indigo-800";
        tag = "A胜";
      } else {
        cls = "bg-amber-100 text-amber-900";
        tag = "B胜";
      }
    }
    return `<span class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded font-mono text-[10.5px] font-bold ${cls}">${sign}${d.toFixed(prec)}${suffix} · ${tag}</span>`;
  }

  function renderRoundBlock(title, sub, roundObj, nameA, nameB) {
    const ra = roundObj?.A || {};
    const rb = roundObj?.B || {};
    const rows = [
      ["权重总分（均值）", ra.scoreMean || 0, rb.scoreMean || 0, "", 1, false],
      ["权重总分（前10%胡局）", ra.scoreTop10Mean || 0, rb.scoreTop10Mean || 0, "", 1, false],
      ["权重总分（最高局）", ra.scoreMax || 0, rb.scoreMax || 0, "", 0, false],
      ["技能 Pt（均值）", ra.meanSkillPt || 0, rb.meanSkillPt || 0, "", 1, false],
      ["UAF 全胜率", (ra.uafAllWinRate || 0) * 100, (rb.uafAllWinRate || 0) * 100, "%", 1, false],
      ["五维全达标率", (ra.allTargetsHitRate || 0) * 100, (rb.allTargetsHitRate || 0) * 100, "%", 1, false],
      ["单局耗时", ra.secPerGame || 0, rb.secPerGame || 0, "s", 3, true],
    ];

    const targets = Array.isArray(ra.targetStats) ? ra.targetStats : [0, 0, 0, 0, 0];
    const meanA = Array.isArray(ra.meanStats) ? ra.meanStats : [0, 0, 0, 0, 0];
    const meanB = Array.isArray(rb.meanStats) ? rb.meanStats : [0, 0, 0, 0, 0];
    const hitA = Array.isArray(ra.targetHitRates) ? ra.targetHitRates : [0, 0, 0, 0, 0];
    const hitB = Array.isArray(rb.targetHitRates) ? rb.targetHitRates : [0, 0, 0, 0, 0];

    const statBarsHtml = STAT_NAMES.map((nm, i) => {
      const sa = Number(meanA[i] || 0);
      const sb = Number(meanB[i] || 0);
      const ha = Number(hitA[i] || 0) * 100;
      const hb = Number(hitB[i] || 0) * 100;
      const tgt = Number(targets[i] || 0);
      const maxVal = Math.max(1800, sa, sb, tgt);
      const pctA = Math.min(100, Math.round((sa / maxVal) * 100));
      const pctB = Math.min(100, Math.round((sb / maxVal) * 100));
      const diff = sa - sb;
      return `
        <div class="p-2 rounded-lg bg-slate-50/90 border border-slate-200/80 space-y-1">
          <div class="flex items-center justify-between text-[11px]">
            <span class="font-extrabold ${STAT_COLORS[i]}">${nm}${tgt > 0 ? ` <span class="text-slate-400 font-normal">(目标≥${tgt})</span>` : ""}</span>
            <span class="font-mono text-[10.5px] font-bold ${diff > 0.5 ? "text-indigo-700" : diff < -0.5 ? "text-amber-700" : "text-slate-500"}">A ${sa.toFixed(0)} vs B ${sb.toFixed(0)} (${diff >= 0 ? "+" : ""}${diff.toFixed(1)})</span>
          </div>
          <div class="space-y-1">
            <div class="flex items-center gap-2">
              <span class="text-[9.5px] font-bold text-indigo-700 w-3">A</span>
              <div class="bench-stat-track flex-1"><div class="bench-stat-fill-a" style="width:${pctA}%;"></div></div>
              <span class="text-[10px] font-mono text-slate-600 w-12 text-right">${tgt > 0 ? `${ha.toFixed(0)}%达标` : sa.toFixed(0)}</span>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-[9.5px] font-bold text-amber-700 w-3">B</span>
              <div class="bench-stat-track flex-1"><div class="bench-stat-fill-b" style="width:${pctB}%;"></div></div>
              <span class="text-[10px] font-mono text-slate-600 w-12 text-right">${tgt > 0 ? `${hb.toFixed(0)}%达标` : sb.toFixed(0)}</span>
            </div>
          </div>
        </div>
      `;
    }).join("");

    return `
      <div class="rounded-xl border border-slate-200 overflow-hidden bg-white">
        <div class="px-3.5 py-2.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
          <div class="font-extrabold text-slate-900 text-xs">${esc(title)}</div>
          <div class="text-[10.5px] font-mono text-slate-500">${esc(sub)} · 共 ${ra.totalGames || 0} 局 · Seed ${ra.seed ?? "-"}</div>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-[11.5px]">
            <thead class="bg-slate-50/70 text-[10.5px] text-slate-500 border-b border-slate-200">
              <tr>
                <th class="px-3 py-2 font-bold">指标</th>
                <th class="px-3 py-2 font-bold text-indigo-800 text-right">A · ${esc(nameA)}</th>
                <th class="px-3 py-2 font-bold text-amber-800 text-right">B · ${esc(nameB)}</th>
                <th class="px-3 py-2 font-bold text-right">差值 (A - B)</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${rows
                .map(
                  ([label, va, vb, suf, prec, inv]) => `
                <tr class="hover:bg-slate-50/60">
                  <td class="px-3 py-2 font-semibold text-slate-800">${esc(label)}</td>
                  <td class="px-3 py-2 text-right font-mono font-bold text-indigo-900">${Number(va).toFixed(prec)}${suf}</td>
                  <td class="px-3 py-2 text-right font-mono font-bold text-amber-900">${Number(vb).toFixed(prec)}${suf}</td>
                  <td class="px-3 py-2 text-right">${fmtDeltaBadge(va, vb, suf, prec, inv)}</td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
        <div class="p-3 border-t border-slate-200 bg-slate-50/40 space-y-2">
          <div class="text-[11px] font-bold text-slate-700">五维面板均值与目标达标率对比</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">${statBarsHtml}</div>
        </div>
      </div>
    `;
  }

  function renderActiveReport(report) {
    activeReport = report;
    const box = byId("benchResultBox");
    if (!box) return;
    if (!report) {
      box.innerHTML = `
        <div class="py-10 text-center space-y-1.5 text-slate-400">
          <div class="text-2xl">🏆</div>
          <div class="text-xs font-bold text-slate-600">还没有选中的 PK 成绩单</div>
          <p class="text-[11px]">跑完一次测分后会自动在此弹出对比成绩单，也可以从右侧点击历史记录随时回看。</p>
        </div>
      `;
      return;
    }

    const rounds = report.rounds || {};
    const primaryKey = rounds.search ? "search" : "nosearch";
    const primary = rounds[primaryKey] || {};
    const sa = Number(primary.A?.scoreMean || 0);
    const sb = Number(primary.B?.scoreMean || 0);
    const diff = sa - sb;
    const winner = diff > 1e-6 ? "A" : diff < -1e-6 ? "B" : "tie";
    const nameA = report.nameA || "模型 A";
    const nameB = report.nameB || "模型 B";
    const winName = winner === "A" ? nameA : winner === "B" ? nameB : "势均力敌（平手）";
    const winPath = winner === "A" ? report.modelA : winner === "B" ? report.modelB : "";
    const winModelExists = Boolean(winPath && modelsList.some((m) => m.path.toLowerCase() === String(winPath).toLowerCase()));
    const winAlreadyActive = Boolean(
      winPath && modelsList.some((m) => m.is_active && m.path.toLowerCase() === String(winPath).toLowerCase())
    );

    const cat = getCatalog();
    const deck = report.deck || {};
    const umaText = deck.umaId ? formatLabel(deck.umaId, cat?.umas) : "默认马娘";
    const blueText = Array.isArray(deck.zhongmaBlue) ? deck.zhongmaBlue.join("/") : "-";

    const bannerCls =
      winner === "A"
        ? "bg-gradient-to-r from-indigo-50 via-white to-emerald-50/70 border-indigo-200"
        : winner === "B"
        ? "bg-gradient-to-r from-amber-50 via-white to-emerald-50/70 border-amber-200"
        : "bg-slate-50 border-slate-200";

    const roundBlocks = [];
    if (rounds.search) {
      roundBlocks.push(renderRoundBlock("第二轮：实战模拟（含搜索树）", "最贴近真实挂机表现", rounds.search, nameA, nameB));
    }
    if (rounds.nosearch) {
      roundBlocks.push(renderRoundBlock("第一轮：裸脑直出（0 步搜索）", "纯神经网络直觉强度", rounds.nosearch, nameA, nameB));
    }

    box.innerHTML = `
      <div class="p-3.5 rounded-xl border ${bannerCls} flex flex-wrap items-center justify-between gap-3">
        <div class="space-y-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2 py-0.5 rounded-full text-[10.5px] font-extrabold ${winner === "A" ? "bg-indigo-600 text-white" : winner === "B" ? "bg-amber-600 text-white" : "bg-slate-600 text-white"}">
              ${winner === "tie" ? "🤝 战平" : `👑 ${winner} 脑胜出`}
            </span>
            <span class="text-sm font-extrabold text-slate-900">${esc(winName)}</span>
            ${winner !== "tie" ? `<span class="text-xs font-mono font-extrabold text-emerald-700">领先 +${Math.abs(diff).toFixed(1)} 分</span>` : ""}
          </div>
          <div class="text-[11px] text-slate-600">
            主判定：${primaryKey === "search" ? "实战模拟均分" : "裸脑直出均分"} · 马娘 ${esc(umaText)} (${deck.umaStars || 3}★) · 蓝因子 ${esc(blueText)} · ${esc(report.timestamp || report.id || "")}
          </div>
          <div class="text-[10.5px] text-slate-500 font-mono">
            A: ${esc(nameA)} (${report.modelASizeMB || "?"} MB) vs B: ${esc(nameB)} (${report.modelBSizeMB || "?"} MB)
          </div>
        </div>
        ${
          winner !== "tie" && winPath
            ? `<button id="btnBenchActivateWinner" type="button" ${winAlreadyActive ? "disabled" : ""} class="px-3.5 py-2 rounded-xl text-xs font-extrabold shadow-sm transition ${
                winAlreadyActive
                  ? "bg-emerald-100 text-emerald-800 border border-emerald-300 cursor-default"
                  : "bg-emerald-600 hover:bg-emerald-700 text-white"
              }">${winAlreadyActive ? "✅ 胜出脑子正在使用中" : "👑 一键换上胜出脑子"}</button>`
            : ""
        }
      </div>
      ${
        !winModelExists && winner !== "tie" && winPath
          ? `<div class="text-[10.5px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5">提示：胜出模型文件可能已移动或删除，点击换装时后端会重新校验文件是否存在。</div>`
          : ""
      }
      <div class="space-y-3">${roundBlocks.join("")}</div>
    `;

    const actBtn = byId("btnBenchActivateWinner");
    if (actBtn && !actBtn.disabled && winPath) {
      actBtn.addEventListener("click", async () => {
        try {
          const res = await window.CrownApi.post("/api/ai/model/activate", { path: winPath });
          if (res?.ai) {
            if (window.CrownAiPanel?.hydrate) window.CrownAiPanel.hydrate(res.ai);
            hydrate(res.ai);
          }
          renderActiveReport(activeReport);
          toast(`已将胜出脑子「${winName}」换装为当前使用模型！`);
        } catch (err) {
          toast(`换装失败：${err.message}`);
        }
      });
    }
  }

  function renderHistoryList() {
    const box = byId("benchHistoryList");
    const cnt = byId("benchHistoryCount");
    if (cnt) cnt.textContent = `共 ${historyList.length} 份记录`;
    if (!box) return;
    if (!historyList.length) {
      box.innerHTML = `<div class="p-4 text-center text-[11px] text-slate-400">暂无历史测分记录</div>`;
      return;
    }

    box.innerHTML = historyList
      .map((it) => {
        const selected = it.id === activeReportId;
        const winBadge =
          it.winner === "A"
            ? `<span class="px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-800 text-[10px] font-bold">A胜 +${Math.abs(it.scoreDelta).toFixed(1)}</span>`
            : it.winner === "B"
            ? `<span class="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 text-[10px] font-bold">B胜 +${Math.abs(it.scoreDelta).toFixed(1)}</span>`
            : `<span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px] font-bold">平局</span>`;
        const roundTag = it.hasSearch ? `裸脑${it.gamesNosearch}+实战${it.gamesSearch}` : `裸脑${it.gamesNosearch}局`;
        return `
          <div data-bench-open="${esc(it.id)}" class="p-2.5 rounded-xl border cursor-pointer transition space-y-1 ${
            selected ? "border-indigo-500 bg-indigo-50/55 shadow-sm" : "border-slate-200 bg-white hover:border-indigo-300"
          }">
            <div class="flex items-center justify-between gap-1.5">
              ${winBadge}
              <div class="flex items-center gap-1">
                <span class="text-[10px] font-mono text-slate-400">${esc(roundTag)}</span>
                <button data-bench-del="${esc(it.id)}" type="button" title="删除此报告" class="px-1.5 py-0.5 rounded hover:bg-rose-100 text-slate-400 hover:text-rose-700 text-[10px] font-bold">删</button>
              </div>
            </div>
            <div class="text-[11px] font-bold text-slate-900 truncate" title="${esc(it.nameA)} vs ${esc(it.nameB)}">
              ${esc(it.nameA)} <span class="text-slate-400 font-normal">vs</span> ${esc(it.nameB)}
            </div>
            <div class="flex items-center justify-between text-[10px] font-mono text-slate-500">
              <span>${Number(it.scoreA).toFixed(1)} vs ${Number(it.scoreB).toFixed(1)}</span>
              <span>${esc(it.mtime || it.timestamp)}</span>
            </div>
          </div>
        `;
      })
      .join("");

    box.querySelectorAll("[data-bench-open]").forEach((card) => {
      card.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-bench-del]")) return;
        loadReportDetail(card.dataset.benchOpen);
      });
    });

    box.querySelectorAll("[data-bench-del]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        const rid = btn.dataset.benchDel;
        try {
          const res = await window.CrownApi.post("/api/ai/bench/reports/delete", { id: rid });
          historyList = Array.isArray(res.reports) ? res.reports : [];
          if (activeReportId === rid) {
            activeReportId = historyList[0]?.id || null;
            if (activeReportId) await loadReportDetail(activeReportId);
            else renderActiveReport(null);
          }
          renderHistoryList();
          toast("已删除该份测分报告");
        } catch (err) {
          toast(`删除失败：${err.message}`);
        }
      });
    });
  }

  async function loadReportDetail(reportId) {
    if (!reportId || !window.CrownApi?.ready) return;
    try {
      const res = await window.CrownApi.get(`/api/ai/bench/reports/${encodeURIComponent(reportId)}`);
      if (res?.report) {
        activeReportId = res.report.id || reportId;
        renderActiveReport(res.report);
        renderHistoryList();
      }
    } catch (err) {
      toast(`读取报告失败：${err.message}`);
    }
  }

  async function refreshHistory(autoSelectId = null) {
    if (!window.CrownApi?.ready) return;
    try {
      const res = await window.CrownApi.get("/api/ai/bench/reports?limit=30");
      historyList = Array.isArray(res.reports) ? res.reports : [];
      renderHistoryList();
      const targetId = autoSelectId || activeReportId || historyList[0]?.id || null;
      if (targetId && historyList.some((x) => x.id === targetId)) {
        await loadReportDetail(targetId);
      } else if (!historyList.length) {
        activeReportId = null;
        renderActiveReport(null);
      }
    } catch {
      // ignore initial offline error
    }
  }

  function wireEventsOnce() {
    if (wired) return;
    wired = true;

    const selA = byId("benchModelASelect");
    const selB = byId("benchModelBSelect");
    if (selA) {
      selA.addEventListener("change", () => {
        const m = modelsList.find((x) => x.path === selA.value);
        const inp = byId("benchNameA");
        if (m && inp) inp.value = m.label || m.name;
        updateModelMeta();
      });
    }
    if (selB) {
      selB.addEventListener("change", () => {
        const m = modelsList.find((x) => x.path === selB.value);
        const inp = byId("benchNameB");
        if (m && inp) inp.value = m.label || m.name;
        updateModelMeta();
      });
    }

    replaceClick("btnBenchSwapModels", () => {
      const sA = byId("benchModelASelect");
      const sB = byId("benchModelBSelect");
      const nA = byId("benchNameA");
      const nB = byId("benchNameB");
      if (sA && sB) {
        const tv = sA.value;
        sA.value = sB.value;
        sB.value = tv;
      }
      if (nA && nB) {
        const tn = nA.value;
        nA.value = nB.value;
        nB.value = tn;
      }
      updateModelMeta();
    });

    replaceClick("btnBenchRefreshModels", async () => {
      try {
        const res = await window.CrownApi.get("/api/ai/status");
        if (res?.ai) {
          if (window.CrownAiPanel?.hydrate) window.CrownAiPanel.hydrate(res.ai);
          hydrate(res.ai);
          toast("已刷新脑子库与测分环境");
        }
      } catch (err) {
        toast(`刷新失败：${err.message}`);
      }
    });

    replaceClick("btnCopyBenchCmd", () => {
      copyStr(buildBenchCliPreview(), "已复制当前测分命令");
    });

    document.querySelectorAll("[data-bench-tier]").forEach((btn) => {
      btn.addEventListener("click", () => applyBenchTier(btn.dataset.benchTier));
    });

    replaceClick("btnToggleAdvBench", () => {
      const box = byId("advBenchDrawer");
      const ch = byId("advBenchChevron");
      if (!box) return;
      const hidden = box.classList.toggle("hidden");
      if (ch) ch.textContent = hidden ? "展开 ▾" : "收起 ▴";
    });

    replaceClick("btnBenchSyncFromHome", syncBenchDeckFromHome);

    replaceClick("btnBenchUseDefaultDeck", () => {
      if (defaultDeckFromServer) applyDeckObj(defaultDeckFromServer);
      renderBenchDeckUI();
      toast("已恢复默认考卷卡组");
    });

    replaceClick("btnBenchPickUma", () => {
      if (window.CrownAiPanel && typeof window.CrownAiPanel.openFixedPicker === "function") {
        window.CrownAiPanel.openFixedPicker("uma", 0, {
          currentId: benchDeckState.umaId,
          onPick: (pickedId) => {
            benchDeckState.umaId = pickedId;
            renderBenchDeckUI();
          },
        });
      }
    });

    const blueBar = byId("benchBluePresetBar");
    if (blueBar) {
      blueBar.querySelectorAll("[data-bench-blue-preset]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const vals = String(btn.dataset.benchBluePreset || "")
            .split(",")
            .map((x) => Math.max(0, Math.min(18, Number(x) || 0)));
          if (vals.length === 5) {
            benchDeckState.blue = vals;
            for (let i = 0; i < 5; i++) {
              const el = byId(`benchBlue${i}`);
              if (el) el.value = String(vals[i]);
            }
          }
        });
      });
    }

    replaceClick("btnBuildBenchExe", async () => {
      const pre = byId("benchLiveLog");
      if (pre) {
        pre.textContent = "[desktop] 正在调用 build_umaai.ps1 -Target Bench 编译 UmaBench.exe…\n";
        pre.classList.remove("hidden");
      }
      try {
        const res = await window.CrownApi.post("/api/ai/bench/build", {});
        updateBenchState(res.job);
        toast("已启动编译 UmaBench.exe，请稍候约半分钟");
      } catch (err) {
        toast(`启动编译失败：${err.message}`);
      }
    });

    replaceClick("btnStartBench", async () => {
      const payload = collectBenchPayload();
      if (!payload.model_a || !payload.model_b) {
        toast("请先选好模型 A 和模型 B！");
        return;
      }
      const pre = byId("benchLiveLog");
      if (pre) {
        pre.textContent = "[desktop] 正在同步当前打分权重并启动同种子 PK 测分…\n";
        pre.classList.remove("hidden");
      }
      try {
        // 防呆：开测前先把当前界面权重写入 weightConfig.json
        if (window.CrownAiPanel && typeof window.CrownAiPanel.getWeightConfig === "function") {
          await window.CrownApi.post("/api/ai/weights", window.CrownAiPanel.getWeightConfig());
        }
        const res = await window.CrownApi.post("/api/ai/bench/start", payload);
        updateBenchState(res.job);
        toast("已同步最新权重并启动同种子 PK！");
      } catch (err) {
        toast(`启动测分失败：${err.message}`);
      }
    });

    replaceClick("btnStopBench", async () => {
      await window.CrownApi.post("/api/ai/bench/stop", {}).catch(() => {});
      toast("已发送中止测分信号");
    });

    replaceClick("btnToggleBenchRawLog", () => {
      byId("benchLiveLog")?.classList.toggle("hidden");
    });

    replaceClick("btnRefreshBenchHistory", () => {
      refreshHistory();
    });

    applyBenchTier("fast");
  }

  function hydrate(ai) {
    if (!ai) return;
    modelsList = Array.isArray(ai.models) ? ai.models : [];
    const benchMeta = ai.bench || {};
    benchExeExists = benchMeta.bench_exe_exists !== false;
    if (benchMeta.default_deck) {
      defaultDeckFromServer = benchMeta.default_deck;
      if (!deckInitialized) {
        applyDeckObj(defaultDeckFromServer);
        deckInitialized = true;
      }
    }

    const warnBanner = byId("benchMissingExeBanner");
    if (warnBanner) warnBanner.classList.toggle("hidden", benchExeExists);
    const btnStart = byId("btnStartBench");
    if (btnStart && !benchJobRunning) btnStart.disabled = !benchExeExists;

    wireEventsOnce();
    renderModelSelects();
    renderBenchDeckUI();
  }

  async function onSubtabShow() {
    if (window.CrownAiPanel?.ensureCnCatalog) {
      await window.CrownAiPanel.ensureCnCatalog();
      renderBenchDeckUI();
    }
    await refreshHistory();
  }

  async function onBenchFinished(reportId) {
    await refreshHistory(reportId);
  }

  window.CrownBenchPanel = {
    hydrate,
    updateBenchState,
    onSubtabShow,
    onBenchFinished,
    refreshHistory,
  };
})();
