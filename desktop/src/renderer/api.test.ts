import { afterEach, describe, expect, it, vi } from "vitest";
import { Api, ApiError, httpBase } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("httpBase", () => {
  it("maps ws schemes to http and trims slashes", () => {
    expect(httpBase("ws://localhost:8787")).toBe("http://localhost:8787");
    expect(httpBase("wss://api.example.com/")).toBe("https://api.example.com");
  });
});

describe("Api", () => {
  it("sends the bearer token and JSON body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 1 }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    await new Api("ws://localhost:8787", "tok").createSession({ company: "A", role: "B", kind: "interview", job_description: "" });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://localhost:8787/sessions");
    const h = new Headers(init.headers);
    expect(h.get("Authorization")).toBe("Bearer tok");
    expect(h.get("Content-Type")).toBe("application/json");
  });

  it("surfaces backend error detail as ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "invalid or missing token" }), { status: 401 })));
    await expect(new Api("ws://x", "bad").listSessions()).rejects.toMatchObject({ status: 401, message: "invalid or missing token" });
    expect(ApiError).toBeDefined();
  });

  it("handles 204 responses", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(new Api("ws://x", "t").deleteSession(3)).resolves.toBeUndefined();
  });

  it("calls the résumé deep-dive and notes endpoints", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ points: [{ point: "P", why_asked: "", followups: [], concepts: [], missing: [] }] }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 4, chars: 10 }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    const api = new Api("ws://localhost:8787", "tok");
    expect((await api.deepDive(5)).points[0].point).toBe("P");
    await api.saveNotes("T", "text");
    const [u1, i1] = fetchMock.mock.calls[0] as [string, RequestInit];
    const [u2, i2] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(u1).toBe("http://localhost:8787/resume/deep-dive");
    expect(JSON.parse(i1.body as string)).toEqual({ max_points: 5 });
    expect(u2).toBe("http://localhost:8787/documents/text");
    expect(JSON.parse(i2.body as string)).toEqual({ title: "T", kind: "facts", text: "text" });
  });
});
