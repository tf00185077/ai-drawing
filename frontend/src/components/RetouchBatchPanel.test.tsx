import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import Gallery from "../pages/Gallery";
import { FolderRetouch } from "./RetouchBatchPanel";

const settings = { ai: 85, long_edge: 4096, format: "png" };
const preset = { id: "publishing", name: "發佈版", settings, revision: 2, builtin: true };
const frozen = (source: string, image_id: number) => ({ image_id, expected_hash: source + image_id, pin_token: "pin" + image_id });

function backend() {
  const writes: { path: string; body: any }[] = [];
  const policy = { enabled: false, revision: 3, include_ready: false, inherit: false, preset_id: null, preset_revision: null };
  const folder = {
    policy, summary: { total: 25, ready: 9, pending: 16, failed: 0, blocked: 0, rerender: 16, ready_batches: 1 },
    items: [{ batch_id: 2, key: "key", name: "cover.png", pinned: true, status: "ready", url: "/saved.png" }],
  };
  let changed = false;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace("/api/retouch", "");
    const body = init?.body && JSON.parse(String(init.body));
    if (path === "/selection") return Response.json(body.image_ids.map((id: number) => frozen(body.source, id)));
    if (init?.method === "POST") writes.push({ path, body });
    if (path.startsWith("/api/gallery/?")) {
      const query = new URL(url, location.origin).searchParams;
      const ids = query.get("checked_ids")?.split(",").map(Number) || [];
      const id = Number(query.get("offset")) ? 1 : 42;
      return Response.json({
        items: [{ id, seed: null, image_url: "/test.png" }], total: 21, folders_enabled: true,
        matching_ids: ids.filter((item) => !changed || item !== 42),
      });
    }
    if (path === "/state") return Response.json({ presets: [preset], capabilities: { ai: true }, jobs: [] });
    if (path === "/controls") return Response.json({ controls: [], defaults: settings });
    if (path === "/runs") return Response.json({ run_id: "frozen", jobs: [] });
    if (path === "/folders" || path === "/folders/preview") return Response.json({ ...folder, policy: body || policy });
    throw new Error(url);
  }));
  return { writes, moveFile: () => { changed = true; } };
}

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

async function selectAcrossPages() {
  render(<Gallery />);
  fireEvent.click(await screen.findByLabelText("選取 #42"));
  fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
  fireEvent.click(await screen.findByLabelText("選取 #1"));
  fireEvent.click(screen.getByRole("button", { name: "修圖選取" }));
  const submit = await screen.findByRole("button", { name: "開始批次修圖" });
  await waitFor(() => expect(submit).toBeEnabled());
  return submit;
}

it("keeps cross-page order and defaults to save-only with no approval or publishing mutation", async () => {
  const { writes } = backend();
  fireEvent.click(await selectAcrossPages());
  await waitFor(() => expect(writes).toEqual([{
    path: "/runs", body: expect.objectContaining({
      image_ids: [42, 1], settings, pin: false, preview: false, source: "original", request_id: expect.any(String),
      selection: [frozen("original", 42), frozen("original", 1)],
    }),
  }]));
});

it("keeps the inspected working files and pin choices frozen from sample through batch submission", async () => {
  const { writes } = backend();
  const submit = await selectAcrossPages();
  fireEvent.change(screen.getByLabelText("批次來源"), { target: { value: "working" } });
  await waitFor(() => expect(submit).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "試算首張" }));
  await screen.findByText(/首張試算 ·/);
  fireEvent.click(screen.getByLabelText("指定主檔為發佈版本"));
  fireEvent.click(submit);
  await waitFor(() => expect(writes).toHaveLength(2));
  expect(writes[0].body).toMatchObject({ preview: true, pin: false, selection: [frozen("working", 42)] });
  expect(writes[1].body).toMatchObject({
    preview: false, pin: true, selection: [frozen("working", 42), frozen("working", 1)],
  });
  expect(vi.mocked(fetch).mock.calls.filter(([url]) => url === "/api/retouch/selection")).toHaveLength(2);
});

it("stops manual runs when the selection changed before submission", async () => {
  const { writes, moveFile } = backend();
  const submit = await selectAcrossPages();
  moveFile();
  fireEvent.click(submit);
  await screen.findByText(/選取範圍已變更/);
  expect(writes).toEqual([]);
});

it("previews shared policy changes before explicitly adopting ready batches", async () => {
  const { writes } = backend();
  render(<FolderRetouch />);
  fireEvent.click(await screen.findByLabelText("啟用自動修圖"));
  fireEvent.click(screen.getByLabelText("包含已就緒批次"));
  fireEvent.click(screen.getByRole("button", { name: "預覽變更" }));
  await screen.findByText(/需重新處理 16 張/);
  const body = {
    enabled: true, revision: 3, include_ready: true, inherit: false, preset_id: "publishing", preset_revision: 2,
  };
  expect(writes).toEqual([{ path: "/folders/preview", body }]);
  fireEvent.click(screen.getByRole("button", { name: "確認套用" }));
  await waitFor(() => expect(writes[1]).toEqual({ path: "/folders", body }));
});

