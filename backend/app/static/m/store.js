// localStorage with a safe fallback (private mode or blocked storage must not break the app).
const mem = new Map();

export function get(key, fallback = null) {
  try {
    const raw = localStorage.getItem(key);
    if (raw !== null) return JSON.parse(raw);
  } catch { /* fall through to memory */ }
  return mem.has(key) ? mem.get(key) : fallback;
}

export function set(key, value) {
  mem.set(key, value);
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch { /* storage unavailable: the in-memory copy still works for this session */ }
}

export const DEFAULT_PROFILE = { role: "", company: "", job_description: "", style: "spoken" };

export function profile() {
  return { ...DEFAULT_PROFILE, ...get("pp_profile", {}) };
}
