import { useState, type FormEvent } from "react";
import ExecutionTargetSelect from "../ExecutionTargetSelect";
import type { ExecutionTarget } from "../../types/api";
import { useGenerationJob, type GenerationRun, type RecipeSaveResult } from "./useGenerationJob";

export interface GenerationForm { id: string; display_name: string }

const STATUS_LABELS: Record<string, string> = {
  queued: "排隊中",
  running: "生成中",
  completed: "已完成",
  failed: "失敗",
  cancelled: "已取消",
};

const INPUT_STYLE = "mt-1 w-full rounded-lg border border-slate-600 bg-slate-800 p-2 text-white";
const ERROR_STYLE = "mt-3 text-sm text-red-300";

function SaveRecipeForm({
  result,
  onSave,
}: {
  result: RecipeSaveResult;
  onSave: (id: string, title: string) => void;
}) {
  const [id, setId] = useState("");
  const [title, setTitle] = useState("");

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const recipeId = id.trim().normalize("NFC");
    const recipeTitle = title.trim();
    if (!recipeId || !recipeTitle || result.status === "saving") return;
    onSave(recipeId, recipeTitle);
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
  onSave: (id: string, title: string) => void;
}) {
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
      {run.phase === "finished" && run.original && (
        <div className="mt-3">
          <img
            alt="生成的 PNG 原圖"
            className="mb-2 max-h-64 max-w-full rounded-lg object-contain"
            src={run.original.artifact_url}
          />
          <a href={run.original.artifact_url} target="_blank" rel="noreferrer" className="text-sm text-sky-300">開啟原圖</a>
          {run.original.can_save_as_recipe === true
            ? <SaveRecipeForm key={run.original.id} result={saveResult} onSave={onSave} />
            : <p className="mt-2 text-sm text-slate-300">此原圖沒有可用的配方設定，無法另存為配方。</p>}
        </div>
      )}
    </div>
  );
}

export default function GenerationPanel({
  forms,
  positivePrompt,
  negativePrompt,
  preflight,
}: {
  forms: GenerationForm[];
  positivePrompt: string;
  negativePrompt: string;
  preflight: () => string | null;
}) {
  const [workflow, setWorkflow] = useState("");
  const [seedMode, setSeedMode] = useState("random");
  const [executionTarget, setExecutionTarget] = useState<ExecutionTarget>("local");
  const [preflightError, setPreflightError] = useState("");
  const { run, submit, saveResult, saveOriginalAsRecipe } = useGenerationJob();

  function generate() {
    const error = preflight();
    setPreflightError(error ?? "");
    if (error) return;

    void submit("/api/generate/", {
      template: workflow,
      prompt: positivePrompt,
      negative_prompt: negativePrompt,
      use_workflow_defaults: true,
      seed_mode: seedMode,
      execution_target: executionTarget,
    });
  }

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-900/70 p-5">
      <h2 className="text-lg font-semibold text-white">Workflow 生圖</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-[minmax(0,1fr)_180px_180px_auto]">
        <label className="text-sm text-slate-400">
          Workflow
          <select value={workflow} onChange={(event) => setWorkflow(event.target.value)} className={INPUT_STYLE}>
            <option value="">選擇 workflow</option>
            {forms.map((form) => <option key={form.id} value={form.id}>{form.display_name}</option>)}
          </select>
        </label>
        <label className="text-sm text-slate-400">
          Seed 模式
          <select value={seedMode} onChange={(event) => setSeedMode(event.target.value)} className={INPUT_STYLE}>
            <option value="random">隨機</option>
            <option value="workflow_default">Workflow 預設</option>
          </select>
        </label>
        <ExecutionTargetSelect value={executionTarget} onChange={setExecutionTarget} />
        <button
          type="button"
          disabled={!workflow || !positivePrompt.trim() || run.phase === "submitting"}
          onClick={generate}
          className="self-end rounded-lg bg-violet-600 px-5 py-2.5 font-medium text-white disabled:bg-slate-700"
        >
          開始生圖
        </button>
      </div>
      {preflightError && <p role="alert" className={ERROR_STYLE}>{preflightError}</p>}
      <GenerationResult run={run} saveResult={saveResult} onSave={saveOriginalAsRecipe} />
    </section>
  );
}
