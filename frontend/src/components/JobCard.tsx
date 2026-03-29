import { Link } from "react-router-dom";
import type { Job } from "../types";

const STATUS_STYLES: Record<string, { dot: string; text: string; label: string }> = {
  pending:   { dot: "bg-slate-400",  text: "text-slate-500", label: "Pending" },
  running:   { dot: "bg-blue-500",   text: "text-blue-600",  label: "Running" },
  completed: { dot: "bg-emerald-500", text: "text-emerald-600", label: "Completed" },
  failed:    { dot: "bg-red-500",    text: "text-red-600",   label: "Failed" },
  canceled:  { dot: "bg-amber-500",  text: "text-amber-600", label: "Canceled" },
};

export function JobCard({ job }: { job: Job }) {
  const status = STATUS_STYLES[job.status] ?? STATUS_STYLES.pending;
  const pct =
    job.total_functions > 0
      ? Math.round((job.processed_functions / job.total_functions) * 100)
      : 0;

  return (
    <Link
      to={`/jobs/${job.job_id}`}
      className="group block bg-white border border-slate-200 rounded-xl p-4 hover:border-slate-300 hover:shadow-md transition-all"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-mono text-sm text-slate-700 truncate">
            {job.job_id.slice(0, 8)}
          </p>
          <p className="text-xs text-slate-400 mt-0.5">
            {new Date(job.created_at).toLocaleString()}
          </p>
        </div>
        <span className={`flex items-center gap-1.5 text-xs font-medium shrink-0 ${status.text}`}>
          <span className={`w-1.5 h-1.5 rounded-full ${status.dot} ${job.status === "running" ? "animate-pulse" : ""}`} />
          {status.label}
        </span>
      </div>

      {job.status === "running" && job.total_functions > 0 && (
        <div className="mt-3">
          <div className="flex items-center justify-between text-xs text-slate-500 mb-1.5">
            <span>Analyzing functions</span>
            <span>{job.processed_functions}/{job.total_functions}</span>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
            <div
              className="bg-indigo-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      )}

      {job.status === "completed" && (
        <p className="mt-2 text-sm text-slate-500">
          {job.total_functions} function{job.total_functions !== 1 ? "s" : ""} analyzed
        </p>
      )}

      {job.status === "failed" && job.error && (
        <p className="mt-2 text-sm text-red-500 truncate">{job.error}</p>
      )}
    </Link>
  );
}
