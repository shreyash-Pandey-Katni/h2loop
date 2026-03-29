import { useEffect, useRef, useState, useCallback } from "react";
import mermaid from "mermaid";
import { downloadSvg, downloadPng } from "../utils/exportDiagram";

mermaid.initialize({ startOnLoad: false, theme: "default" });

const MIN_SCALE = 0.2;
const MAX_SCALE = 4;
const ZOOM_STEP = 0.15;

interface MermaidDiagramProps {
  syntax: string;
  functionName?: string;
}

export function MermaidDiagram({ syntax, functionName }: MermaidDiagramProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<HTMLDivElement>(null);

  const [scale, setScale] = useState(1);
  const [translate, setTranslate] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [renderError, setRenderError] = useState(false);
  const dragStart = useRef({ x: 0, y: 0, tx: 0, ty: 0 });

  // Render mermaid SVG
  useEffect(() => {
    if (!svgRef.current || !syntax) return;
    setRenderError(false);

    const id = `md-${Math.random().toString(36).slice(2)}`;
    mermaid
      .render(id, syntax)
      .then(({ svg }) => {
        if (svgRef.current) {
          svgRef.current.innerHTML = svg;
          // Make SVG fill its container
          const svgEl = svgRef.current.querySelector("svg");
          if (svgEl) {
            svgEl.style.maxWidth = "none";
            svgEl.style.height = "auto";
          }
        }
      })
      .catch(() => {
        setRenderError(true);
      });
  }, [syntax]);

  // Reset view when syntax changes
  useEffect(() => {
    setScale(1);
    setTranslate({ x: 0, y: 0 });
  }, [syntax]);

  // Zoom with mouse wheel — must use native listener with { passive: false }
  // to actually prevent page scroll. React's onWheel is passive by default.
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      setScale((prev) => {
        const delta = e.deltaY > 0 ? -ZOOM_STEP : ZOOM_STEP;
        return Math.min(MAX_SCALE, Math.max(MIN_SCALE, prev + delta));
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  // Pan with mouse drag
  const handlePointerDown = useCallback(
    (e: React.PointerEvent) => {
      if (e.button !== 0) return;
      setDragging(true);
      dragStart.current = { x: e.clientX, y: e.clientY, tx: translate.x, ty: translate.y };
      (e.target as HTMLElement).setPointerCapture(e.pointerId);
    },
    [translate],
  );

  const handlePointerMove = useCallback(
    (e: React.PointerEvent) => {
      if (!dragging) return;
      setTranslate({
        x: dragStart.current.tx + (e.clientX - dragStart.current.x),
        y: dragStart.current.ty + (e.clientY - dragStart.current.y),
      });
    },
    [dragging],
  );

  const handlePointerUp = useCallback(() => {
    setDragging(false);
  }, []);

  // Double-click to reset
  const resetView = useCallback(() => {
    setScale(1);
    setTranslate({ x: 0, y: 0 });
  }, []);

  const zoomIn = useCallback(() => {
    setScale((s) => Math.min(MAX_SCALE, s + ZOOM_STEP));
  }, []);

  const zoomOut = useCallback(() => {
    setScale((s) => Math.max(MIN_SCALE, s - ZOOM_STEP));
  }, []);

  const pct = Math.round(scale * 100);

  const handleExportSvg = useCallback(() => {
    const svg = svgRef.current?.querySelector("svg");
    if (svg) downloadSvg(svg, functionName ?? "diagram");
  }, [functionName]);

  const handleExportPng = useCallback(() => {
    const svg = svgRef.current?.querySelector("svg");
    if (svg) downloadPng(svg, functionName ?? "diagram");
  }, [functionName]);

  if (renderError) {
    return (
      <div className="flex items-center justify-center h-48 bg-slate-50 rounded-lg border border-dashed border-slate-300">
        <p className="text-sm text-red-500">Failed to render diagram</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full rounded-lg border border-slate-200 bg-white overflow-hidden">
      {/* Toolbar */}
      <div className="flex items-center gap-1 px-3 py-1.5 border-b border-slate-100 bg-slate-50/60">
        <button
          onClick={zoomOut}
          className="w-7 h-7 flex items-center justify-center rounded text-slate-500 hover:bg-slate-200 hover:text-slate-700 text-base leading-none transition-colors"
          title="Zoom out"
        >
          -
        </button>
        <span className="text-xs text-slate-400 w-10 text-center tabular-nums">
          {pct}%
        </span>
        <button
          onClick={zoomIn}
          className="w-7 h-7 flex items-center justify-center rounded text-slate-500 hover:bg-slate-200 hover:text-slate-700 text-base leading-none transition-colors"
          title="Zoom in"
        >
          +
        </button>
        <div className="w-px h-4 bg-slate-200 mx-1" />
        <button
          onClick={resetView}
          className="text-xs text-slate-500 hover:text-slate-700 px-2 py-1 rounded hover:bg-slate-200 transition-colors"
          title="Reset view"
        >
          Reset
        </button>
        <div className="w-px h-4 bg-slate-200 mx-1" />
        <button
          onClick={handleExportSvg}
          className="text-xs text-slate-500 hover:text-slate-700 px-2 py-1 rounded hover:bg-slate-200 transition-colors"
          title="Download SVG"
        >
          SVG
        </button>
        <button
          onClick={handleExportPng}
          className="text-xs text-slate-500 hover:text-slate-700 px-2 py-1 rounded hover:bg-slate-200 transition-colors"
          title="Download PNG"
        >
          PNG
        </button>
      </div>

      {/* Diagram viewport */}
      <div
        ref={containerRef}
        className={`relative flex-1 min-h-0 overflow-hidden bg-[repeating-conic-gradient(rgb(241_245_249)_0%_25%,transparent_0%_50%)] bg-[length:20px_20px] ${
          dragging ? "cursor-grabbing" : "cursor-grab"
        }`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onDoubleClick={resetView}
      >
        <div
          ref={svgRef}
          className="absolute inset-0 flex items-center justify-center select-none"
          style={{
            transform: `translate(${translate.x}px, ${translate.y}px) scale(${scale})`,
            transformOrigin: "center center",
            transition: dragging ? "none" : "transform 0.15s ease-out",
          }}
        />
      </div>
    </div>
  );
}
