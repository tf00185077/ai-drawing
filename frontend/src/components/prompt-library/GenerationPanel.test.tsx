import { useState } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import GenerationPanel from "./GenerationPanel";
import type { GenerationForm, RecipeResource, RecipeResourceHash } from "../../types/api";
import { emptyRecipeGenerationEditor } from "./recipeGenerationForm";


const forms: GenerationForm[] = [{
  id: "anima",
  display_name: "Anima",
  model_family: "anima",
  recipe: {
    fields: [
      { name: "seed", kind: "seed", default: "9223372036854775807" },
      { name: "sampler_name", kind: "select", default: "euler", options: ["euler"] },
      { name: "scheduler", kind: "select", default: "normal", options: ["normal"] },
      { name: "steps", kind: "number", default: 20 },
      { name: "cfg", kind: "number", default: 4 },
      { name: "denoise", kind: "number", default: 1 },
      { name: "width", kind: "number", default: 512 },
      { name: "height", kind: "number", default: 512 },
    ],
    min_loras: 0,
    max_loras: 0,
    lora_strength_fields: [],
    fixed_components: { text_encoder: "anima-encoder", vae: "anima-vae" },
  },
}, {
  id: "gen_txt2img_krea2_turbo_lora_model_only",
  display_name: "Krea 2 Turbo with LoRA",
  model_family: "krea2",
  recipe: {
    fields: [
      { name: "seed", kind: "seed", default: "0" },
      { name: "sampler_name", kind: "select", default: "euler", options: ["euler"] },
      { name: "scheduler", kind: "select", default: "simple", options: ["simple"] },
      { name: "steps", kind: "number", default: 8 },
      { name: "cfg", kind: "number", default: 1 },
      { name: "denoise", kind: "number", default: 1 },
      { name: "width", kind: "number", default: 1024 },
      { name: "height", kind: "number", default: 1024 },
    ],
    min_loras: 1,
    max_loras: null,
    lora_strength_fields: ["strength_model"],
    fixed_components: { text_encoder: "qwen3vl_4b_fp8_scaled.safetensors", vae: "qwen_image_vae.safetensors" },
  },
}];
const resources: RecipeResource[] = [{
  resource_id: 86,
  resource_name: "Anima v1.0",
  resource_type: "diffusion_model",
  model_family: "anima",
  status: "installed",
  path_available: true,
  trigger_words: [],
  sha256: "a".repeat(64),
}, {
  resource_id: 87, resource_name: "Alternate Anima", resource_type: "diffusion_model", model_family: "anima",
  status: "installed", path_available: true, trigger_words: [], sha256: "c".repeat(64),
}, {
  resource_id: 88, resource_name: "Krea 2 Turbo", resource_type: "diffusion_model", model_family: "krea2",
  status: "installed", path_available: true, trigger_words: [], sha256: "d".repeat(64),
}, {
  resource_id: 89, resource_name: "CineVivid", resource_type: "lora", model_family: "krea2",
  status: "installed", path_available: true, trigger_words: [], sha256: "e".repeat(64),
}];

