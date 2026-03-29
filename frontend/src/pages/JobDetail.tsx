import { useEffect, useState, useCallback } from "react";
import { useParams, Link } from "react-router-dom";
import { api } from "../api/client";
import { useJobWebSocket } from "../hooks/useJobWebSocket";
import { MermaidDiagram } from "../components/MermaidDiagram";
import type { Job, WsMessage } from "../types";

const STATUS_BADGE: Record<string, { dot: string; text: string; label: string }> = {
  pending:   { dot: "bg-slate-400",    text: "text-slate-600",   label: "Pending" },
  running:   { dot: "bg-blue-500",     text: "text-blue-600",    label: "Running" },
  completed: { dot: "bg-emerald-500",  text: "text-emerald-600", label: "Completed" },
  failed:    { dot: "bg-red-500",      text: "text-red-600",     label: "Failed" },
  canceled:  { dot: "bg-amber-500",    text: "text-amber-600",   label: "Canceled" },
};

export function JobDetail() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fixingIndex, setFixingIndex] = useState<number | null>(null);
  const [expandedSyntax, setExpandedSyntax] = useState<Set<number>>(new Set());

  useEffect(() => {
    if (!id) return;
    api
      .getJob(id)
      .then(setJob)
      .catch((e) => setError(e.message));
  }, [id]);

  const handleWsMessage = useCallback((msg: WsMessage) => {
    setJob((prev) => {
      if (!prev) return prev;
      switch (msg.type) {
        case "start":
          return { ...prev, total_functions: msg.total, status: "running" };
        case "progress":
          return {
            ...prev,
            processed_functions: msg.processed,
            total_functions: msg.total,
            results: [...prev.results, msg.latest],
          };
        case "complete":
          return { ...prev, status: "completed" };
        case "error":
          return { ...prev, status: "failed", error: msg.error };
        default:
          return prev;
      }
    });
  }, []);

  const handleFix = useCallback(
    async (funcIndex: number) => {
      if (!id) return;
      setFixingIndex(funcIndex);
      try {
        const updated = await api.fixFunction(id, funcIndex);
        setJob((prev) => {
          if (!prev) return prev;
          const newResults = [...prev.results];
          newResults[funcIndex] = { ...newResults[funcIndex], mermaid: updated.mermaid };
          return { ...prev, results: newResults };
        });
      } catch (e) {
        setError(e instanceof Error ? e.message : "Fix failed");
      } finally {
        setFixingIndex(null);
      }
    },
    [id],
  );

  const toggleSyntax = useCallback((index: number) => {
    setExpandedSyntax((prev) => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  }, []);

  const wsJobId = job && job.status === "running" ? job.job_id : null;
  useJobWebSocket(wsJobId, handleWsMessage);

  if (error) {
    return (
      <div className="max-w-5xl mx-auto text-center py-16">
        <p className="text-red-600 mb-2">{error}</p>
        <Link to="/jobs" className="text-sm text-indigo-600 hover:text-indigo-700">
          Back to jobs
        </Link>
      </div>
    );
  }

  if (!job) {
    return (
      <div className="max-w-5xl mx-auto flex items-center justify-center py-16">
        <div className="w-5 h-5 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
        <span className="ml-3 text-sm text-slate-500">Loading job...</span>
      </div>
    );
  }

  const status = STATUS_BADGE[job.status] ?? STATUS_BADGE.pending;
  const pct =
    job.total_functions > 0
      ? Math.round((job.processed_functions / job.total_functions) * 100)
      : 0;

  return (
    <div className="max-w-5xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <Link
          to="/jobs"
          className="text-sm text-slate-400 hover:text-slate-600 transition-colors inline-flex items-center gap-1"
        >
          <span>&larr;</span> Jobs
        </Link>

        <div className="flex items-center justify-between mt-2">
          <h1 className="text-xl font-bold text-slate-900 font-mono">
            {job.job_id.slice(0, 8)}
          </h1>
          <span className={`flex items-center gap-1.5 text-xs font-medium ${status.text}`}>
            <span className={`w-1.5 h-1.5 rounded-full ${status.dot} ${job.status === "running" ? "animate-pulse" : ""}`} />
            {status.label}
          </span>
        </div>
      </div>

      {/* Progress bar */}
      {job.status === "running" && job.total_functions > 0 && (
        <div className="mb-8 bg-white border border-slate-200 rounded-xl p-4">
          <div className="flex items-center justify-between text-sm mb-2">
            <span className="text-slate-600">Analyzing functions...</span>
            <span className="text-slate-500 tabular-nums">
              {job.processed_functions} / {job.total_functions}
            </span>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
            <div
              className="bg-indigo-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      )}

      {/* Error */}
      {job.status === "failed" && job.error && (
        <div className="mb-8 px-4 py-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm">
          {job.error}
        </div>
      )}

      {/* Empty state */}
      {job.results.length === 0 && job.status === "completed" && (
        <div className="text-center py-16">
          <p className="text-slate-400 text-sm">No functions found in the submitted code.</p>
        </div>
      )}

      {/* Function results */}
      <div className="space-y-6">
        {job.results.map((fn, i) => (
          <div
            key={i}
            className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm"
          >
            {/* Function header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
              <h2 className="font-mono text-sm font-semibold text-slate-800">
                {fn.name}()
              </h2>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => toggleSyntax(i)}
                  className="text-xs text-slate-400 hover:text-slate-600 px-2 py-1 rounded hover:bg-slate-100 transition-colors"
                >
                  {expandedSyntax.has(i) ? "Hide syntax" : "Show syntax"}
                </button>
                {job.status !== "running" && (
                  <button
                    onClick={() => handleFix(i)}
                    disabled={fixingIndex !== null}
                    className="text-xs font-medium px-3 py-1.5 rounded-md border border-indigo-200 text-indigo-600 hover:bg-indigo-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                  >
                    {fixingIndex === i ? (
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-3 h-3 border-2 border-indigo-400 border-t-transparent rounded-full animate-spin" />
                        Fixing...
                      </span>
                    ) : (
                      "Fix with AI"
                    )}
                  </button>
                )}
              </div>
            </div>

            {/* Syntax panel (collapsible) */}
            {expandedSyntax.has(i) && (
              <div className="border-b border-slate-100 bg-slate-50/50 px-4 py-3">
                <pre className="text-xs font-mono text-slate-600 overflow-auto max-h-64 whitespace-pre-wrap">
                  {fn.mermaid}
                </pre>
              </div>
            )}

            {/* Diagram */}
            <div className="p-2">
              <MermaidDiagram syntax={fn.mermaid} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
