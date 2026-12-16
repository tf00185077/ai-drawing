import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import SeriesPanel from "./SeriesPanel";
import { series, SeriesError, type Preset, type Preview, type PreviewRequest, type Run } from "./seriesApi";
import { initialSettings, makeSelection } from "./SeriesSettings";

const catalog = {
  initialized: true, supports_variants: true, total: 30, labels: { a: ["坐", "站", "走"], b: ["全身"], c: ["白衣", "藍衣"], d: ["無"] },
};
const currentCatalog = { ...catalog, supports_cross_pairs: true, max_series_images: 200 };
const entries = catalog.labels.a.map((a, i) => ({
  id: i + 10, revision: 1, a, b: "全身", c: "白衣", d: "無", e: a + ", white shirt",
  source_row: i + 2, deleted: false,
}));
const style = { schema_version: 1, kind: "image", id: "example", title: "範例", archived: false, revision: 4 } as const;
const panelProps = {
  active: true, resources: [], forms: [], recipes: [style, { ...style, id: "shared", shared_style: true }],
  dirty: false, draftVersion: 1, onRefresh: vi.fn(),
};

function preview(input: PreviewRequest): Preview {
  const original = { width: 512, height: 768, cfg: 4, steps: 20, denoise: 1, sampler_name: "euler", scheduler: "simple", seed_policy: "fixed", seed: "9223372036854775807" } as const;
  return {
    ...input, revision: 4, etag: "v4", digest: "example", matching: 30, issues: [],
    items: input.selection
      ? entries.slice(0, input.selection.count).map(item => ({ ...item, positive_prompt: input.subject + ", " + item.e }))
      : [{ id: null, revision: null, source_row: null, a: "", b: "", c: "", d: "", e: "", positive_prompt: input.subject }],
    negative_prompt: "blurry", template: "anima",
    resource_selection: { checkpoint_id: 1, loras: [], apply_trigger_words: false, apply_recommended_parameters: false },
    original_sampling: input.overrides ? original : undefined,
    sampling: input.overrides ? { ...original, seed: null, ...input.overrides } : original,
  };
}

function prepare() {
  vi.spyOn(series, "catalog").mockResolvedValue(catalog);
  return vi.spyOn(series, "preview").mockImplementation(async input => preview(input));
}

const preset: Preset = {
  name: "日常", recipe_id: "shared", id: 7, revision: 2, discord_enabled: true, images_per_group: 2,
  selection: {
    action_mode: "open", outfit_mode: "fixed", actions: [], outfits: ["白衣"], b: "全身", d: "無",
    entry_ids: [12, 10], count: 2,
  },
};

function withPresets(items: Preset[] = []) {
  const requests = prepare();
  vi.mocked(series.catalog).mockResolvedValue({ ...currentCatalog, supports_presets: true });
  vi.spyOn(series, "presets").mockResolvedValue({ items });
  render(<SeriesPanel {...panelProps} recipes={[style, { ...style, id: "shared", shared_style: true, style_readiness: { ready: true } }]} />);
  return requests;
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

it("can save a subject-free preset and only opts a ready shared style into Discord explicitly", async () => {
  const previews = withPresets();
  const save = vi.spyOn(series, "savePreset").mockImplementation(async fields => ({ ...fields, id: 8, revision: 1 }));
  fireEvent.change(await screen.findByLabelText("已儲存風格"), { target: { value: style.id } });
  fireEvent.click(await screen.findByText("新增方案"));
  expect(screen.getByLabelText("在 Discord 使用")).toBeDisabled();
  fireEvent.change(screen.getByLabelText("已儲存風格"), { target: { value: "shared" } });
  expect(screen.getByLabelText("在 Discord 使用")).not.toBeChecked();
  fireEvent.click(screen.getByLabelText("在 Discord 使用"));
  fireEvent.change(screen.getByLabelText("方案名稱"), { target: { value: "  單人風格  " } });
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "200" } });
  expect(screen.getByText("儲存方案")).toBeDisabled();
  fireEvent.click(screen.getByText("僅風格＋角色"));
  fireEvent.click(screen.getByText("儲存方案"));
  await screen.findByText(/已儲存「單人風格」/);
  expect(save).toHaveBeenCalledWith({
    name: "單人風格", recipe_id: "shared", selection: null, images_per_group: 200, discord_enabled: true,
  }, undefined);
  expect(previews).not.toHaveBeenCalled();
});