it("retains the order and lock on a ready cover while retrying only a failed edited file", async () => {
  const writes: unknown[] = [];
  const folder = {
    policy: { enabled: true, preset_id: preset.id, preset_revision: 2, revision: 5, inherit: true, include_ready: false },
    summary: { total: 2, ready: 1, pending: 0, failed: 1, blocked: 0, rerender: 0, ready_batches: 1 },
    items: [
      { batch_id: 4, key: "lock", name: "cover.png", delivery_name: "cover.png", pinned: true, status: "ready", url: "/delivery/1" },
      { batch_id: 4, key: "edit", name: "page.jpg", delivery_name: "page.webp", modified: true, status: "failed", reason: "缺少素材" },
    ],
  };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/retouch/folders?batch_id=4") return Response.json(folder);
    if (url === "/api/retouch/state") return Response.json({ presets: [preset] });
    writes.push([url, JSON.parse(String(init?.body))]);
    return Response.json({ ok: true });
  }));
  render(<FolderRetouch batchId={4} />);
  expect(await screen.findByRole("img", { name: "預計上傳 cover.png" })).toHaveAttribute("src", "/delivery/1");
  expect(screen.getByText("封面 ·").closest("li")).toHaveTextContent("手動鎖定");
  expect(screen.getByText("缺少素材").closest("li")).toHaveTextContent("外部修改");
  fireEvent.click(screen.getByRole("button", { name: "重試修圖" }));
  await screen.findByText(/已更新檔案選擇/);
  expect(writes).toEqual([["/api/retouch/folders/action", { key: "edit", action: "retry" }]]);
});

it("promotes the next cover after a failed repair, flags empty batches and retries only the selected skip", async () => {
  const writes: unknown[] = [];
  const skipped = { batch_id: 4, key: "missing", name: "first.png", status: "skipped", reason: "重修失敗" };
  const folder = {
    policy: { enabled: true, preset_id: preset.id, preset_revision: 2, revision: 5, inherit: false, include_ready: false },
    summary: { total: 4, ready: 2, pending: 0, failed: 0, blocked: 0, skipped: 2 },
    items: [
      skipped,
      { batch_id: 4, key: "next", name: "second.png", status: "ready", url: "/delivery/2" },
      { batch_id: 4, key: "last", name: "third.png", status: "ready", url: "/delivery/3" },
      { ...skipped, batch_id: 7, key: "only", name: "only.png" },
    ],
  };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/retouch/folders") return Response.json(folder);
    if (url === "/api/retouch/state") return Response.json({ presets: [preset] });
    writes.push([url, JSON.parse(String(init?.body))]);
    return Response.json({ ok: true });
  }));
  render(<FolderRetouch />);
  expect((await screen.findByText("封面 ·")).closest("li")).toHaveTextContent("1. 封面 · second.png");
  expect(screen.getByText("third.png").closest("li")).toHaveTextContent("2. third.png");
  expect(screen.getByText(/批次 #4 · 預計上傳順序/)).toHaveTextContent("2 張");
  expect(screen.getByText(/全部略過，無法發佈/)).toBeVisible();
  const first = screen.getByText("first.png").closest("li")!;
  expect(first).toHaveTextContent("重修失敗");
  fireEvent.click(within(first).getByRole("button", { name: "重試修圖" }));
  await screen.findByText(/已更新檔案選擇/);
  expect(writes).toEqual([["/api/retouch/folders/action", { key: "missing", action: "retry" }]]);
});

it("recovers a partially completed run and retries failures without resubmitting the selection", async () => {
  const done = { run_id: "batch", id: "a", image_id: 2, status: "completed", created_at: "2026-12-18T10:15", settings, url: "/done" };
  const failed = { ...done, id: "b", image_id: 3, url: null, status: "failed", error: "磁碟空間不足" };
  const writes: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") writes.push(url);
    if (url.startsWith("/api/gallery/")) return Response.json({ items: [], total: 0 });
    if (url === "/api/retouch/state") return Response.json({ presets: [preset], capabilities: {}, jobs: [failed, done] });
    if (url === "/api/retouch/controls") return Response.json({ controls: [], defaults: settings });
    if (url.endsWith("/retry")) return Response.json({ jobs: [done, { ...failed, status: "queued", error: null }] });
    return Response.json({ jobs: [done, failed] });
  }));
  render(<Gallery />);
  fireEvent.click(await screen.findByRole("button", { name: "修圖進度" }));
  await screen.findByText("磁碟空間不足");
  fireEvent.click(screen.getByRole("button", { name: "只重試失敗項目" }));
  await screen.findByText("排隊中");
  expect(screen.getByRole("link", { name: "匯出" })).toHaveAttribute("href", "/done");
  expect(writes).toEqual(["/api/retouch/runs/batch/retry"]);
});
