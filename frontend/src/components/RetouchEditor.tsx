import { useEffect, useRef, useState } from "react";
import * as api from "../api/retouch";
import type { Asset, AssetKind, Crop, Edit, Job, Preset, Profile, RetouchState, Settings } from "../api/retouch";
import Canvas from "./retouch/Canvas";
import { Panels, Presets } from "./retouch/Panels";
import { EdgeOptions, JobLink, RetouchDialog, RunProgress, active, box, btn, field, fullVersion, hint, localTime, missingTools, primary, row, useRetouch, useSubmitRun, warning } from "./retouch/Shared";
import { useDraft } from "./retouch/useDraft";

interface Props {
  imageId: number;
  approved?: boolean;
  onClose: () => void;
}

function versionName(job: Job) {
  return localTime(job.created_at) + " · " + job.id.slice(0, 6) + " · " + job.width + " × " + job.height;
}

function Editor({ imageId, approved, onClose, state, profile, reload }: Props & {
  state: RetouchState; profile: Profile; reload: () => void;
}) {
  const sourceHash = (id: string) => id === "original" ? state.source_hash : id === "working" ? state.working_hash || undefined : undefined;
  const draft = useDraft(imageId, state.draft || { revision: 0, settings: profile.defaults, source: "original" }, sourceHash);
  const { edit } = draft;
  const { settings, source } = edit;
  const submitRun = useSubmitRun();
  const [presets, setPresets] = useState(state.presets);
  const [preset, setPreset] = useState<Preset>();
  const [jobs, setJobs] = useState(state.jobs);
  const [pinned, setPinned] = useState(state.pinned_id);
  const [pinToken, setPinToken] = useState(state.pin_token);
  const [view, setView] = useState<Job>();
  const [edges, setEdges] = useState<number[]>([]);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [pending, setPending] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [closing, setClosing] = useState(false);
  const [crop, setCrop] = useState<Crop>({ x: 0.25, y: 0.25, width: 0.5, height: 0.5 });
  const [test, setTest] = useState<{ job: Job; edit: Edit; crop: Crop }>();
  const [pollError, setPollError] = useState("");
  const sample = test?.edit === edit && test?.crop === crop && !view ? test.job : undefined;
  const versions = jobs.filter(fullVersion);
  const available = source === "working" ? state.working_url : source === "original" ? state.source_url
    : versions.find((job) => job.id === source)?.url;
  const blockers = missingTools(profile, state.capabilities, settings);
  const waiting = jobs.filter((job) => !job.preview && !fullVersion(job) && job.status !== "canceled");
  const currentEdit = useRef(edit);
  currentEdit.current = edit;

  // Never infer a preview from "latest job". Only the exact request and unchanged editor may display it.
  useEffect(() => {
    if (!sample || !active(sample)) return;
    let valid = true;
    const timer = window.setTimeout(async () => {
      try {
        const result = await api.getRun(sample.run_id);
        const job = result.jobs.find((v) => v.id === sample.id);
        if (valid && job) setTest({ ...test!, job });
      } catch (e) {
        if (valid) { setTest(undefined); setError(api.errorMessage(e)); }
      }
    }, 1500);
    return () => { valid = false; clearTimeout(timer); };
  }, [sample]);

  useEffect(() => {
    if (pending || pollError || !jobs.some((job) => !job.preview && active(job))) return;
    let valid = true;
    const timer = window.setTimeout(() => {
      api.getState(imageId).then((latest) => {
        if (!valid) return;
        setJobs(latest.jobs);
      }).catch((e) => { if (valid) setPollError(api.errorMessage(e)); });
    }, 2500);
    return () => { valid = false; clearTimeout(timer); };
  }, [jobs, pending, pollError, imageId]);

  function leaveView() {
    setView(undefined);
    setTest(undefined);
    setNote("");
  }

  function adjust(next: Settings, slider?: string) {
    leaveView();
    draft.change({ ...edit, settings: next }, slider);
  }

  function applyVersion(job: Job) {
    const matches = source === "original" || source === "working"
      ? !!job.source_hash && job.source_hash === sourceHash(source)
      : job.source === source;
    if (matches || !job.settings.mask_id) return adjust(job.settings);
    const next = { ...job.settings };
    delete next.mask_id;
    delete next.mask_as_subject;
    adjust(next);
    setNote("來源不同或檔案已變更，已移除舊遮罩。請在目前來源重新建立遮罩。");
  }

  async function close() {
    if (pending || uploading || closing) return;
    setClosing(true);
    if (await draft.flush() || window.confirm("草稿尚未儲存。要放棄本次變更並關閉嗎？")) onClose();
    else setClosing(false);
  }

  async function run(action: () => Promise<void>) {
    if (pending || closing || uploading) return;
    setPending(true);
    setError("");
    setNote("");
    try { await action(); }
    catch (e) { setError(api.errorMessage(e)); }
    finally { setPending(false); }
  }

  function asset(kind: AssetKind, operation: () => Promise<Asset>, asSubject = false) {
    setUploading(true);
    setError("");
    operation().then((result) => {
      if (currentEdit.current === edit) adjust({
        ...settings, [kind + "_id"]: result.id, ...(asSubject && { mask_as_subject: true }),
      });
    }).catch((e) => setError(api.errorMessage(e))).finally(() => setUploading(false));
  }

  function savePreset(name: string, prior?: Preset) {
    run(async () => {
      const result = await api.savePreset({ name, settings, ...(prior && { id: prior.id, revision: prior.revision }) });
      setPresets((list) => [result, ...list]);
      setPreset(result);
      setNote("已儲存「" + result.name + "」v" + result.revision);
    });
  }

  function render(preview: boolean) {
    leaveView();
    run(async () => {
      const result = await submitRun({
        image_ids: [imageId], ...edit, preview, pin: false,
        ...(preview ? { crop } : { extra_edges: edges.filter((edge) => settings.size_mode !== "long" || edge !== settings.long_edge) }),
        ...(preset && preset.settings === settings && { preset_id: preset.id, preset_revision: preset.revision }),
      });
      if (preview) {
        if (currentEdit.current === edit) setTest({ edit, crop, job: result.jobs[0] });
      } else {
        setJobs((existing) => [...result.jobs, ...existing.filter((item) => item.run_id !== result.run_id)]);
        setNote("已送出完整版本，完成後可匯出或鎖定。");
      }
    });
  }

  function choosePin(jobId: string | null) {
    run(async () => {
      const result = await api.pin(imageId, jobId, pinToken);
      setPinned(result.pinned_id);
      setPinToken(result.pin_token);
      setNote(jobId ? "已鎖定發佈版本，核准狀態維持不變。" : "已取消鎖定，跟隨自動設定。");
    });
  }

  const panelDisabled = uploading || closing || draft.stale;
  const blocked = pending || panelDisabled || !!view || !available || blockers.length > 0;
  const isApproved = state.approved ?? approved;

  return (
    <RetouchDialog title={"修圖工作室 · #" + imageId} close={close} full>
      <div className="grid min-w-0 gap-3 p-3 lg:h-[calc(100dvh-3.5rem)] lg:grid-cols-[minmax(0,1fr)_23rem]">
        <div className="flex min-h-0 min-w-0 flex-col gap-3">
          <fieldset disabled={uploading || closing} className={row + " min-w-0"}>
            <select className={field + " flex-1"} aria-label="修圖來源" value={source} onChange={(e) => {
              const next = { ...settings };
              if (next.mask_id && !window.confirm("更換來源會移除目前遮罩。要繼續嗎？")) return;
              delete next.mask_id;
              if (next.mask_as_subject) next.mask_as_subject = false;
              leaveView();
              draft.change({ source: e.target.value, settings: next, expected_hash: sourceHash(e.target.value) });
            }}>
              <option value="original">原圖</option>
              {state.working_url && <option value="working">工作副本</option>}
              {versions.map((job) => <option value={job.id} key={job.id}>版本 {versionName(job)}</option>)}
              {!available && <option value={source} disabled>來源已失效</option>}
            </select>
            <button className={btn} disabled={!draft.canUndo} onClick={() => { leaveView(); draft.undo(); }}>復原</button>
            <button className={btn} disabled={!draft.canRedo} onClick={() => { leaveView(); draft.redo(); }}>重做</button>
            <button className={btn} disabled={draft.stale} onClick={() => adjust(profile.defaults)}>全部重設</button>
          </fieldset>
          {draft.stale && <p role="alert" className={warning}>
            草稿來源已變更。請選擇其他來源，或沿用調整設定並移除舊遮罩。
            {available && <button className={btn} onClick={() => {
              const next = { ...settings };
              delete next.mask_id;
              if (next.mask_as_subject) next.mask_as_subject = false;
              draft.change({ source, settings: next, expected_hash: sourceHash(source) });
            }}>使用目前來源</button>}
          </p>}
          {available ? <Canvas key={source + (view?.id || "")} url={available} settings={settings}
            version={view} preview={sample} crop={crop} selectCrop={setCrop}
            uploadMask={(blob) => asset("mask", () => api.uploadAsset("mask", blob))} busy={panelDisabled || pending} />
            : <p className={warning}>草稿來源目前無法取得。請明確選擇另一個來源。</p>}
          {view && <div className={row}>
            正在檢視 {versionName(view)} · 調整參數會回到草稿
            <button className={btn} onClick={leaveView}>回到草稿</button>
          </div>}
          <div className={row}>
            <button className={btn} disabled={blocked} onClick={() => render(true)}>局部試算</button>
            <button className={primary} disabled={blocked} onClick={() => render(false)}>儲存版本</button>
            <button className={btn} disabled={!draft.dirty || draft.writing || panelDisabled} onClick={draft.flush}>儲存草稿</button>
            <span className={hint} role="status">{uploading ? "處理素材…" : pending ? "送出中…" :
              draft.writing ? "儲存草稿中…" : draft.dirty ? "尚未儲存" : draft.revision ? "已儲存草稿 v" + draft.revision : "新草稿"}</span>
            {sample && active(sample) && <span className={hint}>後端試算中…</span>}
          </div>
          {!view && <EdgeOptions settings={settings} edges={edges} onChange={setEdges} />}
          <p className={hint}>局部試算依目前選區使用後端處理，AI 混合大於 0 時會使用 ComfyUI。請檢查亮部、文字與紋理。儲存版本不會核准或發佈。</p>
          {note && <p className="text-emerald-300" role="status">{note}</p>}
          {draft.error && <div className={warning} role="alert">草稿未儲存 · {draft.error} <button className={btn} disabled={pending || panelDisabled || draft.writing} onClick={reload}>重載草稿</button></div>}
          {(error || sample?.error) && <p className={warning} role="alert">{error || sample?.error}</p>}
          {blockers.length > 0 && <p className={warning}>缺少本機資源，請安裝或停用「{blockers.join("、")}」。</p>}
        </div>
        <aside className="min-w-0 space-y-3 lg:overflow-y-auto lg:pr-1">
          {pollError && <p className={warning}>{pollError} <button className={btn} onClick={() => setPollError("")}>重新查詢</button></p>}
          {!!waiting.length && <RunProgress jobs={waiting} />}
          {(pinned || versions.length > 0) && <section className={box}>
            <div className={row}>
              <h3 className="font-semibold text-white">完整版本 · {versions.length}</h3>
              {pinned && <button className={btn + " ml-auto"} disabled={pending} onClick={() => choosePin(null)}>跟隨自動預設</button>}
            </div>
            {!isApproved && <p className={hint}>尚未核准。手動鎖定只沿用到下次符合來源的核准。</p>}
            <ul className="max-h-56 space-y-3 overflow-y-auto">
              {versions.map((job) => <li className="flex items-start gap-2" key={job.id}>
                <button aria-label={"檢視版本 " + job.id} onClick={() => setView(job)} className="shrink-0">
                  <img className="h-20 w-14 rounded bg-black object-contain" loading="lazy" alt="" src={job.url!} />
                </button>
                <div className="min-w-0 space-y-1">
                  <button className="text-left text-xs text-white hover:underline" onClick={() => setView(job)}>{versionName(job)}</button>
                  <p className={hint}>{String(job.settings.format).toUpperCase()} · {job.source === "original" ? "原圖" :
                    job.source === "working" ? "工作副本" : "來源 " + job.source.slice(0, 6)}</p>
                  <div className={row + " text-xs"}>
                    <button className="text-sky-300 underline" disabled={panelDisabled} onClick={() => applyVersion(job)}>套用參數</button>
                    <JobLink job={job} />
                    {pinned === job.id ? <span className="text-emerald-300">已鎖定</span>
                      : <button className="text-amber-200 underline" disabled={pending} onClick={() => choosePin(job.id)}>
                        {isApproved ? "用於發佈" : "沿用至下次核准"}
                      </button>}
                  </div>
                </div>
              </li>)}
            </ul>
          </section>}
          <fieldset disabled={panelDisabled} className={box + " min-w-0"}>
            <fieldset className="min-w-0" disabled={pending}>
              <Presets presets={presets} current={preset} hasMask={!!settings.mask_id} save={savePreset}
                choose={(p) => { setPreset(p); adjust(p.settings); }} />
            </fieldset>
            <Panels profile={profile} capabilities={state.capabilities} settings={settings} onChange={adjust}
              onUpload={(kind, file) => asset(kind, () => api.uploadAsset(kind, file))}
              onSegment={() => asset("mask", () => api.generateMask(imageId, edit), true)} />
          </fieldset>
        </aside>
      </div>
    </RetouchDialog>
  );
}

export default function RetouchEditor(props: Props) {
  const { data, waiting, reload } = useRetouch(props.imageId);
  if (!data) return <RetouchDialog title="修圖工作室" close={props.onClose}>{waiting}</RetouchDialog>;
  return <Editor {...props} {...data} reload={reload} />;
}
