import { useCallback, useEffect, useRef, useState } from "react";
import { getBatchFolder, PublishingApiError, retryBatchFolder } from "../api/publishing";
import type { BatchFolder, PublishBatch, PublishMedia, UploadSnapshot } from "../types/publishing";

const button = "rounded border border-slate-600 px-2 py-1 text-sm hover:bg-slate-800 disabled:opacity-50";

export function patreonPostLink(value: string | null): string | null {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" && (parsed.host === "www.patreon.com" || parsed.host === "patreon.com") &&
      !parsed.username && !parsed.password && /^\/(?:[^/]+\/)?posts\/[^/]+\/?$/.test(parsed.pathname)
      ? parsed.href : null;
  } catch {
    return null;
  }
}

function PreviewList({ files, version, showCover = true }: { files: PublishMedia[]; version: string; showCover?: boolean }) {
  return (
    <ol className="mt-2 grid grid-cols-[repeat(auto-fill,minmax(7.5rem,1fr))] gap-2 text-xs text-slate-400">
      {files.map((file, index) => (
        <li key={file.name} className="min-w-0">
          <img
            className="mb-1 aspect-square w-full rounded bg-slate-800 object-contain"
            src={file.url} loading="lazy" decoding="async" alt={`${version} ${file.name}`}
          />
          <div className="break-all text-slate-200">{file.name}</div>
          <div>
            {index === 0 && showCover && <span className="mr-1 text-emerald-300">封面</span>}
            {file.image_id == null ? "額外檔案" : `#${file.image_id}`}
            {file.modified && <span className="ml-1 text-amber-300">已修改</span>}
          </div>
        </li>
      ))}
    </ol>
  );
}

function SavedVersion({ snapshot }: { snapshot: UploadSnapshot }) {
  const post = patreonPostLink(snapshot.post_url);
  const label = snapshot.reconstructed ? "重建版本" : snapshot.post_url ? "已發布" : "已擷取的上傳版本";
  return (
    <section className="rounded-lg border border-sky-900 bg-sky-950/20 p-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h4 className="font-medium text-sky-300">
          {label} · {snapshot.files.length} 張
        </h4>
        <span className="break-all text-white">{snapshot.title}</span>
        {snapshot.tier && <span>方案 {snapshot.tier}</span>}
        {post && <a className="text-sky-300 hover:underline" href={post} target="_blank" rel="noreferrer">開啟貼文 ↗</a>}
      </div>
      <p className="mt-1 text-xs text-slate-400">
        {snapshot.attempt_id > 0 && `嘗試 #${snapshot.attempt_id} · `}
        {snapshot.captured_at
          ? `擷取於 ${snapshot.captured_at.slice(0, 19).replace("T", " ")}（台北時間）`
          : "沒有可核實的擷取時間"}
      </p>
      {snapshot.archive_pending && <p className="mt-1 text-amber-300">本機封存未完成。重試同步不會重新發佈。</p>}
      {snapshot.excluded.length > 0 && (
        <p className="mt-1 break-all text-amber-300">
          {snapshot.reconstructed ? "重建時待檢查" : "擷取時略過"} {snapshot.excluded.join("、")}
        </p>
      )}
      <PreviewList files={snapshot.files} version={snapshot.reconstructed ? "重建版本" : "上傳版本"} />
    </section>
  );
}

function FolderContents({ folder, maxImages }: { folder: BatchFolder; maxImages: number }) {
  const { path, files, pending, captured, history } = folder;
  const versions = captured ? [captured, ...history.filter((v) => v.attempt_id !== captured.attempt_id)] : history;
  if (!folder.enabled) return <p>工作資料夾尚未啟用。</p>;
  return (
    <>
      <section className="rounded-lg border border-slate-700 bg-slate-950/50 p-3">
        <h4 className="font-medium text-emerald-300">
          {folder.archived ? "封存資料夾" : "工作資料夾"} · {files.length} 張
        </h4>
        {path
          ? <code className="mt-1 block select-all break-all text-xs text-slate-300">{path}</code>
          : <p className="mt-1 text-amber-300">目前無法取得路徑。請檢查資料夾和存取權限。</p>}
        {folder.reconstructed && (
          <p className="mt-1 text-amber-300">這份歷史副本由圖庫原圖重建，尚無法核實當時上傳的內容。</p>
        )}
        {folder.archived ? (
          <p className="mt-1">請保留封存檔案。編輯批次後，系統會建立獨立的工作副本。</p>
        ) : path && (
          <p className="mt-1 text-xs text-slate-400">
            修圖請保留檔名。工作檔依檔名排序，包含額外圖片。請在「批次修圖與預計上傳」核對封面與順序。成功發佈後，略過且未再異動的原圖會撤回核准。
          </p>
        )}
        {path && !folder.archived && files.length === 0 && <p className="mt-1 text-amber-300">沒有可上傳的圖片。</p>}
        {!folder.archived && files.length > maxImages && <p className="mt-1 text-amber-300">超過 {maxImages} 張上限，請先調整資料夾。</p>}
        {pending.length > 0 && <p className="mt-1 break-all text-amber-300">待同步或檢查的檔案 · {pending.join("、")}</p>}
        <PreviewList files={files} version={folder.archived ? "封存版本" : "工作版本"} showCover={!!folder.archived} />
      </section>
      {versions.map((version) => <SavedVersion key={version.attempt_id} snapshot={version} />)}
      {!versions.length && <p className="text-slate-400">尚無可核對的上傳紀錄。</p>}
    </>
  );
}

