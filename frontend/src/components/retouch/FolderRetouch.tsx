import { useEffect, useState } from "react";
import * as api from "../../api/retouch";
import type { FileAction, FolderItem, Inventory, Policy, Preset } from "../../api/retouch";
import { PresetSelect, box, btn, hint, presetKey, primary, row, warning } from "./Shared";

const labels = { ready: "已備妥", pending: "待完成", blocked: "待處理", failed: "失敗", skipped: "已略過", off: "使用工作檔" };
const actionLabels = { use_working: "直接使用此編輯", retouch: "修圖此編輯", reset: "跟隨自動設定", retry: "重試修圖" };

function bytes(n?: number | null) {
  if (n == null) return "—";
  if (n < 1024) return n + " B";
  if (n < 1024 ** 2) return (n / 1024).toFixed(1) + " KiB";
  return (n / 1024 ** 2).toFixed(1) + " MiB";
}

function findPreset(presets: Preset[], value: Pick<Policy, "preset_id" | "preset_revision">) {
  return presets.find((p) => p.id === value.preset_id && p.revision === value.preset_revision);
}

function policyLabel(presets: Preset[], policy: Policy) {
  const preset = findPreset(presets, policy);
  return (policy.inherit ? "沿用共用設定 · " : "") +
    (!policy.enabled ? "自動修圖已關閉" : preset ? preset.name + " v" + preset.revision : "原預設無法取得");
}

function Delivery({ item, index, preset, onAction }: {
  item: FolderItem; index?: number; preset?: Preset; onAction?: (action: FileAction) => void;
}) {
  const actions: FileAction[] = [];
  if (item.status === "failed" || item.status === "skipped") actions.push("retry");
  if (item.pinned || item.use_working) actions.push("reset");
  if (!item.pinned && item.status !== "off") {
    if (!item.use_working) actions.push("use_working");
    if (item.modified || item.use_working) actions.push("retouch");
  }
  return (
    <li className="flex min-w-0 items-start gap-3 rounded-lg border border-slate-800 bg-slate-950 p-2">
      {item.url ? <a href={item.url} target="_blank" rel="noreferrer" className="shrink-0">
        <img src={item.url} className="h-24 w-20 rounded bg-black object-contain" alt={"預計上傳 " + item.delivery_name}
          loading="lazy" decoding="async" />
      </a> : <span className="grid h-24 w-20 shrink-0 place-content-center rounded bg-slate-800 text-xs text-slate-400">
        {item.use_working || item.status === "off" ? "工作檔" : "尚無成品"}
      </span>}
      <div className="min-w-0 space-y-1">
        <p className="break-all text-xs">
          {index != null && <span className="text-slate-400">{index + 1}. </span>}
          {index === 0 && item.batch_id != null && <span className="text-emerald-300">封面 · </span>}
          {item.delivery_name || item.name}
        </p>
        {item.delivery_name && item.delivery_name !== item.name && <p className={hint + " break-all"}>來源 {item.name}</p>}
        <p className={hint}>
          {item.image_id ? "#" + item.image_id : "額外檔案"} · {bytes(item.bytes)}
          {item.modified && <span className="text-amber-300"> · 外部修改</span>}
        </p>
        <p className="text-xs">
          <span className={item.status === "ready" ? "text-emerald-300" : "text-slate-300"}>{labels[item.status]}</span>
          {item.pinned ? " · 手動鎖定" : item.use_working ? " · 直接使用" : preset ? " · " + preset.name + " v" + preset.revision : ""}
        </p>
        {item.reason && <p className="break-words text-xs text-amber-300">{item.reason}</p>}
        {onAction && <div className={row}>
          {actions.map((action) => <button key={action} className="text-xs text-sky-300 underline disabled:opacity-40"
            onClick={() => onAction(action)}>{actionLabels[action]}</button>)}
        </div>}
      </div>
    </li>
  );
}

