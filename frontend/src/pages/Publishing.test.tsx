import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Publishing from "./Publishing";

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
    text: async () => JSON.stringify(data),
  } as Response;
}

const state = {
  settings: { publish_time: "20:00", default_tier: "Basic", min_images: 3, max_images: 10, paused: false },
  pool: [],
  batches: [
    { id: 7, name: "Hana", status: "needs_check", queue_position: null, tier: "Basic", image_ids: [1, 2, 3], post_url: null, last_error_code: null },
  ],
  next_run: { time: "2026-12-11T20:00:00", batch_id: null },
};

afterEach(() => vi.restoreAllMocks());

describe("Publishing needs_check resolution", () => {
  it("resolving needs_check as published requires a post URL", async () => {
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/publishing/state") return response(state);
      if (url === "/api/publishing/notifications") return response([]);
      if (url === "/api/publishing/batches/7/resolve" && init?.method === "POST") {
        return response({ ...state.batches[0], status: "published" });
      }
      return response({}, 404);
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<Publishing />);

    fireEvent.click(await screen.findByRole("button", { name: "Published (enter URL)" }));
    const submit = screen.getByRole("button", { name: "確認已發佈" });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText("貼文網址"), { target: { value: "https://www.patreon.com/posts/123" } });
    expect(submit).toBeEnabled();
    fireEvent.click(submit);

    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => u === "/api/publishing/batches/7/resolve")).toBe(true),
    );
    const call = fetchMock.mock.calls.find(([u]) => u === "/api/publishing/batches/7/resolve") as [string, RequestInit];
    expect(call[1].method).toBe("POST");
    expect(JSON.parse(String(call[1].body))).toEqual({
      published: true,
      post_url: "https://www.patreon.com/posts/123",
    });
  });
});
