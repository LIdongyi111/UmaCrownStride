const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("crownDesktop", {
  getApiInfo: () => ipcRenderer.invoke("desktop:get-api-info"),
  openPath: (targetPath) => ipcRenderer.invoke("desktop:open-path", targetPath),
  showInFolder: (targetPath) => ipcRenderer.invoke("desktop:show-in-folder", targetPath),
  notify: (payload) => ipcRenderer.invoke("desktop:notify", payload),
  syncState: (partial) => ipcRenderer.invoke("desktop:sync-state", partial),
  minimizeToTray: () => ipcRenderer.invoke("desktop:minimize-to-tray"),
  quitApp: () => ipcRenderer.invoke("desktop:quit"),
  onFocusTab: (cb) => {
    const listener = (_ev, tabName) => cb(tabName);
    ipcRenderer.on("desktop:focus-tab", listener);
    return () => ipcRenderer.removeListener("desktop:focus-tab", listener);
  },
});
