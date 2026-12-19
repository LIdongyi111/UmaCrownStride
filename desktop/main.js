const {
  app,
  BrowserWindow,
  Tray,
  Menu,
  nativeImage,
  Notification,
  dialog,
  ipcMain,
  shell,
} = require("electron");
const path = require("path");
const fs = require("fs");
const net = require("net");
const http = require("http");
const crypto = require("crypto");
const { spawn } = require("child_process");

const DESKTOP_DIR = __dirname;

function resolveProjectRoot() {
  const starts = app.isPackaged
    ? [path.dirname(process.execPath), path.resolve(path.dirname(process.execPath), ".."), process.cwd()]
    : [path.resolve(DESKTOP_DIR, ".."), process.cwd()];
  for (const start of starts) {
    let cur = path.resolve(start);
    for (let i = 0; i < 6; i++) {
      if (
        fs.existsSync(path.join(cur, "app", "desktop_api", "server.py")) &&
        fs.existsSync(path.join(cur, "tools", "auto_loop.py"))
      ) {
        return cur;
      }
      const parent = path.dirname(cur);
      if (parent === cur) break;
      cur = parent;
    }
  }
  return path.resolve(DESKTOP_DIR, "..");
}

const PROJECT_ROOT = resolveProjectRoot();
const BUILD_BASE = app.isPackaged
  ? path.join(DESKTOP_DIR.replace("app.asar", "app.asar.unpacked"), "build")
  : path.join(DESKTOP_DIR, "build");
const ICON_ICO = path.join(BUILD_BASE, "icon.ico");
const ICON_PNG = path.join(BUILD_BASE, "icon.png");
const TRAY_PNG = path.join(BUILD_BASE, "tray.png");

// 单实例锁：防止重复打开两个窗口同时操作模拟器
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
  process.exit(0);
}

app.setAppUserModelId("com.umaauto.crownstride");

let mainWindow = null;
let tray = null;
let pyProc = null;
let apiBaseUrl = "";
let apiToken = "";
let isQuitting = false;
let jobState = {
  careerStatus: "idle",
  trainStatus: "idle",
  minimizeToTray: true,
};

function findFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on("error", reject);
    srv.listen(0, "127.0.0.1", () => {
      const { port } = srv.address();
      srv.close(() => resolve(port));
    });
  });
}

function resolvePythonExe() {
  const candidates = [
    path.join(PROJECT_ROOT, ".venv", "Scripts", "python.exe"),
    path.join(process.resourcesPath || "", "..", ".venv", "Scripts", "python.exe"),
    "python",
  ];
  for (const cand of candidates) {
    if (cand === "python" || fs.existsSync(cand)) return cand;
  }
  return "python";
}

function apiRequest(method, urlPath, bodyObj = null) {
  return new Promise((resolve, reject) => {
    if (!apiBaseUrl) return reject(new Error("API 未启动"));
    const u = new URL(urlPath, apiBaseUrl);
    const payload = bodyObj ? Buffer.from(JSON.stringify(bodyObj), "utf-8") : null;
    const req = http.request(
      {
        hostname: u.hostname,
        port: u.port,
        path: u.pathname + u.search,
        method,
        headers: {
          "X-CrownStride-Token": apiToken,
          ...(payload
            ? {
                "Content-Type": "application/json",
                "Content-Length": payload.length,
              }
            : {}),
        },
        timeout: 4000,
      },
      (res) => {
        const chunks = [];
        res.on("data", (c) => chunks.push(c));
        res.on("end", () => {
          const text = Buffer.concat(chunks).toString("utf-8");
          try {
            resolve({ status: res.statusCode, data: JSON.parse(text) });
          } catch {
            resolve({ status: res.statusCode, data: text });
          }
        });
      }
    );
    req.on("error", reject);
    req.on("timeout", () => {
      req.destroy(new Error("API 请求超时"));
    });
    if (payload) req.write(payload);
    req.end();
  });
}

async function waitForHealth(timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await apiRequest("GET", "/api/health");
      if (res.status === 200 && res.data && res.data.ok) return true;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error("本地 Python 后端启动超时，请检查 .venv 环境");
}

async function startPythonBackend() {
  const port = await findFreePort();
  apiToken = crypto.randomBytes(24).toString("hex");
  apiBaseUrl = `http://127.0.0.1:${port}`;
  const pyExe = resolvePythonExe();

  pyProc = spawn(
    pyExe,
    ["-u", "-m", "app.desktop_api.server", "--host", "127.0.0.1", "--port", String(port)],
    {
      cwd: PROJECT_ROOT,
      env: {
        ...process.env,
        PYTHONIOENCODING: "utf-8",
        PYTHONUTF8: "1",
        UMAAUTO_API_TOKEN: apiToken,
      },
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    }
  );

  pyProc.stderr.on("data", (buf) => {
    process.stderr.write(`[py-api] ${buf.toString("utf-8")}`);
  });
  pyProc.on("exit", (code) => {
    pyProc = null;
    if (!isQuitting) {
      console.error(`[py-api] unexpected exit code=${code}`);
    }
  });

  await waitForHealth(15000);
}

