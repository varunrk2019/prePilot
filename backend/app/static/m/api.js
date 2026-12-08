// REST client for the PrepPilot server. The page is served by that same server, so the address is
// always this page's own origin.
export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function describe(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return "Please check the values you entered.";
  return "The request failed.";
}

export class Api {
  constructor(base, token) {
    this.base = base.replace(/\/+$/, "");
    this.token = token;
  }

  async req(path, opts = {}) {
    const headers = new Headers(opts.headers || {});
    headers.set("Authorization", `Bearer ${this.token}`);
    if (typeof opts.body === "string") headers.set("Content-Type", "application/json");
    let res;
    try {
      res = await fetch(this.base + path, { ...opts, headers });
    } catch {
      throw new ApiError(0, "Cannot reach the server. Is it running on your Mac, and is the phone connected?");
    }
    if (!res.ok) {
      let detail = res.statusText;
      try {
        detail = (await res.json()).detail ?? detail;
      } catch { /* non-JSON error body */ }
      if (res.status === 401) {
        throw new ApiError(401, "Wrong token: copy APP_SECRET from the .env file on your Mac into Settings.");
      }
      throw new ApiError(res.status, describe(detail));
    }
    return res.status === 204 ? null : res.json();
  }

  json(path, method, body) {
    return this.req(path, { method, body: JSON.stringify(body) });
  }

  topics() { return this.req("/study/topics"); }
  questions(topic) { return this.req(`/study/questions?topic=${encodeURIComponent(topic)}`); }
  answer(body) { return this.json("/study/answer", "POST", body); }
  deepDive(n = 10) { return this.json("/resume/deep-dive", "POST", { max_points: n }); }
  saveNotes(title, text) { return this.json("/documents/text", "POST", { title, kind: "facts", text }); }
  docs() { return this.req("/documents"); }
  deleteDoc(id) { return this.req(`/documents/${id}`, { method: "DELETE" }); }
  mockFollowup(body) { return this.json("/mock/followup", "POST", body); }
  mockScore(body) { return this.json("/mock/score", "POST", body); }
  sessions() { return this.req("/sessions"); }
  session(id) { return this.req(`/sessions/${id}`); }
  deleteSession(id) { return this.req(`/sessions/${id}`, { method: "DELETE" }); }
  summarise(id) { return this.req(`/sessions/${id}/summary`, { method: "POST" }); }
  billing() { return this.req("/billing/status"); }

  uploadResume(file) {
    const form = new FormData();
    form.append("file", file);
    form.append("kind", "resume");
    return this.req("/documents", { method: "POST", body: form });
  }
}