it("saves automatic draw rules without the locked preview, subject or fixed seed", async () => {
  withPresets();
  const save = vi.spyOn(series, "savePreset").mockImplementation(async fields => ({ ...fields, id: 9, revision: 1 }));
  await enterSubject();
  fireEvent.change(screen.getByLabelText("固定服裝"), { target: { value: "白衣" } });
  fireEvent.click((await screen.findAllByText("鎖定"))[0]);
  fireEvent.click(screen.getByText("固定 Seed"));
  await screen.findByText("已鎖定");
  fireEvent.click(screen.getByText("新增方案"));
  fireEvent.change(screen.getByLabelText("方案名稱"), { target: { value: "白衣" } });
  fireEvent.click(screen.getByText("儲存方案"));
  await screen.findByText(/已儲存「白衣」/);
  expect(save).toHaveBeenCalledWith({
    name: "白衣", recipe_id: style.id, images_per_group: 1, discord_enabled: false,
    selection: { count: 3, action_mode: "vary", outfit_mode: "fixed", actions: [], outfits: ["白衣"] },
  }, undefined);
});

it("applies a preset's exact hand-picked order and filters while retaining only the current subject", async () => {
  const previews = withPresets([preset]);
  const save = vi.spyOn(series, "savePreset").mockResolvedValue({ ...preset, revision: 3, images_per_group: 3 });
  await enterSubject("Alex");
  fireEvent.click((await screen.findAllByText("鎖定"))[0]);
  fireEvent.click(screen.getByText("固定 Seed"));
  fireEvent.change(screen.getByLabelText("生成方案"), { target: { value: "7" } });
  expect(await screen.findByText("生成 4 張")).toBeEnabled();
  expect(previews.mock.lastCall[0]).toEqual({
    recipe_id: "shared", subject: "Alex", selection: { ...preset.selection, locked: {} },
    images_per_group: 2, overrides: { seed_policy: "random" },
  });
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "3" } });
  fireEvent.click(screen.getByText("管理方案"));
  fireEvent.click(screen.getByText("更新方案"));
  await screen.findByText(/已儲存「日常」/);
  expect(save).toHaveBeenCalledWith({
    name: preset.name, recipe_id: preset.recipe_id, selection: preset.selection,
    images_per_group: 3, discord_enabled: true,
  }, preset);
});

it("restores an inclusive row range and keeps it in the builder after a confirmed preset deletion", async () => {
  const byRow = { ...preset, selection: { ...preset.selection, entry_ids: [], row_start: 6, row_end: 7 } };
  const previews = withPresets([byRow]);
  const remove = vi.spyOn(series, "deletePreset").mockResolvedValue(undefined);
  await enterSubject();
  await screen.findByRole("option", { name: /日常/ });
  fireEvent.change(screen.getByLabelText("生成方案"), { target: { value: "7" } });
  await screen.findByText("生成 4 張");
  expect(previews.mock.lastCall[0].selection).toMatchObject({ row_start: 6, row_end: 7, count: 2 });
  fireEvent.click(screen.getByText("管理方案"));
  fireEvent.click(screen.getByText("刪除方案"));
  expect(remove).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("確認刪除"));
  await screen.findByText(/已刪除方案/);
  expect(remove).toHaveBeenCalledWith(byRow);
  expect(screen.getByLabelText("起始列")).toHaveValue(6);
  expect(screen.getByLabelText("結束列（含）")).toHaveValue(7);
  expect(screen.getByText("生成 4 張")).toBeEnabled();
});

it("keeps staged rows unavailable until the user confirms the import", async () => {
  vi.spyOn(series, "catalog").mockResolvedValueOnce({ ...catalog, initialized: false }).mockResolvedValue(catalog);
  vi.spyOn(series, "stage").mockResolvedValue({ id: "stage", rows: 31, accepted: 30, issues: { missing_result: [12] } });
  const activate = vi.spyOn(series, "activate").mockResolvedValue({});
  render(<SeriesPanel {...panelProps} />);
  fireEvent.click(await screen.findByRole("button", { name: "組合清單" }));
  fireEvent.change(await screen.findByLabelText("選擇 Excel 檔案"), { target: { files: [new File([], "data.xlsx")] } });
  expect(await screen.findByText("來源列 12")).toBeInTheDocument();
  expect(screen.queryByText("自動抽選")).not.toBeInTheDocument();
  expect(activate).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("確認匯入並啟用"));
  await screen.findByText("自動抽選");
  expect(screen.queryByLabelText("選擇 Excel 檔案")).not.toBeInTheDocument();
});

