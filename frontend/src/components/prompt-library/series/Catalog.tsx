import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { columns, errorText, series, seriesImageLimit, type Catalog, type Entry, type EntryFields, type ImportSummary } from "./seriesApi";
import { card, Choices, entrySource, field, labelKeys, link, Notice, primary, PromptText, secondary } from "./controls";

const issueTitles: Record<string, string> = {
  blank_prompt: "提示詞空白", missing_label: "標籤不完整", missing_result: "公式缺少結果",
  cell_error: "儲存格錯誤", duplicate_prompt: "提示詞重複", invalid_prompt: "提示詞格式無效",
};

export function FirstImport({ refresh }: { refresh: () => void }) {
  const [summary, setSummary] = useState<ImportSummary>();
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const upload = useRef<AbortController>();

  async function prepare(file: File) {
    if (file.size > 16 * 1024 * 1024) {
      setError("檔案超過 16 MiB，請縮小檔案後重試。");
      return;
    }
    setError("");
    setPending("正在讀取「全部組合」…");
    const controller = new AbortController();
    upload.current = controller;
    try {
      setSummary(await series.stage(file, controller.signal));
    } catch (cause) {
      if (!controller.signal.aborted) setError(errorText(cause));
    } finally {
      upload.current = undefined;
      setPending("");
    }
  }

  async function finish(accept: boolean) {
    if (!summary) return;
    setError("");
    setPending(accept ? "正在啟用清單…" : "正在取消匯入…");
    try {
      if (accept) await series.activate(summary.id);
      else await series.cancel(summary.id);
      setSummary(undefined);
      refresh();
    } catch (cause) {
      setError(errorText(cause));
      refresh();
    } finally {
      setPending("");
    }
  }

  return (
    <section className={card + " mx-auto max-w-2xl space-y-4"}>
      <h2 className="text-lg font-semibold text-white">建立本機組合清單</h2>
      <p>選擇含有「全部組合」工作表的 .xlsx 檔。系統從第 2 列讀取 A–D 的標籤與 E 欄的完整提示詞。</p>
      <p className="text-amber-200">只能匯入一次。啟用後可在組合清單新增、編輯、刪除與還原。</p>
      {!summary ? (
        <input type="file" accept=".xlsx" aria-label="選擇 Excel 檔案" disabled={!!pending}
          className="w-full rounded-xl border border-dashed border-slate-600 bg-slate-950/50 p-5 file:mr-4 file:rounded-lg file:border-0 file:bg-violet-700 file:px-3 file:py-2 file:text-white"
          onChange={event => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (file) void prepare(file);
          }} />
      ) : (
        <>
          <p className="font-medium text-white">共 {summary.rows} 列，可匯入 {summary.accepted} 列</p>
          <p className="text-slate-400">有效的重複列會保留。缺少標籤的有效列只能手動指定。</p>
          {Object.entries(issueTitles).map(([key, title]) => {
            const rows = summary.issues[key] ?? [];
            return <details key={key} className="rounded-lg bg-slate-800 px-3 py-2">
              <summary className="cursor-pointer">{title} · {rows.length} 列</summary>
              <p className="mt-2 max-h-32 overflow-auto text-xs text-slate-400">{rows.length ? "來源列 " + rows.join("、") : "無"}</p>
            </details>;
          })}
          <div className="flex flex-wrap gap-2">
            <button className={primary} disabled={!!pending || !summary.accepted} onClick={() => void finish(true)}>確認匯入並啟用</button>
            <button className={secondary} disabled={!!pending} onClick={() => void finish(false)}>取消匯入</button>
          </div>
        </>
      )}
      {pending && <p role="status">{pending} {upload.current && <button className={link} onClick={() => upload.current?.abort()}>停止讀取</button>}</p>}
      {error && <Notice>{error}</Notice>}
      <button className={link} disabled={!!pending} onClick={refresh}>重新檢查啟用狀態</button>
    </section>
  );
}

const empty: EntryFields = { a: "", b: "", c: "", d: "", e: "" };
const pageSize = 25;