function PanelHarness({ prompt, savedResourcePins, savedReplaceableSnapshots }: {
  prompt: string; savedResourcePins?: RecipeResourceHash[]; savedReplaceableSnapshots?: string[];
}) {
  const [editor, onEditorChange] = useState(emptyRecipeGenerationEditor);
  return (
    <GenerationPanel

      savedResourcePins={savedResourcePins}
      savedReplaceableSnapshots={savedReplaceableSnapshots}
      forms={forms}
      resources={resources}
      capabilitySource="live"
      editor={editor}
      onEditorChange={onEditorChange}
      positive={[{kind: "literal", ref: null, snapshot: prompt, source_revision: null, weight: 1, order: 10}]}
      negative={[]}
      onInsertTrigger={() => {}}
      onRecipeSaved={() => {}}
      preflight={preflight}
    />
  );
}
const preflight = () => null;

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function beginGeneration() {
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "anima" } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "86" } });
  fireEvent.change(screen.getByLabelText("Seed 模式"), { target: { value: "fixed" } });
  fireEvent.click(screen.getByRole("button", { name: "開始生圖" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("copies the edited workflow and only confirms after the clipboard write", async () => {
  const workflow = { version: 0.4, nodes: [{ id: 1, type: "UNETLoader" }], links: [], extra: {} };
  let finishExport!: (value: Response) => void;
  const exportResult = new Promise<Response>((resolve) => { finishExport = resolve; });
  const fetchMock = vi.fn((_url: string, _init?: RequestInit) => exportResult);
  vi.stubGlobal("fetch", fetchMock);

  class ClipboardItemMock {
    constructor(readonly data: Record<string, Promise<Blob>>) {}
  }
  let finishWrite!: () => void;
  const writeResult = new Promise<void>((resolve) => { finishWrite = resolve; });
  const write = vi.fn((_items: ClipboardItemMock[]) => writeResult);
  vi.stubGlobal("ClipboardItem", ClipboardItemMock);
  vi.stubGlobal("navigator", { clipboard: { write } });

  const pins = [{ resource_id: 87, sha256: "c".repeat(64) }];
  const snapshots = ["edited view", "removed atom"];
  const { rerender } = render(
    <PanelHarness prompt="old view" savedResourcePins={pins} savedReplaceableSnapshots={snapshots} />,
  );
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "anima" } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "86" } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "87" } });
  rerender(<PanelHarness prompt="edited view" savedResourcePins={pins} savedReplaceableSnapshots={snapshots} />);
  fireEvent.click(screen.getByRole("button", { name: "複製工作流" }));

  expect(write).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("button", { name: "複製工作流" })).toBeDisabled();
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/recipes/workflow-clipboard"]);
  const [, request] = fetchMock.mock.calls[0];
  expect(request?.method).toBe("POST");
  expect(JSON.parse(String(request?.body))).toMatchObject({
    positive: [{ snapshot: "edited view" }],
    resource_selection: { checkpoint_id: 87 },
    resource_hashes: pins,
    replaceable_snapshots: ["edited view"],
  });

  await act(async () => finishExport(response(workflow)));
  const [item] = write.mock.calls[0][0];
  expect(Object.keys(item.data)).toEqual(["text/plain"]);
  const blob = await item.data["text/plain"];
  expect(blob.type).toBe("text/plain");
  const text = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(blob);
  });
  expect(JSON.parse(text)).toEqual(workflow);
  expect(screen.queryByText(/已複製工作流/)).not.toBeInTheDocument();
  await act(async () => finishWrite());
  expect(screen.getByRole("status")).toHaveTextContent(
    "已複製工作流。請在 ComfyUI 開啟空白工作流，點一下畫布後按 Ctrl+V。",
  );
});

it("reports unavailable clipboard access without calling the export endpoint", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("navigator", {});
  render(<PanelHarness prompt="garden" />);
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "anima" } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "86" } });

  fireEvent.click(screen.getByRole("button", { name: "複製工作流" }));

  expect(screen.getByRole("alert")).toHaveTextContent("http://127.0.0.1:5173");
  expect(fetchMock).not.toHaveBeenCalled();
});

it("submits a Krea Turbo diffusion model with a model-only LoRA", async () => {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url === "/api/recipes/generate") return response({ job_id: "job-krea", status: "queued" }, 202);
    if (url === "/api/generate/job/job-krea") return response({ job_id: "job-krea", status: "failed" });
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<PanelHarness prompt="night train" />);
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "gen_txt2img_krea2_turbo_lora_model_only" } });
  expect(screen.queryByRole("option", { name: "Krea 2 Turbo（88）" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "88" } });
  fireEvent.click(screen.getByRole("button", { name: "加入 LoRA" }));
  fireEvent.change(screen.getByLabelText("LoRA 1"), { target: { value: "89" } });
  fireEvent.change(screen.getByLabelText("模型強度"), { target: { value: "0.65" } });
  expect(screen.queryByLabelText("CLIP 強度")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "開始生圖" }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/generate/job/job-krea", expect.anything()));
  const submitCall = fetchMock.mock.calls.find(([url]) => url === "/api/recipes/generate");
  expect(JSON.parse(String(submitCall?.[1]?.body)).draft.resource_selection).toEqual({
    checkpoint_id: 88,
    loras: [{ resource_id: 89, strength_model: 0.65 }],
    apply_trigger_words: false,
    apply_recommended_parameters: false,
  });
});

