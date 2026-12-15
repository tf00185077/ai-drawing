import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import SeriesPanel from "./SeriesPanel";
import { series, SeriesError, type Preview, type PreviewRequest, type Run } from "./seriesApi";
import { initialSettings, makeSelection } from "./SeriesSettings";

const catalog = {
  initialized: true, total: 30, labels: { a: ["坐", "站", "走"], b: ["全身"], c: ["白衣", "藍衣"], d: ["無"] },
};
const entries = catalog.labels.a.map((a, i) => ({
  id: i + 10, revision: 1, a, b: "全身", c: "白衣", d: "無", e: a + ", white shirt",
  source_row: i + 2, deleted: false,
}));
const style = { schema_version: 1, kind: "image", id: "example", title: "範例", archived: false, revision: 4 } as const;
const panelProps = {
  active: true, resources: [], recipes: [style, { ...style, id: "shared", shared_style: true }],
  dirty: false, draftVersion: 1, onRefresh: vi.fn(),
};

function preview(input: PreviewRequest): Preview {
  return {
    ...input, revision: 4, etag: "v4", digest: "example", matching: 30, issues: [],
    items: entries.map(item => ({ ...item, positive_prompt: input.subject + ", " + item.e })),
    negative_prompt: "blurry", template: "anima",
    resource_selection: { checkpoint_id: 1, loras: [], apply_trigger_words: false, apply_recommended_parameters: false },
    sampling: { width: 512, height: 768, cfg: 4, steps: 20, denoise: 1, sampler_name: "euler", scheduler: "simple", seed_policy: "fixed", seed: "9223372036854775807" },
  };
}

function prepare() {
  vi.spyOn(series, "catalog").mockResolvedValue(catalog);
  return vi.spyOn(series, "preview").mockImplementation(async input => preview(input));
}

async function enterSubject(subject = "Sam") {
  fireEvent.change(await screen.findByLabelText("已儲存風格"), { target: { value: style.id } });
  fireEvent.change(screen.getByLabelText("角色提示詞"), { target: { value: subject } });
}

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.restoreAllMocks();
});

it("keeps staged rows unavailable until the user confirms the import", async () => {
  vi.spyOn(series, "catalog").mockResolvedValueOnce({ ...catalog, initialized: false }).mockResolvedValue(catalog);
  vi.spyOn(series, "stage").mockResolvedValue({ id: "stage", rows: 31, accepted: 30, issues: { missing_result: [12] } });
  const activate = vi.spyOn(series, "activate").mockResolvedValue({});
  render(<SeriesPanel {...panelProps} />);
  fireEvent.change(await screen.findByLabelText("選擇 Excel 檔案"), { target: { files: [new File([], "data.xlsx")] } });
  expect(await screen.findByText("來源列 12")).toBeInTheDocument();
  expect(screen.queryByText("建立系列")).not.toBeInTheDocument();
  expect(activate).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("確認匯入並啟用"));
  await screen.findByText("建立系列");
  expect(screen.queryByLabelText("選擇 Excel 檔案")).not.toBeInTheDocument();
});

it("requires explicit use of the saved revision and retains the other axis when changing an action", async () => {
  const requests = prepare();
  render(<SeriesPanel {...panelProps} dirty />);
  await enterSubject();
  fireEvent.change(screen.getByLabelText("固定服裝"), { target: { value: "白衣" } });
  fireEvent.click(within(screen.getByRole("group", { name: "動作（A）" })).getByText("固定"));
  expect(await screen.findByText("生成 3 張")).toBeDisabled();
  expect(requests.mock.calls[0][0]).toMatchObject({
    recipe_id: "example", subject: "Sam", selection: { count: 3, action_mode: "fixed", outfit_mode: "fixed", outfits: ["白衣"] },
  });
  expect(screen.getByText(/固定種子 9223372036854775807/)).toBeVisible();
  fireEvent.click(screen.getByLabelText(/保留未儲存的草稿/));
  expect(screen.getByText("生成 3 張")).toBeEnabled();
});

it("ignores a late preview after the user changes the subject", async () => {
  let release: (value: Preview) => void;
  const requests = prepare().mockImplementationOnce(() => new Promise(resolve => { release = resolve; }));
  render(<SeriesPanel {...panelProps} />);
  await enterSubject("Alex");
  await waitFor(() => expect(requests).toHaveBeenCalledOnce());
  fireEvent.change(screen.getByLabelText("角色提示詞"), { target: { value: "Sam" } });
  await screen.findByText("Sam, 坐, white shirt");
  await act(async () => release(preview(requests.mock.calls[0][0])));
  expect(screen.getByText("Sam, 坐, white shirt")).toBeVisible();
  expect(screen.queryByText("Alex, 坐, white shirt")).not.toBeInTheDocument();
});