async function stopPythonBackend() {
  if (!pyProc) return;
  try {
    await apiRequest("POST", "/api/shutdown", {});
  } catch {
    // ignore
  }
  const proc = pyProc;
  pyProc = null;
  if (proc && !proc.killed) {
    try {
      if (process.platform === "win32") {
        spawn("taskkill", ["/PID", String(proc.pid), "/T", "/F"], { windowsHide: true });
      } else {
        proc.kill("SIGTERM");
      }
    } catch {
      // ignore
    }
  }
}

function isAnyTaskRunning() {
  return (
    jobState.careerStatus === "running" ||
    jobState.careerStatus === "stopping" ||
    jobState.trainStatus === "running"
  );
}

function updateTrayMenu() {
  if (!tray) return;
  const statusLabel =
    jobState.careerStatus === "running"
      ? "状态：自动育成运行中"
      : jobState.careerStatus === "stopping"
      ? "状态：等待本回合安全停手…"
      : jobState.trainStatus === "running"
      ? "状态：模型自训练运行中"
      : "状态：空闲待机";

  const menu = Menu.buildFromTemplate([
    { label: `星冕 · CrownStride`, enabled: false },
    { label: statusLabel, enabled: false },
    { type: "separator" },
    {
      label: "显示主窗口",
      click: () => showMainWindow(),
    },
    {
      label: "安全停手（本回合收尾归档）",
      enabled: jobState.careerStatus === "running",
      click: async () => {
        try {
          await apiRequest("POST", "/api/career/stop", { mode: "graceful" });
          showNotification("星冕 · 安全停手", "已发送安全停手信号，本回合结束后将自动归档报告。");
        } catch {
          // ignore
        }
      },
    },
    { type: "separator" },
    {
      label: "退出星冕",
      click: () => requestQuitFlow(),
    },
  ]);
  tray.setToolTip(`星冕 · CrownStride (${statusLabel})`);
  tray.setContextMenu(menu);
}

function showMainWindow(focusTab = null) {
  if (!mainWindow) return;
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
  if (focusTab) {
    mainWindow.webContents.send("desktop:focus-tab", focusTab);
  }
}

function showNotification(title, body, focusTab = "monitor") {
  if (!Notification.isSupported()) return;
  const iconImg = fs.existsSync(ICON_PNG) ? nativeImage.createFromPath(ICON_PNG) : undefined;
  const n = new Notification({
    title: title || "星冕 · CrownStride",
    body: body || "",
    icon: iconImg,
  });
  n.on("click", () => showMainWindow(focusTab));
  n.show();
}

async function requestQuitFlow() {
  if (isQuitting) return;
  if (isAnyTaskRunning() && mainWindow) {
    const res = await dialog.showMessageBox(mainWindow, {
      type: "warning",
      title: "星冕正在运行任务",
      message: "当前有育成或模型训练任务正在运行中，你想怎么处理？",
      detail: "推荐「最小化到托盘」继续后台挂机；或者「安全停手并退出」等待当前步骤安全收尾。",
      buttons: ["最小化到托盘", "强制终止并退出", "取消"],
      defaultId: 0,
      cancelId: 2,
      noLink: true,
    });
    if (res.response === 0) {
      mainWindow.hide();
      return;
    }
    if (res.response === 2) {
      return;
    }
  }
  isQuitting = true;
  await stopPythonBackend();
  app.quit();
}

function createTray() {
  const iconPath = fs.existsSync(TRAY_PNG) ? TRAY_PNG : ICON_PNG;
  const img = nativeImage.createFromPath(iconPath);
  tray = new Tray(img);
  tray.on("double-click", () => showMainWindow());
  tray.on("click", () => showMainWindow());
  updateTrayMenu();
}

