import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import PromptWorkbench from "./PromptWorkbench";
import type { GenerationForm, RecipeDraftDocument, RecipeImageDocument, RecipeResource } from "../../types/api";

const LIST_URL = "/api/recipes?include_style_readiness=true";

function jsonResponse(data: unknown, etag?: string): Response {
  return {
    ok: true,
    status: 200,
    headers: new Headers(etag ? { ETag: etag } : undefined),
    json: async () => data,
  } as Response;
}

const draft: RecipeDraftDocument = {
  schema_version: 1, id: "forest", revision: 1, title: "Forest", archived: false, kind: "draft",
  positive: [{ kind: "literal", ref: null, source_revision: null, snapshot: "trees", weight: 1, order: 10 }],
  negative: [],
};

const checkpoint: RecipeResource = {
  resource_id: 7, resource_type: "checkpoint", resource_name: "SDXL", model_family: "sdxl",
  status: "installed", path_available: true, trigger_words: [], sha256: "a".repeat(64),
};
const form: GenerationForm = {
  id: "default", display_name: "SDXL", model_family: "sdxl",
  recipe: {
    fields: [
      { name: "sampler_name", kind: "select", default: "euler", options: ["euler"] },
      { name: "scheduler", kind: "select", default: "normal", options: ["normal"] },
      { name: "steps", kind: "number", default: 20 },
      { name: "cfg", kind: "number", default: 7 },
      { name: "denoise", kind: "number", default: 1 },
      { name: "width", kind: "number", default: 512 },
      { name: "height", kind: "number", default: 512 },
    ],
    min_loras: 0, max_loras: 0, lora_strength_fields: [], fixed_components: {},
  },
};
const imageStyle: RecipeImageDocument = {
  ...draft, id: "woodcut", title: "Woodcut", kind: "image", template: form.id,
  sampling: {
    seed_policy: "random", seed: null, sampler_name: "euler", scheduler: "normal",
    steps: 20, cfg: 7, denoise: 1, width: 512, height: 512,
  },
  resource_selection: {
    checkpoint_id: checkpoint.resource_id, loras: [], apply_trigger_words: false, apply_recommended_parameters: false,
  },
  resource_hashes: [{ resource_id: checkpoint.resource_id, sha256: checkpoint.sha256! }],
};

function standardResponse(url: string): Response {
  if (url === "/api/prompt-library/migration-status") {
    return jsonResponse({ comma_atomic_ready: true, atomic_enforcement_active: true, marker_present: false });
  }
  if (url === "/api/prompt-library/catalog") return jsonResponse({ categories: [] });
  if (url === "/api/workflow-catalog/generation-forms") return jsonResponse({ items: [], capability_source: "fallback" });
  if (url.startsWith("/api/resources?")) return jsonResponse({ items: [], total: 0 });
  throw new Error("Unexpected path " + url);
}

async function loadRecipe(recipeId: string) {
  const selector = await screen.findByLabelText("已儲存配方");
  await waitFor(() => expect(screen.getByRole("option", { name: new RegExp(recipeId) })).toBeInTheDocument());
  fireEvent.change(selector, { target: { value: recipeId } });
  fireEvent.click(screen.getByRole("button", { name: "載入" }));
}

afterEach(() => vi.unstubAllGlobals());

it("labels literals by prompt polarity, falling back only to an unambiguous active entry", async () => {
  const entry = (id: string, prompt: string, name_zh: string, archived = false) => ({ id, prompt, name_zh, archived });
  const categories = [
    { id: "scene", polarity: "positive", name_zh: "場景", entries: [
      entry("trees", "trees", "樹木"), entry("old-trees", "trees", "舊樹木", true),
      entry("rain", "rain", "雨景"), entry("rain-2", "rain", "降雨"),
      entry("fog", "fog", "霧景"),
    ] },
    { id: "exclude", polarity: "negative", name_zh: "排除", entries: [
      entry("trees", "trees", "排除樹木"), entry("rain", "rain", "排除降雨"),
    ] },
  ];
  const recipe = { ...draft, negative: draft.positive };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === LIST_URL) return jsonResponse({ items: [recipe] });
    if (url === "/api/recipes/forest") return jsonResponse(recipe, '"first"');
    if (url === "/api/prompt-library/catalog") return jsonResponse({ categories });
    const category = categories.find((item) => url === `/api/prompt-library/categories/${item.polarity}/${item.id}`);
    if (category) return jsonResponse({ category });
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await loadRecipe("forest");
  const positive = await screen.findByLabelText("樹木 內容");
  expect(screen.getByLabelText("排除樹木 內容")).toHaveValue("trees");
  fireEvent.change(positive, { target: { value: "rain" } });
  expect(screen.getByLabelText("自訂文字 內容")).toHaveValue("rain");
  fireEvent.change(screen.getByLabelText("Negative Prompt 最終文字"), { target: { value: "rain, fog" } });
  expect(screen.getByLabelText("排除降雨 內容")).toHaveValue("rain");
  expect(screen.getByLabelText("霧景 內容")).toHaveValue(" fog");
});

