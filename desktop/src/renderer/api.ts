/** REST client for the PrepPilot backend. The bearer token is the backend APP_SECRET. */

export type Brief = {
  id: number; created_at: string; company: string; role: string; kind: string;
  seconds_used: number; has_summary: boolean;
};
export type Detail = Brief & {
  summary: string; job_description: string;
  turns: { speaker: string; text: string }[];
  answers: { question: string; type: string; text: string }[];
};
export type MockScore = { structure: number; relevance: number; clarity: number; tips: string[] };
export type DivePoint = {
  point: string; why_asked: string; followups: string[]; concepts: string[]; missing: string[];
};
export type Billing = { free_sessions_left: number; balance_minutes: number };

/** ws://host:port -> http://host:port (and wss -> https). */
export function httpBase(wsUrl: string): string {
  return wsUrl.replace(/^ws(s?):\/\//, "http$1://").replace(/\/+$/, "");
}

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

export class Api {
  private readonly base: string;
  constructor(wsUrl: string, private readonly token: string) {
    this.base = httpBase(wsUrl);
  }

  private async req<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${this.token}`);
    if (typeof init.body === "string") headers.set("Content-Type", "application/json");
    const res = await fetch(this.base + path, { ...init, headers });
    if (!res.ok) {
      let detail = res.statusText;
      try {
        detail = ((await res.json()) as { detail?: string }).detail ?? detail;
      } catch {
        /* non-JSON error body */
      }
      throw new ApiError(res.status, detail);
    }
    return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
  }

  createSession(body: { company: string; role: string; kind: string; job_description: string }) {
    return this.req<Brief>("/sessions", { method: "POST", body: JSON.stringify(body) });
  }
  listSessions() { return this.req<Brief[]>("/sessions"); }
  getSession(id: number) { return this.req<Detail>(`/sessions/${id}`); }
  deleteSession(id: number) { return this.req<void>(`/sessions/${id}`, { method: "DELETE" }); }
  summarise(id: number) { return this.req<{ summary: string }>(`/sessions/${id}/summary`, { method: "POST" }); }
  billing() { return this.req<Billing>("/billing/status"); }

  uploadResume(file: File) {
    const form = new FormData();
    form.append("file", file);
    form.append("kind", "resume");
    return this.req<{ id: number; filename: string; chars: number }>("/documents", { method: "POST", body: form });
  }

  deepDive(maxPoints = 10) {
    return this.req<{ points: DivePoint[] }>("/resume/deep-dive", { method: "POST", body: JSON.stringify({ max_points: maxPoints }) });
  }
  saveNotes(title: string, text: string) {
    return this.req<{ id: number; chars: number }>("/documents/text", { method: "POST", body: JSON.stringify({ title, kind: "facts", text }) });
  }

  mockQuestion(body: { role: string; company: string; job_description: string; kind: string; difficulty: string; previous: string[] }) {
    return this.req<{ question: string }>("/mock/question", { method: "POST", body: JSON.stringify(body) });
  }
  mockScore(body: { question: string; answer: string; role: string }) {
    return this.req<MockScore>("/mock/score", { method: "POST", body: JSON.stringify(body) });
  }
  visionAnswer(imageB64: string, language: string) {
    return this.req<{ text: string }>("/vision/answer", {
      method: "POST", body: JSON.stringify({ image_b64: imageB64, media_type: "image/png", language }),
    });
  }
}
