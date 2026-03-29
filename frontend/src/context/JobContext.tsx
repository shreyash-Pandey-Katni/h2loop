import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  useRef,
  type ReactNode,
} from "react";
import { api } from "../api/client";
import { useJobWebSocket } from "../hooks/useJobWebSocket";
import type { Job, WsMessage } from "../types";

interface JobContextValue {
  jobs: Job[];
  currentJob: Job | null;
  setCurrentJobId: (id: string | null) => void;
  refreshJobs: () => void;
  streamingTokens: Record<number, string>;
  updateFunctionResult: (funcIndex: number, newMermaid: string) => void;
}

const JobContext = createContext<JobContextValue | null>(null);

export function useJobContext() {
  const ctx = useContext(JobContext);
  if (!ctx) throw new Error("useJobContext must be used within JobProvider");
  return ctx;
}

export function JobProvider({ children }: { children: ReactNode }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [currentJobId, setCurrentJobId] = useState<string | null>(null);
  const [currentJob, setCurrentJob] = useState<Job | null>(null);
  const [streamingTokens, setStreamingTokens] = useState<Record<number, string>>({});
  const pollRef = useRef<ReturnType<typeof setInterval>>(undefined);

  // Fetch job list
  const refreshJobs = useCallback(() => {
    api.listJobs().then(setJobs).catch(() => {});
  }, []);

  // Initial load + polling
  useEffect(() => {
    refreshJobs();
    pollRef.current = setInterval(refreshJobs, 5000);
    return () => clearInterval(pollRef.current);
  }, [refreshJobs]);

  // Fetch current job when ID changes
  useEffect(() => {
    if (!currentJobId) {
      setCurrentJob(null);
      setStreamingTokens({});
      return;
    }
    api
      .getJob(currentJobId)
      .then(setCurrentJob)
      .catch(() => setCurrentJob(null));
  }, [currentJobId]);

  // WebSocket for running jobs
  const wsJobId =
    currentJob && (currentJob.status === "running" || currentJob.status === "pending")
      ? currentJob.job_id
      : null;

  const handleWsMessage = useCallback(
    (msg: WsMessage) => {
      switch (msg.type) {
        case "start":
          setCurrentJob((prev) =>
            prev ? { ...prev, total_functions: msg.total, status: "running" } : prev,
          );
          setStreamingTokens({});
          break;
        case "token":
          setStreamingTokens((prev) => ({
            ...prev,
            [msg.func_index]: (prev[msg.func_index] ?? "") + msg.content,
          }));
          break;
        case "progress":
          setStreamingTokens((prev) => {
            const next = { ...prev };
            delete next[msg.processed - 1];
            return next;
          });
          setCurrentJob((prev) =>
            prev
              ? {
                  ...prev,
                  processed_functions: msg.processed,
                  total_functions: msg.total,
                  results: [...prev.results, msg.latest],
                }
              : prev,
          );
          // Also update the job in the jobs list
          setJobs((prev) =>
            prev.map((j) =>
              j.job_id === currentJob?.job_id
                ? {
                    ...j,
                    processed_functions: msg.processed,
                    total_functions: msg.total,
                    status: "running" as const,
                  }
                : j,
            ),
          );
          break;
        case "complete":
          setCurrentJob((prev) => (prev ? { ...prev, status: "completed" } : prev));
          setStreamingTokens({});
          refreshJobs();
          break;
        case "error":
          setCurrentJob((prev) =>
            prev ? { ...prev, status: "failed", error: msg.error } : prev,
          );
          setStreamingTokens({});
          refreshJobs();
          break;
      }
    },
    [currentJob?.job_id, refreshJobs],
  );

  useJobWebSocket(wsJobId, handleWsMessage);

  const updateFunctionResult = useCallback(
    (funcIndex: number, newMermaid: string) => {
      setCurrentJob((prev) => {
        if (!prev) return prev;
        const updated = [...prev.results];
        if (updated[funcIndex]) {
          updated[funcIndex] = { ...updated[funcIndex], mermaid: newMermaid };
        }
        return { ...prev, results: updated };
      });
    },
    [],
  );

  return (
    <JobContext.Provider
      value={{ jobs, currentJob, setCurrentJobId, refreshJobs, streamingTokens, updateFunctionResult }}
    >
      {children}
    </JobContext.Provider>
  );
}
