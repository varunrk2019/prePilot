import type { HotkeyAction } from "../shared/protocol";

declare global {
  interface Window {
    api?: {
      onHotkey(cb: (action: HotkeyAction) => void): () => void;
      setOpacity(v: number): Promise<void>;
      quit(): Promise<void>;
    };
  }
}
export {};
