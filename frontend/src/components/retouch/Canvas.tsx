import { useEffect, useRef, useState, type PointerEvent } from "react";
import { maskUrl, type Crop, type Job, type Settings } from "../../api/retouch";
import { btn, hint, row, warning } from "./Shared";

type Point = { x: number; y: number };
type Tool = "pan" | "crop" | "paint" | "erase";
type Size = { width: number; height: number };
const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(max, n));
const center = { x: 0, y: 0 };
const tools: [Tool, string][] = [["pan", "平移"], ["crop", "選取試算區"], ["paint", "畫筆"], ["erase", "橡皮擦"]];

export function cropAt(point: Point, size: Size, edge: number): Crop {
  const width = Math.min(1, edge / size.width);
  const height = Math.min(1, edge / size.height);
  return { width, height, x: clamp(point.x - width / 2, 0, 1 - width), y: clamp(point.y - height / 2, 0, 1 - height) };
}

function approximation(settings: Settings) {
  const brightness = Number(settings.brightness ?? 100);
  const saturation = Number(settings.saturation ?? 100);
  const contrast = Number(settings.contrast ?? 100);
  const soft = Math.min(3, Number(settings.soft_focus || 0) / 30);
  const look = settings.look === "mono" ? "grayscale(1)" : settings.look === "sepia" ? "sepia(1)"
    : settings.look === "vivid" ? "saturate(1.25) contrast(1.08)" : "grayscale(" + Number(settings.grayscale || 0) + "%)";
  const light = brightness * 2 ** Number(settings.exposure || 0);
  return "brightness(" + light + "%) saturate(" + saturation + "%) contrast(" + contrast + "%) blur(" + soft + "px) " + look;
}

interface Props {
  url: string;
  settings: Settings;
  version?: Job;
  preview?: Job;
  crop: Crop;
  selectCrop: (crop: Crop) => void;
  uploadMask: (mask: Blob) => void;
  busy: boolean;
}

