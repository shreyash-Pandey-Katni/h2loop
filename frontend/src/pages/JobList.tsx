import { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useJobWebSocket } from "../hooks/useJobWebSocket";
import { JobCard } from "../components/JobCard";
import type { Job, WsMessage } from "../types";

export function JobList() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listJobs()
      .then(setJobs)
      .catch((e) => setError(e.message));
  }, []);

  // Find the first running job to attach a WebSocket
  const runningJob = jobs.find((j) => j.status === "running");

  const handleWsMessage = useCallback(
    (msg: WsMessage) => {
      if (!runningJob) return;
      setJobs((prev) =>
        prev.map((j) => {
          if (j.job_id !== runningJob.job_id) return j;
          switch (msg.type) {
            case "start":
              return { ...j, total_functions: msg.total, status: "running" };
            case "progress":
              return {
                ...j,
                processed_functions: msg.processed,
                total_functions: msg.total,
                results: [...j.results, msg.latest],
              };
            case "complete":
              return { ...j, status: "completed" };
            case "error":
              return { ...j, status: "failed", error: msg.error };
            default:
              return j;
          }
        }),
      );
    },
    [runningJob?.job_id],
  );

  useJobWebSocket(runningJob?.job_id ?? null, handleWsMessage);

  // Poll to pick up new jobs and status changes for jobs without WebSocket
  useEffect(() => {
    const interval = setInterval(() => {
      api.listJobs().then(setJobs).catch(() => {});
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Jobs</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {jobs.length} job{jobs.length !== 1 ? "s" : ""}
          </p>
        </div>
        <Link
          to="/"
          className="text-sm font-medium text-indigo-600 hover:text-indigo-700 px-3 py-1.5 rounded-md hover:bg-indigo-50 transition-colors"
        >
          + New analysis
        </Link>
      </div>

      {error && (
        <div className="mb-4 px-4 py-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
          {error}
        </div>
      )}

      {jobs.length === 0 && !error && (
        <div className="text-center py-16">
          <p className="text-slate-400 text-sm">No jobs yet.</p>
          <Link
            to="/"
            className="text-sm text-indigo-600 hover:text-indigo-700 mt-1 inline-block"
          >
            Submit some C code to get started
          </Link>
        </div>
      )}

      <div className="space-y-3">
        {jobs.map((job) => (
          <JobCard key={job.job_id} job={job} />
        ))}
      </div>
    </div>
  );
}