it("uses the returned recipe ETag for a subsequent save without overwriting edits made during the first save", async () => {
  const firstEtag = '"' + "1".repeat(64) + '"';
  const secondEtag = '"' + "2".repeat(64) + '"';
  let finishSave!: (response: Response) => void;
  const pending = new Promise<Response>((resolve) => { finishSave = resolve; });
  const updates: RequestInit[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === LIST_URL) return jsonResponse({ items: [draft] });
    if (url === "/api/recipes/forest") {
      if (init?.method !== "PUT") return jsonResponse(draft, firstEtag);
      updates.push(init);
      if (updates.length === 1) return pending;
      return jsonResponse({ ...draft, revision: 3, title: "Second edit" }, '"' + "3".repeat(64) + '"');
    }
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await loadRecipe("forest");
  const title = screen.getByLabelText("編輯中配方名稱");
  await waitFor(() => expect(title).toHaveValue("Forest"));
  fireEvent.change(title, { target: { value: "First edit" } });
  fireEvent.click(screen.getByRole("button", { name: "更新配方" }));
  await waitFor(() => expect(updates).toHaveLength(1));
  fireEvent.change(title, { target: { value: "Second edit" } });
  await act(async () => finishSave(jsonResponse({ ...draft, revision: 2, title: "First edit" }, secondEtag)));

  expect(title).toHaveValue("Second edit");
  expect(screen.getByText(/revision 2.*未儲存變更/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "更新配方" }));
  await waitFor(() => expect(updates).toHaveLength(2));
  expect(new Headers(updates[1].headers).get("If-Match")).toBe(secondEtag);
  expect(JSON.parse(String(updates[1].body))).toMatchObject({ expected_revision: 2, document: { title: "Second edit" } });
});

it("authors a shared image recipe and edits the same ID with its version", async () => {
  const writes: RequestInit[] = [];
  let saved: RecipeImageDocument | undefined;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === LIST_URL) {
      return jsonResponse({ items: saved ? [saved] : [] });
    }
    if (url === "/api/recipes" && init?.method === "POST") {
      writes.push(init);
      saved = { ...JSON.parse(String(init.body)), resource_hashes: imageStyle.resource_hashes };
      return jsonResponse(saved, '"first"');
    }
    if (url === "/api/recipes/woodcut") {
      if (init?.method !== "PUT") return jsonResponse(saved, '"first"');
      writes.push(init);
      saved = { ...saved, ...JSON.parse(String(init.body)).document, revision: 2 };
      return jsonResponse(saved, '"second"');
    }
    if (url === "/api/workflow-catalog/generation-forms") {
      return jsonResponse({ items: [form], capability_source: "live" });
    }
    if (url.startsWith("/api/resources?")) return jsonResponse({ items: [checkpoint], total: 1 });
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await screen.findByRole("option", { name: "SDXL" });
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: form.id } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: String(checkpoint.resource_id) } });
  fireEvent.change(screen.getByLabelText("自由文字"), { target: { value: "ink forest" } });
  fireEvent.click(screen.getByRole("button", { name: "加入目前正向" }));
  fireEvent.change(screen.getByLabelText("新配方 ID"), { target: { value: "woodcut" } });
  fireEvent.change(screen.getByLabelText("編輯中配方名稱"), { target: { value: "Woodcut" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "分享至 Discord /draw" }));
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "" } });
  expect(screen.getByRole("checkbox", { name: "分享至 Discord /draw" })).toBeChecked();
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: String(checkpoint.resource_id) } });
  fireEvent.click(screen.getByRole("button", { name: "另存為新風格預設" }));
  await screen.findByText("已儲存配方 woodcut");
  expect(JSON.parse(String(writes[0].body))).toMatchObject({
    id: "woodcut", kind: "image", shared_style: true,
    positive: [{ snapshot: "ink forest" }], resource_selection: { checkpoint_id: checkpoint.resource_id },
  });

  await loadRecipe("woodcut");
  await waitFor(() => expect(screen.getByRole("button", { name: "更新配方" })).toBeEnabled());
  expect(screen.getByRole("checkbox", { name: "分享至 Discord /draw" })).toBeChecked();
  fireEvent.change(screen.getByLabelText("編輯中配方名稱"), { target: { value: "Woodcut portrait" } });
  fireEvent.click(screen.getByRole("button", { name: "更新配方" }));
  await screen.findByText(/woodcut · revision 2/);
  const update = JSON.parse(String(writes[1].body));
  expect(new Headers(writes[1].headers).get("If-Match")).toBe('"first"');
  expect(update).toMatchObject({
    expected_revision: 1, document: { id: "woodcut", title: "Woodcut portrait", shared_style: true },
  });
  expect(update.rebind_resources).toBeUndefined();
});

