import type { AnswerNowFrame, ContextFrame, ServerMessage, Speaker } from "../../shared/protocol";

export class StreamClient {
  private ws: WebSocket | null = null;
  constructor(
    private readonly baseUrl: string,
    private readonly speaker: Speaker,
    private readonly onMessage: (m: ServerMessage) => void,
    private readonly onClose: () => void,
  ) {}

  connect(context: ContextFrame): Promise<void> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(`${this.baseUrl}/ws/stream?speaker=${this.speaker}`);
      ws.binaryType = "arraybuffer";
      ws.onopen = () => {
        ws.send(JSON.stringify(context));
        resolve();
      };
      ws.onerror = () => reject(new Error("cannot reach backend"));
      ws.onclose = () => this.onClose();
      ws.onmessage = (ev) => {
        if (typeof ev.data !== "string") return;
        try {
          this.onMessage(JSON.parse(ev.data) as ServerMessage);
        } catch {
          /* ignore malformed frames */
        }
      };
      this.ws = ws;
    });
  }

  sendAudio(chunk: Int16Array): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(chunk.buffer as ArrayBuffer);
  }

  sendJson(frame: AnswerNowFrame | ContextFrame): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(frame));
  }

  close(): void {
    this.ws?.close();
    this.ws = null;
  }
}
