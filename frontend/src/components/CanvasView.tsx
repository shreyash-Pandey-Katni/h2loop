import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useJobContext } from "../context/JobContext";
import { MermaidDiagram } from "./MermaidDiagram";

export function CanvasView() {
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const fnParam = searchParams.get("fn");
  const selectedFn = fnParam !== null ? Number(fnParam) : null;
  const [panelOpen, setPanelOpen] = useState(true);

  const { currentJob, setCurrentJobId, streamingTokens } = useJobContext();

  // Sync route param → context
  useEffect(() => {
    setCurrentJobId(id ?? null);
  }, [id, setCurrentJobId]);

  if (!currentJob) {
    return (
      <div className="h-full flex items-center justify-center">
        <span className="w-5 h-5 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
        <span className="ml-3 text-sm text-slate-500">Loading...</span>
      </div>
    );
  }

  // Progress bar for running jobs
  const isRunning = currentJob.status === "running";
  const pct =
    currentJob.total_functions > 0
      ? Math.round((currentJob.processed_functions / currentJob.total_functions) * 100)
      : 0;

  // Determine what to show on canvas
  const fnResult = selectedFn !== null ? currentJob.results[selectedFn] : null;
  const streamingText = selectedFn !== null ? streamingTokens[selectedFn] : null;

  // Error state
  if (currentJob.status === "failed" && currentJob.error) {
    return (
      <div className="h-full flex flex-col">
        {renderHeader()}
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <p className="text-red-600 text-sm mb-1">Analysis failed</p>
            <p className="text-xs text-red-400">{currentJob.error}</p>
          </div>
        </div>
      </div>
    );
  }

  function renderHeader() {
    return (
      <div className="shrink-0 flex items-center justify-between px-4 py-2 border-b border-slate-200 bg-white">
        <div className="flex items-center gap-3">
          <span className="font-mono text-xs text-slate-500">
            {currentJob!.job_id.slice(0, 8)}
          </span>
          {fnResult && (
            <>
              <span className="text-slate-300">/</span>
              <span className="font-mono text-sm font-medium text-slate-800">
                {fnResult.name}()
              </span>
            </>
          )}
        </div>
        {isRunning && currentJob!.total_functions > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500 tabular-nums">
              {currentJob!.processed_functions}/{currentJob!.total_functions}
            </span>
            <div className="w-24 bg-slate-100 rounded-full h-1.5 overflow-hidden">
              <div
                className="bg-indigo-500 h-full rounded-full transition-all duration-300"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        )}
      </div>
    );
  }

  // If streaming tokens for the selected function — show raw preview
  if (streamingText) {
    return (
      <div className="h-full flex flex-col">
        {renderHeader()}
        <div className="flex-1 overflow-auto p-4 bg-slate-50">
          <div className="flex items-center gap-2 mb-3">
            <span className="w-3 h-3 border-2 border-indigo-400 border-t-transparent rounded-full animate-spin" />
            <span className="text-xs text-slate-500">Generating diagram...</span>
          </div>
          <pre className="text-xs font-mono text-slate-600 whitespace-pre-wrap bg-white border border-slate-200 rounded-lg p-4">
            {streamingText}
          </pre>
        </div>
      </div>
    );
  }

  // If a function is selected and has a result — show split pane
  if (fnResult) {
    return (
      <div className="h-full flex flex-col">
        {renderHeader()}
        <div className="flex-1 flex min-h-0 relative">
          {/* Left: Diagram */}
          <div className="flex-1 overflow-hidden p-2 min-w-0">
            <MermaidDiagram syntax={fnResult.mermaid} functionName={fnResult.name} />
          </div>

          {/* Right: Source + Syntax panel */}
          {panelOpen && (
            <div className="w-[380px] shrink-0 border-l border-slate-200 flex flex-col min-h-0 bg-white">
              {/* Source Code */}
              {fnResult.code && (
                <div className="flex-1 min-h-0 flex flex-col border-b border-slate-200">
                  <div className="px-3 py-1.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider bg-slate-50 border-b border-slate-100 shrink-0">
                    Source Code
                  </div>
                  <pre className="flex-1 overflow-auto p-3 text-xs font-mono text-slate-700 whitespace-pre bg-white">
                    {fnResult.code}
                  </pre>
                </div>
              )}
              {/* Mermaid Syntax */}
              <div className="flex-1 min-h-0 flex flex-col">
                <div className="px-3 py-1.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider bg-slate-50 border-b border-slate-100 shrink-0">
                  Mermaid Syntax
                </div>
                <pre className="flex-1 overflow-auto p-3 text-xs font-mono text-slate-600 whitespace-pre bg-white">
                  {fnResult.mermaid}
                </pre>
              </div>
            </div>
          )}

          {/* Panel toggle */}
          <button
            onClick={() => setPanelOpen((v) => !v)}
            className="absolute top-14 right-2 z-10 w-7 h-7 flex items-center justify-center rounded bg-white border border-slate-200 text-slate-400 hover:text-slate-600 shadow-sm"
            title={panelOpen ? "Hide panel" : "Show panel"}
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              {panelOpen ? (
                <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5 21 12l-7.5 7.5M3 12h18" />
              ) : (
                <path strokeLinecap="round" strokeLinejoin="round" d="M10.5 19.5 3 12l7.5-7.5M21 12H3" />
              )}
            </svg>
          </button>
        </div>
      </div>
    );
  }

  // Job selected but no function selected — show overview or prompt
  if (currentJob.results.length === 0) {
    if (currentJob.status === "completed") {
      return (
        <div className="h-full flex flex-col">
          {renderHeader()}
          <div className="flex-1 flex items-center justify-center">
            <p className="text-sm text-slate-400">No functions found in the submitted code.</p>
          </div>
        </div>
      );
    }
    // Still running/pending
    return (
      <div className="h-full flex flex-col">
        {renderHeader()}
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <span className="inline-block w-5 h-5 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
            <p className="text-sm text-slate-400 mt-3">Analyzing functions...</p>
          </div>
        </div>
      </div>
    );
  }

  // Has results but none selected — show first function's diagram with split pane
  const firstFn = currentJob.results[0];
  return (
    <div className="h-full flex flex-col">
      {renderHeader()}
      <div className="flex-1 flex min-h-0 relative">
        <div className="flex-1 overflow-hidden p-2 min-w-0">
          <MermaidDiagram syntax={firstFn.mermaid} functionName={firstFn.name} />
        </div>

        {panelOpen && (
          <div className="w-[380px] shrink-0 border-l border-slate-200 flex flex-col min-h-0 bg-white">
            {firstFn.code && (
              <div className="flex-1 min-h-0 flex flex-col border-b border-slate-200">
                <div className="px-3 py-1.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider bg-slate-50 border-b border-slate-100 shrink-0">
                  Source Code
                </div>
                <pre className="flex-1 overflow-auto p-3 text-xs font-mono text-slate-700 whitespace-pre bg-white">
                  {firstFn.code}
                </pre>
              </div>
            )}
            <div className="flex-1 min-h-0 flex flex-col">
              <div className="px-3 py-1.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider bg-slate-50 border-b border-slate-100 shrink-0">
                Mermaid Syntax
              </div>
              <pre className="flex-1 overflow-auto p-3 text-xs font-mono text-slate-600 whitespace-pre bg-white">
                {firstFn.mermaid}
              </pre>
            </div>
          </div>
        )}

        <button
          onClick={() => setPanelOpen((v) => !v)}
          className="absolute top-14 right-2 z-10 w-7 h-7 flex items-center justify-center rounded bg-white border border-slate-200 text-slate-400 hover:text-slate-600 shadow-sm"
          title={panelOpen ? "Hide panel" : "Show panel"}
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            {panelOpen ? (
              <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5 21 12l-7.5 7.5M3 12h18" />
            ) : (
              <path strokeLinecap="round" strokeLinejoin="round" d="M10.5 19.5 3 12l7.5-7.5M21 12H3" />
            )}
          </svg>
        </button>
      </div>
    </div>
  );
}
