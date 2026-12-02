import type { Speaker } from "../../shared/protocol";
import { Chunker, downsample, floatToInt16 } from "./pcm";

export type CaptureHandle = { stop: () => void };

/** Streams one MediaStream as 16 kHz PCM chunks via an AudioWorklet. */
async function pipeStream(
  stream: MediaStream,
  onChunk: (c: Int16Array) => void,
): Promise<CaptureHandle> {
  const ctx = new AudioContext();
  await ctx.audioWorklet.addModule("./pcm-worklet.js");
  const source = ctx.createMediaStreamSource(stream);
  const node = new AudioWorkletNode(ctx, "pcm-forwarder");
  const chunker = new Chunker(1600);
  node.port.onmessage = (ev: MessageEvent<Float32Array>) => {
    const pcm = floatToInt16(downsample(ev.data, ctx.sampleRate, 16000));
    for (const c of chunker.push(pcm)) onChunk(c);
  };
  source.connect(node); // never connected to destination: no echo of the call audio
  return {
    stop: () => {
      stream.getTracks().forEach((t) => t.stop());
      void ctx.close();
    },
  };
}

/** Interviewer = system audio (main process grants loopback). User = microphone. */
export async function startCapture(
  speaker: Speaker,
  onChunk: (c: Int16Array) => void,
): Promise<CaptureHandle> {
  if (speaker === "interviewer") {
    const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
    stream.getVideoTracks().forEach((t) => {
      t.stop();
      stream.removeTrack(t);
    });
    if (stream.getAudioTracks().length === 0) {
      throw new Error("no system audio: grant Screen Recording permission and restart the app");
    }
    return pipeStream(stream, onChunk);
  }
  const mic = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  });
  return pipeStream(mic, onChunk);
}