function Editor({ catalog, initial, previous, onSaved, onClose }: {
  catalog: Catalog;
  initial: EntryFields;
  previous?: Entry;
  onSaved: (item: Entry) => void;
  onClose: () => void;
}) {
  const [fields, setFields] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function save(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const { a, b, c, d, e } = fields;
      onSaved(await series.save({ a, b, c, d, e }, previous));
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={save} className={card + " space-y-4"}>
      <h3 className="font-semibold text-white">{previous ? "編輯 " + entrySource(previous) : "新增組合"}</h3>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {labelKeys.map(key => (
          <label key={key}>{columns[key]}（{key.toUpperCase()}）
            <input autoFocus={key === "a"} className={field} list={"series-" + key} maxLength={512} placeholder="選擇或輸入標籤"
              value={fields[key]} onChange={event => setFields({ ...fields, [key]: event.target.value })} />
            <datalist id={"series-" + key}>{catalog.labels[key].map(value => <option key={value} value={value} />)}</datalist>
          </label>
        ))}
      </div>
      <label className="block">完整組合提示詞（E）
        <textarea rows={5} required maxLength={32767} className={field} value={fields.e} onChange={event => setFields({ ...fields, e: event.target.value })} />
      </label>
      <p className="text-xs text-slate-400">修改標籤不會改寫提示詞。未填齊四個標籤的組合只能手動指定。</p>
      {error && <Notice>{error}</Notice>}
      <div className="flex gap-2">
        <button className={primary} disabled={busy || !fields.e.trim()} type="submit">儲存組合</button>
        <button className={secondary} disabled={busy} type="button" onClick={onClose}>取消</button>
      </div>
    </form>
  );
}

