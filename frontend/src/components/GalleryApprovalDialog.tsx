import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { approveImages, getState, PublishingApiError } from "../api/publishing";
import type { ApprovalDestination, ApprovalResult, ApprovalScope } from "../api/publishing";
import type { PublishBatch } from "../types/publishing";

const choices = [
  { value: "only", label: "僅核准圖片", hint: "保留原本的分批狀態" },
  { value: "new", label: "建立新批次", hint: "依勾選順序建立草稿，第一張為封面" },
  { value: "existing", label: "加入現有草稿批次", hint: "將新選取的圖片依序加到批次末尾" },
] as const;
type Choice = typeof choices[number]["value"];

interface Props {
  imageIds: number[];
  expectedScope?: ApprovalScope;
  checkingSelection?: boolean;
  onCancel: () => void;
  onRefresh: () => void;
  onApproved: (result: ApprovalResult) => void;
}

export default function GalleryApprovalDialog({
  imageIds, expectedScope, checkingSelection, onCancel, onRefresh, onApproved,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [choice, setChoice] = useState<Choice>("only");
  const [name, setName] = useState("");
  const [drafts, setDrafts] = useState<PublishBatch[] | null>(null);
  const [draftId, setDraftId] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [loadFailed, setLoadFailed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useLayoutEffect(() => {
    const element = dialog.current!;
    if (element.showModal) element.showModal();
    else element.open = true;
    return () => element.close?.();
  }, []);

  useEffect(() => {
    if (choice !== "existing") return;
    let cancelled = false;
    setDrafts(null);
    setDraftId("");
    setLoadFailed(false);
    getState().then(({ batches }) => {
      if (!cancelled) setDrafts(batches.filter((batch) => batch.status === "draft"));
    }).catch(() => {
      if (!cancelled) setLoadFailed(true);
    });
    return () => { cancelled = true; };
  }, [choice, refresh]);

  const draft = drafts?.find((batch) => String(batch.id) === draftId);
  const canSubmit = !submitting && !checkingSelection && imageIds.length > 0 &&
    (choice === "only" || (choice === "new" ? !!name.trim() : !!draft));

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    let destination: ApprovalDestination | undefined;
    if (choice === "new") destination = { new_batch_name: name.trim() };
    if (choice === "existing") destination = { batch_id: draft!.id };
    setSubmitting(true);
    setError("");
    try {
      const result = await approveImages(imageIds, "web", destination, expectedScope);
      onApproved(result);
    } catch (e) {
      setSubmitting(false);
      if (e instanceof PublishingApiError) {
        if (e.code === "batch_locked" || e.code === "batch_not_found") {
          setError("這個批次已無法編輯，請重新選擇草稿。");
          setRefresh((n) => n + 1);
        } else {
          setError(`${e.message} ${e.hint}`.trim());
        }
      } else {
        setError("核准失敗，請檢查連線後再試。");
      }
    } finally {
      onRefresh();
    }
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby="approval-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!submitting) onCancel();
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md max-h-[90dvh] overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 p-5 text-slate-200 shadow-2xl backdrop:bg-black/70"
    >
      <form onSubmit={submit} className="space-y-4 text-sm">
        <div className="flex items-center justify-between gap-2">
          <h2 id="approval-title" className="text-lg font-semibold text-white">核准選取圖片</h2>
          <span className="text-slate-400">已選 {imageIds.length} 張</span>
        </div>
        <fieldset disabled={submitting} className="space-y-2">
          {choices.map(({ value, label, hint }) => (
            <div key={value} className={`rounded-lg border ${choice === value
              ? "border-emerald-500 bg-emerald-500/10"
              : "border-slate-700 hover:border-slate-500"}`}>
              <label className="flex cursor-pointer items-start gap-3 p-3">
                <input
                  type="radio" name="approval" value={value} checked={choice === value}
                  aria-label={label} className="mt-0.5 h-4 w-4 accent-emerald-400"
                  onChange={() => { setChoice(value); setError(""); }}
                />
                <span>
                  <span className="block font-medium text-white">{label}</span>
                  <span className="mt-1 block text-xs text-slate-400">{hint}</span>
                </span>
              </label>
              {choice === value && value === "new" && (
                <label className="block pb-3 pl-10 pr-3">
                  批次名稱
                  <input
                    type="text" autoFocus required maxLength={256} value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="與 Patreon 草稿標題相同"
                    className="mt-1 w-full rounded-md border border-slate-600 bg-slate-950 px-3 py-2 text-white placeholder-slate-500 focus:border-emerald-400 focus:outline-none"
                  />
                </label>
              )}
              {choice === value && value === "existing" && (
                <div className="pb-3 pl-10 pr-3">
                  {loadFailed ? (
                    <p role="alert" className="text-amber-400">
                      無法載入草稿。
                      <button type="button" className="underline" onClick={() => setRefresh((n) => n + 1)}>重試</button>
                    </p>
                  ) : !drafts ? (
                    <p role="status">正在載入草稿…</p>
                  ) : drafts.length === 0 ? (
                    <p role="status">目前沒有草稿批次，請改選「建立新批次」。</p>
                  ) : (
                    <select
                      aria-label="草稿批次" required value={draftId}
                      onChange={(e) => { setDraftId(e.target.value); setError(""); }}
                      className="w-full rounded-md border border-slate-600 bg-slate-950 px-2 py-2 text-white"
                    >
                      <option value="" disabled>選擇草稿批次</option>
                      {drafts.map((batch) => (
                        <option key={batch.id} value={batch.id}>
                          #{batch.id} {batch.name || "未命名"}（{batch.image_ids.length} 張）
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              )}
            </div>
          ))}
        </fieldset>
        <p className="text-xs text-slate-400">啟用自動修圖後，核准的圖片會依目的資料夾設定準備。核准後不會自動發佈。請到「發佈」頁確認批次，再標為就緒。</p>
        {error && <p role="alert" className="text-amber-400">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" disabled={submitting} onClick={onCancel}
            className="rounded-lg border border-slate-600 px-4 py-2 hover:bg-slate-800">取消</button>
          <button type="submit" disabled={!canSubmit}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-white hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50">
            {submitting ? "核准中…" : "確認核准"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