export default function Canvas({ url, settings, version, preview, crop, selectCrop, uploadMask, busy }: Props) {
  const viewport = useRef<HTMLDivElement>(null);
  const drawing = useRef<HTMLCanvasElement>(null);
  const drag = useRef<{ id: number; last: Point }>();
  const [bounds, setBounds] = useState<Size>({ width: 600, height: 450 });
  const [size, setSize] = useState<Size>();
  const [scale, setScale] = useState<number | null>(null);
  const [offset, setOffset] = useState(center);
  const [tool, setTool] = useState<Tool>("pan");
  const [brush, setBrush] = useState(44);
  const [edge, setEdge] = useState(384);
  const [wipe, setWipe] = useState(40);
  const [before, setBefore] = useState(false);
  const [failed, setFailed] = useState(false);
  const [maskError, setMaskError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const painting = tool === "paint" || tool === "erase";
  const base = version?.width ? { width: version.width, height: version.height } : size || bounds;
  const fit = Math.min(bounds.width / base.width, bounds.height / base.height);
  const zoom = scale ?? fit;
  const width = zoom * base.width;
  const height = zoom * base.height;
  const mask = String(settings.mask_id || "");

  // The painting layer intentionally hides color approximations. Reveal an explicitly requested test crop.
  useEffect(() => {
    if (!preview?.url) return;
    setTool("pan");
    setWipe((value) => Math.min(value, Math.floor(crop.x * 100)));
  }, [preview?.url]);

  useEffect(() => {
    if (!window.ResizeObserver) return;
    const observer = new ResizeObserver(([entry]) => setBounds(entry.contentRect));
    observer.observe(viewport.current!);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const element = viewport.current!;
    const wheel = (event: WheelEvent) => {
      if (Math.abs(event.deltaY) < 1) return;
      event.preventDefault();
      const rect = element.getBoundingClientRect();
      magnify(event.deltaY > 0 ? 0.9 : 1.1, {
        x: event.clientX - rect.left - rect.width / 2, y: event.clientY - rect.top - rect.height / 2,
      });
    };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, [bounds, zoom, offset, base.width, base.height]);
  useEffect(() => {
    if (!painting || !size) return;
    const canvas = drawing.current!;
    const ratio = Math.min(1, 1600 / Math.max(size.width, size.height));
    canvas.width = Math.max(1, Math.round(size.width * ratio));
    canvas.height = Math.max(1, Math.round(size.height * ratio));
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    setMaskError("");
    ctx.fillStyle = "black";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    setLoaded(!mask);
    if (!mask) return;
    const image = new Image();
    image.onload = () => {
      ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
      setLoaded(true);
    };
    image.onerror = () => setMaskError("遮罩載入失敗，請重試或移除遮罩。");
    image.src = maskUrl(mask);
    return () => { image.onload = image.onerror = null; };
  }, [painting, size, mask]);

  function position(e: PointerEvent<HTMLDivElement>): Point {
    const bounds = e.currentTarget.getBoundingClientRect();
    return { x: (e.clientX - bounds.left) / bounds.width, y: (e.clientY - bounds.top) / bounds.height };
  }
  function limitOffset(point: Point, z = zoom) {
    const x = (bounds.width + base.width * z) / 2 - 20;
    const y = (bounds.height + base.height * z) / 2 - 20;
    return { x: clamp(point.x, -x, x), y: clamp(point.y, -y, y) };
  }
  function magnify(factor: number, pointer = center) {
    const z = clamp(zoom * factor, Math.min(0.05, fit), Math.max(8, fit));
    const shift = (v: number, cursor: number) => cursor + (v - cursor) * z / zoom;
    setScale(z);
    setOffset(limitOffset({ x: shift(offset.x, pointer.x), y: shift(offset.y, pointer.y) }, z));
  }
  function stroke(last: Point, current: Point) {
    const canvas = drawing.current;
    const ctx = canvas?.getContext("2d");
    if (!ctx) return;
    ctx.strokeStyle = tool === "paint" ? "white" : "black";
    ctx.lineWidth = brush * canvas.width / size!.width;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(last.x * canvas.width, last.y * canvas.height);
    ctx.lineTo(current.x * canvas.width + 0.01, current.y * canvas.height);
    ctx.stroke();
  }
  function move(e: PointerEvent<HTMLDivElement>) {
    if (drag.current?.id !== e.pointerId || !size) return;
    const current = position(e);
    if (tool === "crop") selectCrop(cropAt(current, size, edge));
    else if (painting) stroke(drag.current.last, current);
    else {
      const dx = e.clientX - drag.current.last.x;
      const dy = e.clientY - drag.current.last.y;
      setOffset((p) => limitOffset({ x: p.x + dx, y: p.y + dy }));
      drag.current.last = { x: e.clientX, y: e.clientY };
      return;
    }
    drag.current.last = current;
  }
  function finish(e: PointerEvent<HTMLDivElement>) {
    if (drag.current?.id !== e.pointerId) return;
    drag.current = undefined;
    if (painting) {
      drawing.current!.toBlob((blob) => {
        if (blob) uploadMask(blob);
        else setMaskError("遮罩編碼失敗。");
      }, "image/png");
    }
  }

  return (
    <section className="flex min-w-0 flex-1 flex-col gap-2">
      <div className={row}>
        <button className={btn} onClick={() => { setScale(null); setOffset(center); }}>適合視窗</button>
        <button className={btn} onClick={() => magnify(1 / zoom)}>100%</button>
        <button className={btn} aria-label="縮小" onClick={() => magnify(0.8)}>−</button>
        <span className="w-12 text-center tabular-nums">{Math.round(zoom * 100)}%</span>
        <button className={btn} aria-label="放大" onClick={() => magnify(1.25)}>＋</button>
        {size && <span className={hint}>來源 {size.width} × {size.height}</span>}
        <button className={btn + " ml-auto select-none touch-none"}
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); setBefore(true); }}
          onLostPointerCapture={() => setBefore(false)}
          onKeyDown={(e) => { if (e.key === " ") setBefore(true); }} onKeyUp={() => setBefore(false)}
          onBlur={() => setBefore(false)}>按住看原圖</button>
      </div>
      <div ref={viewport} className="relative min-h-64 flex-1 touch-none select-none overflow-hidden rounded-xl bg-black/70 overscroll-contain lg:min-h-[max(260px,calc(100dvh-344px))]">
        <div className={"absolute " + (tool === "pan" ? "cursor-grab active:cursor-grabbing" : "cursor-crosshair")}
          style={{ width, height, left: (bounds.width - width) / 2 + offset.x, top: (bounds.height - height) / 2 + offset.y }}
          onPointerDown={(event) => {
            if (!size || drag.current || (painting && (busy || !loaded))) return;
            event.currentTarget.setPointerCapture(event.pointerId);
            drag.current = { id: event.pointerId, last: tool === "pan" ? { x: event.clientX, y: event.clientY } : position(event) };
            move(event);
          }} onPointerMove={move} onPointerUp={finish} onPointerCancel={finish} onLostPointerCapture={finish}>
          <img src={url} draggable={false} alt="來源圖" className="absolute inset-0 h-full w-full object-contain"
            onError={() => setFailed(true)} onLoad={(event) => {
              const next = { width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight };
              setSize(next);
              selectCrop(cropAt({ x: 0.5, y: 0.5 }, next, edge));
            }} />
          {!before && !painting && <>
            <div className="absolute inset-0 bg-black" style={{ clipPath: "inset(0 0 0 " + wipe + "%)" }}>
              <img src={version?.url || url} draggable={false} alt={version ? "完整版本" : "即時調色預覽"}
                className="h-full w-full object-contain" style={{ filter: version ? undefined : approximation(settings) }} />
              {preview?.url && <img src={preview.url} alt="局部試算結果" className="absolute" draggable={false}
                style={{ left: crop.x * 100 + "%", top: crop.y * 100 + "%", width: crop.width * 100 + "%", height: crop.height * 100 + "%" }} />}
            </div>
            {wipe > 0 && wipe < 100 && <span className="absolute inset-y-0 z-10 flex w-6 -translate-x-1/2 cursor-ew-resize items-center justify-center"
              aria-hidden="true" style={{ left: wipe + "%" }}
              onPointerDown={(e) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); }}
              onPointerMove={(e) => {
                if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
                e.stopPropagation();
                const frame = e.currentTarget.parentElement!.getBoundingClientRect();
                setWipe(clamp(Math.round((e.clientX - frame.left) * 100 / frame.width), 0, 100));
              }}>
              <span className="absolute inset-y-0 w-px bg-white shadow" />
              <span className="z-10 rounded-full border border-white/70 bg-slate-900 px-1 text-white">↔</span>
            </span>}
            {(tool === "crop" || preview) && <div className="pointer-events-none absolute border-2 border-dashed border-amber-300"
              style={{ left: crop.x * 100 + "%", top: crop.y * 100 + "%", width: crop.width * 100 + "%", height: crop.height * 100 + "%" }} />}
          </>}
          {painting && <canvas ref={drawing} className={"absolute inset-0 h-full w-full mix-blend-screen " + (before ? "opacity-0" : "opacity-60")} />}
        </div>
        {failed && <p className="absolute inset-0 grid place-content-center bg-black/70 text-amber-300">找不到來源圖，請重新選擇來源。</p>}
        <span className="pointer-events-none absolute bottom-2 right-2 rounded bg-black/75 px-2 py-1 text-xs text-white">
          {before ? "原圖" : painting ? "白色區域套用效果" : version ? "完整版本" : preview ? "框內為後端試算" : "即時近似 · 僅基本調色"}
        </span>
      </div>
      <label className={row + " text-xs"}>
        修圖前
        <input aria-label="修圖前後分界" value={wipe} className="min-w-16 flex-1 accent-emerald-400" type="range"
          disabled={painting} min={0} max={100} onChange={(e) => setWipe(Number(e.target.value))} />
        修圖後
      </label>
      <div className={row}>
        {tools.filter(([key]) => !version || key === "pan").map(([key, label]) => (
          <button key={key} className={btn + " aria-pressed:border-emerald-400 aria-pressed:text-emerald-300"}
            aria-pressed={tool === key} onClick={() => setTool(key)}>{label}</button>
        ))}
        {painting && <label className={row + " text-xs"}>
          筆刷 {brush} px
          <input className="w-28 accent-emerald-400" type="range" min={2} max={200} value={brush} onChange={(e) => setBrush(+e.target.value)} />
        </label>}
        {tool === "crop" && <label className={row + " text-xs"}>
          拖曳定位 · {edge} px
          <input className="w-24 accent-emerald-400" type="range" min={128} max={512} step={32} value={edge}
            onChange={(e) => {
              const next = +e.target.value;
              setEdge(next);
              if (size) selectCrop(cropAt({ x: crop.x + crop.width / 2, y: crop.y + crop.height / 2 }, size, next));
            }} />
        </label>}
        {preview?.url && <a className="text-sky-300 underline" href={preview.url} target="_blank" rel="noreferrer">檢視試算細節</a>}
      </div>
      {maskError && <p className={warning}>{maskError}</p>}
    </section>
  );
}