function createWindow() {
  const winIcon = fs.existsSync(ICON_ICO) ? ICON_ICO : ICON_PNG;
  mainWindow = new BrowserWindow({
    width: 1380,
    height: 860,
    minWidth: 1040,
    minHeight: 680,
    title: "星冕 · CrownStride — UmaAuto 智驾育成台",
    icon: winIcon,
    backgroundColor: "#faf7f2",
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      preload: path.join(DESKTOP_DIR, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  });

  mainWindow.once("ready-to-show", () => {
    mainWindow.show();
  });

  mainWindow.on("close", (ev) => {
    if (isQuitting) return;
    ev.preventDefault();
    if (isAnyTaskRunning()) {
      requestQuitFlow();
      return;
    }
    if (jobState.minimizeToTray) {
      mainWindow.hide();
      showNotification("星冕已最小化到系统托盘", "双击右下角托盘图标可随时恢复窗口，右键可退出。", null);
    } else {
      requestQuitFlow();
    }
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith("http://") || url.startsWith("https://")) {
      shell.openExternal(url);
    }
    return { action: "deny" };
  });

  mainWindow.loadFile(path.join(DESKTOP_DIR, "renderer", "index.html"));

  if (process.env.CROWNSTRIDE_SMOKE === "1") {
    const errors = [];
    mainWindow.webContents.on("console-message", (_ev, level, msg) => {
      if (level >= 3) errors.push(msg);
    });
    mainWindow.webContents.once("did-finish-load", async () => {
      try {
        await new Promise((r) => setTimeout(r, 2500));
        // 跳过开屏动画，可选切换到指定标签页以便截到目标页面
        const targetTab = process.env.CROWNSTRIDE_SMOKE_TAB || "";
        const report = await mainWindow.webContents.executeJavaScript(`(function(){
          if (typeof closeOpeningSplash === 'function') closeOpeningSplash(true);
          const splash = document.getElementById('openingSplash');
          if (splash) splash.remove();
          if (${JSON.stringify(targetTab)} && typeof switchTab === 'function') {
            switchTab(${JSON.stringify(targetTab)}, false);
          }
          const scOpts = Array.from(document.querySelectorAll('#headerScenarioSelect option')).map(o => o.value);
          const toolsCount = document.querySelectorAll('#toolCmdList [data-run-tool]').length;
          const aiSize = document.getElementById('aiModelSize')?.textContent || '';
          const runsRows = document.querySelectorAll('#runHistoryTableBody tr').length;
          const imgs = Array.from(document.querySelectorAll('img')).filter(i => i.offsetParent !== null);
          const brokenImgs = imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src'));
          return {
            apiReady: Boolean(window.CrownApi && window.CrownApi.ready),
            scenarios: scOpts,
            toolsCount,
            aiSize,
            runsRows,
            umasCount: typeof getAllUmas === 'function' ? getAllUmas().length : 0,
            cardsCount: typeof getAllCards === 'function' ? getAllCards().length : 0,
            aiBuiltinPresets: document.querySelectorAll('#builtinWeightPresetsBar [data-apply-builtin]').length,
            aiFivePenInputs: document.querySelectorAll('#aiFiveStatWeightsGrid [data-w-pen]').length,
            aiSimRendered: Boolean(document.getElementById('simScoreSummary')?.textContent?.trim()),
            visibleImgs: imgs.length,
            brokenImgs
          };
        })()`);
        if (process.env.CROWNSTRIDE_SMOKE_SHOT) {
          await new Promise((r) => setTimeout(r, 400));
          const cap = await mainWindow.webContents.capturePage();
          fs.writeFileSync(process.env.CROWNSTRIDE_SMOKE_SHOT, cap.toPNG());
        }
        console.log("SMOKE_REPORT=" + JSON.stringify({ ...report, consoleErrors: errors }));
        isQuitting = true;
        await stopPythonBackend();
        app.exit(errors.length === 0 && report.apiReady && report.toolsCount >= 10 && report.brokenImgs.length === 0 ? 0 : 1);
      } catch (err) {
        console.error("SMOKE_ERR=" + err.stack);
        isQuitting = true;
        await stopPythonBackend();
        app.exit(1);
      }
    });
  }
}

// IPC 通道
ipcMain.handle("desktop:get-api-info", () => ({
  baseUrl: apiBaseUrl,
  token: apiToken,
  projectRoot: PROJECT_ROOT,
  appVersion: app.getVersion(),
  isPackaged: app.isPackaged,
}));

ipcMain.handle("desktop:open-path", async (_ev, targetPath) => {
  if (!targetPath || typeof targetPath !== "string") return { ok: false };
  const err = await shell.openPath(targetPath);
  return { ok: !err, error: err || "" };
});

ipcMain.handle("desktop:show-in-folder", async (_ev, targetPath) => {
  if (!targetPath || typeof targetPath !== "string") return { ok: false };
  shell.showItemInFolder(targetPath);
  return { ok: true };
});

ipcMain.handle("desktop:notify", (_ev, { title, body, focusTab }) => {
  showNotification(title, body, focusTab || "monitor");
  return { ok: true };
});

ipcMain.handle("desktop:sync-state", (_ev, partial) => {
  if (partial && typeof partial === "object") {
    jobState = { ...jobState, ...partial };
    updateTrayMenu();
  }
  return { ok: true };
});

ipcMain.handle("desktop:minimize-to-tray", () => {
  if (mainWindow) mainWindow.hide();
  return { ok: true };
});

ipcMain.handle("desktop:quit", () => {
  requestQuitFlow();
  return { ok: true };
});

app.on("second-instance", () => {
  showMainWindow();
});

app.whenReady().then(async () => {
  try {
    await startPythonBackend();
    createTray();
    createWindow();
  } catch (err) {
    dialog.showErrorBox("星冕启动失败", String(err && err.message ? err.message : err));
    isQuitting = true;
    await stopPythonBackend();
    app.quit();
  }
});

app.on("before-quit", async () => {
  isQuitting = true;
  await stopPythonBackend();
});
