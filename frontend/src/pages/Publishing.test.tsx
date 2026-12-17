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

afterEach(() => {
  window.history.replaceState(null, "", "/");
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Publishing working versions", () => {
  const uploaded = {
    attempt_id: 21, title: "原始標題", tier: "Gold", captured_at: "2026-12-16T09:01:02+08:00",
    files: [
      { image_id: 1, name: "001_1.png", url: "/saved/1", modified: true },
      { image_id: null, name: "extra.png", url: "/saved/extra", modified: false },
    ],
    excluded: ["002_2.png"], post_url: "https://www.patreon.com/posts/123", archive_pending: true,
  };
  const working = {
    enabled: true, path: "E:/test/工作區", pending: ["003_3.png"],
    files: [{ image_id: 1, name: "001_1.png", url: "/working/1", modified: true }],
    captured: null, history: [uploaded],
  };

  function setup(status: string, { preCapture = false, reconstructed = false } = {}) {
    const batch = {
      ...state.batches[0], status, working_tier: "Silver",
      active_attempt_id: status === "publishing" ? 21 : null,
      upload: preCapture || reconstructed ? null : {
        attempt_id: 21, captured_at: "2026-12-16T09:01:02+08:00", confirmed: status === "published",
        archived: false, names: ["001_1.png", "extra.png"],
      },
    };
    let folder = status === "published" ? working : {
      ...working, captured: { ...uploaded, archive_pending: false, post_url: null }, history: [],
    };
    const writes: unknown[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/publishing/state") return response({ ...state, folders_enabled: true, batches: [batch] });
      if (url === "/api/publishing/attempts") return response([]);
      if (url === "/api/publishing/batches/7/folder") {
        if (reconstructed) return response({
          ...working, archived: true, reconstructed: true, pending: [],
          history: [{ ...uploaded, attempt_id: 0, captured_at: null, reconstructed: true, archive_pending: false }],
        });
        return response(folder);
      }
      if (init?.method && init.method !== "GET") {
        const body = init.body && JSON.parse(String(init.body));
        writes.push({ url, method: init.method, body });
        if (url === "/api/publishing/batches/7/folder/retry") {
          folder = { ...working, pending: [], history: [{ ...uploaded, archive_pending: false }] };
          return response(folder);
        }
        if (init.method === "PATCH") Object.assign(batch, body);
        if (init.method === "PUT") batch.image_ids = body.image_ids;
        return response(batch);
      }
      return response({}, 404);
    }));
    render(<Publishing />);
    return writes;
  }

  it("opens saved history from Gallery and retries only local archival without touching the published post", async () => {
    window.history.replaceState(null, "", "/publishing#history-7");
    const writes = setup("published");
    expect(await screen.findByText("原始標題")).toBeInTheDocument();
    expect(screen.getByText(/擷取於 2026-12-16 09:01:02/)).toBeInTheDocument();
    expect(screen.getByText(/已發布 · 2 張/)).toBeInTheDocument();
    expect(screen.getByText("extra.png")).toBeInTheDocument();
    expect(screen.getByText(/002_2.png/)).toBeInTheDocument();
    expect(screen.getByText(/003_3.png/)).toBeInTheDocument();
    expect(screen.getByText(/封存未完成/)).toBeInTheDocument();
    expect(screen.getByText("E:/test/工作區")).toBeInTheDocument();
    expect(screen.getByText(/圖庫指派 · 3\/10 張/)).toBeInTheDocument();
    expect(screen.getByText(/工作資料夾 · 1 張/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "上傳版本 001_1.png" })).toHaveAttribute("src", "/saved/1");
    expect(screen.getByRole("img", { name: "工作版本 001_1.png" })).toHaveAttribute("src", "/working/1");
    expect(screen.queryByRole("button", { name: "標為就緒" })).not.toBeInTheDocument();
    expect(writes).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "重試本機同步" }));
    await waitFor(() => expect(screen.queryByText(/封存未完成/)).not.toBeInTheDocument());
    expect(writes).toEqual([{ url: "/api/publishing/batches/7/folder/retry", method: "POST" }]);
  });

  it("offers a return to draft only while a claimed folder is still awaiting capture", async () => {
    const writes = setup("publishing", { preCapture: true });
    expect(await screen.findByText(/尚未擷取/)).toBeInTheDocument();
    expect(writes).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "退回草稿" }));
    await waitFor(() => expect(writes).toEqual([{ url: "/api/publishing/batches/7/draft", method: "POST" }]));
  });

  it("reconciles the controls with a capture made after the batch list loaded", async () => {
    const writes = setup("publishing", { preCapture: true });
    await screen.findByText(/尚未擷取/);
    fireEvent.click(screen.getByRole("button", { name: "查看工作資料夾與上傳紀錄 #7" }));
    await screen.findByText("原始標題");
    expect(screen.queryByText(/尚未擷取/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "退回草稿" })).not.toBeInTheDocument();
    expect(screen.getByText(/已擷取的圖片仍可能發布/)).toBeInTheDocument();
    expect(writes).toEqual([]);
  });

  it("returns a confirmed non-publication to draft for separate authorization", async () => {
    const writes = setup("needs_check");
    fireEvent.click(await screen.findByRole("button", { name: "確認未發布，退回草稿" }));
    expect(screen.getByText(/須重新標為就緒/)).toBeInTheDocument();
    await waitFor(() => expect(writes).toEqual([{
      url: "/api/publishing/batches/7/resolve", method: "POST", body: { published: false, expected_attempt_id: 21 },
    }]));
  });

  it("labels reconstructed copies without inventing an upload time or offering the archive for editing", async () => {
    window.history.replaceState(null, "", "/publishing#history-7");
    setup("published", { reconstructed: true });
    expect(await screen.findByText(/由圖庫原圖重建/)).toBeInTheDocument();
    expect(screen.getByText(/封存資料夾 · 1 張/)).toBeInTheDocument();
    expect(screen.getByText(/重建版本 · 2 張/)).toBeInTheDocument();
    expect(screen.queryByText(/擷取於|嘗試 #0|修圖請保留檔名/)).not.toBeInTheDocument();
  });

  it("retries an unbatched folder error without queuing or publishing", async () => {
    const writes: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/publishing/state") return response({
        ...state, batches: [], pool: [1], folders_enabled: true, folder_error: writes.length ? null : "file_locked",
      });
      if (url === "/api/publishing/attempts") return response([]);
      if (init?.method === "POST") {
        writes.push(url);
        return response(null, 204);
      }
      return response({}, 404);
    }));
    render(<Publishing />);
    fireEvent.click(await screen.findByRole("button", { name: "重試全部本機同步" }));
    await waitFor(() => expect(screen.queryByText(/file_locked/)).not.toBeInTheDocument());
    expect(writes).toEqual(["/api/publishing/folder/retry"]);
  });

  it.each(["publishing", "needs_check", "published"])("edits %s work without requeueing or changing the captured version", async (status) => {
    const writes = setup(status);
    fireEvent.click(await screen.findByRole("button", { name: "查看工作資料夾與上傳紀錄 #7" }));
    expect(await screen.findByText("原始標題")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "退回草稿" })).not.toBeInTheDocument();
    expect(screen.getByText(/Silver/)).toBeInTheDocument();
    const name = screen.getByLabelText("批次 #7 名稱");
    fireEvent.change(name, { target: { value: "修改版" } });
    fireEvent.click(screen.getByRole("button", { name: "儲存名稱" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "儲存名稱" })).toBeDisabled());
    fireEvent.click(screen.getByRole("button", { name: "圖 #1 移出批次" }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "圖 #1 移出批次" })).not.toBeInTheDocument());
    expect(screen.getByLabelText("批次 #7 名稱")).toHaveValue("修改版");
    expect(screen.getByText("原始標題")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "上傳版本 001_1.png" })).toHaveAttribute("src", "/saved/1");
    expect(writes).toEqual([
      { url: "/api/publishing/batches/7", method: "PATCH", body: { name: "修改版" } },
      { url: "/api/publishing/batches/7/images", method: "PUT", body: {
        image_ids: [2, 3], expected_image_ids: [1, 2, 3], expected_sources: { 1: 7 },
      } },
    ]);
  });
});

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

it("shows the next ready batch without displaying or editing the legacy schedule", async () => {
  const ready = { ...state.batches[0], status: "ready", queue_position: 1, recovery_attempt_id: null };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/api/publishing/state") {
      return response({ ...state, batches: [ready], next_run: { ...state.next_run, batch_id: 7 } });
    }
    if (url === "/api/publishing/attempts") return response([]);
    return response({}, 404);
  }));
  render(<Publishing />);
  expect(await screen.findByText(/批次 #7/)).toBeInTheDocument();
  expect(screen.queryByText(/20:00/)).not.toBeInTheDocument();
  expect(screen.queryByDisplayValue("20:00")).not.toBeInTheDocument();
});

it("changing the image limit preserves a concurrent pause and tier update", async () => {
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
  const limit = await screen.findByRole("spinbutton", { name: "最多張數" });
  server.paused = true;
  server.default_tier = "New tier";
  fireEvent.change(limit, { target: { value: "11" } });
  fireEvent.click(screen.getByRole("button", { name: "儲存設定" }));
  await waitFor(() => expect(patches).toEqual([{ max_images: 11 }]));
  expect(server).toMatchObject({ paused: true, default_tier: "New tier" });
});