it("refreshes the shared catalog and lets an unavailable style be unshared independently of unsaved content", async () => {
  const receipt = { ...imageStyle, shared_style: true, replaceable_snapshots: ["trees"] };
  let listCalls = 0;
  let unshared = false;
  const updates: RequestInit[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === LIST_URL) {
      const style = {
        ...receipt, shared_style: !unshared, revision: unshared ? 2 : 1,
        style_readiness: unshared ? null : {
          ready: false, code: "recipe_resource_mismatch", hint: "Restore the pinned checkpoint.",
        },
      };
      return jsonResponse({ items: ++listCalls > 1 ? [draft, style] : [draft] });
    }
    if (url === "/api/recipes/woodcut") {
      if (init?.method !== "PUT") return jsonResponse(receipt, '"first"');
      updates.push(init);
      unshared = true;
      return jsonResponse({ ...receipt, revision: 2, shared_style: false }, '"second"');
    }
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await screen.findByRole("option", { name: "Forest（forest）" });
  fireEvent.click(screen.getByRole("checkbox", { name: "僅顯示共用風格" }));
  expect(screen.queryByRole("option", { name: "Forest（forest）" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "重新整理配方清單" }));
  await loadRecipe("woodcut");
  await screen.findByText(/recipe_resource_mismatch.*Restore the pinned checkpoint/);

  const title = screen.getByLabelText("編輯中配方名稱");
  fireEvent.change(title, { target: { value: "Unsaved woodcut edit" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "分享至 Discord /draw" }));
  fireEvent.click(screen.getByRole("button", { name: "儲存分享設定" }));
  await screen.findByText(/woodcut · revision 2/);
  expect(updates).toHaveLength(1);
  expect(new Headers(updates[0].headers).get("If-Match")).toBe('"first"');
  expect(JSON.parse(String(updates[0].body))).toEqual({
    expected_revision: 1, document: { ...receipt, shared_style: false },
  });
  expect(title).toHaveValue("Unsaved woodcut edit");
  expect(screen.queryByRole("option", { name: /Woodcut/ })).not.toBeInTheDocument();
});