it("previews multiple random images from one subject before any catalog import", async () => {
  const requests = prepare();
  vi.mocked(series.catalog).mockResolvedValue({ ...currentCatalog, initialized: false, total: 0 });
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.change(screen.getByLabelText("生成張數"), { target: { value: "200" } });
  expect(await screen.findByText("生成 200 張")).toBeEnabled();
  expect(requests.mock.calls[0][0]).toEqual({
    recipe_id: style.id, subject: "Sam", selection: null, images_per_group: 200, overrides: { seed_policy: "random" },
  });
  expect(screen.queryByText("組合原文（E）")).not.toBeInTheDocument();
  expect(screen.queryByText("鎖定")).not.toBeInTheDocument();
});

it("converts a short draw into repeats of the exact displayed group and waits for Generate", async () => {
  const requests = prepare().mockImplementationOnce(async input => {
    const result = preview(input);
    return { ...result, items: [result.items[0]], matching: 1, issues: ["符合 1 組"] };
  });
  const start = vi.spyOn(series, "start").mockRejectedValue(new Error("lost reply"));
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.change(screen.getByLabelText("組合數"), { target: { value: "8" } });
  fireEvent.click(await screen.findByText("改用這 1 組預覽 8 張"));
  const generate = await screen.findByText("1 組 × 每組 8 張，共 8 張");
  expect(generate).toBeVisible();
  expect(requests.mock.calls[1][0]).toMatchObject({
    selection: { count: 1, locked: { 0: entries[0].id } }, images_per_group: 8,
  });
  expect(start).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("生成 8 張"));
  expect(start.mock.calls[0][0].preview).toMatchObject({ images_per_group: 8, items: [{ id: entries[0].id }] });
  expect(await screen.findByText("example · 8 張 · Sam")).toBeVisible();
});

it("keeps the previewed order when changing copies or sampling without adding user locks", async () => {
  const requests = prepare();
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.click((await screen.findAllByText("鎖定"))[1]);
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "2" } });
  fireEvent.click(screen.getByText("固定 Seed"));
  const input = screen.getByLabelText("Seed 值");
  input.focus();
  fireEvent.change(input, { target: { value: "" } });
  expect(screen.getByText(/固定 Seed 必須/)).toBeVisible();
  fireEvent.change(input, { target: { value: "9223372036854775806" } });
  expect(await screen.findByText("生成 6 張")).toBeEnabled();
  expect(input).toHaveFocus();
  expect(screen.getByText(/圖片可能相同/)).toBeVisible();
  expect(requests.mock.calls[1][0]).toMatchObject({
    selection: { count: 3, locked: { 0: 10, 1: 11, 2: 12 } }, images_per_group: 2,
    overrides: { seed_policy: "fixed", seed: "9223372036854775806" },
  });
  fireEvent.click(screen.getByText("重新抽選"));
  await screen.findByText("生成 6 張");
  expect(requests.mock.calls[2][0].selection.locked).toEqual({ 1: 11 });
  fireEvent.change(screen.getByLabelText("已儲存風格"), { target: { value: "shared" } });
  await screen.findByText("生成 6 張");
  expect(requests.mock.calls[3][0].overrides).toEqual({ seed_policy: "random" });
});

it("respects the 25-image limit of backends that do not report their series limit", async () => {
  const requests = prepare();
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.click(screen.getByText("Excel 列號"));
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "9" } });
  expect(screen.getByText(/超過上限 25 張/)).toBeVisible();
  expect(screen.queryByText("生成 27 張")).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "8" } });
  expect(await screen.findByText("生成 24 張")).toBeEnabled();
  expect(requests.mock.calls[0][0]).toMatchObject({
    selection: { count: 3, row_start: 2, row_end: 4 }, images_per_group: 8,
  });
});

it("allows exactly 200 images across groups and blocks an oversized preview", async () => {
  const requests = prepare();
  vi.mocked(series.catalog).mockResolvedValue(currentCatalog);
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.change(screen.getByLabelText("組合數"), { target: { value: "200" } });
  expect(screen.getByLabelText("組合數")).toHaveValue("200");
  fireEvent.change(screen.getByLabelText("組合數"), { target: { value: "2" } });
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "101" } });
  expect(screen.getByText(/本次共 202 張，超過上限 200 張/)).toBeVisible();
  expect(requests).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "100" } });
  expect(await screen.findByText("生成 200 張")).toBeEnabled();
  expect(requests.mock.calls[0][0]).toMatchObject({ selection: { count: 2 }, images_per_group: 100 });
});

async function varyBoth() {
  const outfits = await screen.findByRole("group", { name: "服裝（C）" });
  fireEvent.click(within(outfits).getByText("變化"));
}

