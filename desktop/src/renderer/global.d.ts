import type { HotkeyAction } from "../shared/protocol";

declare global {
  interface Window {
    api?: {
      onHotkey(cb: (action: HotkeyAction) => void): () => void;
      setOpacity(v: number): Promise<void>;
      captureScreen(): Promise<string | null>;
      quit(): Promise<void>;
    };
  }
}
export {};
