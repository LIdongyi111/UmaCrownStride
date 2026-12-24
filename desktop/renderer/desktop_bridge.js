/**
 * CrownStride Electron 桌面直连桥接层
 * 负责将原前端界面全部真实功能接入本地 Python API（育成主循环 / 实时监控 / 历史 Runs / AI 权重与自训练 / ADB 与工具箱）。
 */
(function () {
  const api = window.CrownApi;
  const desktop = window.crownDesktop;
  if (!api || !desktop) return;

  let liveRuns = [];
  let selectedRunId = null;
  let lastAppConfig = {};
  let saveStateTimer = null;
  let logFollowEnabled = true;

  function replaceClick(id, handler) {
    const el = document.getElementById(id);
    if (!el || !el.parentNode) return null;
    const clone = el.cloneNode(true);
    el.parentNode.replaceChild(clone, el);
    clone.addEventListener("click", handler);
    return clone;
  }

  function safeText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function appendLogLine(preId, line, follow = true) {
    const pre = document.getElementById(preId);
    if (!pre) return;
    const needPrefix = pre.textContent && !pre.textContent.endsWith("\n");
    pre.textContent += (needPrefix ? "\n" : "") + line + "\n";
    if (pre.textContent.length > 120000) {
      pre.textContent = pre.textContent.slice(-90000);
    }
    if (follow) pre.scrollTop = pre.scrollHeight;
  }

  function formatFive(arr) {
    if (!Array.isArray(arr) || arr.length !== 5) return "—";
    return arr.join("/");
  }

  function sumFive(arr) {
    if (!Array.isArray(arr) || !arr.length) return 0;
    return arr.reduce((a, b) => a + (Number(b) || 0), 0);
  }

  function renderChartWithFive(five) {
    if (!Array.isArray(five) || five.length !== 5) return;
    try {
      if (typeof simState !== "undefined") {
        simState.stats = five.map((n) => Number(n) || 0);
      }
      if (typeof initOrUpdateChart === "function") {
        initOrUpdateChart();
      }
    } catch {
      // ignore
    }
  }

  let liveScreenEnabled = true;
  let liveScreenIntervalMs = Number(localStorage.getItem("cs_live_screen_ms") || 250) || 250;
  let liveScreenTimer = null;
  let liveScreenBusy = false;
  let liveScreenObjectUrl = "";

  function isMonitorTabVisible() {
    const el = document.getElementById("tab-monitor");
    return Boolean(el && !el.classList.contains("hidden") && !document.hidden);
  }

  function updateLiveScreenToggleUI() {
    const btn = document.getElementById("btnToggleLiveScreen");
    const dot = document.getElementById("monLiveDot");
    const sel = document.getElementById("selLiveScreenInterval");
    if (sel) sel.value = String(liveScreenIntervalMs);
    if (btn) {
      btn.textContent = liveScreenEnabled ? "实时预览：开" : "实时预览：关";
      btn.className = liveScreenEnabled
        ? "px-2 py-0.5 rounded-md bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-emerald-700 text-[10px] font-bold transition"
        : "px-2 py-0.5 rounded-md bg-slate-100 hover:bg-slate-200 border border-slate-200 text-slate-600 text-[10px] font-bold transition";
    }
    if (dot) {
      dot.className = liveScreenEnabled
        ? "w-2 h-2 rounded-full bg-emerald-500 animate-pulse shrink-0"
        : "w-2 h-2 rounded-full bg-slate-300 shrink-0";
    }
  }

  async function fetchLiveScreenFrame(force = false) {
    const img = document.getElementById("monLiveScreenImg");
    const tag = document.getElementById("monScreenStateTag");
    const desc = document.getElementById("monScreenDesc");
    if (!img || liveScreenBusy) return;
    if (!force && (!liveScreenEnabled || !isMonitorTabVisible())) return;

    liveScreenBusy = true;
    try {
      const url = api.assetUrl("/api/live/screen?live=1&format=jpeg");
      const resp = await fetch(url, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const blob = await resp.blob();
      const nextUrl = URL.createObjectURL(blob);
      img.src = nextUrl;
      if (liveScreenObjectUrl) {
        URL.revokeObjectURL(liveScreenObjectUrl);
      }
      liveScreenObjectUrl = nextUrl;
      const srcType = resp.headers.get("X-Live-Source") || "snapshot";
      if (tag) {
        tag.textContent = srcType === "mumu_ipc" ? `实时 · ${liveScreenIntervalMs}ms` : "最新快照";
        tag.className = "text-[10px] font-semibold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 shrink-0";
      }
      if (desc) {
        desc.textContent = `${srcType === "mumu_ipc" ? "MuMu 内存直连实时画面" : "脚本最新快照"} · ${new Date().toLocaleTimeString()}（点击放大）`;
      }
    } catch {
      if (tag) {
        tag.textContent = "等待画面";
        tag.className = "text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 shrink-0";
      }
    } finally {
      liveScreenBusy = false;
    }
  }

  function scheduleLiveScreenLoop() {
    if (liveScreenTimer) clearTimeout(liveScreenTimer);
    liveScreenTimer = setTimeout(async () => {
      if (liveScreenEnabled && isMonitorTabVisible()) {
        await fetchLiveScreenFrame(false);
      }
      scheduleLiveScreenLoop();
    }, Math.max(150, liveScreenIntervalMs));
  }

  function refreshLiveScreenImage(screenInfo) {
    // 实时流开启时由定时流接管，仅在关闭实时流时按事件刷一次快照
    if (liveScreenEnabled && isMonitorTabVisible()) return;
    const img = document.getElementById("monLiveScreenImg");
    const tag = document.getElementById("monScreenStateTag");
    if (!img) return;
    if (screenInfo && screenInfo.exists) {
      img.src = api.assetUrl("/api/live/screen");
      if (tag) {
        tag.textContent = `快照 · ${screenInfo.name}`;
        tag.className = "text-[10px] font-semibold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 shrink-0";
      }
    }
  }

  function applyLiveState(live, careerJob) {
    if (!live) return;
    refreshLiveScreenImage(live.screen);

    const five = live.fiveStatus || [];
    const total = sumFive(five);
    if (five.length === 5) {
      safeText("monStatSum", total.toLocaleString());
      safeText("monStatDetail", formatFive(five));
      renderChartWithFive(five);
    }
    if (live.skillPt != null) {
      safeText("monSkillPt", Number(live.skillPt).toLocaleString());
    }
    const turnVal = careerJob?.current_turn ?? live.turn;
    if (live.turn != null) {
      safeText("monStateTurnBadge", `当前数据：第 ${Number(live.turn) + 1} 回合`);
    } else if (turnVal != null) {
      safeText("monStateTurnBadge", `当前数据：第 ${Number(turnVal) + 1} 回合`);
    }
    const dateVal = careerJob?.current_date || "实时读取中";
    if (turnVal != null) {
      safeText("monTurnVal", `回合 ${turnVal} / 77`);
      safeText("monDateTurnCompact", `${dateVal} · ${turnVal}/77`);
      safeText("headerTurnBadge", `回合 ${turnVal}/77`);
    }
    if (live.vital != null) {
      const mx = live.maxVital || 100;
      safeText("monEnergyMood", `${live.vital}/${mx} · ${live.motivation_name || "未知"}`);
    }
    if (live.uaf_xiangtanRemain != null) {
      safeText("monRemainInfo", `剩余商量 ${live.uaf_xiangtanRemain} 次`);
    }

    // U.A.F. 三色等级与激化
    const lv = live.uaf_trainingLevel || [];
    if (lv.length === 15) {
      const blueSum = lv.slice(0, 5).reduce((a, b) => a + b, 0);
      const redSum = lv.slice(5, 10).reduce((a, b) => a + b, 0);
      const yelSum = lv.slice(10, 15).reduce((a, b) => a + b, 0);
      safeText("uafBlueLv", `Lv ${blueSum}`);
      safeText("uafRedLv", `Lv ${redSum}`);
      safeText("uafYellowLv", `Lv ${yelSum}`);
    }
    const act = live.uaf_buffActivated || [];
    const num = live.uaf_buffNum || [];
    if (act.length === 3) {
      safeText("uafBlueBuff", act[0] ? `激化：激活 · 剩 ${num[0] || 0} 次` : "激化：未激活");
      safeText("uafRedBuff", act[1] ? `激化：激活 · 剩 ${num[1] || 0} 次` : "激化：未激活");
      safeText("uafYellowBuff", act[2] ? `激化：激活 · 剩 ${num[2] || 0} 次` : "激化：未激活");
    }
  }

  function applyCareerJobState(job) {
    if (!job) return;
    const st = job.status || "idle";
    const statusMap = {
      idle: { ui: "idle", label: "空闲待机", action: "待命中", eta: "未运行" },
      running: { ui: "running", label: "自动育成运行中", action: `运行中 (${job.scenario || "uaf"})`, eta: "自动推进中…" },
      paused: { ui: "paused", label: "已暂停育成", action: "等待手动操作后继续", eta: "已暂停" },
      stopping: { ui: "running", label: "等待本回合安全停手…", action: "本回合完成后自动归档", eta: "即将停手" },
      alert_stopped: { ui: "paused", label: "触发安全停手", action: "已停手待人工确认", eta: "需处理后继续" },
      finished: { ui: "finished", label: "本局育成已完成", action: "已停在培育结束确认页", eta: "已完成" },
    };
    const info = statusMap[st] || statusMap.idle;

    try {
      if (typeof careerRunState !== "undefined") {
        careerRunState = info.ui;
        if (typeof updateCareerControlUI === "function") updateCareerControlUI();
        if (typeof updateGlobalHeaderStatus === "function") updateGlobalHeaderStatus();
      }
    } catch {
      // ignore
    }

    const btnPause = document.getElementById("btnPauseCareer");
    const btnPauseLabel = document.getElementById("btnPauseCareerLabel");
    const btnStop = document.getElementById("btnStopCareer");
    const btnStopLabel = document.getElementById("btnStopCareerLabel");
    const btnResume = document.getElementById("btnResumeCareer");
    if (btnPause && btnPauseLabel) {
      btnPause.disabled = st !== "running";
      btnPauseLabel.textContent = st === "paused" ? "已暂停" : "暂停育成";
    }
    if (btnStop && btnStopLabel) {
      if (st === "stopping") {
        btnStop.disabled = false;
        btnStopLabel.textContent = "强制终止";
      } else if (st === "running" || st === "paused") {
        btnStop.disabled = false;
        btnStopLabel.textContent = "安全停手";
      }
    }
    if (btnResume) {
      btnResume.disabled = st === "running" || st === "stopping";
    }

    safeText("monDateVal", info.label);
    safeText("monCurrentAction", info.action);
    safeText("monEtaBadge", `状态：${info.eta}`);
    safeText("monStopReason", job.stop_reason || (st === "finished" ? "正常终局安全停手" : "无异常"));

    const alertBox = document.getElementById("monAlertBox");
    if (alertBox) {
      if (st === "alert_stopped") {
        alertBox.classList.remove("hidden");
        safeText("monAlertTitle", "检测到红线或未知界面，已自动安全停手");
        safeText("monAlertAdvice", `停手原因：${job.stop_reason || "请查看日志与模拟器画面"}。手动处理完毕后点击「已处理，继续」即可续跑。`);
      } else {
        alertBox.classList.add("hidden");
      }
    }

    const finBanner = document.getElementById("monFinishedBanner");
    if (finBanner) {
      finBanner.classList.toggle("hidden", st !== "finished" && liveRuns.length === 0);
    }

    desktop.syncState({ careerStatus: st });
  }

  function renderRealRunsTable(runs) {
    liveRuns = Array.isArray(runs) ? runs : [];
    const tbody = document.getElementById("runHistoryTableBody");
    const cmpBox = document.getElementById("runCompareBox");
    const baseLabel = document.getElementById("baselineRunLabel");
    if (!tbody) return;

    if (!liveRuns.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="py-6 text-center text-slate-400 text-xs">暂无本地育成记录（完成一局后会自动出现在 runtime/runs/）</td></tr>`;
      if (cmpBox) cmpBox.innerHTML = `<div class="text-xs text-slate-500">完成至少 1 局育成后，此处将自动展示真实五维与赛事统计对比。</div>`;
      return;
    }

    const latest = liveRuns[0];
    if (!selectedRunId || !liveRuns.some((r) => r.id === selectedRunId)) {
      selectedRunId = latest.id;
    }
    if (baseLabel) baseLabel.textContent = latest.id;

    // 同步终局汇总卡片为最新一局真实数据
    safeText("monEndRunId", latest.id);
    safeText("monEndStatSum", (latest.final_stat_sum || 0).toLocaleString());
    safeText("monEndStatLine", formatFive(latest.final_five));
    safeText("monEndRaceFans", `${latest.races || 0} 场 · 大会 ${latest.conferences || 0} 次`);
    safeText("monEndSkillPt", latest.final_pt != null ? Number(latest.final_pt).toLocaleString() : "—");
    safeText("monEndFanVerify", latest.warnings_count === 0 ? "0 警告" : `${latest.warnings_count} 条警告`);
    safeText("monEndRunVerify", latest.stop_reason || "正常结束");

    if (cmpBox) {
      const prev = liveRuns[1];
      const deltaSum = prev ? (latest.final_stat_sum || 0) - (prev.final_stat_sum || 0) : 0;
      const deltaSign = deltaSum > 0 ? `+${deltaSum}` : `${deltaSum}`;
      cmpBox.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div>
            <span class="font-bold text-slate-800">最近一局：</span>
            <span class="font-mono text-emerald-700 font-bold">${escapeHtml(latest.id)}</span>
            <span class="text-slate-500 ml-2">剧本 ${escapeHtml(latest.scenario || "uaf")} · 回合 ${latest.turns_logged} · 五维总计 ${latest.final_stat_sum || 0}</span>
          </div>
          ${prev ? `<span class="text-[11px] font-mono px-2 py-0.5 rounded-full ${deltaSum >= 0 ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}">较上一局 (${escapeHtml(prev.id)}) ${deltaSign}</span>` : ""}
        </div>
      `;
    }

    tbody.innerHTML = liveRuns
      .map(
        (r) => `
      <tr class="hover:bg-amber-50/40 transition ${r.id === selectedRunId ? "bg-emerald-50/40" : ""}">
        <td class="py-2.5 pr-3">
          <div class="font-mono font-bold text-slate-900">${escapeHtml(r.id)}</div>
          <div class="text-[10px] text-slate-500">${escapeHtml(r.scenario || "uaf")} · 五维 ${formatFive(r.final_five)} (${r.final_stat_sum || 0})</div>
        </td>
        <td class="py-2.5 px-2 font-mono text-slate-700">${r.turns_logged} 回合</td>
        <td class="py-2.5 px-2 text-slate-700">${r.races || 0} 场 · Pt ${r.final_pt ?? "—"}</td>
        <td class="py-2.5 px-2 text-slate-700">大会 ${r.conferences || 0}</td>
        <td class="py-2.5 px-2 font-mono text-[11px] ${r.stop_reason === "career_finished" ? "text-emerald-700 font-bold" : "text-amber-700"}">${escapeHtml(r.stop_reason || "ok")}</td>
        <td class="py-2.5 px-2 text-[11px]">
          <span class="px-1.5 py-0.5 rounded ${r.warnings_count === 0 ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800"} font-semibold">${r.warnings_count === 0 ? "无警告" : r.warnings_count + " 警告"}</span>
        </td>
        <td class="py-2.5 pl-2 text-right whitespace-nowrap space-x-1">
          <button data-run-view="${escapeHtml(r.id)}" class="px-2 py-1 rounded-lg bg-white hover:bg-emerald-50 border border-slate-200 text-emerald-700 font-semibold text-[11px]">报告</button>
          <button data-run-open="${escapeHtml(r.dir_path)}" class="px-2 py-1 rounded-lg bg-white hover:bg-slate-100 border border-slate-200 text-slate-700 font-medium text-[11px]">目录</button>
          ${r.has_zip ? `<button data-run-zip="${escapeHtml(r.zip_path)}" class="px-2 py-1 rounded-lg bg-amber-50 hover:bg-amber-100 border border-amber-200 text-amber-900 font-medium text-[11px]">ZIP</button>` : ""}
        </td>
      </tr>
    `
      )
      .join("");

    tbody.querySelectorAll("[data-run-view]").forEach((btn) => {
      btn.addEventListener("click", () => openRunReportModal(btn.dataset.runView));
    });
    tbody.querySelectorAll("[data-run-open]").forEach((btn) => {
      btn.addEventListener("click", () => desktop.openPath(btn.dataset.runOpen));
    });
    tbody.querySelectorAll("[data-run-zip]").forEach((btn) => {
      btn.addEventListener("click", () => desktop.showInFolder(btn.dataset.runZip));
    });
  }

  async function openRunReportModal(runId) {
    try {
      const res = await api.get(`/api/runs/${encodeURIComponent(runId)}`);
      const run = res.run;
      if (run.summary && Array.isArray(run.summary.final_five)) {
        renderChartWithFive(run.summary.final_five);
      }
      openModal(`整局运行报告 · ${runId}`, `
        <div class="space-y-3 text-xs">
          <div class="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-slate-50 border border-slate-200">
            <div>
              <span class="font-bold text-slate-800">目录：</span>
              <code class="font-mono text-[11px] text-slate-600">${escapeHtml(run.dir_path)}</code>
            </div>
            <div class="flex items-center gap-1.5">
              <button id="btnModalOpenRunDir" class="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold">打开文件夹</button>
              ${run.zip_path ? `<button id="btnModalShowRunZip" class="px-2.5 py-1 rounded-lg bg-amber-500 hover:bg-amber-600 text-white font-semibold">定位 ZIP 归档</button>` : ""}
            </div>
          </div>
          <pre class="bg-slate-900 text-slate-100 font-mono text-[11px] leading-relaxed p-3.5 rounded-xl max-h-[420px] overflow-auto whitespace-pre-wrap">${escapeHtml(run.report_md || "尚无 summary.md（可能正在运行中）")}</pre>
        </div>
      `);
      document.getElementById("btnModalOpenRunDir")?.addEventListener("click", () => desktop.openPath(run.dir_path));
      document.getElementById("btnModalShowRunZip")?.addEventListener("click", () => desktop.showInFolder(run.zip_path));
    } catch (err) {
      showToast(`读取报告失败：${err.message}`);
    }
  }

  function hydrateAiPanel(ai) {
    if (window.CrownAiPanel && typeof window.CrownAiPanel.hydrate === "function") {
      window.CrownAiPanel.hydrate(ai);
    }
    if (window.CrownBenchPanel && typeof window.CrownBenchPanel.hydrate === "function") {
      window.CrownBenchPanel.hydrate(ai);
    }
  }

  function applyTrainJobState(job) {
    if (window.CrownAiPanel && typeof window.CrownAiPanel.updateTrainState === "function") {
      window.CrownAiPanel.updateTrainState(job);
    }
  }

  function applyBenchJobState(job) {
    if (window.CrownBenchPanel && typeof window.CrownBenchPanel.updateBenchState === "function") {
      window.CrownBenchPanel.updateBenchState(job);
    }
  }

  const COMMON_TOOL_IDS = new Set([
    "probe_screen",
    "live_panel",
    "umaai_profile",
    "skill_buy_dry_run",
    "skill_buy_live",
    "sync_bwiki_cn",
    "sync_wiki_skills",
  ]);

  function renderToolCardHtml(t) {
    return `
      <div class="p-3 rounded-xl border border-slate-200 hover:border-emerald-300 bg-white transition flex flex-col justify-between gap-2">
        <div class="space-y-1">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-slate-900">${escapeHtml(t.name)}</span>
            <span class="text-[9.5px] px-1.5 py-0.5 rounded font-semibold ${t.writes_game ? "bg-amber-100 text-amber-800" : "bg-emerald-50 text-emerald-700"}">${t.writes_game ? "操作画面" : "只读/安全"}</span>
          </div>
          <p class="text-[11px] text-slate-500 leading-snug">${escapeHtml(t.desc)}</p>
        </div>
        <div class="flex items-center gap-1.5 pt-1">
          <button data-run-tool="${escapeHtml(t.id)}" type="button" class="flex-1 px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[11px] font-bold transition">直接运行</button>
          <button data-copy-tool="${escapeHtml(t.cmd_ps)}" type="button" class="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-[11px] font-semibold transition">复制</button>
        </div>
      </div>
    `;
  }

  async function renderRealToolsList() {
    const listEl = document.getElementById("toolCmdList");
    if (!listEl) return;
    try {
      const sc = (state.env && state.env.scenario) || "uaf";
      const res = await api.get(`/api/tools?scenario=${encodeURIComponent(sc)}`);
      const tools = res.tools || [];
      const commonTools = tools.filter((t) => COMMON_TOOL_IDS.has(t.id));
      const devTools = tools.filter((t) => !COMMON_TOOL_IDS.has(t.id));

      const sections = [];
      if (commonTools.length) {
        sections.push(`
          <div class="space-y-2">
            <div class="flex items-center justify-between text-[11px] font-bold text-slate-700">
              <span>常用工具（${commonTools.length} 项）</span>
              <span class="text-[10px] font-normal text-slate-400">日常排查、点技能与刷新图鉴</span>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              ${commonTools.map(renderToolCardHtml).join("")}
            </div>
          </div>
        `);
      }
      if (devTools.length) {
        sections.push(`
          <details class="rounded-xl border border-slate-200 bg-slate-50/70 overflow-hidden">
            <summary class="px-3 py-2 cursor-pointer select-none flex items-center justify-between text-xs font-bold text-slate-700 hover:bg-slate-100/80 transition">
              <span>🔧 开发者调试与审计工具（${devTools.length} 项 · 默认收起）</span>
              <span class="text-[10.5px] font-normal text-slate-500">点击展开</span>
            </summary>
            <div class="p-2.5 pt-1 grid grid-cols-1 sm:grid-cols-2 gap-2.5 border-t border-slate-200/80 bg-white/60">
              ${devTools.map(renderToolCardHtml).join("")}
            </div>
          </details>
        `);
      }
      listEl.innerHTML = sections.join("");

      listEl.querySelectorAll("[data-run-tool]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const toolId = btn.dataset.runTool;
          const outBox = document.getElementById("toolOutputBox");
          const outPre = document.getElementById("toolLiveOutput");
          const stopBtn = document.getElementById("btnStopTool");
          if (outBox) outBox.classList.remove("hidden");
          if (outPre) outPre.textContent = `[desktop] 正在启动工具 ${toolId}…\n`;
          try {
            const r = await api.post("/api/tools/run", { tool_id: toolId, scenario: sc });
            safeText("toolOutputTitle", `正在运行：${r.job.tool_name}`);
            if (stopBtn) stopBtn.classList.remove("hidden");
          } catch (err) {
            appendLogLine("toolLiveOutput", `[error] ${err.message}`);
            showToast(err.message);
          }
        });
      });
      listEl.querySelectorAll("[data-copy-tool]").forEach((btn) => {
        btn.addEventListener("click", () => copyText(btn.dataset.copyTool, "已复制 PowerShell 命令"));
      });
    } catch (err) {
      console.error("renderRealToolsList error:", err);
    }
  }

  async function runAdbCheck(silent = false) {
    const box = document.getElementById("adbCheckResult");
    const resInput = document.getElementById("envResolution");
    if (box && !silent) box.textContent = "正在检测 MuMu ADB 连接与分辨率…";
    try {
      const r = await api.get("/api/adb/check");
      if (r.ok && r.connected) {
        if (resInput) resInput.value = r.resolution || "720x1280";
        if (box) {
          box.className = "p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-[11px] text-emerald-900 space-y-0.5";
          box.innerHTML = `<div class="font-bold">✅ 已连接模拟器 (${escapeHtml(r.adb_serial)})</div><div>分辨率：${escapeHtml(r.resolution)} ${r.resolution_ok ? "（符合 720×1280 要求）" : "（⚠️ 非 720×1280，请调整模拟器分辨率）"}</div>`;
        }
        if (!silent) showToast(`ADB 连接成功 (${r.resolution})`);
      } else {
        if (box) {
          box.className = "p-3 rounded-xl bg-amber-50 border border-amber-200 text-[11px] text-amber-900";
          box.textContent = `⚠️ 未连上模拟器：${r.error || "请先启动 MuMu 模拟器"}`;
        }
        if (!silent) showToast("未连上 MuMu 模拟器");
      }
    } catch (err) {
      if (box) box.textContent = `检测失败：${err.message}`;
    }
  }

  function openRealStopModal() {
    openModal("确认安全停手 / 终止育成", `
      <div class="space-y-4 text-xs">
        <div class="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-950 space-y-1">
          <div class="font-bold">推荐使用「安全停手」</div>
          <p class="text-[11px] leading-relaxed">安全停手会等当前这一回合完成动作后自动收尾，完整生成 <code>summary.md</code> 报告和 <code>.zip</code> 日志归档；只有卡死时才需要用「强制终止」。</p>
        </div>
        <div class="flex flex-wrap justify-end gap-2">
          <button id="btnRealStopCancel" type="button" class="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">取消</button>
          <button id="btnRealStopGraceful" type="button" class="px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-white font-bold">安全停手（本回合后归档）</button>
          <button id="btnRealStopForce" type="button" class="px-3.5 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white font-bold">立即强制终止</button>
        </div>
      </div>
    `);
    document.getElementById("btnRealStopCancel")?.addEventListener("click", closeModal);
    document.getElementById("btnRealStopGraceful")?.addEventListener("click", async () => {
      closeModal();
      try {
        const r = await api.post("/api/career/stop", { mode: "graceful" });
        applyCareerJobState(r.job);
        showToast("已发送安全停手信号，本回合结束后自动归档");
      } catch (err) {
        showToast(`停手失败：${err.message}`);
      }
    });
    document.getElementById("btnRealStopForce")?.addEventListener("click", async () => {
      closeModal();
      try {
        const r = await api.post("/api/career/stop", { mode: "force" });
        applyCareerJobState(r.job);
        showToast("已强制终止育成进程");
      } catch (err) {
        showToast(`终止失败：${err.message}`);
      }
    });
  }

  function wireAllHandlers() {
    // 1. 启动 / 安全停手 / 继续育成
    replaceClick("btnStartCareer", async () => {
      const prof = getActiveProfile();
      const uma = typeof getUmaById === "function" ? getUmaById(prof.umaId) : null;
      const deckPreset = typeof getCurrentDeckPreset === "function" ? getCurrentDeckPreset(prof) : null;
      const borrowCardId = deckPreset && Array.isArray(deckPreset.cards) && deckPreset.cards[5] ? String(deckPreset.cards[5].cardId || "") : "";
      const sc = (state.env && state.env.scenario) || "uaf";
      const server = (state.env && state.env.server) || "cn";
      const maxTurns = Math.max(1, Math.min(200, Number(document.getElementById("inputMaxTurns")?.value) || 78));
      const loops = Math.max(1, Math.min(99, Number(document.getElementById("inputLoopCount")?.value) || prof.run?.loopCount || 1));
      const autoStart = true;
      const autoSettle = document.getElementById("chkAutoSettle") ? Boolean(document.getElementById("chkAutoSettle").checked) : (prof.run?.autoSettle !== false);
      const saveScreenshots = document.getElementById("chkSaveScreenshots") ? Boolean(document.getElementById("chkSaveScreenshots").checked) : Boolean(prof.run?.saveScreenshots);
      const initDeck = Boolean(document.getElementById("chkInitDeck")?.checked);
      const initApt = Boolean(document.getElementById("chkInitApt")?.checked);
      const tpRefill = document.getElementById("strTpRefill")?.value || prof.strategy?.tpRefill || "none";
      const tpJewelCap = Number(prof.strategy?.tpJewelCap || 3);
      const runName = (document.getElementById("inputRunName")?.value || "").trim();
      const deck = Number(prof.activeDeckSlot || 1);

      try {
        // 启动前强制同步最新 UI 配置与 runtime/strategy_config.json
        await api.post("/api/config/ui-state", state).catch(() => {});
        const logEl = document.getElementById("turnLogOutput");
        if (logEl) logEl.textContent = `[desktop] 启动 auto_loop.py (--scenario ${sc} --max ${maxTurns} --deck ${deck} --loops ${loops}${autoStart ? " --auto-start" : ""}${autoSettle ? " --auto-settle" : " --no-auto-settle"})…\n`;
        const res = await api.post("/api/career/start", {
          scenario: sc,
          server,
          max_turns: maxTurns,
          loops,
          auto_start: autoStart,
          auto_settle: autoSettle,
          save_screenshots: saveScreenshots,
          deck,
          uma_id: uma?.wikiId || prof.umaId || "",
          uma_name: uma?.name || "",
          borrow_card_id: borrowCardId,
          tp_refill: tpRefill,
          tp_jewel_cap: tpJewelCap,
          init_deck: initDeck,
          init_apt: initApt,
          run_name: runName,
        });
        applyCareerJobState(res.job);
        switchTab("monitor");
        showToast("已启动自动育成，已切换至实时监控");
      } catch (err) {
        showToast(`启动失败：${err.message}`);
      }
    });

    replaceClick("btnPauseCareer", async () => {
      try {
        const res = await api.post("/api/career/pause", {});
        applyCareerJobState(res.job);
        showToast("已暂停育成，手动操作完成后点「继续育成」即可恢复");
      } catch (err) {
        showToast(`暂停失败：${err.message}`);
      }
    });

    replaceClick("btnStopCareer", () => openRealStopModal());

    replaceClick("btnResumeCareer", async () => {
      try {
        const res = await api.post("/api/career/resume", {});
        applyCareerJobState(res.job);
        switchTab("monitor");
        showToast("已恢复育成，正在自动识别当前画面…");
      } catch (err) {
        showToast(`续跑失败：${err.message}`);
      }
    });

    // 2. 监控页：真实告警动作 / 画面放大 / 手动刷新 / 打开目录 / 报告
    replaceClick("btnAlertResolved", async () => {
      try {
        const res = await api.post("/api/career/resume", {});
        applyCareerJobState(res.job);
        showToast("已继续育成");
      } catch (err) {
        showToast(`续跑失败：${err.message}`);
      }
    });
    replaceClick("btnAlertRetry", async () => {
      try {
        const res = await api.post("/api/career/resume", {});
        applyCareerJobState(res.job);
        showToast("正在重新识别并继续…");
      } catch (err) {
        showToast(`重试失败：${err.message}`);
      }
    });
    replaceClick("btnAlertStop", async () => {
      try {
        const res = await api.post("/api/career/stop", { mode: "force" });
        applyCareerJobState(res?.job || { status: "idle" });
      } catch {
        applyCareerJobState({ status: "idle" });
      }
      document.getElementById("monAlertBox")?.classList.add("hidden");
      showToast("已停止本局");
    });

    replaceClick("btnToggleLiveScreen", () => {
      liveScreenEnabled = !liveScreenEnabled;
      updateLiveScreenToggleUI();
      if (liveScreenEnabled) {
        fetchLiveScreenFrame(true);
      }
    });

    const selLiveMs = document.getElementById("selLiveScreenInterval");
    if (selLiveMs) {
      selLiveMs.value = String(liveScreenIntervalMs);
      selLiveMs.addEventListener("change", () => {
        const v = Number(selLiveMs.value) || 250;
        liveScreenIntervalMs = Math.max(150, Math.min(5000, v));
        localStorage.setItem("cs_live_screen_ms", String(liveScreenIntervalMs));
        updateLiveScreenToggleUI();
        if (liveScreenEnabled) fetchLiveScreenFrame(true);
      });
    }
    updateLiveScreenToggleUI();
    scheduleLiveScreenLoop();

    replaceClick("btnRefreshLiveScreen", async () => {
      try {
        await fetchLiveScreenFrame(true);
        showToast("已刷新最新游戏画面");
      } catch (err) {
        showToast(err.message);
      }
    });

    replaceClick("btnPreviewScreen", () => {
      const url = api.assetUrl("/api/live/screen?live=1&format=jpeg");
      openModal("当前模拟器真实游戏画面 (720×1280)", `
        <div class="flex flex-col items-center gap-3">
          <img src="${url}" alt="当前游戏画面" class="max-h-[70vh] rounded-xl border border-slate-200 shadow-lg bg-slate-900" />
          <p class="text-[11px] text-slate-500">运行期间直接展示脚本最近一次截取的画面，绝不额外抢占 ADB。</p>
        </div>
      `);
    });

    replaceClick("btnOpenLogDir", () => {
      desktop.openPath(`${api.projectRoot}\\runtime\\runs`);
    });

    replaceClick("btnEndViewReport", () => {
      if (liveRuns[0]) openRunReportModal(liveRuns[0].id);
    });
    replaceClick("btnEndViewLog", () => {
      if (liveRuns[0]) desktop.openPath(liveRuns[0].dir_path);
    });
    replaceClick("btnEndDownloadArchive", () => {
      if (liveRuns[0] && liveRuns[0].zip_path) desktop.showInFolder(liveRuns[0].zip_path);
      else if (liveRuns[0]) desktop.openPath(liveRuns[0].dir_path);
    });
    replaceClick("btnEndNextRun", () => switchTab("overview"));

    replaceClick("btnToggleLogFollow", () => {
      logFollowEnabled = !logFollowEnabled;
      safeText("logFollowLabel", logFollowEnabled ? "实时跟随：开" : "实时跟随：关");
    });

    // 3. AI 页事件统一由 ai_panel.js 接管

    // 4. 设备与工具页
    replaceClick("btnSaveAppConfig", async () => {
      try {
        const payload = {
          adb_path: (document.getElementById("envAdbPath")?.value || "").trim(),
          adb_serial: (document.getElementById("envDevice")?.value || "").trim(),
          server: document.getElementById("envServer")?.value || "cn",
          minimize_to_tray: Boolean(document.getElementById("chkMinimizeToTray")?.checked),
        };
        const res = await api.post("/api/config/app", payload);
        lastAppConfig = res.appConfig;
        desktop.syncState({ minimizeToTray: Boolean(lastAppConfig.minimize_to_tray) });
        showToast("设备与桌面配置已保存到 runtime/app_config.json");
      } catch (err) {
        showToast(`保存失败：${err.message}`);
      }
    });

    replaceClick("btnCheckAdb", () => runAdbCheck(false));
    replaceClick("btnStopTool", async () => {
      await api.post("/api/tools/stop", {}).catch(() => {});
      showToast("已发送工具停止信号");
    });
    replaceClick("btnClearToolOutput", () => {
      const pre = document.getElementById("toolLiveOutput");
      if (pre) pre.textContent = "";
    });

    // 5. 剧本切换同步刷新工具列表
    document.getElementById("headerScenarioSelect")?.addEventListener("change", () => {
      renderRealToolsList();
    });

    window.lucide && lucide.createIcons();
  }

  function hookStatePersistence() {
    if (typeof window.saveState === "function") {
      const origSave = window.saveState;
      window.saveState = function (...args) {
        const res = origSave.apply(this, args);
        clearTimeout(saveStateTimer);
        saveStateTimer = setTimeout(() => {
          api.post("/api/config/ui-state", state).catch(() => {});
        }, 650);
        return res;
      };
    }
  }

  function bindSseEvents() {
    api.on("init", (payload) => {
      if (payload.jobs) {
        applyCareerJobState(payload.jobs.career);
        applyTrainJobState(payload.jobs.train);
        applyBenchJobState(payload.jobs.bench);
      }
      if (payload.logs) {
        if (payload.logs.career?.length) {
          const pre = document.getElementById("turnLogOutput");
          if (pre) {
            pre.textContent = payload.logs.career.map((x) => x.line).join("\n") + "\n";
            pre.scrollTop = pre.scrollHeight;
          }
        }
        if (payload.logs.train?.length) {
          const pre = document.getElementById("trainLiveLog");
          if (pre) {
            pre.textContent = payload.logs.train.map((x) => x.line).join("\n") + "\n";
            document.getElementById("trainLogPanel")?.classList.remove("hidden");
          }
        }
        if (payload.logs.bench?.length) {
          const pre = document.getElementById("benchLiveLog");
          if (pre) {
            pre.textContent = payload.logs.bench.map((x) => x.line).join("\n") + "\n";
          }
        }
      }
    });

    api.on("career_log", (d) => {
      appendLogLine("turnLogOutput", d.line || "", logFollowEnabled);
    });

    api.on("career_state", async (job) => {
      applyCareerJobState(job);
      try {
        const [liveRes, runsRes] = await Promise.all([api.get("/api/live/state"), api.get("/api/runs")]);
        applyLiveState(liveRes.live, job);
        renderRealRunsTable(runsRes.runs);
      } catch {
        // ignore
      }
    });

    api.on("train_log", (d) => {
      appendLogLine("trainLiveLog", d.line || "", true);
    });

    api.on("train_state", async (job) => {
      applyTrainJobState(job);
      if (job.status === "done") {
        const stRes = await api.get("/api/ai/status").catch(() => null);
        if (stRes?.ai) hydrateAiPanel(stRes.ai);
      }
    });

    api.on("bench_log", (d) => {
      appendLogLine("benchLiveLog", d.line || "", true);
    });

    api.on("bench_state", async (job) => {
      applyBenchJobState(job);
      if (job.status === "done") {
        if (job.action === "build_bench") {
          const stRes = await api.get("/api/ai/status").catch(() => null);
          if (stRes?.ai) hydrateAiPanel(stRes.ai);
        } else if (window.CrownBenchPanel && typeof window.CrownBenchPanel.onBenchFinished === "function") {
          window.CrownBenchPanel.onBenchFinished(job.report_id || null);
        }
      }
    });

    api.on("tool_log", (d) => {
      appendLogLine("toolLiveOutput", d.line || "", true);
    });

    api.on("tool_state", (job) => {
      const stopBtn = document.getElementById("btnStopTool");
      if (job.status !== "running" && stopBtn) stopBtn.classList.add("hidden");
      if (job.status === "done") {
        safeText("toolOutputTitle", `已完成：${job.tool_name} (rc=0)`);
      } else if (job.status === "failed") {
        safeText("toolOutputTitle", `执行结束：${job.tool_name} (rc=${job.returncode})`);
      }
    });

    api.on("alert", (a) => {
      const shouldNotify =
        (a.kind === "career_stop" && lastAppConfig.notify_on_stop !== false) ||
        (a.kind === "career_finished" && lastAppConfig.notify_on_finish !== false) ||
        a.kind === "train_done" ||
        a.kind === "train_failed" ||
        a.kind === "bench_done" ||
        a.kind === "bench_failed" ||
        a.kind === "bench_build_done" ||
        a.kind === "bench_build_failed";
      if (shouldNotify) {
        desktop.notify({
          title: a.title || "星冕提醒",
          body: a.message || "",
          focusTab: a.kind && (a.kind.startsWith("train") || a.kind.startsWith("bench")) ? "ai" : "monitor",
        });
      }
    });

    api.connectEvents();
  }

  const CARD_COMMUNITY_ALIASES = {
    "鸣声雷动": ["大鸣大放", "大鸣", "速大鸣", "耐大鸣", "duramente"],
    "万籁争鸣": ["耐万籁", "万籁", "sounds of earth"],
    "黄金巨匠": ["根巨匠", "根黄金", "巨匠", "orfevre"],
    "都留岐凉花": ["凉花", "友人凉花", "ryoka"],
    "神鹰": ["速神鹰", "酱鹰", "el condor pasa"],
    "曼城茶座": ["智茶座", "茶座", "咖啡", "manhattan cafe"],
    "目白麦昆": ["智麦昆", "麦昆", "mcqueen"],
    "北部玄驹": ["小北", "北黑", "速北黑", "根小北", "kitasan"],
    "超级小海湾": ["小溪", "小海湾", "耐小海湾", "super creek"],
    "美妙姿势": ["美妙", "智美妙", "fine motion"],
    "佐岳鸣": ["佐岳五月", "佐岳", "凯旋门友人"],
    "贵妇人": ["速贵妇人", "gentildonna"],
    "里见光钻": ["光钻", "satono diamond"],
    "目白拉莫娜": ["目白高峰", "高峰", "智高峰", "ramonu"],
    "待兼唐怀瑟": ["待兼诗歌剧", "诗歌剧", "mambo"],
    "阿斯顿真弓": ["真弓快车", "machan"],
  };

  function buildCardAliases(c) {
    const typeShort = { spd: "速", sta: "耐", pow: "力", gut: "根", wis: "智", frd: "友", grp: "团" }[c.type] || "";
    const extra = CARD_COMMUNITY_ALIASES[c.name] || [];
    const list = [
      c.name,
      c.title || "",
      c.full_name || "",
      `${c.rarity || ""}${c.name}`,
      `${c.type_cn || ""}${c.name}`,
      typeShort ? `${typeShort}${c.name}` : "",
      ...extra,
    ].filter(Boolean);
    return [...new Set(list)];
  }

  function mergeFullCnCatalog(catalog) {
    if (!catalog) return;
    // 1. 以 BWiki 真马娘库（159 位 6 位真 ID + 真头像）完全替换旧 HTML 占位表
    if (Array.isArray(catalog.umas) && catalog.umas.length && typeof PRESET_UMAS !== "undefined") {
      PRESET_UMAS.length = 0;
      for (const u of catalog.umas) {
        const uid = String(u.id);
        const iconUrl = api.staticAssetUrl(`/api/assets/uma/${uid}`);
        PRESET_UMAS.push({
          id: uid,
          charaId: String(u.chara_id || ""),
          name: u.name,
          title: u.title || "",
          fullName: u.full_name || u.name,
          en: u.en || u.title || "",
          stars: Number(u.stars || 3),
          img: iconUrl,
          bonuses: Array.isArray(u.bonuses) && u.bonuses.length ? u.bonuses : ["无成长率"],
          apt: u.apt || { turf: "A", dirt: "G", short: "G", mile: "G", mid: "A", long: "A", front: "G", pace: "A", late: "A", end: "G" },
          hiddenRaces: Array.isArray(u.hidden_races) ? u.hidden_races : [],
        });
      }
    }

    // 2. 以 BWiki 真协助卡库（362 张 5 位真 ID + 真卡图 + 真事件库 + 常用简称别名）完全替换旧 HTML 占位卡表
    const realEventsMap = (catalog && catalog.card_events && typeof catalog.card_events === "object") ? catalog.card_events : {};
    if (Array.isArray(catalog.cards) && catalog.cards.length && typeof PRESET_CARDS !== "undefined") {
      PRESET_CARDS.length = 0;
      for (const c of catalog.cards) {
        const cid = String(c.id);
        const iconUrl = api.staticAssetUrl(`/api/assets/card/${cid}`);
        const libEvs = Array.isArray(realEventsMap[cid]) && realEventsMap[cid].length ? realEventsMap[cid] : undefined;
        PRESET_CARDS.push({
          id: cid,
          name: c.name,
          title: c.display_title || `${c.rarity || "SSR"} ${c.type_cn || ""} · 【${c.title || ""}】`,
          fullName: c.full_name || c.name,
          cardSubtitle: c.title ? `【${c.title}】` : `#${cid}`,
          rarity: c.rarity || "SSR",
          type: c.type || "spd",
          typeCn: c.type_cn || "",
          lb: 4,
          aliases: buildCardAliases(c),
          img: iconUrl,
          events: libEvs,
        });
      }
    }
  }

  async function bootstrapDesktop() {
    const ok = await api.init();
    if (!ok) return;

    desktop.onFocusTab((tabName) => {
      if (tabName && typeof switchTab === "function") switchTab(tabName);
    });

    try {
      const [boot, catalog] = await Promise.all([
        api.get("/api/bootstrap"),
        api.get("/api/catalog").catch(() => null),
      ]);

      // 0. 合并国服全量马娘与协助卡图鉴（159 马娘 + 362 协助卡）
      mergeFullCnCatalog(catalog);

      // 1. 恢复服务端持久化的 UI 状态（并执行一次性清空演示种马迁移）
      if (boot.uiState && typeof boot.uiState === "object" && Array.isArray(boot.uiState.profiles)) {
        state = boot.uiState;
      }
      if (!state._parentsClearedV1 && Array.isArray(state.profiles)) {
        state.profiles.forEach((p) => {
          p.parents = [];
          p.parentCrossG1 = 0;
          if (p.run && p.run.autoSettle === undefined) p.run.autoSettle = true;
          if (p.strategy && !p.strategy.eventDefaultPolicy) p.strategy.eventDefaultPolicy = "smart";
        });
        state._parentsClearedV1 = true;
        api.post("/api/config/ui-state", state).catch(() => {});
      }
      if (typeof renderAll === "function") renderAll();

      // 2. 动态填充后端注册的剧本卡带列表
      const scSel = document.getElementById("headerScenarioSelect");
      if (scSel && Array.isArray(boot.scenarios) && boot.scenarios.length) {
        scSel.innerHTML =
          boot.scenarios
            .map((s) => `<option value="${escapeHtml(s.name)}">剧本：${escapeHtml(s.display_name || s.name)}</option>`)
            .join("") + `<option value="next_cartridge">剧本：下一代剧本卡带（预留）</option>`;
        if (state.env && boot.scenarios.some((s) => s.name === state.env.scenario)) {
          scSel.value = state.env.scenario;
        } else {
          scSel.value = boot.scenarios[0].name;
          if (state.env) state.env.scenario = scSel.value;
        }
        if (typeof applyScenarioVisibility === "function") applyScenarioVisibility();
      }

      // 3. 回填真实应用与设备配置
      lastAppConfig = boot.appConfig || {};
      const adbPathEl = document.getElementById("envAdbPath");
      const devEl = document.getElementById("envDevice");
      const trayEl = document.getElementById("chkMinimizeToTray");
      if (adbPathEl) adbPathEl.value = lastAppConfig.adb_path || "";
      if (devEl) devEl.value = lastAppConfig.adb_serial || "127.0.0.1:16384";
      if (trayEl) trayEl.checked = lastAppConfig.minimize_to_tray !== false;
      desktop.syncState({ minimizeToTray: lastAppConfig.minimize_to_tray !== false });

      // 4. 回填真实 AI / 实时状态 / 历史 Runs / 工具箱
      hydrateAiPanel(boot.ai);
      renderRealRunsTable(boot.runs || []);
      applyLiveState(boot.live, boot.jobs?.career);
      applyCareerJobState(boot.jobs?.career);
      applyTrainJobState(boot.jobs?.train);
      applyBenchJobState(boot.jobs?.bench);
      await renderRealToolsList();

      wireAllHandlers();
      hookStatePersistence();
      bindSseEvents();
      runAdbCheck(true);
    } catch (err) {
      console.error("[CrownStride Desktop] bootstrap failed:", err);
      if (typeof showToast === "function") showToast(`桌面后端连接失败：${err.message}`);
    }
  }

  // 等原 app.js 首帧渲染完成后接入桌面后端
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(bootstrapDesktop, 0));
  } else {
    setTimeout(bootstrapDesktop, 0);
  }
})();
