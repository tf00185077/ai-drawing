import { useEffect, useRef, useState } from "react";
import type {
  GalleryArtifactDetail,
  GenerateResponse,
  GenerationArtifactSummary,
  GenerationJobStatus,
  RecipeFromArtifactRequest,
} from "../../types/api";

type OriginalPng = GalleryArtifactDetail & { artifact_url: string };

type FinishedRun = {
  phase: "finished";
  job: GenerateResponse;
  error?: string;
  notice?: string;
  originals?: OriginalPng[];
};

export type GenerationRun =
  | { phase: "idle" }
  | { phase: "submitting" }
  | { phase: "submission_failed"; error: string }
  | { phase: "polling"; job: GenerateResponse; retrying: boolean }
  | FinishedRun;

export type RecipeSaveResult =
  | { status: "idle" | "saving" }
  | { status: "failed"; error: string }
  | { status: "saved"; id: string };

interface ActiveRun {
  controller: AbortController;
  submitting: boolean;
  saving: boolean;
  originals?: OriginalPng[];
}

const POLL_DELAY_MS = 1500;

function waitForNextPoll(signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const finish = () => {
      window.clearTimeout(timer);
      signal.removeEventListener("abort", finish);
      resolve();
    };
    const timer = window.setTimeout(finish, POLL_DELAY_MS);
    signal.addEventListener("abort", finish, { once: true });
  });
}

class GenerationRequestError extends Error {}

function failureText(code: unknown, message: unknown, hint: unknown): string {
  return [code, message, hint].filter((part): part is string => typeof part === "string" && !!part.trim()).join(" · ");
}

async function requestJson<T>(path: string, signal: AbortSignal, body?: object): Promise<T> {
  const options: RequestInit = body === undefined ? { signal } : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    const fallback = "HTTP " + response.status;
    const message = typeof detail?.message === "string" ? detail.message : fallback;
    throw new GenerationRequestError(failureText(detail?.code, message, detail?.hint));
  }
  return data as T;
}

function isCanonicalPng(artifact: GenerationArtifactSummary): boolean {
  return Number.isSafeInteger(artifact.id) && artifact.id > 0
    && artifact.source_node_type === "SaveImage"
    && artifact.artifact_type === "image" && artifact.mime_type === "image/png";
}

async function readOriginal(job: GenerationJobStatus, artifactId: number, signal: AbortSignal): Promise<OriginalPng | null> {
  const detail = await requestJson<GalleryArtifactDetail>("/api/gallery/artifacts/" + artifactId, signal);
  if (
    detail?.id !== artifactId || detail.job_id !== job.job_id || !isCanonicalPng(detail)
    || typeof detail.artifact_url !== "string" || !detail.artifact_url.trim()
  ) {
    return null;
  }
  return { ...detail, artifact_url: detail.artifact_url };
}

async function readOriginals(job: GenerationJobStatus, signal: AbortSignal): Promise<Pick<FinishedRun, "originals" | "notice">> {
  const candidates = job.artifacts?.filter(isCanonicalPng) ?? [];
  if (candidates.length === 0) {
    return { notice: "此工作沒有 SaveImage PNG 原圖，無法另存為配方。" };
  }
  const read = await Promise.allSettled(candidates.map((artifact) => readOriginal(job, artifact.id, signal)));
  const originals = read.flatMap((result) => result.status === "fulfilled" && result.value ? [result.value] : []);
  if (originals.length === 0) return { notice: "圖庫沒有提供這個工作的 PNG 原圖連結。" };
  return {
    originals,
    ...(originals.length < candidates.length ? { notice: "圖庫沒有提供部分原圖的連結。" } : {}),
  };
}