it("keeps the locked position on resample and blocks generation for a short draw", async () => {
  const requests = prepare();
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.click((await screen.findAllByText("鎖定"))[1]);
  requests.mockImplementationOnce(async input => {
    const result = preview(input);
    return { ...result, items: result.items.slice(0, 2), issues: ["不足三張"] };
  });
  fireEvent.click(screen.getByText("重新抽選"));
  await screen.findByText("已選 2 / 3 張");
  expect(requests.mock.calls[1][0].selection.locked).toEqual({ 1: 11 });
  expect(screen.getByText("生成 3 張")).toBeDisabled();
  expect(screen.getByText("減為 2 張後重抽")).toBeVisible();
  fireEvent.click(screen.getByText("重新抽選"));
  await screen.findByText("已選 3 / 3 張");
  expect(requests.mock.calls[2][0].selection.locked).toEqual({ 1: 11 });
});

it("retains the original Generate key and frozen preview across a lost reply and remount", async () => {
  prepare();
  const start = vi.spyOn(series, "start").mockRejectedValue(new Error("connection closed"));
  const first = render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.click(await screen.findByText("生成 3 張"));
  await screen.findByText("重試上次送出");
  first.unmount();
  render(<SeriesPanel {...panelProps} />);
  fireEvent.click(await screen.findByText("重試上次送出"));
  await screen.findByText("重試上次送出");
  expect(start.mock.calls[1][0]).toEqual(start.mock.calls[0][0]);
  expect(start.mock.calls[1][0].preview.items.map(item => item.id)).toEqual([10, 11, 12]);
});

it("refreshes a stale preview and waits for a second Generate click", async () => {
  const requests = prepare();
  const start = vi.spyOn(series, "start").mockRejectedValue(new SeriesError("已更新", 409, "series_preview_stale"));
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.click(await screen.findByText("生成 3 張"));
  await screen.findByText("已更新");
  expect(await screen.findByText("生成 3 張")).toBeEnabled();
  expect(requests).toHaveBeenCalledTimes(2);
  expect(start).toHaveBeenCalledOnce();
});

it("counts only the explicit ordered entries or inclusive row range and rejects a 26th row", () => {
  const settings = { ...initialSettings(), actions: ["坐"], from: "5", to: "29" };
  expect(makeSelection(settings, "chosen", [25, 3])).toMatchObject({ entry_ids: [25, 3], count: 2, actions: ["坐"] });
  expect(makeSelection(settings, "range", [])).toMatchObject({ row_start: 5, row_end: 29, count: 25 });
  expect(makeSelection({ ...settings, to: "30" }, "range", [])).toMatch(/25/);
});

it("offers an empty prompt with the selected labels when no combination matches", async () => {
  prepare().mockImplementation(async input => ({ ...preview(input), matching: 0, items: [], issues: ["沒有符合項目"] }));
  vi.spyOn(series, "entries").mockResolvedValue({ items: [], total: 0 });
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.change(screen.getByLabelText("固定服裝"), { target: { value: "藍衣" } });
  fireEvent.click(await screen.findByRole("button", { name: "新增組合" }));
  expect(screen.getByRole("combobox", { name: "服裝（C）" })).toHaveValue("藍衣");
  expect(screen.getByRole("textbox", { name: "完整組合提示詞（E）" })).toHaveValue("");
});

it("saves changed catalog labels with the original E text and the displayed revision", async () => {
  prepare();
  vi.spyOn(series, "entries").mockResolvedValue({ items: [entries[0]], total: 1 });
  const save = vi.spyOn(series, "save").mockResolvedValue({ ...entries[0], c: "藍衣", revision: 2 });
  render(<SeriesPanel {...panelProps} />);
  fireEvent.click(await screen.findByRole("button", { name: "組合清單" }));
  fireEvent.click(await screen.findByRole("button", { name: "編輯" }));
  fireEvent.change(screen.getByRole("combobox", { name: "服裝（C）" }), { target: { value: "藍衣" } });
  fireEvent.click(screen.getByRole("button", { name: "儲存組合" }));
  await screen.findByText(/已儲存 #10 · v2/);
  expect(save).toHaveBeenCalledWith(expect.objectContaining({ c: "藍衣", e: entries[0].e }), entries[0]);
});

it("lists uncertain results without offering a retry and links successful Gallery originals", async () => {
  prepare();
  const run: Run = {
    id: 1, recipe_id: style.id, subject: "Sam", status: "partial", total: 3, completed: 1,
    failed: 1, needs_review: 1, outstanding: 0, error: null, negative_prompt: "",
    items: entries.map((entry, position) => ({
      position, entry: { ...entry, positive_prompt: entry.e }, job_id: "job-" + position, seed: "99", error: null,
      status: position === 0 ? "completed" : position === 1 ? "needs_review" : "failed",
      image_id: null, artifact_id: position === 0 ? 42 : null, original_url: position === 0 ? "/gallery/original.png" : null,
    })),
  };
  vi.spyOn(series, "runs").mockResolvedValue({ items: [run] });
  vi.spyOn(series, "run").mockResolvedValue(run);
  render(<SeriesPanel {...panelProps} />);
  fireEvent.click(await screen.findByRole("button", { name: "生成紀錄" }));
  expect(await screen.findByRole("link", { name: /查看 Gallery 原圖/ })).toHaveAttribute("href", "/gallery/original.png");
  expect(screen.getByText(/第 2 張 · 組合 #11/)).toBeVisible();
  expect(screen.getByText("重試第 3 張")).toBeVisible();
  expect(screen.queryByText("重試第 2 張")).not.toBeInTheDocument();
});
