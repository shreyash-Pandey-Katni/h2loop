import type { Job } from "../types";

const BASE = "/api";

export const api = {
  createJob: async (code: string, model?: string, diagramMode?: string): Promise<{ job_id: string; status: string }> => {
    const body: Record<string, string> = { code };
    if (model) body.model = model;
    if (diagramMode) body.diagram_mode = diagramMode;
    const resp = await fetch(`${BASE}/jobs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!resp.ok) throw new Error(`Failed to create job: ${resp.status}`);
    return resp.json();
  },

  listJobs: async (): Promise<Job[]> => {
    const resp = await fetch(`${BASE}/jobs`);
    if (!resp.ok) throw new Error(`Failed to list jobs: ${resp.status}`);
    return resp.json();
  },

  getJob: async (id: string): Promise<Job> => {
    const resp = await fetch(`${BASE}/jobs/${id}`);
    if (!resp.ok) throw new Error(`Failed to get job: ${resp.status}`);
    return resp.json();
  },

  fixFunction: async (
    jobId: string,
    funcIndex: number
  ): Promise<{ name: string; mermaid: string }> => {
    const resp = await fetch(`${BASE}/jobs/${jobId}/functions/${funcIndex}/fix`, {
      method: "POST",
    });
    if (!resp.ok) throw new Error(`Failed to fix function: ${resp.status}`);
    return resp.json();
  },
};
