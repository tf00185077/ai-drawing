/**
 * Phase 10: daily Patreon publishing control page.
 * Sections: unbatched pool, batches by status, queue, settings, attempts/errors.
 * Reordering uses native HTML5 drag-and-drop plus up/down buttons.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "../api/publishing";
import BatchFolderPanel, { patreonPostLink } from "../components/BatchFolderPanel";
import { batchLabels } from "../types/publishing";
import type {
  BatchStatus,
  PublishBatch,
  PublishAttempt,
  PublishSettings,
  PublishingState,
} from "../types/publishing";

function canEdit(batch: PublishBatch, state: PublishingState) {
  return state.folders_enabled || ["draft", "ready", "failed"].includes(batch.status);
}
const STATUS_ORDER: BatchStatus[] = ["draft", "ready", "failed", "needs_check", "publishing", "published"];

const IMAGE_MIME = "application/x-publish-image";
const BATCH_MIME = "application/x-publish-batch";

type ImageDrag = { imageId: number; from: number | null };

function moveItem<T>(list: T[], from: number, to: number): T[] {
  if (from < 0 || to < 0 || from >= list.length || to >= list.length) return list;
  const next = list.slice();
  const [it] = next.splice(from, 1);
  next.splice(to, 0, it);
  return next;
}

const thumbCache = new Map<number, string | null>();

function Thumb({ imageId }: { imageId: number }) {
  const [url, setUrl] = useState<string | null>(thumbCache.get(imageId) ?? null);
  useEffect(() => {
    if (thumbCache.has(imageId)) return;
    let cancelled = false;
    fetch(`/api/gallery/${imageId}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((d) => {
        const u = d ? d.image_url || (d.image_path ? `/gallery/${encodeURIComponent(d.image_path)}` : null) : null;
        thumbCache.set(imageId, u);
        if (!cancelled) setUrl(u);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [imageId]);
  return (
    <div className="w-20 h-20 bg-slate-800 rounded overflow-hidden flex items-center justify-center text-xs text-slate-500">
      {url ? <img src={url} alt={`#${imageId}`} className="w-full h-full object-cover" /> : `#${imageId}`}
    </div>
  );
}

const btn = "px-2 py-1 rounded border border-slate-600 text-sm hover:bg-slate-800 disabled:opacity-50";
const btnPrimary = "px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-sm disabled:opacity-50";
const input = "px-2 py-1 rounded bg-slate-800 border border-slate-600 text-white text-sm";

export default function Publishing() {
  const [state, setState] = useState<PublishingState | null>(null);
  const [attempts, setAttempts] = useState<PublishAttempt[]>([]);
  const [error, setError] = useState<{ message: string; hint: string } | null>(null);
  const [selectedPool, setSelectedPool] = useState<number[]>([]);
  const latestRead = useRef(0);

  const reload = useCallback(async () => {
    const read = ++latestRead.current;
    const [current, history] = await Promise.all([api.getState(), api.getAttempts()]);
    if (read !== latestRead.current) return;
    setState(current);
    setAttempts(history);
    setSelectedPool((selected) => selected.filter((id) => current.pool.includes(id)));
  }, []);

  const run = useCallback(
    async (fn: () => Promise<unknown>) => {
      setError(null);
      try {
        await fn();
        await reload();
      } catch (e) {
        if (e instanceof api.PublishingApiError) setError({ message: e.message, hint: e.hint });
        else setError({ message: e instanceof Error ? e.message : "請求失敗", hint: "" });
        // Re-sync so the screen reflects what the Backend actually holds.
        reload().catch(() => {});
      }
    },
    [reload],
  );

  const refresh = useCallback(() => {
    setError(null);
    return reload().catch((e) => setError({ message: e.message, hint: e.hint }));
  }, [reload]);

  useEffect(() => { refresh(); }, [refresh]);

  if (!state) {
    return (
      <div>
        <h1 className="text-2xl font-bold text-white">發佈</h1>
        {error ? <>
          <ErrorBanner error={error} />
          <button className={btn} onClick={refresh}>重新整理</button>
        </> : <p className="mt-4 text-slate-500">載入中...</p>}
      </div>
    );
  }

  const batchById = new Map(state.batches.map((b) => [b.id, b]));
  const queue = state.batches
    .filter((b) => (b.status === "ready" || b.status === "failed") && b.queue_position != null)
    .sort((a, b) => (a.queue_position ?? 0) - (b.queue_position ?? 0));

  /** Move an image to a batch (or to the pool when target is null) at an optional index. */
  const moveImage = (drag: ImageDrag, target: number | null, index?: number) =>
    run(async () => {
      const { imageId, from } = drag;
      const source = from === null ? undefined : batchById.get(from);
      if (from !== null && (!source || !canEdit(source, state))) return;
      if (target === null) {
        if (source) await api.setBatchImages(
          source.id, source.image_ids.filter((id) => id !== imageId), source.image_ids, { [imageId]: from },
        );
        return;
      }
      const destination = batchById.get(target);
      if (!destination || !canEdit(destination, state)) return;
      const order = destination.image_ids.filter((id) => id !== imageId);
      order.splice(index ?? order.length, 0, imageId);
      await api.setBatchImages(target, order, destination.image_ids, { [imageId]: from });
    });

  const reorderQueue = (ids: number[]) => run(() => api.setQueue(ids));

  const batchesByStatus = STATUS_ORDER.map((st) => ({
    status: st,
    batches: state.batches.filter((b) => b.status === st),
  })).filter((g) => g.batches.length > 0);

  return (
    <div className="space-y-8">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-bold text-white">發佈</h1>
          <button className={btn} onClick={refresh}>重新整理</button>
          <a className="text-sm text-emerald-400 hover:underline" href="/gallery">返回圖庫</a>
        </div>
        <p className="text-slate-400 mt-1">
          今日開放領取時間 {state.next_run.time.replace("T", " ")}
          {state.next_run.batch_id != null && `（批次 #${state.next_run.batch_id}）`}
          {state.settings.paused && <span className="ml-2 text-amber-500">已暫停</span>}
        </p>
      </div>

      {error && <ErrorBanner error={error} />}
      {state.folders_enabled && state.folder_error && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded border border-amber-600 bg-amber-950/40 px-3 py-2 text-sm text-amber-300">
          工作資料夾同步未完成 · {state.folder_error}
          <button className={btn} onClick={() => run(api.retryFolders)}>重試全部本機同步</button>
        </div>
      )}

      <section>
        <h2 className="text-lg font-semibold text-white">未分批圖片（{state.pool.length}）</h2>
        <div
          className="mt-2 flex flex-wrap gap-3 min-h-24 p-2 rounded border border-dashed border-slate-700"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            const raw = e.dataTransfer.getData(IMAGE_MIME);
            if (raw) moveImage(JSON.parse(raw), null);
          }}
        >
          {state.pool.length === 0 && <p className="text-slate-500 text-sm">沒有未分批的已核准圖片。</p>}
          {state.pool.map((id) => (
            <div
              key={id}
              draggable
              onDragStart={(e) => e.dataTransfer.setData(IMAGE_MIME, JSON.stringify({ imageId: id, from: null }))}
              className="space-y-1"
            >
              <Thumb imageId={id} />
              <div className="flex items-center gap-1 text-xs">
                <input
                  type="checkbox"
                  aria-label={`選取 #${id}`}
                  checked={selectedPool.includes(id)}
                  onChange={(e) =>
                    setSelectedPool((s) => (e.target.checked ? [...s, id] : s.filter((x) => x !== id)))
                  }
                />
                <span className="text-slate-400">#{id}</span>
                <button className={btn} onClick={() => run(() => api.withdrawApprovals([id]))}>
                  撤回核准
                </button>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-2 flex gap-2">
          <button
            className={btnPrimary}
            onClick={() =>
              run(async () => {
                await api.createBatch(undefined, selectedPool);
                setSelectedPool([]);
              })
            }
          >
            {selectedPool.length > 0 ? `用選取的 ${selectedPool.length} 張建立批次` : "建立空批次"}
          </button>
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold text-white">佇列（{queue.length}）</h2>
        {queue.length === 0 && <p className="mt-2 text-slate-500 text-sm">佇列是空的。把批次標為就緒後會排入。</p>}
        <ol className="mt-2 space-y-1">
          {queue.map((b, i) => (
            <li
              key={b.id}
              draggable
              onDragStart={(e) => e.dataTransfer.setData(BATCH_MIME, String(b.id))}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                const raw = e.dataTransfer.getData(BATCH_MIME);
                if (!raw) return;
                const from = queue.findIndex((q) => q.id === Number(raw));
                if (from >= 0) reorderQueue(moveItem(queue, from, i).map((q) => q.id));
              }}
              className="flex items-center gap-2 px-3 py-2 rounded border border-slate-700 bg-slate-900/50"
            >
              <span className="text-slate-500 w-6">{i + 1}.</span>
              <span className="flex-1 text-white">
                {b.name || `批次 #${b.id}`}（{b.image_ids.length} 張）
                {b.status === "failed" && <span className="ml-2 text-amber-500">失敗 {b.last_error_code}</span>}
              </span>
              <button
                className={btn}
                aria-label={`佇列上移 #${b.id}`}
                disabled={i === 0}
                onClick={() => reorderQueue(moveItem(queue, i, i - 1).map((q) => q.id))}
              >
                上移
              </button>
              <button
                className={btn}
                aria-label={`佇列下移 #${b.id}`}
                disabled={i === queue.length - 1}
                onClick={() => reorderQueue(moveItem(queue, i, i + 1).map((q) => q.id))}
              >
                下移
              </button>
            </li>
          ))}
        </ol>
      </section>

      <section>
        <h2 className="text-lg font-semibold text-white">批次</h2>
        {batchesByStatus.length === 0 && <p className="mt-2 text-slate-500 text-sm">還沒有批次。</p>}
        {batchesByStatus.map((g) => (
          <div key={g.status} className="mt-4">
            <h3 className="text-slate-300 font-medium">
              {batchLabels[g.status]}（{g.batches.length}）
            </h3>
            <div className="mt-2 space-y-3">
              {g.batches.map((b) => (
                <BatchCard key={b.id} batch={b} state={state} run={run} moveImage={moveImage} refresh={refresh} />
              ))}
            </div>
          </div>
        ))}
      </section>

      <SettingsForm key={JSON.stringify(state.settings)} settings={state.settings} run={run} />

      <section>
        <h2 className="text-lg font-semibold text-white">發佈紀錄與錯誤</h2>
        {attempts.length === 0 && <p className="mt-2 text-slate-500 text-sm">沒有發佈紀錄。</p>}
        <ul className="mt-2 space-y-2">
          {attempts.map((n) => (
            <li key={n.attempt_id} className="flex items-start gap-3 px-3 py-2 rounded border border-slate-700">
              <div className="flex-1 text-sm">
                <div className="text-white">
                  嘗試 #{n.attempt_id}
                  {n.batch_id != null && `，批次 #${n.batch_id}`}：{n.outcome ?? "進行中"}
                </div>
                {n.error_code && <div className="text-amber-500">錯誤：{n.error_code}{n.error_hint && " · " + n.error_hint}</div>}
                {n.post_url && <div className="text-slate-400 break-all">貼文：{n.post_url}</div>}
                {n.batch_id != null && state.folders_enabled && (
                  <a className="text-sky-300 hover:underline" href={`#history-${n.batch_id}`}>查看批次上傳紀錄</a>
                )}
                {n.draft_url && <div className="text-slate-400 break-all">草稿：{n.draft_url}</div>}
                <div className="text-slate-500">{n.started_at.slice(0, 19).replace("T", " ")}</div>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function ErrorBanner({ error }: { error: { message: string; hint: string } }) {
  return (
    <div role="alert" className="px-3 py-2 rounded border border-amber-600 bg-amber-950/40 text-amber-400 text-sm">
      <div>{error.message}</div>
      {error.hint && <div className="text-amber-300/80">{error.hint}</div>}
    </div>
  );
}

function BatchCard({
  batch,
  state,
  run,
  moveImage,
  refresh,
}: {
  batch: PublishBatch;
  state: PublishingState;
  run: (fn: () => Promise<unknown>) => Promise<void>;
  moveImage: (drag: ImageDrag, target: number | null, index?: number) => Promise<void>;
  refresh: () => Promise<void>;
}) {
  const editable = canEdit(batch, state);
  const [editedName, setEditedName] = useState<string | null>(null);
  const [editedTier, setEditedTier] = useState<string | null>(null);
  const name = editedName ?? batch.name ?? "";
  const tier = editedTier ?? batch.tier_override ?? "";
  const recoveryId = batch.recovery_attempt_id;
  const canRecover = typeof recoveryId === "number" && Number.isSafeInteger(recoveryId) && recoveryId > 0;
  const [resolution, setResolution] = useState<{ attemptId: number } | null>(null);
  const [postUrl, setPostUrl] = useState("");
  const ids = batch.image_ids;
  const count = `${ids.length}/${state.settings.max_images}`;
  const postHref = patreonPostLink(batch.post_url);
  const workingTier = batch.working_tier === undefined ? batch.tier : batch.working_tier;

  const reorder = (from: number, to: number) => run(() => api.setBatchImages(batch.id, moveItem(ids, from, to), ids, { [ids[from]]: batch.id }));

  return (
    <div
      id={`history-${batch.id}`}
      className="scroll-mt-4 p-3 rounded-lg border border-slate-700 bg-slate-900/50 target:border-sky-500"
      onDragOver={(e) => editable && e.preventDefault()}
      onDrop={(e) => {
        const raw = e.dataTransfer.getData(IMAGE_MIME);
        if (editable && raw) moveImage(JSON.parse(raw), batch.id);
      }}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-slate-500">#{batch.id}</span>
        {editable ? (
          <>
            <input
              aria-label={`批次 #${batch.id} 名稱`}
              className={input}
              value={name}
              placeholder="批次名稱"
              onChange={(e) => setEditedName(e.target.value)}
            />
            <button
              className={btn}
              disabled={name === (batch.name ?? "")}
              onClick={() => run(async () => {
                await api.patchBatch(batch.id, { name });
                setEditedName(null);
              })}
            >
              儲存名稱
            </button>
            <input
              aria-label={`批次 #${batch.id} 方案`}
              className={`${input} w-32`}
              value={tier}
              placeholder="使用預設方案"
              onChange={(e) => setEditedTier(e.target.value)}
            />
            <button
              className={btn}
              disabled={(tier.trim() || null) === (batch.tier_override ?? null)}
              onClick={() =>
                run(async () => {
                  await api.patchBatch(batch.id, { tier_override: tier.trim() || null });
                  setEditedTier(null);
                })
              }
            >
              設定方案
            </button>
          </>
        ) : (
          <span className="text-white">{batch.name || `批次 #${batch.id}`}</span>
        )}
        <span className="px-2 py-0.5 rounded bg-slate-800 text-xs text-slate-300">{batchLabels[batch.status]}</span>
        <span className="text-xs text-slate-400">
          {state.folders_enabled && "圖庫指派 · "}{count} 張{workingTier ? `，方案 ${workingTier}` : ""}
        </span>
      </div>

      {batch.last_error_code && (
        <p className="mt-1 text-sm text-amber-500">
          錯誤：{batch.last_error_code}{batch.last_error_hint && " · " + batch.last_error_hint}
        </p>
      )}
      {postHref && (
        <p className="mt-1 text-sm text-slate-400 break-all">
          貼文：
          <a href={postHref} target="_blank" rel="noreferrer" className="text-emerald-400 hover:underline">
            {batch.post_url}
          </a>
        </p>
      )}
      {state.folders_enabled && (
        <>
          <BatchFolderPanel
            batch={batch}
            maxImages={state.settings.max_images}
            syncError={state.folder_error}
            refresh={refresh}
            returnToDraft={() => run(() => api.markDraft(batch.id))}
          />
          <p className="mt-3 text-xs text-slate-400">圖庫原圖 · 拖曳以排序或移至其他批次，移出後保留核准。</p>
        </>
      )}

      <div className="mt-2 flex flex-wrap gap-3">
        {ids.map((id, i) => (
          <div
            key={id}
            draggable={editable}
            onDragStart={(e) => e.dataTransfer.setData(IMAGE_MIME, JSON.stringify({ imageId: id, from: batch.id }))}
            onDragOver={(e) => editable && e.preventDefault()}
            onDrop={(e) => {
              const raw = e.dataTransfer.getData(IMAGE_MIME);
              if (!editable || !raw) return;
              e.stopPropagation();
              moveImage(JSON.parse(raw), batch.id, i);
            }}
            className="space-y-1"
          >
            <Thumb imageId={id} />
            {editable && (
              <div className="flex gap-1">
                <button className={btn} aria-label={`圖 #${id} 前移`} disabled={i === 0} onClick={() => reorder(i, i - 1)}>
                  ←
                </button>
                <button
                  className={btn}
                  aria-label={`圖 #${id} 後移`}
                  disabled={i === ids.length - 1}
                  onClick={() => reorder(i, i + 1)}
                >
                  →
                </button>
                <button
                  className={btn}
                  aria-label={`圖 #${id} 移出批次`}
                  onClick={() => run(() => api.setBatchImages(batch.id, ids.filter((x) => x !== id), ids, { [id]: batch.id }))}
                >
                  ✕
                </button>
              </div>
            )}
          </div>
        ))}
        {ids.length === 0 && <p className="text-slate-500 text-sm">空的。從未分批圖片拖進來。</p>}
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        {batch.status === "draft" && (
          <button className={btnPrimary} onClick={() => run(() => api.markReady(batch.id))}>
            標為就緒
          </button>
        )}
        {batch.status === "ready" && (
          <button className={btn} onClick={() => run(() => api.markDraft(batch.id))}>
            退回草稿
          </button>
        )}
        {batch.status === "failed" && (
          <button className={btnPrimary} disabled={!canRecover} onClick={() => canRecover && run(() => api.retryBatch(batch.id, recoveryId))}>
            重試
          </button>
        )}
        {batch.status === "needs_check" && !resolution && (
          <>
            <button className={btnPrimary} disabled={!canRecover} onClick={() => canRecover && setResolution({ attemptId: recoveryId })}>
              {state.folders_enabled ? "已發布，填寫貼文網址" : "Published (enter URL)"}
            </button>
            <button className={btn} disabled={!canRecover} onClick={() => canRecover && run(() => api.resolveBatch(batch.id, false, undefined, recoveryId))}>
              {state.folders_enabled ? "確認未發布，退回草稿" : "Not published, return to queue"}
            </button>
            {state.folders_enabled && <span className="self-center text-sm text-slate-400">退回草稿後，須重新標為就緒才會排入佇列。</span>}
          </>
        )}
      </div>

      {batch.status === "needs_check" && resolution && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(async () => {
              await api.resolveBatch(batch.id, true, postUrl.trim(), resolution.attemptId);
              setResolution(null);
              setPostUrl("");
            });
          }}
        >
          <label className="text-sm text-slate-300" htmlFor={`post-url-${batch.id}`}>
            貼文網址
          </label>
          <input
            id={`post-url-${batch.id}`}
            className={`${input} w-96 max-w-full`}
            value={postUrl}
            onChange={(e) => setPostUrl(e.target.value)}
            placeholder="https://www.patreon.com/posts/..."
          />
          <button type="submit" className={btnPrimary} disabled={!postUrl.trim()}>
            確認已發佈
          </button>
          <button type="button" className={btn} onClick={() => { setResolution(null); setPostUrl(""); }}>
            取消
          </button>
        </form>
      )}
    </div>
  );
}

function SettingsForm({
  settings,
  run,
}: {
  settings: PublishSettings;
  run: (fn: () => Promise<unknown>) => Promise<void>;
}) {
  const [form, setForm] = useState({
    publish_time: settings.publish_time,
    default_tier: settings.default_tier ?? "",
    min_images: String(settings.min_images),
    max_images: String(settings.max_images),
    paused: settings.paused,
  });
  const save = () => {
    const patch: Partial<PublishSettings> = {};
    if (form.publish_time !== settings.publish_time) patch.publish_time = form.publish_time;
    if (form.paused !== settings.paused) patch.paused = form.paused;
    if (Number(form.min_images) !== settings.min_images) patch.min_images = Number(form.min_images);
    if (Number(form.max_images) !== settings.max_images) patch.max_images = Number(form.max_images);
    const tier = form.default_tier.trim() || null;
    if (tier !== settings.default_tier) patch.default_tier = tier;
    return run(() => api.patchSettings(patch));
  };

  return (
    <section>
      <h2 className="text-lg font-semibold text-white">設定</h2>
      <div className="mt-2 flex flex-wrap items-end gap-3 text-sm">
        <label className="flex flex-col gap-1 text-slate-300">
          發佈時間（HH:MM）
          <input
            className={`${input} w-28`}
            value={form.publish_time}
            onChange={(e) => setForm({ ...form, publish_time: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-slate-300">
          預設方案
          <input
            className={`${input} w-40`}
            value={form.default_tier}
            onChange={(e) => setForm({ ...form, default_tier: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-slate-300">
          最少張數
          <input
            type="number"
            min={10}
            max={60}
            className={`${input} w-24`}
            value={form.min_images}
            onChange={(e) => setForm({ ...form, min_images: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-slate-300">
          最多張數
          <input
            type="number"
            min={10}
            max={60}
            className={`${input} w-24`}
            value={form.max_images}
            onChange={(e) => setForm({ ...form, max_images: e.target.value })}
          />
        </label>
        <label className="flex items-center gap-2 text-slate-300">
          <input
            type="checkbox"
            checked={form.paused}
            onChange={(e) => setForm({ ...form, paused: e.target.checked })}
          />
          暫停發佈
        </label>
        <button className={btnPrimary} onClick={save}>
          儲存設定
        </button>
      </div>
    </section>
  );
}