function Contents({ report, presets, onAction, preview }: {
  report: Inventory; presets: Preset[]; preview: boolean; onAction?: (item: FolderItem, action: FileAction) => void;
}) {
  const { summary: s, items, excluded } = report;
  const groups = Array.from(new Set(items.map((item) => item.batch_id)));
  const available = items.filter((item) => item.bytes != null);
  const renderItem = (item: FolderItem, index?: number) => (
    <Delivery key={item.key} item={item} index={index} preset={findPreset(presets, item)}
      onAction={onAction && ((action) => onAction(item, action))} />
  );
  return <>
    <div className="space-y-1 rounded-lg bg-slate-950/70 p-3">
      <h4 className="font-medium text-white">{preview ? "變更預覽" : "工作檔案"} · {s.total} 張</h4>
      <p className="text-xs leading-relaxed text-slate-300">
        已備妥 {s.ready} · 待完成 {s.pending} · 失敗 {s.failed} · 待處理 {s.blocked} · 已略過 {s.skipped ?? 0} ·
        手動鎖定 {items.filter((i) => i.pinned).length} · 外部修改 {items.filter((i) => i.modified).length} ·
        額外檔案 {items.filter((i) => i.image_id == null).length} · 排除 {s.excluded || 0}
      </p>
      <p className={hint}>已有檔案 {bytes(available.reduce((n, i) => n + i.bytes!, 0))} · 預估新增空間 {bytes(s.estimated_bytes)}</p>
      <p className={hint}>修圖成品遺失或損壞時，系統會自動重修一次。重修失敗的圖片會略過，其餘圖片依原順序上傳，第一張作為封面。</p>
      {preview && <p className="text-emerald-300">需重新處理 {s.rerender} 張 · 影響 {s.ready_batches} 個就緒批次</p>}
      {!!(s.pending || s.failed || s.blocked) && <p className={warning}>
        仍可標為就緒。發佈前須等候修圖完成，並解決清單中標示「失敗」或「待處理」的項目。
      </p>}
      {!!excluded?.length && <p className={warning + " break-all"}>已排除 · {excluded.join("、")}</p>}
    </div>
    {groups.map((group) => {
      const list = items.filter((i) => i.batch_id === group);
      const included = list.filter((i) => i.status !== "skipped");
      const skipped = list.filter((i) => i.status === "skipped");
      return <section key={group || "pool"}>
        <h4 className="mb-2 font-medium text-white">{group == null ? "未分批 · 只準備圖片" : "批次 #" + group + " · 預計上傳順序"}
          {" · "}{included.length} 張
          {list[0].batch_status === "ready" && <span className="ml-2 text-emerald-300">已標為就緒</span>}
        </h4>
        {included.length > 0 && <ol className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{included.map(renderItem)}</ol>}
        {skipped.length > 0 && <>
          <h5 className="my-2 font-medium text-amber-300">略過 · {skipped.length} 張</h5>
          {group != null && !included.length && <p className={warning}>本批圖片已全部略過，無法發佈。請重試修圖或調整選擇。</p>}
          <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{skipped.map((item) => renderItem(item))}</ul>
        </>}
      </section>;
    })}
  </>;
}

interface FolderProps {
  batchId?: number;
  onChange?: () => void;
  /** A successful Publishing refresh or move also invalidates any visible delivery list. */
  refreshToken?: object;
}