export function CatalogManager({ catalog, prefill, chosen, onChoose, onChange, onBuild }: {
  catalog: Catalog;
  prefill?: EntryFields;
  chosen: number[];
  onChoose: (ids: number[]) => void;
  onChange: (item: Entry) => void;
  onBuild: () => void;
}) {
  const [view, setView] = useState<"active" | "deleted">("active");
  const [filters, setFilters] = useState(empty);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<{ items: Entry[]; total: number }>();
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState<EntryFields | Entry | undefined>(prefill);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<Entry>();
  const maxImages = seriesImageLimit(catalog);

  useEffect(() => {
    setPage(undefined);
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      const params = new URLSearchParams({
        offset: String(offset), limit: String(pageSize), deleted: String(view === "deleted"),
      });
      if (filters.e.trim()) params.set("q", filters.e.trim());
      for (const key of labelKeys) if (filters[key]) params.set(key, filters[key]);
      try {
        const result = await series.entries(params, controller.signal);
        if (controller.signal.aborted) return;
        if (!result.items.length && offset > 0) setOffset(Math.max(0, offset - pageSize));
        else setPage(result);
      } catch (cause) {
        if (!controller.signal.aborted) setError(errorText(cause));
      }
    }, 200);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [view, filters, offset, refresh]);

  const previous = editing && "id" in editing ? editing : undefined;
  function reload() {
    setEditing(undefined);
    setError("");
    setRefresh(n => n + 1);
  }
  function changed(item: Entry) {
    setSaved(item);
    onChange(item);
    reload();
  }
  async function toggle(item: Entry) {
    setBusy(true);
    try {
      changed(await series.toggleDeleted(item));
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }
  function filter(values: EntryFields) {
    setFilters(values);
    setOffset(0);
    setError("");
  }
  function pick(id: number) {
    onChoose(chosen.includes(id) ? chosen.filter(other => other !== id) : [...chosen, id]);
  }

  return (
    <div className="space-y-4">
      {editing ? <Editor catalog={catalog} initial={editing} previous={previous} onSaved={changed} onClose={reload} /> : (
        <section className={card + " space-y-4"}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Choices label="清單狀態" values={{ active: "使用中", deleted: "已刪除" }} selected={view}
              onSelect={value => { setView(value); filter(empty); setSaved(undefined); }} />
            <button className={primary} onClick={() => setEditing(empty)}>新增組合</button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <label className="sm:col-span-2 xl:col-span-4">搜尋提示詞（E）
              <input type="search" className={field} value={filters.e} onChange={event => filter({ ...filters, e: event.target.value })} />
            </label>
            {labelKeys.map(key => (
              <label key={key}>{columns[key]}（{key.toUpperCase()}）
                <input list={"filter-" + key} className={field} type="search" placeholder="不限" maxLength={512}
                  value={filters[key]} onChange={event => filter({ ...filters, [key]: event.target.value })} />
                <datalist id={"filter-" + key}>{catalog.labels[key].map(value => <option key={value} value={value} />)}</datalist>
              </label>
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{page ? "符合 " + page.total.toLocaleString() + " 筆" : "讀取中…"}</span>
            <button className={link} onClick={() => filter(empty)}>清除篩選</button>
            <button className={link} onClick={reload}>重新載入</button>
          </div>
        </section>
      )}
      {error && <Notice>{error}</Notice>}
      {saved && !editing && <div role="status" className="flex flex-wrap items-center gap-3 rounded-lg bg-emerald-500/10 p-3 text-emerald-200">
        {saved.deleted ? "已刪除 " : "已儲存 "}{entrySource(saved)}
        {!saved.deleted && <button className={link} disabled={chosen.length >= maxImages && !chosen.includes(saved.id)} onClick={() => pick(saved.id)}>{chosen.includes(saved.id) ? "移出手選" : "加入手選"}</button>}
      </div>}
      {!editing && <>
        <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2">
          <p className="min-w-0 flex-1 break-words">手選 {chosen.length} / {maxImages}　<span className="block max-h-16 overflow-y-auto text-xs text-slate-400">{chosen.map(id => "#" + id).join(" → ")}</span></p>
          {chosen.length > 0 && <button className={link} onClick={() => onChoose([])}>清空</button>}
          <button disabled={!chosen.length} className={secondary} onClick={onBuild}>使用手選順序</button>
        </div>
        {page && !page.items.length && <p className="py-8 text-center text-slate-400">沒有符合條件的組合</p>}
        {page && page.total > 0 && <>
          <div className="overflow-x-auto rounded-xl border border-slate-700">
            <table className="w-full min-w-[740px] table-fixed text-left">
              <thead className="bg-slate-800 text-xs text-slate-400"><tr>
                <th className="w-44 p-3">編號與來源</th>
                {labelKeys.map(key => <th key={key} className="p-3">{columns[key]}</th>)}
                <th className="w-48 p-3">操作</th>
              </tr></thead>
              {page.items.map(item => <tbody key={item.id} className="border-t border-slate-700 bg-slate-900">
                <tr>
                  <td className="p-3 text-xs text-slate-400">{entrySource(item)}</td>
                  {labelKeys.map(key => <td key={key} className="break-words p-3 text-white">{item[key] || "—"}</td>)}
                  <td className="p-3">
                    <div className="flex items-center justify-end gap-3">
                      {!item.deleted && <>
                        <button className={secondary} disabled={!chosen.includes(item.id) && chosen.length >= maxImages}
                          aria-pressed={chosen.includes(item.id)} onClick={() => pick(item.id)}>
                          {chosen.includes(item.id) ? "已選 " + (chosen.indexOf(item.id) + 1) : "手選"}
                        </button>
                        <button className={link} disabled={busy} onClick={() => setEditing(item)}>編輯</button>
                      </>}
                      <button className={link} disabled={busy} onClick={() => void toggle(item)}>{item.deleted ? "還原" : "刪除"}</button>
                    </div>
                  </td>
                </tr>
                <tr><td colSpan={6} className="px-3 pb-3">
                  <details>
                    <summary className="cursor-pointer truncate text-xs text-slate-400">E　{item.e}</summary>
                    <PromptText text={item.e} />
                  </details>
                </td></tr>
              </tbody>)}
            </table>
          </div>
          <div className="flex items-center justify-center gap-4">
            <button className={secondary} disabled={!offset} onClick={() => setOffset(offset - pageSize)}>上一頁</button>
            {offset / pageSize + 1} / {Math.ceil(page.total / pageSize)}
            <button className={secondary} disabled={offset + pageSize >= page.total} onClick={() => setOffset(offset + pageSize)}>下一頁</button>
          </div>
        </>}
      </>}
    </div>
  );
}
