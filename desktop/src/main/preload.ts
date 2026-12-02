import { contextBridge, ipcRenderer } from "electron";
import type { HotkeyAction } from "../shared/protocol";

contextBridge.exposeInMainWorld("api", {
  onHotkey(cb: (action: HotkeyAction) => void): () => void {
    const handler = (_e: unknown, action: HotkeyAction) => cb(action);
    ipcRenderer.on("hotkey", handler);
    return () => ipcRenderer.removeListener("hotkey", handler);
  },
  setOpacity: (v: number) => ipcRenderer.invoke("set-opacity", v),
  captureScreen: (): Promise<string | null> => ipcRenderer.invoke("capture-screen"),
  quit: () => ipcRenderer.invoke("quit"),
});