interface Props {
  batch: PublishBatch;
  maxImages: number;
  syncError?: string | null;
  refresh: () => Promise<void>;
  returnToDraft: () => void;
}

/** Only inspect folders the owner has opened. A scan can involve many large retouches. */
export default function BatchFolderPanel({ batch, maxImages, syncError, refresh, returnToDraft }: Props) {
  const [open, setOpen] = useState(false);
  const [folder, setFolder] = useState<BatchFolder | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const requestId = useRef(0);

  useEffect(() => {
    const anchor = `history-${batch.id}`;
    const openHistory = () => {
      if (window.location.hash !== `#${anchor}`) return;
      setOpen(true);
      document.getElementById(anchor)?.scrollIntoView?.({ block: "start" });
    };
    openHistory();
    window.addEventListener("hashchange", openHistory);
    return () => window.removeEventListener("hashchange", openHistory);
  }, [batch.id]);

  const load = useCallback(async (retry: boolean) => {
    const request = ++requestId.current;
    setLoading(true);
    setError("");
    try {
      const result = await (retry ? retryBatchFolder(batch.id) : getBatchFolder(batch.id));
      if (request === requestId.current) setFolder(result);
      if (retry) await refresh();
    } catch (e) {
      if (request !== requestId.current) return;
      setError(e instanceof PublishingApiError ? `${e.message} ${e.hint}`.trim() : "無法讀取工作資料夾，請檢查連線。");
    } finally {
      if (request === requestId.current) setLoading(false);
    }
  }, [batch.id, refresh]);

  useEffect(() => {
    if (open) load(false);
    return () => { requestId.current++; };
  }, [open, load, batch]);

  const { upload, status } = batch;
  // A folder read can be newer than the batch list. Never offer to discard a captured claim.
  const confirmed = status === "published" || !!folder?.history.length;
  const snapshot = folder?.captured;
  const captured = !!upload || (snapshot && snapshot.attempt_id >= (batch.active_attempt_id ?? 0));
  const beforeCapture = status === "publishing" && !confirmed && !captured;
  const recovery = syncError || error || (folder?.enabled && !folder.path) ||
    folder?.pending.length || folder?.captured?.archive_pending || folder?.history.some((version) => version.archive_pending) ||
    (upload?.confirmed && !upload.archived);
  return (
    <div className="mt-3 space-y-2 text-sm text-slate-300">
      {batch.membership_pending && <p className="text-amber-300">已發布，圖片清單待核對。請先核實這篇貼文。</p>}
      {upload && (
        <p className="text-sky-300">
          {upload.confirmed ? "已發布" : "已擷取"} {upload.names.length} 張 · {upload.captured_at.slice(0, 19).replace("T", " ")}（台北時間）
          {upload.confirmed && !upload.archived && " · 本機封存待完成"}
        </p>
      )}
      {!upload && captured && snapshot?.captured_at && (
        <p className="text-sky-300">
          已擷取 {snapshot.files.length} 張 · {snapshot.captured_at.slice(0, 19).replace("T", " ")}（台北時間）
        </p>
      )}
      {confirmed ? (
        <p>編輯只影響工作版本，不會更動貼文、封存或重新排入佇列。</p>
      ) : beforeCapture ? (
        <p className="text-amber-300">本次尚未擷取，變更會影響上傳。擷取前可退回草稿。</p>
      ) : status === "needs_check" || status === "publishing" ? (
        <p className="text-amber-300">變更只影響工作版本。即使現在移出圖片或撤回核准，已擷取的圖片仍可能發布。</p>
      ) : (
        <p className="text-slate-400">發佈前才會擷取資料夾，擷取前的變更會影響本次上傳。</p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <button
          className={button} aria-expanded={open} aria-controls={`folder-${batch.id}`}
          aria-label={`${open ? "收合" : "查看"}工作資料夾與上傳紀錄 #${batch.id}`}
          onClick={() => setOpen(!open)}
        >{open ? "收合" : "查看"}工作資料夾與上傳紀錄</button>
        {beforeCapture && batch.active_attempt_id != null && (
          <button className={button} disabled={open && loading} onClick={returnToDraft}>退回草稿</button>
        )}
        {open && (
          <>
            <button className={button} disabled={loading} onClick={refresh}>重新讀取資料夾</button>
            {!!recovery && (
              <button className={button} disabled={loading} onClick={() => load(true)}>重試本機同步</button>
            )}
            {loading && <span role="status" className="text-xs text-slate-400">更新中…</span>}
          </>
        )}
      </div>
      {open && (
        <div id={`folder-${batch.id}`} className="space-y-2" aria-busy={loading}>
          {error && <p role="alert" className="text-amber-300">{error} {folder && "下方顯示上次讀取的內容。"}</p>}
          {folder && <FolderContents folder={folder} maxImages={maxImages} />}
        </div>
      )}
    </div>
  );
}