it("selects all available action and outfit pairs before a style or subject is required", async () => {
  const requests = prepare();
  const actions = Array.from({ length: 7 }, (_, i) => "動作" + i);
  const outfits = Array.from({ length: 6 }, (_, i) => "衣服" + i);
  vi.mocked(series.catalog).mockResolvedValue({ ...currentCatalog, labels: {
    ...catalog.labels, a: [...actions, "其他動作"], c: [...outfits, "其他衣服"],
  } });
  const stats = vi.spyOn(series, "pairs").mockResolvedValue({ possible: 42, available: 42 });
  render(<SeriesPanel {...panelProps} />);
  await varyBoth();
  expect(screen.getByText("交叉組合")).toHaveAttribute("aria-pressed", "true");
  for (const label of [...actions, ...outfits]) fireEvent.click(screen.getByLabelText(label));
  await screen.findByText("可用配對 42 / 42 組");
  const filters = { action_mode: "vary", outfit_mode: "vary", pairing: "cross", actions, outfits };
  expect(stats.mock.lastCall[0]).toMatchObject(filters);
  fireEvent.click(screen.getByText("全部選取"));
  expect(screen.getByLabelText("組合數")).toHaveValue("42");
  expect(requests).not.toHaveBeenCalled();
  await enterSubject();
  await waitFor(() => expect(requests).toHaveBeenCalledOnce());
  expect(requests.mock.lastCall[0].selection).toMatchObject({ ...filters, count: 42 });
  expect(stats).toHaveBeenCalledOnce();
});

it("ignores stale pair counts, reports missing pairs and offers only groups within the image budget", async () => {
  prepare();
  vi.mocked(series.catalog).mockResolvedValue(currentCatalog);
  let release: (stats: { possible: number; available: number }) => void;
  const stats = vi.spyOn(series, "pairs")
    .mockImplementationOnce(() => new Promise(resolve => { release = resolve; }))
    .mockResolvedValue({ possible: 42, available: 41 });
  render(<SeriesPanel {...panelProps} />);
  await varyBoth();
  await waitFor(() => expect(stats).toHaveBeenCalledOnce());
  fireEvent.change(screen.getByLabelText("裸露程度（B）"), { target: { value: "全身" } });
  fireEvent.change(screen.getByLabelText("內衣（D）"), { target: { value: "無" } });
  await screen.findByText("可用配對 41 / 42 組");
  expect(stats.mock.lastCall[0]).toMatchObject({ b: "全身", d: "無" });
  await act(async () => release({ possible: 42, available: 42 }));
  fireEvent.click(screen.getByText("全部選取"));
  expect(screen.getByLabelText("組合數")).toHaveValue("41");
  fireEvent.change(screen.getByLabelText("每組張數"), { target: { value: "5" } });
  expect(screen.queryByText("全部選取")).not.toBeInTheDocument();
  fireEvent.click(screen.getByText("選取 40 組"));
  expect(screen.getByLabelText("組合數")).toHaveValue("40");
  expect(screen.getByText("共 200 張")).toBeVisible();
});

it("keeps a legacy preset distinct and saves a new pairing choice only for automatic dual variation", async () => {
  const legacy: Preset = { ...preset, selection: {
    action_mode: "vary", outfit_mode: "vary", actions: [], outfits: [], count: 2,
  } };
  const previews = withPresets([legacy]);
  const save = vi.spyOn(series, "savePreset").mockImplementation(async fields => ({ ...fields, id: 7, revision: 3 }));
  vi.spyOn(series, "pairs").mockResolvedValue({ possible: 6, available: 5 });
  await screen.findByRole("option", { name: /日常/ });
  fireEvent.change(screen.getByLabelText("生成方案"), { target: { value: "7" } });
  expect(screen.getByText("各自不重複")).toHaveAttribute("aria-pressed", "true");
  fireEvent.change(screen.getByLabelText("角色提示詞"), { target: { value: "Sam" } });
  await screen.findByText("生成 4 張");
  expect(previews.mock.lastCall[0].selection.pairing).toBe("distinct");
  fireEvent.click(screen.getByText("交叉組合"));
  fireEvent.click(screen.getByText("管理方案"));
  fireEvent.click(screen.getByText("更新方案"));
  await screen.findByText(/已儲存「日常」/);
  expect(save.mock.lastCall[0].selection.pairing).toBe("cross");
  fireEvent.click(screen.getByText("Excel 列號"));
  expect(screen.queryByText("交叉組合")).not.toBeInTheDocument();
  await screen.findByText("生成 6 張");
  expect(previews.mock.lastCall[0].selection).not.toHaveProperty("pairing");
});

