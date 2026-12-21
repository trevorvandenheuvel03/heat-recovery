"use strict";
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("nativeApp", {
  platform: process.platform,
  saveFile: (filename, data, encoding) => ipcRenderer.invoke("save-file", { filename, data, encoding }),
  openFile: () => ipcRenderer.invoke("open-file"),
  pendingFile: () => ipcRenderer.invoke("pending-file"),
  printPdf: filename => ipcRenderer.invoke("print-pdf", { filename }),
  onMenu: cb => { ipcRenderer.on("app-menu", (_e, kind, payload) => cb(kind, payload)); },
  ai: {
    status: () => ipcRenderer.invoke("ai-status"),
    set: o => ipcRenderer.invoke("ai-set", o),
    clear: () => ipcRenderer.invoke("ai-clear"),
    ask: o => ipcRenderer.invoke("ai-ask", o),
  },
});