it("recovers a status read using the accepted job ID without resubmitting", async () => {
  vi.useFakeTimers();
  const statuses = [
    response({ detail: "Unavailable" }, 503),
    response({ job_id: "job-recovery", status: "running" }),
    response({
      job_id: "job-recovery",
      status: "failed",
      failure_code: "recording_failed",
      error: "無法存入圖庫",
      failure_hint: "請檢查圖庫的寫入權限",
    }),
  ];
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/recipes/generate") return response({ job_id: "job-recovery", status: "queued" }, 202);
    if (url === "/api/generate/job/job-recovery" && statuses.length) return statuses.shift()!;
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<PanelHarness prompt="garden" />);
  beginGeneration();

  await act(async () => {});
  expect(screen.getByText(/重試/)).toBeInTheDocument();
  expect(screen.getByText(/job-recovery/)).toBeInTheDocument();

  await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
  expect(screen.getByRole("alert")).toHaveTextContent("recording_failed");
  expect(screen.getByRole("alert")).toHaveTextContent("請檢查圖庫的寫入權限");
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
    "/api/recipes/generate",
    "/api/generate/job/job-recovery",
    "/api/generate/job/job-recovery",
    "/api/generate/job/job-recovery",
  ]);
});

it("shares the completed canonical PNG and keeps its character slot after the editor changes", async () => {
  let finishJob!: (data: Response) => void;
  const jobStatus = new Promise<Response>((resolve) => { finishJob = resolve; });
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url === "/api/recipes/generate") return response({ job_id: "job-capture", status: "queued" }, 202);
    if (url === "/api/generate/job/job-capture") return jobStatus;
    if (url === "/api/gallery/artifacts/303") {
      return response({
        id: 303,
        job_id: "job-capture",
        artifact_type: "image",
        mime_type: "image/png",
        source_node_type: "SaveImage",
        artifact_url: "/gallery/canonical-original.png",
        can_save_as_recipe: true,
      });
    }
    if (url === "/api/recipes/from-artifact") return response({ id: "garden-recipe" }, 201);
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  const { rerender } = render(
    <PanelHarness prompt="original garden" savedReplaceableSnapshots={["original garden", "removed atom"]} />,
  );
  beginGeneration();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/generate/job/job-capture", expect.anything()));

  rerender(<PanelHarness prompt="changed editor" />);
  await act(async () => finishJob(response({
    job_id: "job-capture",
    status: "completed",
    image_id: 501,
    artifacts: [
      { id: 302, artifact_type: "image", mime_type: "image/png", source_node_type: "PreviewImage" },
      { id: 303, artifact_type: "image", mime_type: "image/png", source_node_type: "SaveImage" },
    ],
  })));

  expect(await screen.findByRole("link", { name: "開啟原圖" })).toHaveAttribute("href", "/gallery/canonical-original.png");
  expect(screen.getByRole("img")).toHaveAttribute("src", "/gallery/canonical-original.png");
  fireEvent.change(screen.getByLabelText("配方 ID"), { target: { value: "garden-recipe" } });
  fireEvent.change(screen.getByLabelText("配方名稱"), { target: { value: "Garden" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "分享至 Discord /draw" }));
  fireEvent.click(screen.getByRole("button", { name: "另存配方" }));

  await screen.findByText(/已儲存配方/);
  const submitCall = fetchMock.mock.calls.find(([url]) => url === "/api/recipes/generate");
  expect(JSON.parse(String(submitCall?.[1]?.body))).toEqual({
    draft: {
      positive: [{ kind: "literal", ref: null, snapshot: "original garden", source_revision: null, weight: 1, order: 10 }],
      negative: [],
      replaceable_snapshots: ["original garden"],
      template: "anima",
      resource_selection: {
        checkpoint_id: 86,
        loras: [],
        apply_trigger_words: false,
        apply_recommended_parameters: false,
      },
      sampling: {
        seed_policy: "fixed", seed: "9223372036854775807", sampler_name: "euler", scheduler: "normal",
        steps: 20, cfg: 4, denoise: 1, width: 512, height: 512,
      },
    },
  });
  const saveCalls = fetchMock.mock.calls.filter(([url]) => url === "/api/recipes/from-artifact");
  expect(saveCalls).toHaveLength(1);
  expect(saveCalls[0][1]?.method).toBe("POST");
  expect(JSON.parse(String(saveCalls[0][1]?.body))).toEqual({
    id: "garden-recipe",
    title: "Garden",
    source_artifact_id: 303,
    shared_style: true,
  });
  expect(fetchMock.mock.calls.filter(([url]) => url.includes("/api/gallery/")).map(([url]) => url)).toEqual([
    "/api/gallery/artifacts/303",
  ]);
});

