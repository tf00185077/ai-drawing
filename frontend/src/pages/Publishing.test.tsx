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
    { id: 7, name: "Hana", status: "needs_check", recovery_attempt_id: 21, queue_position: null, tier: "Basic", image_ids: [1, 2, 3], post_url: null, last_error_code: null },
  ],
  next_run: { time: "2026-12-11T20:00:00", batch_id: null },
};

afterEach(() => vi.restoreAllMocks());

describe("Publishing needs_check resolution", () => {
  it("resolving needs_check as published requires a post URL", async () => {
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/publishing/state") return response(state);
      if (url === "/api/publishing/attempts") return response([]);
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
      expected_attempt_id: 21,
      published: true,
      post_url: "https://www.patreon.com/posts/123",
    });
  });
});

it("moves a cross-batch drop in one destination update", async () => {
  const drafts = [
    { ...state.batches[0], status: "draft", image_ids: [1] },
    { ...state.batches[0], id: 8, name: "Miko", status: "draft", image_ids: [4] },
  ];
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/publishing/state") return response({ ...state, batches: drafts });
    if (url === "/api/publishing/attempts") return response([]);
    if (init?.method === "PUT") return response(drafts[1]);
    return response({}, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Publishing />);

  const remove = await screen.findByRole("button", { name: "圖 #4 移出批次" });
  const destination = remove.closest('[draggable="true"]')!;
  fireEvent.drop(destination, {
    dataTransfer: { getData: () => JSON.stringify({ imageId: 1, from: 7 }) },
  });

  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
    "/api/publishing/batches/8/images",
    expect.objectContaining({ method: "PUT", body: '{"image_ids":[1,4],"expected_image_ids":[4],"expected_sources":{"1":7}}' }),
  ));
  expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "PUT").map(([url]) => url))
    .toEqual(["/api/publishing/batches/8/images"]);
});

it("changing the scheduled time preserves a concurrent pause and tier update", async () => {
  const server = { ...state.settings };
  const patches: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/publishing/state") return response({ ...state, settings: { ...server } });
    if (url === "/api/publishing/attempts") return response([]);
    if (url === "/api/publishing/settings") {
      const patch = JSON.parse(String(init?.body));
      patches.push(patch);
      Object.assign(server, patch);
      return response(server);
    }
    return response({}, 404);
  }));
  render(<Publishing />);
  const time = await screen.findByDisplayValue("20:00");
  server.paused = true;
  server.default_tier = "New tier";
  fireEvent.change(time, { target: { value: "21:30" } });
  fireEvent.click(screen.getByRole("button", { name: "儲存設定" }));
  await waitFor(() => expect(patches).toEqual([{ publish_time: "21:30" }]));
  expect(server).toMatchObject({ paused: true, default_tier: "New tier" });
});
