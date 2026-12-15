import { useEffect, useState } from "react";
import type { RecipeSummary } from "../../../types/api";
import { card, field, link, Notice, primary, secondary } from "./controls";
import { errorText, series, type Preset, type Selection } from "./seriesApi";

function optionLabel(item: Preset) {
  const count = (item.selection?.count ?? 1) * item.images_per_group;
  return item.name + " · " + item.recipe_id + " · " + count + " 張" + (item.discord_enabled ? " · Discord" : "");
}

export function SeriesPresets({ style, selection, perGroup, issue, onApply }: {
  style?: RecipeSummary;
  selection: Selection | null | string;
  perGroup: number;
  issue: string;
  onApply: (item: Preset) => void;
}) {
  const [items, setItems] = useState<Preset[]>();
  const [refresh, setRefresh] = useState(0);
  const [active, setActive] = useState<Preset>();
  const [mode, setMode] = useState<"idle" | "edit" | "delete">("idle");
  const [name, setName] = useState("");
  const [discordRecipe, setDiscordRecipe] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const canShare = !!style?.shared_style && !!style.style_readiness?.ready;
  const enabled = canShare && discordRecipe === style?.id;

  useEffect(() => {
    const controller = new AbortController();
    series.presets(controller.signal)
      .then(result => { if (!controller.signal.aborted) setItems(result.items); })
      .catch(reason => { if (!controller.signal.aborted) setError(errorText(reason)); });
    return () => controller.abort();
  }, [refresh]);

  function select(item?: Preset) {
    setActive(item);
    setMode("idle");
    setError("");
    setNotice("");
    if (item) {
      onApply(item);
      setNotice("已套用方案，保留角色並恢復每張隨機 Seed。");
    }
  }

  function edit(item?: Preset) {
    setActive(item);
    setMode("edit");
    setName(item?.name ?? "");
    setDiscordRecipe(item?.discord_enabled ? item.recipe_id : undefined);
    setError("");
    setNotice("");
  }

  async function save() {
    if (!style || issue || typeof selection === "string" || !name.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      // Store the user's selection rules, never the preview's sampled rows or locks.
      const saved = await series.savePreset({
        name: name.trim(), recipe_id: style.id, selection, images_per_group: perGroup, discord_enabled: enabled,
      }, active);
      setItems(previous => [saved, ...previous.filter(item => item.id !== saved.id)]);
      setActive(saved);
      setMode("idle");
      setNotice("已儲存「" + saved.name + "」" + (saved.discord_enabled ? "，可在 Discord 使用。" : "。"));
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!active || busy) return;
    setBusy(true);
    setError("");
    try {
      await series.deletePreset(active);
      setItems(previous => previous.filter(item => item.id !== active.id));
      select();
      setNotice("已刪除方案，現有配方和生成紀錄不受影響。");
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <fieldset className={card + " space-y-3"} disabled={busy}>
      <div className="flex items-center justify-between gap-2">
        <label htmlFor="series-preset" className="font-medium text-white">生成方案</label>
        <button className={link} onClick={() => {
          select();
          setItems(undefined);
          setRefresh(n => n + 1);
        }}>更新方案清單</button>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <select id="series-preset" className={field + " flex-1"} value={active?.id ?? ""} disabled={!items?.length}
          onChange={event => select(items.find(item => item.id === Number(event.target.value)))}>
          <option value="">{!items ? (error ? "無法讀取方案" : "讀取方案中…") : items.length ? "選擇方案即可套用" : "尚未儲存方案"}</option>
          {items?.map(item => <option key={item.id} value={item.id}>{optionLabel(item)}</option>)}
        </select>
        {active && <button className={link} onClick={() => select(active)}>重新套用</button>}
        {mode === "idle" && <button className={secondary} disabled={!items} onClick={() => edit(active)}>{active ? "管理方案" : "新增方案"}</button>}
      </div>
      {mode === "edit" && <div className="space-y-3 text-sm">
        <label className="block">方案名稱
          <input className={field} maxLength={60} placeholder="例如，日常穿搭" value={name}
            onChange={event => setName(event.target.value)} />
        </label>
        <p className="text-xs leading-relaxed text-slate-400">
          儲存下方的風格、選取條件和張數。保留手選順序或 Excel 列號，不儲存角色、抽選結果、鎖定或本次生成參數。
        </p>
        <label className="flex items-center gap-2">
          <input type="checkbox" className="accent-violet-500" disabled={!canShare} checked={enabled}
            onChange={event => setDiscordRecipe(event.target.checked ? style.id : undefined)} />
          在 Discord 使用
        </label>
        <p className="text-xs leading-relaxed text-slate-400">
          {!canShare && "請選已分享且可用的風格。"}僅限本人在指定的年齡限制頻道操作。能查看頻道的人都能看到進度和原圖。
        </p>
        {issue && <Notice>{issue}</Notice>}
        <div className="flex flex-wrap items-center gap-3">
          <button className={primary} disabled={!!issue || !name.trim()} onClick={() => void save()}>
            {active ? "更新方案" : "儲存方案"}
          </button>
          {active && <button className={link} onClick={() => edit()}>另存新方案</button>}
          <button className={link} onClick={() => { setMode("idle"); setError(""); }}>取消</button>
          {active && <button className="ml-auto text-rose-300" onClick={() => setMode("delete")}>刪除方案</button>}
        </div>
      </div>}
      {mode === "delete" && active && <Notice>
        <p>確定刪除方案「{active.name}」？此操作無法復原。</p>
        <div className="mt-2 flex gap-3">
          <button className={secondary} onClick={() => void remove()}>確認刪除</button>
          <button className={link} onClick={() => setMode("edit")}>取消</button>
        </div>
      </Notice>}
      {error && <Notice>{error}</Notice>}
      {notice && <p role="status" className="break-words text-xs text-emerald-300">{notice}</p>}
    </fieldset>
  );
}
