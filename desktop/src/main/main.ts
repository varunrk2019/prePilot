import { BrowserWindow, app, desktopCapturer, globalShortcut, ipcMain, session } from "electron";
import path from "node:path";
import { HOTKEYS, type HotkeyAction } from "../shared/protocol";

let win: BrowserWindow | null = null;

function createWindow(): void {
  win = new BrowserWindow({
    width: 520,
    height: 680,
    frame: false,
    alwaysOnTop: true,
    resizable: true,
    backgroundColor: "#111418",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  win.setAlwaysOnTop(true, "floating");
  if (process.env.PREPPILOT_DEV) {
    void win.loadURL("http://localhost:5173");
  } else {
    void win.loadFile(path.join(__dirname, "../renderer/index.html"));
  }
  win.on("closed", () => {
    win = null;
  });
}

/** Lets the renderer call getDisplayMedia() with no picker; audio:"loopback" = system audio
 *  (macOS 13+ via ScreenCaptureKit, Windows via WASAPI). Needs Screen Recording permission. */
function installDisplayMediaHandler(): void {
  session.defaultSession.setDisplayMediaRequestHandler(
    (_request, callback) => {
      desktopCapturer
        .getSources({ types: ["screen"] })
        .then((sources) => {
          if (sources.length === 0) return callback({});
          callback({ video: sources[0], audio: "loopback" });
        })
        .catch(() => callback({}));
    },
    { useSystemPicker: false },
  );
}

function registerHotkeys(): void {
  (Object.keys(HOTKEYS) as HotkeyAction[]).forEach((action) => {
    const ok = globalShortcut.register(HOTKEYS[action], () => {
      if (action === "toggle") {
        if (win?.isVisible()) win.hide();
        else win?.show();
        return;
      }
      win?.webContents.send("hotkey", action);
    });
    if (!ok) console.warn(`hotkey not registered: ${action}`);
  });
}

ipcMain.handle("set-opacity", (_e, value: unknown) => {
  const v = typeof value === "number" ? Math.min(1, Math.max(0.3, value)) : 1;
  win?.setOpacity(v);
});
ipcMain.handle("capture-screen", async () => {
  const sources = await desktopCapturer.getSources({
    types: ["screen"],
    thumbnailSize: { width: 1600, height: 1000 },
  });
  return sources[0]?.thumbnail.toPNG().toString("base64") ?? null;
});
ipcMain.handle("quit", () => app.quit());

void app.whenReady().then(() => {
  installDisplayMediaHandler();
  createWindow();
  registerHotkeys();
});

app.on("will-quit", () => globalShortcut.unregisterAll());
app.on("window-all-closed", () => app.quit());
