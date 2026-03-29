import { useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";

const MODEL_OPTIONS = [
  { value: "", label: "Default (from server)" },
  { value: "ollama/granite4", label: "Ollama — granite4" },
  { value: "github/gpt-4o-mini", label: "GitHub — gpt-4o-mini" },
];

export function CreateJob() {
  const [code, setCode] = useState("");
  const [model, setModel] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);

  const loadFile = (file: File) => {
    const reader = new FileReader();
    reader.onload = () => setCode(reader.result as string);
    reader.readAsText(file);
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) loadFile(file);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file && (file.name.endsWith(".c") || file.name.endsWith(".h"))) {
      loadFile(file);
    }
  };

  const handleSubmit = async () => {
    if (!code.trim()) return;
    setLoading(true);
    setError(null);
    try {
      await api.createJob(code, model || undefined);
      navigate("/jobs");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job");
    } finally {
      setLoading(false);
    }
  };

  const lineCount = code ? code.split("\n").length : 0;

  return (
    <div className="max-w-3xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900">Analyze C Code</h1>
        <p className="text-sm text-slate-500 mt-1">
          Paste your C source code or upload a file to generate control-flow diagrams.
        </p>
      </div>

      <div
        className={`relative rounded-xl border-2 transition-colors ${
          dragOver
            ? "border-indigo-400 bg-indigo-50/50"
            : "border-slate-200 bg-white"
        }`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5">
          <div className="flex items-center gap-3">
            <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
              Source
            </span>
            {lineCount > 0 && (
              <span className="text-xs text-slate-400">
                {lineCount} line{lineCount !== 1 ? "s" : ""}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="text-xs font-medium text-slate-500 hover:text-slate-700 px-2.5 py-1 rounded-md hover:bg-slate-100 transition-colors"
            >
              Upload .c file
            </button>
            {code && (
              <button
                type="button"
                onClick={() => setCode("")}
                className="text-xs text-slate-400 hover:text-slate-600 px-2 py-1 rounded-md hover:bg-slate-100 transition-colors"
              >
                Clear
              </button>
            )}
          </div>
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
          placeholder={"int main(void) {\n    printf(\"Hello\");\n    return 0;\n}"}
          className="w-full h-72 font-mono text-sm p-4 bg-transparent focus:outline-none resize-y text-slate-800 placeholder:text-slate-300"
          spellCheck={false}
        />

        {dragOver && (
          <div className="absolute inset-0 flex items-center justify-center rounded-xl bg-indigo-50/80 backdrop-blur-sm pointer-events-none">
            <p className="text-sm font-medium text-indigo-600">Drop .c file here</p>
          </div>
        )}
      </div>

      {error && (
        <div className="mt-4 px-4 py-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
          {error}
        </div>
      )}

      <div className="mt-6 flex items-center gap-4">
        <button
          onClick={handleSubmit}
          disabled={!code.trim() || loading}
          className="px-5 py-2.5 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors shadow-sm"
        >
          {loading ? "Analyzing..." : "Analyze Code"}
        </button>
        <select
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="px-3 py-2.5 border border-slate-200 rounded-lg text-sm text-slate-700 bg-white hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400 transition-colors"
        >
          {MODEL_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
