import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import RetouchEditor from "./RetouchEditor";

const defaults = { brightness: 100, ai: 0, long_edge: 4096, format: "png" };
const controls = [{ key: "brightness", type: "range", label: "亮度", min: 0, max: 200, group: "色彩" }];
const version = {
  image_id: 42, id: "full", run_id: "manual", status: "completed", settings: defaults, preview: false,
  url: "/full.png", created_at: "2026-12-18T08:00:00", source: "original", width: 2803, height: 4096,
};
const draft = { revision: 7, settings: { ...defaults, brightness: 108 }, source: "working" };
const state = {
  presets: [], jobs: [version], draft, capabilities: {}, source_url: "/orig.png", working_url: "/work.png",
  pinned_id: null, approved: true,
};

function editor(write: (path: string, body: any) => Response | Promise<Response>, initial: unknown = state, onClose = () => {}) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") return write(url, JSON.parse(String(init.body)));
    if (url === "/api/retouch/controls") return Response.json({ controls, defaults });
    if (url === "/api/retouch/state?image_id=42") return Response.json(initial);
    throw new Error(url);
  }));
  render(<RetouchEditor imageId={42} approved onClose={onClose} />);
}

afterEach(() => vi.unstubAllGlobals());

it("resumes the working draft and coalesces slider edits into an undoable revision without saving a version", async () => {
  const writes = vi.fn((_url, body) => Response.json({ ...body, revision: 8 }));
  editor(writes);
  const slider = await screen.findByLabelText("亮度");
  expect(slider).toHaveValue("108");
  expect(screen.getByLabelText("修圖來源")).toHaveValue("working");
  fireEvent.change(slider, { target: { value: "112" } });
  fireEvent.change(slider, { target: { value: "120" } });
  fireEvent.click(screen.getByRole("button", { name: "復原" }));
  expect(slider).toHaveValue("108");
  fireEvent.click(screen.getByRole("button", { name: "重做" }));
  expect(slider).toHaveValue("120");
  await waitFor(() => expect(writes).toHaveBeenCalledWith("/api/retouch/drafts/42", {
    revision: 7, settings: { ...defaults, brightness: 120 }, source: "working",
  }));
  expect(writes).toHaveBeenCalledTimes(1);
});

it("keeps local settings on a draft conflict until the owner reloads", async () => {
  editor(() => Response.json({ detail: "draft_conflict" }, { status: 409 }));
  const slider = await screen.findByLabelText("亮度");
  fireEvent.change(slider, { target: { value: "92" } });
  fireEvent.click(screen.getByRole("button", { name: "儲存草稿" }));
  await screen.findByText(/draft_conflict/);
  expect(slider).toHaveValue("92");
  fireEvent.click(screen.getByRole("button", { name: "重載草稿" }));
  expect(await screen.findByLabelText("亮度")).toHaveValue("108");
});

it("discards a crop returned after another edit and never offers its bytes for publishing", async () => {
  let resolve: (res: Response) => void;
  const delayed = new Promise<Response>((done) => { resolve = done; });
  const writes = vi.fn((path, body) => path.endsWith("/runs") ? delayed : Response.json({ ...body, revision: 8 }));
  editor(writes);
  const slider = await screen.findByLabelText("亮度");
  fireEvent.click(screen.getByRole("button", { name: "局部試算" }));
  await waitFor(() => expect(writes).toHaveBeenCalledWith("/api/retouch/runs", expect.objectContaining({
    image_ids: [42], source: "working", preview: true, pin: false, crop: expect.any(Object),
  })));
  fireEvent.change(slider, { target: { value: "92" } });
  resolve(Response.json({ run_id: "test", jobs: [{ ...version, id: "crop", preview: true, url: "/crop.png" }] }));
  await waitFor(() => expect(screen.getByRole("button", { name: "局部試算" })).toBeEnabled());
  expect(document.querySelector('[src="/crop.png"], [href="/crop.png"]')).toBeNull();
  expect(writes.mock.calls.filter(([path]) => path.endsWith("/pin"))).toHaveLength(0);
});