export function FolderRetouch({ batchId, onChange, refreshToken }: FolderProps) {
  const [current, setCurrent] = useState<Inventory>();
  const [preview, setPreview] = useState<Inventory>();
  const [presets, setPresets] = useState<Preset[]>([]);
  const [draft, setDraft] = useState<Policy>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [read, setRead] = useState(0);
  const [note, setNote] = useState("");
  const global = batchId == null;
  const chosen = draft && findPreset(presets, draft);

  useEffect(() => {
    let valid = true;
    setBusy(true);
    setError("");
    Promise.all([api.inventory(batchId), api.getState()]).then(([data, state]) => {
      if (!valid) return;
      setCurrent(data);
      setPresets(state.presets);
      setDraft({ ...data.policy, include_ready: false });
      setPreview(undefined);
    }).catch((e) => { if (valid) setError(api.errorMessage(e)); })
      .finally(() => { if (valid) setBusy(false); });
    return () => { valid = false; };
  }, [batchId, read, refreshToken]);

  useEffect(() => {
    if (busy || preview || error || !current?.summary.pending) return;
    let valid = true;
    const timer = window.setTimeout(async () => {
      try {
        const result = await api.inventory(batchId);
        if (valid && current.policy.revision !== result.policy.revision) {
          setError("其他視窗已更新設定。請重新讀取清單再編輯。");
        } else if (valid) setCurrent(result);
      } catch (e) { if (valid) setError(api.errorMessage(e)); }
    }, 10000);
    return () => { valid = false; clearTimeout(timer); };
  }, [current, preview, error, busy, batchId]);

  function edit(values: Partial<Policy>) {
    const next = { ...draft!, ...values };
    if (next.enabled && !next.preset_id && !next.inherit) {
      const initial = presets.find((p) => p.id === "publishing") || presets[0];
      if (initial) Object.assign(next, { preset_id: initial.id, preset_revision: initial.revision });
    }
    setDraft(next);
    setNote("");
    setPreview(undefined);
  }

  async function update(mode: "preview" | "apply" | "file", item?: FolderItem, action?: FileAction) {
    setError("");
    setBusy(true);
    setNote("");
    try {
      if (mode === "file") await api.folderAction(item!.key, action!);
      const result = await api.inventory(batchId, mode === "file" ? undefined : draft, mode === "preview");
      if (mode === "preview") setPreview(result);
      else {
        setCurrent(result);
        setDraft({ ...result.policy, include_ready: false });
        setPreview(undefined);
        setNote(mode === "file" ? "已更新檔案選擇。" : "已更新修圖設定。");
        onChange?.();
      }
    } catch (e) { setError(api.errorMessage(e)); setPreview(undefined); }
    finally { setBusy(false); }
  }

  return (
    <div className={box}>
      <div className={row}>
        <h3 className="font-semibold text-white">{global ? "共用自動修圖" : batchId ? "批次修圖與預計上傳" : "未分批修圖"}</h3>
        <button className={btn + " ml-auto"} disabled={busy} onClick={() => { setRead((n) => n + 1); setNote(""); }}>重新讀取清單</button>
      </div>
      {error && <p className={warning} role="alert">{error}</p>}
      {busy && <p role="status" className={hint}>核對工作檔案中…</p>}
      {note && <p className="text-emerald-300" role="status">{note}</p>}
      {current && draft && <fieldset disabled={busy} className="min-w-0 space-y-3">
        <p>目前 · {policyLabel(presets, current.policy)}</p>
        {global ? <p className={hint}>涵蓋全部未分批與草稿工作檔，包含現有和日後新增的圖片，不受圖庫篩選影響。保留各批次獨立設定、手動鎖定與已擷取紀錄。</p>
          : <label className={row}>
            <input type="checkbox" checked={draft.inherit} onChange={(e) => edit({ inherit: e.target.checked })} />
            沿用共用設定
          </label>}
        {!draft.inherit && <div className={row}>
          <label className={row}>
            <input className="accent-emerald-400" type="checkbox" checked={draft.enabled} onChange={(e) => edit({ enabled: e.target.checked })} />
            啟用自動修圖
          </label>
          <PresetSelect presets={presets} value={presetKey(chosen)} disabled={!draft.enabled}
            onChange={(p) => edit({ preset_id: p.id, preset_revision: p.revision })} />
        </div>}
        {global && <label className={row}>
          <input type="checkbox" checked={draft.include_ready} onChange={(e) => edit({ include_ready: e.target.checked })} />
          包含已就緒批次
        </label>}
        <div className={row}>
          <button className={btn} disabled={!draft.inherit && draft.enabled && !chosen} onClick={() => update("preview")}>預覽變更</button>
          {preview && <>
            <button className={primary} onClick={() => update("apply")}>確認套用</button>
            <button className={btn} onClick={() => setPreview(undefined)}>取消預覽</button>
          </>}
        </div>
        {preview && <p className={warning}>
          將套用「{policyLabel(presets, preview.policy)}」。請核對下方清單。
          {!preview.policy.enabled && "停用後，受影響且未鎖定的檔案將改為直接使用工作檔。"}
          就緒批次保留佇列位置。
        </p>}
        <Contents report={preview || current} presets={presets} preview={!!preview}
          onAction={preview ? undefined : (item, action) => update("file", item, action)} />
      </fieldset>}
    </div>
  );
}

export function FolderToggle({ batchId, onChange, refreshToken }: FolderProps) {
  const [open, setOpen] = useState(false);
  return <div className="mt-2 space-y-2">
    <button className={btn} aria-expanded={open} onClick={() => setOpen(!open)}>
      {batchId == null ? "自動修圖" : batchId ? "批次修圖與預計上傳 #" + batchId : "未分批修圖"}
      <span aria-hidden="true"> {open ? "−" : "＋"}</span>
    </button>
    {open && <FolderRetouch batchId={batchId} onChange={onChange} refreshToken={refreshToken} />}
  </div>;
}
