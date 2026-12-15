import { useState, type FormEvent } from "react";
import type {
  GenerationForm, GenerationFormsResponse, PromptFragment, RecipeImageInputs, RecipeResource, RecipeResourceHash,
} from "../../types/api";
import { getWorkflowClipboard } from "./promptLibraryApi";
import {
  RECIPE_FIELD_LABELS, RECIPE_NUMBER_RANGES, recipeInputsFromEditor, resourcesFor, samplingValue,
  type RecipeGenerationEditor,
} from "./recipeGenerationForm";
import { useGenerationJob, type GenerationRun, type RecipeSaveResult } from "./useGenerationJob";

const STATUS_LABELS: Record<string, string> = {
  queued: "排隊中",
  running: "生成中",
  completed: "已完成",
  failed: "失敗",
  cancelled: "已取消",
};

const INPUT_STYLE = "mt-1 w-full rounded-lg border border-slate-600 bg-slate-800 p-2 text-white";
const ERROR_STYLE = "mt-3 text-sm text-red-300";
const MAX_IMAGES = 8;

type CopyState = { phase: "idle" | "pending" | "success" } | { phase: "failed"; error: string };

export function SaveRecipeForm({
  result,
  onSave,
}: {
  result: RecipeSaveResult;
  onSave: (id: string, title: string, sharedStyle: boolean) => void;
}) {
  const [id, setId] = useState("");
  const [title, setTitle] = useState("");
  const [sharedStyle, setSharedStyle] = useState(false);

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const recipeId = id.trim().normalize("NFC");
    const recipeTitle = title.trim();
    if (!recipeId || !recipeTitle || result.status === "saving") return;
    onSave(recipeId, recipeTitle, sharedStyle);
  }

  return (
    <form onSubmit={save} className="mt-3">
      <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] md:items-end">
        <label className="text-sm text-slate-400">
          配方 ID
          <input className={INPUT_STYLE} value={id} required onChange={(event) => setId(event.target.value)} />
        </label>
        <label className="text-sm text-slate-400">
          配方名稱
          <input className={INPUT_STYLE} value={title} required onChange={(event) => setTitle(event.target.value)} />
        </label>
        <button
          className="rounded-lg bg-violet-700 px-4 py-2.5 text-sm font-medium text-white disabled:bg-slate-700"
          disabled={!id.trim() || !title.trim() || result.status === "saving"}
          type="submit"
        >
          {result.status === "saving" ? "正在儲存…" : "另存配方"}
        </button>
      </div>
      <div className="mt-2 text-sm text-slate-300">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={sharedStyle} disabled={result.status === "saving"} onChange={(event) => setSharedStyle(event.target.checked)} />
          分享至 Discord /draw
        </label>
        <p className="mt-1 text-slate-400">伺服器中可執行 /draw 的成員皆可使用。</p>
      </div>
      {result.status === "failed" && <p role="alert" className={ERROR_STYLE}>{result.error}</p>}
      {result.status === "saved" && <p role="status" className="mt-3 text-sm text-emerald-300">已儲存配方 {result.id}</p>}
    </form>
  );
}

