import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import PromptWorkbench from "./PromptWorkbench";
import type { RecipeDraftDocument, RecipePresetDocument } from "../../types/api";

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

const migratedPreset: RecipePresetDocument = {
  schema_version: 1, id: "preset-forest", revision: 1, title: "Forest preset", archived: false, kind: "preset",
  legacy_source: { kind: "preset", id: "forest" },
  preset: { profiles: { "warm-pastel": {} } },
};

function standardResponse(url: string): Response {
  if (url === "/api/prompt-library/migration-status") {
    return jsonResponse({ comma_atomic_ready: true, atomic_enforcement_active: true, marker_present: false });
  }
  if (url === "/api/prompt-library/catalog") return jsonResponse({ categories: [], combinations: [] });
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

it("uses the returned recipe ETag for a subsequent save without overwriting edits made during the first save", async () => {
  const firstEtag = '"' + "1".repeat(64) + '"';
  const secondEtag = '"' + "2".repeat(64) + '"';
  let finishSave!: (response: Response) => void;
  const pending = new Promise<Response>((resolve) => { finishSave = resolve; });
  const updates: RequestInit[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/recipes") return jsonResponse({ items: [draft] });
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

it("composes the base preset with blank content and accepts a nested override object", async () => {
  const requests: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/recipes") return jsonResponse({ items: [migratedPreset] });
    if (url === "/api/recipes/preset-forest") return jsonResponse(migratedPreset, '"preset"');
    if (url.endsWith("/compose")) {
      requests.push(JSON.parse(String(init?.body)));
      return jsonResponse({ generation: { prompt: "forest" } });
    }
    return standardResponse(url);
  }));

  render(<PromptWorkbench />);
  await loadRecipe("preset-forest");
  const compose = await screen.findByRole("button", { name: "組合提示詞" });
  fireEvent.click(compose);
  await waitFor(() => expect(requests).toHaveLength(1));
  expect(requests[0]).toEqual({ content_prompt: " ", profile: null });

  const overrides = screen.getByLabelText("預設覆寫（JSON）");
  fireEvent.change(overrides, { target: { value: '["not an object"]' } });
  fireEvent.click(compose);
  expect(screen.getByRole("alert")).toHaveTextContent("JSON");
  expect(requests).toHaveLength(1);

  fireEvent.change(screen.getByLabelText("預設設定檔"), { target: { value: "warm-pastel" } });
  fireEvent.change(screen.getByLabelText("圖片內容"), { target: { value: " evening " } });
  fireEvent.change(overrides, { target: { value: '{"cfg":5,"revision_context":{"feedback_ref":"local"}}' } });
  fireEvent.click(compose);
  await waitFor(() => expect(requests).toHaveLength(2));
  expect(requests[1]).toEqual({
    content_prompt: " evening ",
    profile: "warm-pastel",
    overrides: { cfg: 5, revision_context: { feedback_ref: "local" } },
  });
});