it("keeps original source and draft separate from export, pin and follow-automatic actions", async () => {
  const writes = vi.fn((_url, body) => Response.json({ pinned_id: body.job_id }));
  editor(writes);
  const link = await screen.findByRole("link", { name: "匯出" });
  expect(link).toHaveAttribute("href", "/full.png");
  expect(link).toHaveAttribute("download");
  fireEvent.click(screen.getByRole("button", { name: "用於發佈" }));
  expect(writes).toHaveBeenCalledWith("/api/retouch/images/42/pin", { job_id: "full" });
  fireEvent.click(await screen.findByRole("button", { name: "跟隨自動預設" }));
  expect(writes).toHaveBeenLastCalledWith("/api/retouch/images/42/pin", { job_id: null });
  await screen.findByText(/已取消鎖定/);
  expect(screen.getByLabelText("修圖來源")).toHaveValue("working");
});

it("flushes an undo on close even if the preceding draft revision was still saving", async () => {
  let resolve: (response: Response) => void;
  const first = new Promise<Response>((done) => { resolve = done; });
  const onClose = vi.fn();
  const writes = vi.fn((_url, body) => body.revision === 7 ? first : Response.json({ ...body, revision: 9 }));
  editor(writes, state, onClose);
  fireEvent.change(await screen.findByLabelText("亮度"), { target: { value: "94" } });
  fireEvent.click(screen.getByRole("button", { name: "儲存草稿" }));
  fireEvent.click(screen.getByRole("button", { name: "復原" }));
  fireEvent.click(screen.getByRole("button", { name: "關閉修圖" }));
  expect(onClose).not.toHaveBeenCalled();
  resolve(Response.json({ revision: 8 }));
  await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
  expect(writes).toHaveBeenLastCalledWith("/api/retouch/drafts/42", { ...draft, revision: 8 });
});

it("keeps painted masks image-specific and creates a portable copy after removal", async () => {
  const writes = vi.fn((_url, body) => Response.json({ ...body, id: "copy", revision: 1 }));
  editor(writes, { ...state, draft: { ...draft, settings: { ...draft.settings, mask_id: "mask" } } });
  fireEvent.change(await screen.findByLabelText("預設名稱"), { target: { value: "室外" } });
  const button = screen.getByRole("button", { name: "儲存預設" });
  expect(button).toBeDisabled();
  fireEvent.click(screen.getByText("遮罩與本機素材"));
  fireEvent.click(screen.getByRole("button", { name: "移除黑白遮罩" }));
  fireEvent.click(button);
  await screen.findByText(/已儲存「室外」v1/);
  expect(writes).toHaveBeenCalledWith("/api/retouch/presets", { name: "室外", settings: draft.settings });
});

it("reuses an unanswered render request and never treats a completed preview as a source", async () => {
  const writes = vi.fn()
    .mockRejectedValueOnce(new Error("connection lost"))
    .mockResolvedValueOnce(Response.json({ run_id: "manual", jobs: [version] }));
  editor(writes, { ...state, jobs: [{ ...version, preview: true }] });
  const save = await screen.findByRole("button", { name: "儲存版本" });
  expect(screen.queryByRole("link", { name: "匯出" })).not.toBeInTheDocument();
  fireEvent.click(save);
  await screen.findByText(/connection lost/);
  fireEvent.click(save);
  await screen.findByRole("link", { name: "匯出" });
  expect(writes.mock.calls[1]).toEqual(writes.mock.calls[0]);
  expect(writes.mock.calls[0][1]).toMatchObject({ source: "working", pin: false, preview: false });
});

it("blocks an externally replaced working draft until the owner accepts the current source", async () => {
  const writes = vi.fn((_url, body) => Response.json({ ...body, revision: 8 }));
  editor(writes, { ...state, draft: { ...draft, expected_hash: "prior" }, working_hash: "new" });
  await screen.findByText(/草稿來源已變更/);
  expect(screen.getByRole("button", { name: "儲存版本" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "局部試算" })).toBeDisabled();
  expect(writes).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "使用目前來源" }));
  fireEvent.click(screen.getByRole("button", { name: "儲存草稿" }));
  await screen.findByText("已儲存草稿 v8");
  expect(writes).toHaveBeenCalledWith("/api/retouch/drafts/42", { ...draft, expected_hash: "new" });
});

