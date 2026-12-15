import { memo, useEffect, useState } from "react";
import { CatalogManager, FirstImport } from "./Catalog";
import { Choices, link, Notice } from "./controls";
import { errorText, series, type Catalog, type Entry, type EntryFields, type Run } from "./seriesApi";
import { SeriesBuilder, type StyleProps } from "./SeriesBuilder";
import { SeriesHistory } from "./SeriesHistory";
import type { Kind } from "./SeriesSettings";

const pages = { builder: "建立系列", catalog: "組合清單", history: "生成紀錄" };

function SeriesPanel({ active, ...styles }: StyleProps & { active: boolean }) {
  const [catalog, setCatalog] = useState<Catalog>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [changed, setChanged] = useState<Entry>();
  const [page, setPage] = useState<keyof typeof pages>("builder");
  const [chosen, setChosen] = useState<number[]>([]);
  const [kind, setKind] = useState<Kind>("sample");
  const [prefill, setPrefill] = useState<EntryFields>();
  const [managerKey, setManagerKey] = useState(0);
  const [started, setStarted] = useState<Run>();

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setError("");
    series.catalog(controller.signal)
      .then(data => {
        if (controller.signal.aborted) return;
        setCatalog(data);
        if (!data.initialized && data.supports_variants) setKind("plain");
        if (!data.supports_variants) setKind(current => current === "plain" ? "sample" : current);
      })
      .catch(cause => { if (!controller.signal.aborted) setError(errorText(cause)); });
    return () => controller.abort();
  }, [revision, active]);

  function refresh() {
    setRevision(n => n + 1);
  }

  function openManager(fields?: EntryFields) {
    setPrefill(fields);
    setManagerKey(value => value + 1);
    setPage("catalog");
  }

  return (
    <div className="space-y-4 text-sm text-slate-300">
      {error && <Notice>{error} <button className={link} onClick={refresh}>重新讀取</button></Notice>}
      {!catalog && !error && <p role="status">讀取本機組合清單…</p>}
      {catalog && <>
        {!catalog.supports_variants && <Notice>
          目前的後端版本每組只能生成一張，種子與參數沿用配方。後端更新後請按「更新統計」。
        </Notice>}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Choices label="系列功能" values={pages} selected={page} onSelect={next => {
            if (next === "catalog" && !managerKey) openManager();
            else setPage(next);
          }} />
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span>本機 {catalog.total.toLocaleString()} 筆組合</span>
            <button className={link} onClick={refresh}>更新統計</button>
          </div>
        </div>
        <div hidden={page !== "builder"}>
          {!catalog.initialized && !catalog.supports_variants ? (
            <button className={link} onClick={() => openManager()}>匯入 Excel 建立本機組合清單</button>
          ) : (
            <SeriesBuilder {...styles} {...{ catalog, changed, kind, setKind, chosen }} onChoose={setChosen}
              onBrowse={openManager} onStarted={run => { setStarted(run); setPage("history"); }} />
          )}
        </div>
        {managerKey > 0 && <div hidden={page !== "catalog"}>
          {!catalog.initialized ? <FirstImport refresh={refresh} /> : (
            <CatalogManager key={managerKey} catalog={catalog} prefill={prefill} chosen={chosen} onChoose={setChosen}
              onChange={item => { setChanged(item); refresh(); }}
              onBuild={() => { setKind("chosen"); setPage("builder"); }} />
          )}
        </div>}
        <div hidden={page !== "history"}>
          <SeriesHistory key={started?.id ?? 0} initial={started} active={active && page === "history"} onRefresh={styles.onRefresh} />
        </div>
      </>}
    </div>
  );
}

// Keep the pending preview and selection mounted, without rendering the hidden
// catalog on every Workbench draft edit. Reopening always takes the latest props.
export default memo(SeriesPanel, (previous, next) => !previous.active && !next.active);