function GenerationResult({
  run,
  saveResult,
  onSave,
}: {
  run: GenerationRun;
  saveResult: RecipeSaveResult;
  onSave: (artifactId: number, id: string, title: string, sharedStyle: boolean) => void;
}) {
  const [chosenId, setChosenId] = useState<number | null>(null);
  if (run.phase === "idle") return null;
  if (run.phase === "submitting") return <p role="status" className="mt-3 text-sm text-slate-300">正在提交生圖…</p>;
  if (run.phase === "submission_failed") return <p role="alert" className={ERROR_STYLE}>{run.error}</p>;

  const jobStatus = STATUS_LABELS[run.job.status] ?? "工作已結束";
  return (
    <div className="mt-3">
      <p role="status" className="text-sm text-slate-300">Job {run.job.job_id} · {jobStatus}</p>
      {run.phase === "polling" && run.retrying && (
        <p role="status" className="mt-2 text-sm text-amber-200">暫時無法取得狀態，正在重試同一個工作。</p>
      )}
      {run.phase === "finished" && run.error && <p role="alert" className={ERROR_STYLE}>{run.error}</p>}
      {run.phase === "finished" && run.notice && (
        <p role="status" className="mt-2 text-sm text-slate-300">{run.notice}</p>
      )}
      {run.phase === "finished" && run.originals && run.originals.length > 0 && (() => {
        const originals = run.originals;
        const chosen = originals.find((item) => item.id === chosenId) ?? originals[0];
        return (
          <div className="mt-3">
            <div className="flex flex-wrap gap-3">
              {originals.map((original, index) => (
                <div key={original.id} className={"rounded-lg p-1 " + (originals.length > 1 && original.id === chosen.id ? "ring-2 ring-violet-500" : "")}>
                  <img
                    alt={originals.length > 1 ? "生成的 PNG 原圖 " + (index + 1) : "生成的 PNG 原圖"}
                    className="mb-2 max-h-64 max-w-full rounded-lg object-contain"
                    src={original.artifact_url}
                  />
                  <div className="flex gap-3 text-sm">
                    <a href={original.artifact_url} target="_blank" rel="noreferrer" className="text-sky-300">開啟原圖</a>
                    {originals.length > 1 && (
                      <button type="button" className="text-violet-300" onClick={() => setChosenId(original.id)}>
                        {original.id === chosen.id ? "已選此張" : "選此張另存"}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
            {chosen.can_save_as_recipe === true
              ? <SaveRecipeForm key={chosen.id} result={saveResult} onSave={(id, title, shared) => onSave(chosen.id, id, title, shared)} />
              : <p className="mt-2 text-sm text-slate-300">此原圖沒有可用的配方設定，無法另存為配方。</p>}
          </div>
        );
      })()}
    </div>
  );
}

interface GenerationPanelProps {
  forms: GenerationForm[];
  resources: RecipeResource[];
  capabilitySource: GenerationFormsResponse["capability_source"];
  editor: RecipeGenerationEditor;
  onEditorChange: (editor: RecipeGenerationEditor) => void;
  positive: PromptFragment[];
  negative: PromptFragment[];
  onInsertTrigger: (word: string) => void;
  onRecipeSaved: (id: string) => void;
  preflight: () => string | null;
  disabledReason?: string;
  savedResourcePins?: readonly RecipeResourceHash[];
  savedReplaceableSnapshots?: readonly string[] | null;
  replaceablePositions?: number[];
}

function ResourceSelect({
  label, value, options, onChange,
}: {
  label: string;
  value: number | null;
  options: RecipeResource[];
  onChange: (value: number | null) => void;
}) {
  return (
    <label className="text-sm text-slate-400">
      {label}
      <select className={INPUT_STYLE} value={value ?? ""} onChange={(event) => onChange(event.target.value ? Number(event.target.value) : null)}>
        <option value="">請選擇</option>
        {value !== null && !options.some((option) => option.resource_id === value) && (
          <option value={value} disabled>資源 {value} 無法使用</option>
        )}
        {options.map((option) => (
          <option value={option.resource_id} key={option.resource_id}>{option.resource_name}（{option.resource_id}）</option>
        ))}
      </select>
    </label>
  );
}

export default function GenerationPanel({
  forms, resources, capabilitySource, editor, onEditorChange, positive, negative,
  onInsertTrigger, onRecipeSaved, preflight, disabledReason, savedResourcePins, savedReplaceableSnapshots, replaceablePositions,
}: GenerationPanelProps) {
  const [preflightError, setPreflightError] = useState("");
  const [count, setCount] = useState("1");
  const [copyState, setCopyState] = useState<CopyState>({ phase: "idle" });
  const { run, submit, saveResult, saveOriginalAsRecipe } = useGenerationJob();
  const selectableForms = forms.filter((form) => !!form.recipe);
  const form = selectableForms.find((item) => item.id === editor.template);
  const recipe = form?.recipe;
  const availableLoras = form ? resourcesFor(form, resources, "lora") : [];
  const { inputs, error } = recipeInputsFromEditor(editor, forms, resources);
  const fixedSeed = editor.sampling.seed_policy === "fixed";
  const parsedCount = Number(count);
  const imageCount = fixedSeed ? 1 : parsedCount;
  const countError = !fixedSeed && !(Number.isInteger(parsedCount) && parsedCount >= 1 && parsedCount <= MAX_IMAGES)
    ? "張數須為 1 至 " + MAX_IMAGES + " 的整數。" : null;
  const draftBlocked = disabledReason ?? error;
  const blocked = draftBlocked ?? countError;
  const triggerWords = [...new Set(
    editor.loras.flatMap((lora) => availableLoras.find((entry) => entry.resource_id === lora.resource_id)?.trigger_words ?? []),
  )];

  function updateLora(index: number, patch: Partial<RecipeGenerationEditor["loras"][number]>) {
    onEditorChange({ ...editor, loras: editor.loras.map((lora, i) => i === index ? { ...lora, ...patch } : lora) });
  }

  function moveLora(index: number, direction: -1 | 1) {
    const loras = [...editor.loras];
    const target = index + direction;
    [loras[index], loras[target]] = [loras[target], loras[index]];
    onEditorChange({ ...editor, loras });
  }

  function prepareDraft(): RecipeImageInputs | null {
    if (!inputs || disabledReason || !positive.length) return null;
    const issue = preflight();
    setPreflightError(issue ?? "");
    if (issue) return null;
    const selection = inputs.resource_selection;
    const ids = [selection.checkpoint_id, ...selection.loras.map((entry) => entry.resource_id)];
    const pinsMatch = savedResourcePins?.length === ids.length
      && savedResourcePins.every((pin, index) => pin.resource_id === ids[index]);
    const snapshots = new Set(positive.map((fragment) => fragment.snapshot));
    const replaceable = savedReplaceableSnapshots?.filter((snapshot) => snapshots.has(snapshot));
    return {
      ...inputs, positive, negative,
      ...(pinsMatch ? { resource_hashes: [...savedResourcePins] } : {}),
      ...(replaceable ? { replaceable_snapshots: replaceable } : {}),
      ...(replaceablePositions && { replaceable_positions: replaceablePositions }),
    };
  }

  function generate() {
    const draft = prepareDraft();
    if (draft) void submit("/api/recipes/generate", {
      draft,
      ...(imageCount > 1 ? { count: imageCount } : {}),
    });
  }

  async function copyWorkflow() {
    if (copyState.phase === "pending") return;
    setCopyState({ phase: "idle" });
    const draft = prepareDraft();
    if (!draft) return;

    const clipboard = navigator.clipboard;
    const supportsItems = typeof ClipboardItem === "function" && typeof clipboard?.write === "function";
    if (!supportsItems && typeof clipboard?.writeText !== "function") {
      setCopyState({
        phase: "failed",
        error: "此瀏覽器無法寫入剪貼簿。請從 http://127.0.0.1:5173 開啟 Workbench 並允許剪貼簿存取。",
      });
      return;
    }

    setCopyState({ phase: "pending" });
    try {
      const workflow = getWorkflowClipboard(draft);
      if (supportsItems) {
        // Begin the write in the click handler while the browser grants user activation.
        const data = workflow.then((text) => new Blob([text], { type: "text/plain" }));
        // A browser can reject the write before consuming the promised data.
        void data.catch(() => {});
        await Promise.all([workflow, clipboard.write([new ClipboardItem({ "text/plain": data })])]);
      } else {
        await clipboard.writeText(await workflow);
      }
      setCopyState({ phase: "success" });
    } catch (reason) {
      const error = reason instanceof Error && reason.name === "NotAllowedError"
        ? "瀏覽器拒絕寫入剪貼簿。請允許這個頁面的剪貼簿存取後再試。"
        : `複製工作流失敗。${reason instanceof Error ? reason.message : "請稍後重試。"}`;
      setCopyState({ phase: "failed", error });
    }
  }

  async function saveRecipe(artifactId: number, id: string, title: string, sharedStyle: boolean) {
    const saved = await saveOriginalAsRecipe(artifactId, id, title, sharedStyle);
    if (saved) onRecipeSaved(saved);
  }

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-900/70 p-5">
      <h2 className="text-lg font-semibold text-white">配方生圖</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <label className="text-sm text-slate-400">
          Workflow
          <select
            value={editor.template}
            onChange={(event) => onEditorChange({ ...editor, template: event.target.value })}
            className={INPUT_STYLE}
          >
            <option value="">選擇 Workflow</option>
            {editor.template && !form && <option value={editor.template} disabled>{editor.template}（不支援）</option>}
            {selectableForms.map((item) => <option key={item.id} value={item.id}>{item.display_name}</option>)}
          </select>
        </label>
        {form && (
          <ResourceSelect
            label="基礎模型"
            value={editor.checkpoint_id}
            options={resourcesFor(form, resources, "base")}
            onChange={(checkpoint_id) => onEditorChange({ ...editor, checkpoint_id })}
          />
        )}
      </div>

      {form && recipe && (
        <>
          <div className="mt-3 text-sm text-slate-400">
            {capabilitySource === "live" ? "選項來自 ComfyUI" : "使用 Workflow 預設選項"}
            {recipe.fixed_components.text_encoder && <p>固定文字編碼器 · {recipe.fixed_components.text_encoder}</p>}
            {recipe.fixed_components.vae && <p>固定 VAE · {recipe.fixed_components.vae}</p>}
          </div>
          <fieldset className="mt-4 space-y-3">
            <legend className="text-sm font-semibold text-white">LoRA</legend>
            {recipe.max_loras === 0 && editor.loras.length === 0 && (
              <p className="text-sm text-slate-400">此 Workflow 不使用 LoRA。</p>
            )}
            {editor.loras.map((lora, index) => (
              <div key={index} className="flex flex-wrap items-end gap-3 rounded-lg border border-slate-700 p-3">
                <ResourceSelect label={"LoRA " + (index + 1)} value={lora.resource_id} options={availableLoras} onChange={(resource_id) => updateLora(index, { resource_id })} />
                {recipe.lora_strength_fields.map((field) => (
                  <label key={field} className="w-28 text-sm text-slate-400">
                    {field === "strength_model" ? "模型強度" : "CLIP 強度"}
                    <input type="number" min={0} max={2} step="any" className={INPUT_STYLE} value={lora[field]} onChange={(event) => updateLora(index, { [field]: event.target.value })} />
                  </label>
                ))}
                <button type="button" className="text-sm text-slate-300 disabled:opacity-50" disabled={index === 0} onClick={() => moveLora(index, -1)}>上移</button>
                <button type="button" className="text-sm text-slate-300 disabled:opacity-50" disabled={index === editor.loras.length - 1} onClick={() => moveLora(index, 1)}>下移</button>
                <button type="button" className="text-sm text-red-300" onClick={() => onEditorChange({ ...editor, loras: editor.loras.filter((_, i) => i !== index) })}>移除</button>
              </div>
            ))}
            {(recipe.max_loras === null || editor.loras.length < recipe.max_loras) && (
              <button
                type="button"
                className="rounded-lg bg-slate-700 px-3 py-2 text-sm text-white"
                onClick={() => onEditorChange({ ...editor, loras: [...editor.loras, { resource_id: null, strength_model: "1", strength_clip: "1" }] })}
              >加入 LoRA</button>
            )}
            {triggerWords.length > 0 && (
              <div className="flex flex-wrap gap-2 text-sm text-slate-300">
                {triggerWords.map((word) => (
                  <button key={word} type="button" className="rounded-lg bg-sky-900 px-2 py-1" onClick={() => onInsertTrigger(word)}>
                    加入觸發詞 · {word}
                  </button>
                ))}
              </div>
            )}
          </fieldset>
          <div className="mt-4 grid gap-3 md:grid-cols-3">
            {recipe.fields.some((field) => field.name === "seed") && (
              <label className="text-sm text-slate-400">
                Seed 模式
                <select
                  className={INPUT_STYLE}
                  value={editor.sampling.seed_policy}
                  onChange={(event) => {
                    const seed_policy = event.target.value === "fixed" ? "fixed" : "random";
                    onEditorChange({ ...editor, sampling: { ...editor.sampling, seed_policy } });
                  }}
                >
                  <option value="random">隨機</option>
                  <option value="fixed">固定</option>
                </select>
              </label>
            )}
            {recipe.fields.map((field) => {
              if (field.name === "seed" && editor.sampling.seed_policy !== "fixed") return null;
              const value = samplingValue(editor, form, field.name);
              const onChange = (next: string) => onEditorChange({ ...editor, sampling: { ...editor.sampling, [field.name]: next } });
              const range = field.kind === "number" ? RECIPE_NUMBER_RANGES[field.name as keyof typeof RECIPE_NUMBER_RANGES] : undefined;
              return (
                <label key={field.name} className="text-sm text-slate-400">
                  {RECIPE_FIELD_LABELS[field.name]}
                  {field.kind === "select" ? (
                    <select className={INPUT_STYLE} value={value} onChange={(event) => onChange(event.target.value)}>
                      {value && !field.options?.includes(value) && <option value={value} disabled>{value}（不支援）</option>}
                      {field.options?.map((option) => <option value={option} key={option}>{option}</option>)}
                    </select>
                  ) : (
                    <input
                      className={INPUT_STYLE}
                      type={field.kind === "seed" ? "text" : "number"}
                      inputMode={field.kind === "seed" ? "numeric" : undefined}
                      min={field.minimum ?? range?.[0]}
                      max={field.maximum ?? range?.[1]}
                      step={field.step ?? (field.name === "cfg" || field.name === "denoise" ? "any" : 1)}
                      value={value}
                      onChange={(event) => onChange(event.target.value)}
                    />
                  )}
                </label>
              );
            })}
          </div>
        </>
      )}
      {blocked && <p className="mt-3 text-sm text-amber-200">{blocked}</p>}
      {preflightError && <p role="alert" className={ERROR_STYLE}>{preflightError}</p>}
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="w-28 text-sm text-slate-400">
          張數
          <input
            type="number" min={1} max={MAX_IMAGES} step={1}
            className={INPUT_STYLE}
            disabled={fixedSeed}
            value={fixedSeed ? "1" : count}
            onChange={(event) => setCount(event.target.value)}
          />
        </label>
        <button
          type="button"
          disabled={!!blocked || !positive.length || run.phase === "submitting"}
          onClick={generate}
          className="rounded-lg bg-violet-600 px-5 py-2.5 font-medium text-white disabled:bg-slate-700"
        >開始生圖</button>
        <button
          type="button"
          disabled={!!draftBlocked || !positive.length || copyState.phase === "pending"}
          onClick={() => void copyWorkflow()}
          className="rounded-lg bg-slate-700 px-5 py-2.5 font-medium text-white disabled:text-slate-400"
        >複製工作流</button>
        {fixedSeed && <p className="text-sm text-slate-400">固定 Seed 時每次只生成 1 張；要多張請改用隨機 Seed。</p>}
      </div>
      {copyState.phase === "pending" && <p role="status" className="mt-3 text-sm text-slate-300">正在複製工作流…</p>}
      {copyState.phase === "failed" && <p role="alert" className={ERROR_STYLE}>{copyState.error}</p>}
      {copyState.phase === "success" && (
        <p role="status" className="mt-3 text-sm text-emerald-300">
          已複製工作流。請在 ComfyUI 開啟空白工作流，點一下畫布後按 Ctrl+V。
        </p>
      )}
      <GenerationResult run={run} saveResult={saveResult} onSave={saveRecipe} />
    </section>
  );
}