it("saves an edited style preset as a new preset that keeps its character slot", async () => {
  const style: RecipeImageDocument = { ...imageStyle, shared_style: true, replaceable_snapshots: ["trees", "gone"] };
  const creates: RequestInit[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === LIST_URL) return jsonResponse({ items: [style] });
    if (url === "/api/recipes/woodcut") return jsonResponse(style, '"first"');
    if (url === "/api/recipes" && init?.method === "POST") {
      creates.push(init);
      return jsonResponse({ ...JSON.parse(String(init.body)), revision: 1 }, '"copy"');
    }
    if (url === "/api/workflow-catalog/generation-forms") return jsonResponse({ items: [form], capability_source: "live" });
    if (url.startsWith("/api/resources?")) return jsonResponse({ items: [checkpoint], total: 1 });
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await screen.findByRole("option", { name: "SDXL" });
  await loadRecipe("woodcut");
  await waitFor(() => expect(screen.getByLabelText("編輯中配方名稱")).toHaveValue("Woodcut"));
  fireEvent.change(screen.getByLabelText("自由文字"), { target: { value: "night sky" } });
  fireEvent.click(screen.getByRole("button", { name: "加入目前正向" }));
  fireEvent.change(screen.getByLabelText("新配方 ID"), { target: { value: "woodcut-night" } });
  fireEvent.change(screen.getByLabelText("編輯中配方名稱"), { target: { value: "Woodcut night" } });
  fireEvent.click(screen.getByRole("button", { name: "另存為新風格預設" }));

  await screen.findByText("已儲存配方 woodcut-night");
  expect(creates).toHaveLength(1);
  expect(JSON.parse(String(creates[0].body))).toMatchObject({
    id: "woodcut-night", title: "Woodcut night", kind: "image", shared_style: true, template: form.id,
    positive: [{ snapshot: "trees" }, { snapshot: "night sky" }],
    replaceable_snapshots: ["trees"],
  });
});

it("tracks individual subject occurrences through raw deletion, card edits, reorder, copy and reload", async () => {
  const style: RecipeImageDocument = {
    ...imageStyle,
    positive: [
      { ...draft.positive[0], snapshot: "blue", order: 20 },
      { ...draft.positive[0], snapshot: "Alex", order: 10 },
      { ...draft.positive[0], snapshot: "blue", order: 20 },
    ],
    replaceable_positions: [0, 1],
  };
  let copy: RecipeImageDocument | undefined;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === LIST_URL) return jsonResponse({ items: copy ? [style, copy] : [style] });
    if (url === "/api/recipes/woodcut") return jsonResponse(style, '"first"');
    if (url === "/api/recipes" && init?.method === "POST") {
      copy = JSON.parse(String(init.body));
      return jsonResponse(copy, '"copy"');
    }
    if (url === "/api/recipes/derived") {
      if (init?.method === "PUT") copy = { ...JSON.parse(String(init.body)).document, revision: 2 };
      return jsonResponse(copy, '"saved"');
    }
    if (url === "/api/workflow-catalog/generation-forms") return jsonResponse({ items: [form], capability_source: "live" });
    if (url.startsWith("/api/resources?")) return jsonResponse({ items: [checkpoint], total: 1 });
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await screen.findByRole("option", { name: "SDXL" });
  await loadRecipe("woodcut");
  fireEvent.change(await screen.findByDisplayValue("Alex"), { target: { value: "Sam,Bob" } });
  const lane = screen.getByLabelText("Positive Prompt 最終文字");
  expect(lane).toHaveValue("Sam,Bob,blue,blue");
  // Remove the subject's "blue," and leave the identical outfit occurrence.
  fireEvent.change(lane, { target: { value: "Sam,Bob,blue", selectionStart: 8, selectionEnd: 8 } });
  fireEvent.click(screen.getAllByRole("button", { name: "上移" })[2]);
  fireEvent.change(screen.getByLabelText("新配方 ID"), { target: { value: "derived" } });
  fireEvent.click(screen.getByRole("button", { name: "儲存新生圖配方" }));
  await screen.findByText("已儲存配方 derived");
  expect(copy?.positive.map((fragment) => fragment.snapshot)).toEqual(["Sam", "blue", "Bob"]);
  expect(copy?.replaceable_positions).toEqual([0, 2]);
  expect(copy?.replaceable_snapshots).toBeUndefined();

  await loadRecipe("woodcut");
  await screen.findByDisplayValue("Alex");
  await loadRecipe("derived");
  await screen.findByDisplayValue("Sam");
  fireEvent.click(screen.getAllByRole("button", { name: "刪除" })[2]);
  fireEvent.click(screen.getAllByRole("button", { name: "刪除" })[0]);
  fireEvent.click(screen.getByRole("button", { name: "更新配方" }));
  await screen.findByText(/derived · revision 2/);
  expect(copy?.positive.map((fragment) => fragment.snapshot)).toEqual(["blue"]);
  expect(copy?.replaceable_positions).toEqual([]);
});