it("omits the pairing control and request field for a server with the prior 100-image limit", async () => {
  const requests = prepare();
  vi.mocked(series.catalog).mockResolvedValue({ ...catalog, max_series_images: 100 });
  render(<SeriesPanel {...panelProps} />);
  await varyBoth();
  await enterSubject();
  await screen.findByText("生成 3 張");
  expect(screen.queryByText("交叉組合")).not.toBeInTheDocument();
  expect(requests.mock.lastCall[0].selection).not.toHaveProperty("pairing");
});

it("shows the frozen run settings in history but clears them for the next series", async () => {
  const requests = prepare();
  vi.spyOn(series, "runs").mockResolvedValue({ items: [] });
  const detail = vi.spyOn(series, "run");
  vi.spyOn(series, "start").mockImplementation(async ({ preview: view }) => {
    const run: Run = {
      id: 31, recipe_id: view.recipe_id, subject: view.subject, status: "completed", total: 2, completed: 2,
      failed: 0, needs_review: 0, outstanding: 0, error: null, negative_prompt: view.negative_prompt,
      sampling: view.sampling, images_per_group: view.images_per_group,
      items: [0, 1].map(position => ({
        position, entry: view.items[0], job_id: "job-" + position, seed: view.sampling.seed, error: null,
        status: "completed", image_id: null, artifact_id: null, original_url: null,
      })),
    };
    detail.mockResolvedValue(run);
    return run;
  });
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  fireEvent.click(screen.getByText("僅風格＋角色"));
  fireEvent.change(screen.getByLabelText("生成張數"), { target: { value: "2" } });
  fireEvent.click(await screen.findByText("固定 Seed"));
  fireEvent.click(screen.getByText(/取樣與尺寸/));
  fireEvent.change(screen.getByLabelText("步數"), { target: { value: "30" } });
  fireEvent.click(await screen.findByText("生成 2 張"));
  expect(await screen.findByText(/第 1 組 · 第 2 \/ 2 張 · 種子 9223372036854775807/)).toBeVisible();
  expect(within(screen.getByText("系列 #31 · example").closest("section")).getByText(/30 步/)).toBeVisible();
  fireEvent.click(screen.getByText("建立系列"));
  expect(await screen.findByText("生成 1 張")).toBeEnabled();
  expect(screen.getByLabelText("步數")).toHaveValue(20);
  expect(requests.mock.lastCall[0].overrides).toEqual({ seed_policy: "random" });
});

it("keeps legacy generation available and states which seed will be used until the backend updates", async () => {
  const requests = prepare();
  vi.mocked(series.catalog).mockResolvedValue({ ...catalog, supports_variants: undefined });
  render(<SeriesPanel {...panelProps} />);
  await enterSubject();
  expect(await screen.findByText("生成 3 張")).toBeEnabled();
  expect(screen.getByText(/固定種子 9223372036854775807/)).toBeVisible();
  expect(screen.queryByText("每張隨機 Seed")).not.toBeInTheDocument();
  expect(requests.mock.calls[0][0]).not.toHaveProperty("overrides");
  expect(requests.mock.calls[0][0]).not.toHaveProperty("images_per_group");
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
  expect(screen.getByText(/每張隨機種子/)).toBeVisible();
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
  await screen.findByText("已選 2 / 3 組");
  expect(requests.mock.calls[1][0].selection.locked).toEqual({ 1: 11 });
  expect(screen.getByText("生成 3 張")).toBeDisabled();
  expect(screen.getByText("減為 2 組後重抽")).toBeVisible();
  fireEvent.click(screen.getByText("重新抽選"));
  await screen.findByText("3 組 × 每組 1 張，共 3 張");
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

it("accepts 200 ordered entries or inclusive rows and rejects a 201st", () => {
  const settings = { ...initialSettings(200), actions: ["坐"], from: "5", to: "204" };
  const ids = Array.from({ length: 200 }, (_, i) => 200 - i);
  expect(makeSelection(settings, "chosen", ids, 200)).toMatchObject({ entry_ids: ids, count: 200, actions: ["坐"] });
  expect(makeSelection(settings, "chosen", [...ids, 201], 200)).toMatch(/200/);
  expect(makeSelection(settings, "range", [], 200)).toMatchObject({ row_start: 5, row_end: 204, count: 200 });
  expect(makeSelection({ ...settings, to: "205" }, "range", [], 200)).toMatch(/200/);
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
