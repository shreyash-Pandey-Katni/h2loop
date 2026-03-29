import { useState, useRef, useCallback } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useJobContext } from "../context/JobContext";

const MODEL_OPTIONS = [
  { value: "", label: "Default (server)" },
  { value: "ollama/granite4", label: "Ollama — granite4" },
  { value: "github/gpt-4o-mini", label: "GitHub — gpt-4o-mini" },
];

const DIAGRAM_MODE_OPTIONS = [
  { value: "", label: "Default (server)" },
  { value: "ast", label: "AST (deterministic)" },
  { value: "llm", label: "LLM (AI-generated)" },
];

const STATUS_DOT: Record<string, string> = {
  pending: "bg-slate-400",
  running: "bg-blue-500 animate-pulse",
  completed: "bg-emerald-500",
  failed: "bg-red-500",
  canceled: "bg-amber-500",
};

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

interface SidebarProps {
  onNavigate?: () => void;
}

export function Sidebar({ onNavigate }: SidebarProps) {
  const navigate = useNavigate();
  const { id: activeJobId } = useParams<{ id: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFn = searchParams.get("fn");

  const { jobs, currentJob, refreshJobs, streamingTokens, updateFunctionResult } = useJobContext();

  // --- New Analysis section ---
  const [newOpen, setNewOpen] = useState(false);
  const [code, setCode] = useState("");
  const [model, setModel] = useState("");
  const [diagramMode, setDiagramMode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = () => setCode(reader.result as string);
      reader.readAsText(file);
    }
  };

  const handleSubmit = async () => {
    if (!code.trim()) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const { job_id } = await api.createJob(code, model || undefined, diagramMode || undefined);
      setCode("");
      setNewOpen(false);
      refreshJobs();
      navigate(`/jobs/${job_id}`);
      onNavigate?.();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Failed to create job");
    } finally {
      setSubmitting(false);
    }
  };

  // --- Function list expanded syntax state ---
  const [expandedFns, setExpandedFns] = useState<Set<number>>(new Set());
  const toggleFnExpand = useCallback((idx: number) => {
    setExpandedFns((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      return next;
    });
  }, []);

  // --- Fix with AI ---
  const [fixingIndex, setFixingIndex] = useState<number | null>(null);
  const handleFix = useCallback(
    async (idx: number) => {
      if (!activeJobId) return;
      setFixingIndex(idx);
      try {
        const result = await api.fixFunction(activeJobId, idx);
        updateFunctionResult(idx, result.mermaid);
      } catch {
        // silent
      } finally {
        setFixingIndex(null);
      }
    },
    [activeJobId, refreshJobs],
  );

  return (
    <div className="flex flex-col h-full text-sm">
      {/* Section 1: New Analysis */}
      <div className="border-b border-slate-100">
        <button
          onClick={() => setNewOpen((v) => !v)}
          className="w-full flex items-center justify-between px-3 py-2.5 text-xs font-semibold text-slate-500 uppercase tracking-wider hover:bg-slate-50 transition-colors"
        >
          <span>+ New Analysis</span>
          <svg
            className={`w-3.5 h-3.5 transition-transform ${newOpen ? "rotate-180" : ""}`}
            fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}
          >
            <path strokeLinecap="round" strokeLinejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" />
          </svg>
        </button>

        {newOpen && (
          <div className="px-3 pb-3 space-y-2">
            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="text-[11px] text-indigo-600 hover:text-indigo-700"
              >
                Upload .c file
              </button>
              {code && (
                <button
                  type="button"
                  onClick={() => setCode("")}
                  className="text-[11px] text-slate-400 hover:text-slate-600"
                >
                  Clear
                </button>
              )}
              <input
                ref={fileRef}
                type="file"
                accept=".c,.h"
                onChange={handleFileUpload}
                className="hidden"
              />
            </div>
            <textarea
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder={"int main() {\n  return 0;\n}"}
              className="w-full h-28 font-mono text-xs p-2 border border-slate-200 rounded-md bg-slate-50 focus:outline-none focus:ring-1 focus:ring-indigo-400 resize-y text-slate-800 placeholder:text-slate-300"
              spellCheck={false}
            />
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Model</label>
              <select
                value={model}
                onChange={(e) => setModel(e.target.value)}
                disabled={diagramMode === "ast"}
                className={`w-full px-2 py-1.5 text-xs border border-slate-200 rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-indigo-400${diagramMode === "ast" ? " opacity-40 cursor-not-allowed" : ""}`}
              >
                {MODEL_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Diagram Mode</label>
              <select
                value={diagramMode}
                onChange={(e) => setDiagramMode(e.target.value)}
                className="w-full px-2 py-1.5 text-xs border border-slate-200 rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-indigo-400"
              >
                {DIAGRAM_MODE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>
            {submitError && (
              <p className="text-[11px] text-red-500">{submitError}</p>
            )}
            <button
              onClick={handleSubmit}
              disabled={!code.trim() || submitting}
              className="w-full py-1.5 bg-indigo-600 text-white rounded-md text-xs font-medium hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              {submitting ? "Analyzing..." : "Analyze"}
            </button>
          </div>
        )}
      </div>

      {/* Section 2: Job List */}
      <div className="border-b border-slate-100 flex-1 overflow-y-auto">
        <div className="px-3 py-2 text-xs font-semibold text-slate-500 uppercase tracking-wider">
          Jobs
        </div>
        {jobs.length === 0 ? (
          <p className="px-3 pb-3 text-xs text-slate-400">No jobs yet</p>
        ) : (
          <div className="pb-1">
            {jobs.map((job) => (
              <button
                key={job.job_id}
                onClick={() => {
                  navigate(`/jobs/${job.job_id}`);
                  onNavigate?.();
                }}
                className={`w-full flex items-center gap-2 px-3 py-1.5 text-left hover:bg-slate-50 transition-colors ${
                  job.job_id === activeJobId ? "bg-indigo-50" : ""
                }`}
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full shrink-0 ${STATUS_DOT[job.status] ?? "bg-slate-400"}`}
                />
                <span className="font-mono text-xs text-slate-700 truncate">
                  {job.job_id.slice(0, 8)}
                </span>
                <span className="ml-auto text-[10px] text-slate-400 shrink-0">
                  {relativeTime(job.created_at)}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Section 3: Function List (only when a job is selected) */}
      {currentJob && currentJob.results.length > 0 && (
        <div className="overflow-y-auto">
          <div className="px-3 py-2 text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Functions
          </div>
          {currentJob.results.map((fn, idx) => {
            const isSelected = selectedFn === String(idx);
            const isExpanded = expandedFns.has(idx);
            const isStreaming = idx in streamingTokens;

            return (
              <div key={idx} className={`border-b border-slate-50 ${isSelected ? "bg-indigo-50/50" : ""}`}>
                <div className="flex items-center gap-1 px-3 py-1.5">
                  {/* Expand chevron */}
                  <button
                    onClick={() => toggleFnExpand(idx)}
                    className="w-4 h-4 flex items-center justify-center text-slate-400 hover:text-slate-600 shrink-0"
                    title={isExpanded ? "Hide syntax" : "Show syntax"}
                  >
                    <svg
                      className={`w-3 h-3 transition-transform ${isExpanded ? "rotate-90" : ""}`}
                      fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}
                    >
                      <path strokeLinecap="round" strokeLinejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" />
                    </svg>
                  </button>

                  {/* Function name — click to select on canvas */}
                  <button
                    onClick={() => {
                      setSearchParams({ fn: String(idx) });
                      onNavigate?.();
                    }}
                    className="flex-1 text-left font-mono text-xs text-slate-700 truncate hover:text-indigo-600 transition-colors"
                  >
                    {fn.name}()
                  </button>

                  {/* Status indicator */}
                  {isStreaming ? (
                    <span className="w-3 h-3 border-2 border-indigo-400 border-t-transparent rounded-full animate-spin shrink-0" />
                  ) : (
                    <svg className="w-3.5 h-3.5 text-emerald-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="m4.5 12.75 6 6 9-13.5" />
                    </svg>
                  )}
                </div>

                {/* Expanded: mermaid syntax + Fix with AI */}
                {isExpanded && (
                  <div className="px-3 pb-2">
                    <pre className="text-[10px] font-mono text-slate-500 bg-slate-50 rounded p-2 overflow-auto max-h-40 whitespace-pre-wrap border border-slate-100">
                      {fn.mermaid}
                    </pre>
                    {currentJob.status !== "running" && (
                      <button
                        onClick={() => handleFix(idx)}
                        disabled={fixingIndex !== null}
                        className="mt-1.5 text-[11px] font-medium text-indigo-600 hover:text-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        {fixingIndex === idx ? "Fixing..." : "Fix with AI"}
                      </button>
                    )}
                  </div>
                )}
              </div>
            );
          })}

          {/* Show streaming functions that don't have results yet */}
          {Object.entries(streamingTokens).map(([idxStr]) => {
            const idx = Number(idxStr);
            if (idx < currentJob.results.length) return null; // Already in results
            return (
              <div key={`streaming-${idx}`} className="border-b border-slate-50">
                <div className="flex items-center gap-1 px-3 py-1.5">
                  <div className="w-4 h-4 shrink-0" />
                  <span className="flex-1 font-mono text-xs text-slate-400 italic">
                    Processing function {idx + 1}...
                  </span>
                  <span className="w-3 h-3 border-2 border-indigo-400 border-t-transparent rounded-full animate-spin shrink-0" />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Progress indicator when job is running with no results yet */}
      {currentJob && currentJob.status === "running" && currentJob.results.length === 0 && (
        <div className="px-3 py-4 text-center">
          <span className="inline-block w-4 h-4 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
          <p className="text-xs text-slate-400 mt-2">Analyzing...</p>
        </div>
      )}
    </div>
  );
}
