import { describe, expect, it, vi } from "vitest";
import { releaseFetch } from "./release";

const id = "a".repeat(40);
const status = (epoch: string) => new Response(JSON.stringify({ commit: id, loaded_commit: id, epoch, loaded_epoch: epoch }));

describe("production Workbench", () => {
  it("reports the matching build once and keeps status reads read-only", async () => {
    const prove = vi.fn();
    for (const build of ["b".repeat(40), id]) {
      const send = vi.fn().mockResolvedValueOnce(status("first")).mockResolvedValueOnce(status("first"));
      await releaseFetch(build, send, vi.fn(), prove)("/api/system/release");
    }
    expect(prove).toHaveBeenCalledOnce();
    expect(prove).toHaveBeenCalledWith(id, "first");
  });

  it("keeps the first activation even after an identical build is reopened", async () => {
    const stale = vi.fn();
    const send = vi.fn()
      .mockResolvedValueOnce(status("first"))
      .mockResolvedValueOnce(status("second"));
    const managed = releaseFetch(id, send, stale);
    await managed("/api/system/release");
    const response = await managed("/api/recipes", { method: "POST", body: "{}" });
    expect(response.status).toBe(409);
    expect(send).toHaveBeenCalledTimes(2);
    expect(stale).toHaveBeenCalledOnce();
  });

  it("tags same-origin uploads and never resends rejected writes or leaks headers", async () => {
    const stale = vi.fn();
    const send = vi.fn()
      .mockResolvedValueOnce(status("one"))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: { code: "release_stale" } }), { status: 409 }))
      .mockResolvedValueOnce(new Response());
    const managed = releaseFetch(id, send, stale);
    const body = new FormData();
    body.set("caption", "keep");
    await managed("/api/lora-docs/upload", { method: "POST", body });
    expect(stale).toHaveBeenCalledOnce();
    const options = send.mock.calls[1][1];
    expect(options.body).toBe(body);
    expect(options.headers.get("X-AI-Drawing-Commit")).toBe(id);
    expect(options.headers.get("X-AI-Drawing-Epoch")).toBe("one");
    expect(options.headers.get("Content-Type")).toBeNull();
    await managed("https://example.com/api/log", { method: "POST" });
    expect(send.mock.calls[2][1]).toEqual({ method: "POST" });
    expect(send).toHaveBeenCalledTimes(3);
  });
});