it("binds a preview and subsequent manual choice to the inspected file and approval", async () => {
  const writes = vi.fn((path, body) => Response.json(path.endsWith("/pin")
    ? { pinned_id: body.job_id, pin_token: "after" }
    : { run_id: "s", jobs: [{ ...version, id: "test", preview: true }] }));
  editor(writes, { ...state, working_hash: "viewed", pin_token: "before" });
  fireEvent.click(await screen.findByRole("button", { name: "局部試算" }));
  await screen.findByAltText("局部試算結果");
  expect(writes).toHaveBeenCalledWith("/api/retouch/runs", expect.objectContaining({ expected_hash: "viewed", preview: true }));
  fireEvent.click(screen.getByRole("button", { name: "用於發佈" }));
  fireEvent.click(await screen.findByRole("button", { name: "跟隨自動預設" }));
  await screen.findByText(/已取消鎖定/);
  expect(writes).toHaveBeenCalledWith("/api/retouch/images/42/pin", { job_id: "full", pin_token: "before" });
  expect(writes).toHaveBeenLastCalledWith("/api/retouch/images/42/pin", { job_id: null, pin_token: "after" });
});

it("resumes an immutable prior version without comparing its hash to the current working file", async () => {
  const writes = vi.fn((_path, body) => Response.json({ run_id: "next", jobs: [{ ...version, id: "new", run_id: "next" }] }));
  editor(writes, {
    ...state, draft: { ...draft, source: version.id, expected_hash: "prior-version" }, working_hash: "different",
  });
  expect(await screen.findByLabelText("修圖來源")).toHaveValue(version.id);
  expect(screen.queryByText(/草稿來源已變更/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "儲存版本" }));
  await screen.findByText(/已送出完整版本/);
  expect(writes.mock.calls[0][1].source).toBe(version.id);
  expect(writes.mock.calls[0][1]).not.toHaveProperty("expected_hash");
});

it.each([
  ["working", "working", "replaced", false],
  ["working", "original", "other", false],
  ["working", "working", "current", true],
  [version.id, version.id, "immutable", true],
] as const)("applies painted settings to %s from %s only with matching source %s", async (source, prior, hash, matches) => {
  const writes = vi.fn((_url, body) => Response.json({ ...body, revision: 8 }));
  const settings = { ...defaults, mask_id: "paint", mask_as_subject: true };
  const previous = { ...version, id: "previous", source: prior, source_hash: hash, settings };
  editor(writes, { ...state, draft: { ...draft, source }, working_hash: "current", jobs: [previous, version] });
  fireEvent.click((await screen.findAllByRole("button", { name: "套用參數" }))[0]);
  fireEvent.click(screen.getByRole("button", { name: "儲存草稿" }));
  await screen.findByText("已儲存草稿 v8");
  expect(writes.mock.calls[0][1].settings).toEqual(matches ? settings : defaults);
  if (!matches) expect(screen.getByText(/已移除.*遮罩/)).toBeVisible();
});

it("uses an editable automatic mask as the subject until removed", async () => {
  const writes = vi.fn((path, body) => path.endsWith("/mask") ? Response.json({ id: "subject" })
    : Response.json({ run_id: "test", jobs: [{ ...version, preview: true }] }));
  editor(writes, { ...state, working_hash: "seen", capabilities: { segment: true } });
  fireEvent.click(await screen.findByText("遮罩與本機素材"));
  fireEvent.click(screen.getByRole("button", { name: "自動建立主體遮罩" }));
  const remove = await screen.findByRole("button", { name: "移除黑白遮罩" });
  expect(writes).toHaveBeenCalledWith("/api/retouch/images/42/mask", { source: "working", expected_hash: "seen" });
  const preview = screen.getByRole("button", { name: "局部試算" });
  fireEvent.click(preview);
  await screen.findByAltText("局部試算結果");
  expect(writes.mock.calls[1][1].settings).toMatchObject({ mask_id: "subject", mask_as_subject: true });
  fireEvent.click(remove);
  fireEvent.click(preview);
  await screen.findByAltText("局部試算結果");
  expect(writes.mock.calls[2][1].settings.mask_as_subject).toBe(false);
  expect(writes.mock.calls[2][1].settings.mask_id).toBeUndefined();
});