it("uses the stored digest for matching IDs and drops the pin on a changed selection", async () => {
  const fetchMock = vi.fn(async (_url: string, _init?: RequestInit) => response({
    detail: { code: "recipe_resource_mismatch", message: "The stored model differs." },
  }, 409));
  vi.stubGlobal("fetch", fetchMock);
  const pins = [{ resource_id: 86, sha256: "b".repeat(64) }];
  render(<PanelHarness prompt="edited prompt" savedResourcePins={pins} />);
  beginGeneration();
  await screen.findByRole("alert");

  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "87" } });
  fireEvent.click(screen.getByRole("button", { name: "開始生圖" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

  const [first, second] = fetchMock.mock.calls.map(([, init]) => JSON.parse(String(init?.body)).draft);
  expect(first.resource_hashes).toEqual(pins);
  expect(first.positive[0].snapshot).toBe("edited prompt");
  expect(second.resource_selection.checkpoint_id).toBe(87);
  expect(second.resource_hashes).toBeUndefined();
});

it("submits the chosen image count and saves the picked image from the batch", async () => {
  const original = (id: number) => response({
    id, job_id: "job-batch", artifact_type: "image", mime_type: "image/png", source_node_type: "SaveImage",
    artifact_url: "/gallery/" + id + ".png", can_save_as_recipe: true,
  });
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url === "/api/recipes/generate") return response({ job_id: "job-batch", status: "queued" }, 202);
    if (url === "/api/generate/job/job-batch") {
      return response({
        job_id: "job-batch", status: "completed",
        artifacts: [401, 402, 403].map((id) => ({ id, artifact_type: "image", mime_type: "image/png", source_node_type: "SaveImage" })),
      });
    }
    if (url === "/api/gallery/artifacts/401") return original(401);
    if (url === "/api/gallery/artifacts/402") return original(402);
    if (url === "/api/gallery/artifacts/403") return original(403);
    if (url === "/api/recipes/from-artifact") return response({ id: "picked" }, 201);
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<PanelHarness prompt="harbor" />);
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "anima" } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "86" } });
  fireEvent.change(screen.getByLabelText("張數"), { target: { value: "3" } });
  fireEvent.click(screen.getByRole("button", { name: "開始生圖" }));

  expect(await screen.findAllByRole("link", { name: "開啟原圖" })).toHaveLength(3);
  const submitCall = fetchMock.mock.calls.find(([url]) => url === "/api/recipes/generate");
  const body = JSON.parse(String(submitCall?.[1]?.body));
  expect(body.count).toBe(3);
  expect(body.draft.sampling.seed_policy).toBe("random");

  expect(screen.getByRole("button", { name: "已選此張" })).toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: "選此張另存" })[0]);
  fireEvent.change(screen.getByLabelText("配方 ID"), { target: { value: "picked" } });
  fireEvent.change(screen.getByLabelText("配方名稱"), { target: { value: "Picked" } });
  fireEvent.click(screen.getByRole("button", { name: "另存配方" }));
  await screen.findByText(/已儲存配方/);
  const save = fetchMock.mock.calls.find(([url]) => url === "/api/recipes/from-artifact");
  expect(JSON.parse(String(save?.[1]?.body)).source_artifact_id).toBe(402);
});

it("keeps the readable batch images when one Gallery read fails", async () => {
  const original = (id: number) => response({
    id, job_id: "job-partial", artifact_type: "image", mime_type: "image/png", source_node_type: "SaveImage",
    artifact_url: "/gallery/" + id + ".png", can_save_as_recipe: true,
  });
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === "/api/recipes/generate") return response({ job_id: "job-partial", status: "queued" }, 202);
    if (url === "/api/generate/job/job-partial") {
      return response({
        job_id: "job-partial", status: "completed",
        artifacts: [501, 502, 503].map((id) => ({ id, artifact_type: "image", mime_type: "image/png", source_node_type: "SaveImage" })),
      });
    }
    if (url === "/api/gallery/artifacts/501") return original(501);
    if (url === "/api/gallery/artifacts/502") return response({ detail: "Unavailable" }, 503);
    if (url === "/api/gallery/artifacts/503") return original(503);
    throw new Error("Unexpected request: " + url);
  }));
  render(<PanelHarness prompt="harbor" />);
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "anima" } });
  fireEvent.change(screen.getByLabelText("基礎模型"), { target: { value: "86" } });
  fireEvent.change(screen.getByLabelText("張數"), { target: { value: "3" } });
  fireEvent.click(screen.getByRole("button", { name: "開始生圖" }));

  expect(await screen.findByText(/部分原圖/)).toBeInTheDocument();
  expect(screen.getAllByRole("link", { name: "開啟原圖" }).map((link) => link.getAttribute("href")))
    .toEqual(["/gallery/501.png", "/gallery/503.png"]);
});
