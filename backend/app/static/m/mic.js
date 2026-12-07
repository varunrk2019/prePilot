// Microphone capture + live transcription through the server (your own voice, for practice).
import { Chunker, downsample, floatToInt16 } from "./pcm.js";

export class MicError extends Error {
  constructor(kind, message) {
    super(message);
    this.kind = kind; // insecure | denied | nomic | error
  }
}

export const INSECURE_HELP =
  "Chrome only allows the microphone on secure pages. Open the app through USB (adb reverse) so the " +
  "address is http://localhost:8787/m/, or allow this address in chrome://flags (see the setup notes).";

// Checked before anything else, so a page that cannot use the microphone says so immediately.
export function micUnsupported() {
  if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    return new MicError("insecure", INSECURE_HELP);
  }
  return null;
}

export async function startMic(onChunk) {
  const unsupported = micUnsupported();
  if (unsupported) throw unsupported;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
  } catch (e) {
    if (e && e.name === "NotAllowedError") {
      throw new MicError("denied", "Microphone permission was denied. Allow it for this site in Chrome's site settings.");
    }
    if (e && e.name === "NotFoundError") throw new MicError("nomic", "No microphone was found.");
    throw new MicError("error", "Could not start the microphone.");
  }
  const ctx = new AudioContext();
  await ctx.resume();
  await ctx.audioWorklet.addModule("pcm-worklet.js");
  const source = ctx.createMediaStreamSource(stream);
  const node = new AudioWorkletNode(ctx, "pcm-forwarder");
  const chunker = new Chunker(1600);
  node.port.onmessage = (ev) => {
    const pcm = floatToInt16(downsample(ev.data, ctx.sampleRate, 16000));
    for (const c of chunker.push(pcm)) onChunk(c);
  };
  source.connect(node); // never connected to the speaker: no echo
  let wake = null;
  try {
    if (navigator.wakeLock) wake = await navigator.wakeLock.request("screen");
  } catch { /* optional: the screen may simply dim */ }
  return {
    stop() {
      stream.getTracks().forEach((t) => t.stop());
      void ctx.close();
      if (wake) void wake.release().catch(() => {});
    },
  };
}

export class Transcriber {
  constructor(base, token, handlers) {
    this.base = base;
    this.token = token;
    this.onText = handlers.onText;
    this.onError = handlers.onError;
    this.onClose = handlers.onClose || (() => {});
    this.closing = false;
    this.dead = false; // the server closed the connection on us
    this.finals = [];
    this.interim = "";
    this.ws = null;
    this.sawFinalSinceFlush = false;
  }

  open() {
    return new Promise((resolve, reject) => {
      const url = this.base.replace(/^http/, "ws") + `/ws/stream?speaker=user&token=${encodeURIComponent(this.token)}`;
      let ws;
      try {
        ws = new WebSocket(url);
      } catch {
        reject(new Error("Cannot open the audio connection."));
        return;
      }
      ws.binaryType = "arraybuffer";
      ws.onopen = () => resolve();
      ws.onerror = () => reject(new Error("Cannot reach the server for transcription."));
      ws.onclose = () => {
        if (!this.closing) {
          this.dead = true;
          this.onClose();
        }
      };
      ws.onmessage = (ev) => {
        if (typeof ev.data !== "string") return;
        let m;
        try {
          m = JSON.parse(ev.data);
        } catch {
          return;
        }
        if (m.type === "transcript") {
          if (m.is_final) {
            this.finals.push(m.text);
            this.interim = "";
            this.sawFinalSinceFlush = true;
          } else {
            this.interim = m.text;
          }
          this.onText(this.text());
        } else if (m.type === "error") {
          this.onError(m.message);
        }
      };
      this.ws = ws;
    });
  }

  text() {
    return [...this.finals, this.interim].filter(Boolean).join(" ").trim();
  }

  send(chunk) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(chunk.buffer);
  }

  // After you stop speaking, feed a little silence so the speech service closes your last sentence,
  // then wait briefly for it before closing.
  async finish(waitMs = 2500) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.sawFinalSinceFlush = false;
      const silence = new Int16Array(1600);
      for (let i = 0; i < 15; i++) this.ws.send(silence.buffer.slice(0));
      const t0 = Date.now();
      while (!this.sawFinalSinceFlush && Date.now() - t0 < waitMs) await new Promise((r) => setTimeout(r, 100));
    }
    this.close();
    return this.text();
  }

  close() {
    this.closing = true;
    try {
      if (this.ws) this.ws.close();
    } catch { /* already closed */ }
    this.ws = null;
  }
}