export function useGenerationJob() {
  const active = useRef<ActiveRun | null>(null);
  const [run, setRun] = useState<GenerationRun>({ phase: "idle" });
  const [saveResult, setSaveResult] = useState<RecipeSaveResult>({ status: "idle" });

  useEffect(() => () => active.current?.controller.abort(), []);

  async function followJob(accepted: GenerateResponse, operation: ActiveRun) {
    const signal = operation.controller.signal;
    const jobUrl = "/api/generate/job/" + encodeURIComponent(accepted.job_id);
    let lastStatus = accepted;
    setRun({ phase: "polling", job: lastStatus, retrying: false });

    while (!signal.aborted) {
      let job: GenerationJobStatus;
      try {
        job = await requestJson<GenerationJobStatus>(jobUrl, signal);
        if (signal.aborted) return;
        if (job?.job_id !== accepted.job_id || typeof job.status !== "string") {
          throw new GenerationRequestError("工作狀態與提交的 Job ID 不符。");
        }
      } catch {
        if (signal.aborted) return;
        setRun({ phase: "polling", job: lastStatus, retrying: true });
        await waitForNextPoll(signal);
        continue;
      }

      lastStatus = job;
      if (job.status === "queued" || job.status === "running") {
        setRun({ phase: "polling", job, retrying: false });
        await waitForNextPoll(signal);
        continue;
      }
      if (job.status !== "completed") {
        const error = failureText(job.failure_code, job.error, job.failure_hint);
        setRun({ phase: "finished", job, error: error || (job.status === "failed" ? "生圖失敗。" : undefined) });
        return;
      }

      setRun({ phase: "finished", job, notice: "正在讀取圖庫原圖…" });
      try {
        const result = await readOriginals(job, signal);
        if (signal.aborted) return;
        operation.originals = result.originals;
        setRun({ phase: "finished", job, ...result });
      } catch (error) {
        if (signal.aborted) return;
        const detail = error instanceof GenerationRequestError ? " " + error.message : "";
        setRun({ phase: "finished", job, notice: "無法從圖庫讀取 PNG 原圖。" + detail });
      }
      return;
    }
  }

  async function submit(path: string, body: object) {
    if (active.current?.submitting) return;
    active.current?.controller.abort();
    const operation: ActiveRun = { controller: new AbortController(), submitting: true, saving: false };
    active.current = operation;
    setRun({ phase: "submitting" });
    setSaveResult({ status: "idle" });

    const signal = operation.controller.signal;
    let job: GenerateResponse;
    try {
      job = await requestJson<GenerateResponse>(path, signal, body);
      if (signal.aborted) return;
      if (typeof job?.job_id !== "string" || !job.job_id || typeof job.status !== "string") {
        throw new GenerationRequestError("提交回應沒有可追蹤的 Job ID。請先檢查佇列。");
      }
    } catch (error) {
      if (!signal.aborted) {
        setRun({
          phase: "submission_failed",
          error: error instanceof GenerationRequestError
            ? error.message
            : "無法確認生圖是否已提交。請先檢查佇列。",
        });
      }
      return;
    } finally {
      operation.submitting = false;
    }
    await followJob(job, operation);
  }

  async function saveOriginalAsRecipe(artifactId: number, id: string, title: string, sharedStyle: boolean) {
    const operation = active.current;
    const original = operation?.originals?.find((item) => item.id === artifactId);
    if (!operation || original?.can_save_as_recipe !== true || operation.saving) return;

    operation.saving = true;
    const signal = operation.controller.signal;
    const body: RecipeFromArtifactRequest = {
      id, title, source_artifact_id: original.id, shared_style: sharedStyle,
    };
    setSaveResult({ status: "saving" });
    try {
      await requestJson("/api/recipes/from-artifact", signal, body);
      if (signal.aborted) return;
      setSaveResult({ status: "saved", id });
      return id;
    } catch (error) {
      if (!signal.aborted) {
        setSaveResult({
          status: "failed",
          error: error instanceof GenerationRequestError ? error.message : "無法確認配方是否已儲存。請先檢查該配方 ID。",
        });
      }
    } finally {
      operation.saving = false;
    }
  }

  return { run, submit, saveResult, saveOriginalAsRecipe };
}
