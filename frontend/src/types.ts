export type JobStatus = "pending" | "running" | "completed" | "failed" | "canceled";

export interface FunctionResult {
  name: string;
  mermaid: string;
  code?: string;
}

export interface Job {
  job_id: string;
  status: JobStatus;
  model: string | null;
  diagram_mode: string | null;
  created_at: string;
  total_functions: number;
  processed_functions: number;
  results: FunctionResult[];
  error: string | null;
  code?: string;
}

export type WsMessage =
  | { type: "start"; total: number }
  | { type: "progress"; processed: number; total: number; latest: FunctionResult }
  | { type: "complete" }
  | { type: "error"; error: string }
  | { type: "token"; content: string; func_index: number };
