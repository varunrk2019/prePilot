// Read text aloud with the phone's built-in voice (no network needed).
export function canSpeak() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export function speak(text, onEnd) {
  if (!canSpeak()) return false;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1;
    if (onEnd) u.onend = onEnd;
    window.speechSynthesis.speak(u);
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking() {
  if (canSpeak()) window.speechSynthesis.cancel();
}

// Read text aloud, then call `then` once (when the voice finishes, or after a safety timeout because some
// phones never report the end). The callback is skipped if stopSpeaking() is called first via `alive()`.
export function speakThen(text, then, alive = () => true) {
  let fired = false;
  const go = () => {
    if (fired) return;
    fired = true;
    clearTimeout(timer);
    if (alive()) then();
  };
  const timer = setTimeout(go, Math.max(4000, text.length * 90 + 3000));
  if (!speak(text, go)) { clearTimeout(timer); fired = true; if (alive()) setTimeout(then, 0); }
}
