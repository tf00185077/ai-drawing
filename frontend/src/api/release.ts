export const releaseId = import.meta.env.VITE_RELEASE_ID as string | undefined;
export const releasePath = "/api/system/release";
export const staleEvent = "ai-drawing-release-stale";

export type Check = {
  id: string; status: string; observed: string | null; reason?: string;
  hint?: string; source?: string; checked_at?: number;
};
export type Snapshot = {
  commit: string; epoch: string; previous?: string; stage: string;
  target?: string; decision_stage?: string; choices?: string[]; authorized?: string[];
  loaded_commit: string; loaded_epoch: string;
  opened: string[]; admitted?: string[]; enabled: string[]; selected: string[]; checks: Check[];
};

async function identity(response: Response, build: string) {
  if (!response.ok) return null;
  const data: Snapshot = await response.json();
  return data.commit === build && data.loaded_commit === build && data.epoch === data.loaded_epoch
    && typeof data.epoch === "string" && data.epoch ? data.epoch : null;
}

/** Pin the serving activation once. A refreshed status must never retag an old draft. */
export function releaseFetch(build: string, send: typeof fetch, onStale: () => void,
  reportBuild?: (build: string, epoch: string) => void): typeof fetch {
  let stale = false;
  function stop() {
    if (!stale) onStale();
    stale = true;
  }
  const pinned = send(releasePath, { cache: "no-store" })
    .then(response => identity(response, build))
    .then(epoch => {
      if (epoch) reportBuild?.(build, epoch);
      return epoch;
    }).catch(() => null);
  return async (input, init) => {
    const request = input instanceof Request ? input : null;
    const url = new URL(request ? request.url : String(input), location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) return send(input, init);
    const epoch = await pinned;
    const method = (init?.method ?? request?.method ?? "GET").toUpperCase();
    if (!epoch) stop();
    if (url.pathname === releasePath && method === "GET") {
      const response = await send(input, { ...init, cache: "no-store" });
      if (response.ok) {
        if ((await identity(response.clone(), build)) !== epoch) stop();
        else if (!stale && epoch) reportBuild?.(build, epoch);
      }
      return response;
    }
    if (stale || !epoch) {
      return new Response(JSON.stringify({ detail: { code: "release_stale",
        message: "此分頁的版本已失效。請先保存輸入內容，再重新載入。" } }),
        { status: 409, headers: { "Content-Type": "application/json" } });
    }
    const headers = new Headers(init?.headers ?? request?.headers);
    headers.set("X-AI-Drawing-Client", "workbench");
    headers.set("X-AI-Drawing-Commit", build);
    headers.set("X-AI-Drawing-Epoch", epoch);
    const response = await send(input, { ...init, headers, redirect: "error" });
    if (response.status === 409) {
      const error = await response.clone().json().catch(() => null);
      if (error?.detail?.code === "release_stale") stop();
    }
    return response;
  };
}
