"use client";

import { useState, useCallback, useRef } from "react";
import {
  Upload,
  FileText,
  Presentation,
  Loader2,
  Download,
  CheckCircle2,
  AlertCircle,
  ChevronRight,
  X,
} from "lucide-react";

type Format = "pptx" | "pdf";
type Phase = "idle" | "generating" | "done" | "error";

interface JobState {
  jobId: string | null;
  phase: Phase;
  errorMsg: string | null;
  downloadUrl: string | null;
  filename: string | null;
}

const EXAMPLE_PROMPTS = [
  "Create a board-level summary of quarterly sales performance, highlight top regions and products.",
  "Analyse customer churn trends and show which segments are most at risk.",
  "Build an executive overview of marketing campaign performance with ROI breakdown.",
];

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [prompt, setPrompt] = useState("");
  const [format, setFormat] = useState<Format>("pptx");
  const [apiKey, setApiKey] = useState("");
  const [job, setJob] = useState<JobState>({
    jobId: null,
    phase: "idle",
    errorMsg: null,
    downloadUrl: null,
    filename: null,
  });

  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<NodeJS.Timeout | null>(null);

  // ── File drag-and-drop ──────────────────────────────────────────────────
  const onDrop = useCallback((e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const dropped = e.dataTransfer.files[0];
    if (dropped?.name.endsWith(".csv")) setFile(dropped);
  }, []);

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    if (picked) setFile(picked);
  };

  // ── Polling ─────────────────────────────────────────────────────────────
  const startPolling = (jobId: string, fmt: Format) => {
    let interval = 1500;

    const poll = async () => {
      try {
        const res = await fetch(`/api/status/${jobId}`);
        const data = await res.json();

        if (data.status === "done") {
          const dlRes = await fetch(`/api/download/${jobId}`);
          const blob = await dlRes.blob();
          const url = URL.createObjectURL(blob);
          const cd = dlRes.headers.get("content-disposition") ?? "";
          const match = cd.match(/filename="(.+?)"/);
          const filename = match ? match[1] : `report.${fmt}`;
          setJob((j) => ({ ...j, phase: "done", downloadUrl: url, filename }));
          return;
        }

        if (data.status === "failed") {
          setJob((j) => ({
            ...j,
            phase: "error",
            errorMsg: data.error ?? "Generation failed.",
          }));
          return;
        }

        // Still running — back off gradually
        interval = Math.min(interval * 1.3, 5000);
        pollRef.current = setTimeout(poll, interval);
      } catch {
        setJob((j) => ({
          ...j,
          phase: "error",
          errorMsg: "Network error while checking status.",
        }));
      }
    };

    pollRef.current = setTimeout(poll, interval);
  };

  // ── Generate ─────────────────────────────────────────────────────────────
  const handleGenerate = async () => {
    if (!file || !prompt.trim() || !apiKey.trim()) return;

    if (pollRef.current) clearTimeout(pollRef.current);
    setJob({ jobId: null, phase: "generating", errorMsg: null, downloadUrl: null, filename: null });

    const body = new FormData();
    body.append("file", file);
    body.append("prompt", prompt.trim());
    body.append("format", format);
    body.append("openai_api_key", apiKey.trim());

    try {
      const res = await fetch("/api/generate", { method: "POST", body });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Unknown error" }));
        setJob((j) => ({ ...j, phase: "error", errorMsg: err.detail ?? "Server error." }));
        return;
      }
      const data = await res.json();
      setJob((j) => ({ ...j, jobId: data.job_id }));
      startPolling(data.job_id, format);
    } catch {
      setJob((j) => ({ ...j, phase: "error", errorMsg: "Could not reach the server." }));
    }
  };

  const reset = () => {
    if (pollRef.current) clearTimeout(pollRef.current);
    if (job.downloadUrl) URL.revokeObjectURL(job.downloadUrl);
    setJob({ jobId: null, phase: "idle", errorMsg: null, downloadUrl: null, filename: null });
  };

  const canSubmit =
    file !== null &&
    prompt.trim().length > 0 &&
    apiKey.trim().length > 0 &&
    job.phase === "idle";

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-gradient-to-br from-brand-50 via-white to-blue-50">
      {/* Header */}
      <header className="border-b border-gray-200 bg-white/80 backdrop-blur-sm sticky top-0 z-10">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-brand-700 flex items-center justify-center">
            <Presentation className="w-4 h-4 text-white" />
          </div>
          <span className="font-semibold text-gray-900 text-lg">ReportGen</span>
          <span className="ml-2 text-xs bg-brand-100 text-brand-700 px-2 py-0.5 rounded-full font-medium">
            Beta
          </span>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-12 space-y-8">
        {/* Hero */}
        <div className="text-center space-y-3">
          <h1 className="text-4xl font-bold text-gray-900 tracking-tight">
            Turn your data into a polished report
          </h1>
          <p className="text-gray-500 text-lg max-w-xl mx-auto">
            Upload a CSV, describe what you want, and get a professional
            PowerPoint or PDF in seconds — powered by GPT-4o.
          </p>
        </div>

        {/* Steps */}
        <div className="grid grid-cols-3 gap-4 text-center">
          {[
            { n: "1", label: "Upload CSV" },
            { n: "2", label: "Describe report" },
            { n: "3", label: "Download" },
          ].map((step, i) => (
            <div key={step.n} className="flex items-center gap-2 justify-center">
              <div className="w-7 h-7 rounded-full bg-brand-700 text-white text-sm font-bold flex items-center justify-center shrink-0">
                {step.n}
              </div>
              <span className="text-sm text-gray-600 font-medium">{step.label}</span>
              {i < 2 && <ChevronRight className="w-4 h-4 text-gray-300 hidden sm:block" />}
            </div>
          ))}
        </div>

        {/* Card */}
        <div className="bg-white rounded-2xl shadow-sm border border-gray-200 divide-y divide-gray-100">

          {/* ① File upload */}
          <section className="p-6 space-y-3">
            <h2 className="font-semibold text-gray-800 flex items-center gap-2">
              <Upload className="w-4 h-4 text-brand-700" />
              Upload your CSV
            </h2>
            <div
              onDrop={onDrop}
              onDragOver={(e) => e.preventDefault()}
              onClick={() => fileInputRef.current?.click()}
              className={`relative cursor-pointer rounded-xl border-2 border-dashed transition-colors p-8 text-center
                ${file ? "border-brand-400 bg-brand-50" : "border-gray-300 hover:border-brand-400 hover:bg-brand-50/40"}`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv"
                className="hidden"
                onChange={onFileChange}
              />
              {file ? (
                <div className="flex items-center justify-center gap-3">
                  <FileText className="w-6 h-6 text-brand-700" />
                  <div className="text-left">
                    <p className="font-medium text-gray-900">{file.name}</p>
                    <p className="text-sm text-gray-400">
                      {(file.size / 1024).toFixed(1)} KB
                    </p>
                  </div>
                  <button
                    onClick={(e) => { e.stopPropagation(); setFile(null); }}
                    className="ml-auto p-1 rounded-full hover:bg-gray-200 text-gray-400"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ) : (
                <div className="space-y-1 text-gray-400">
                  <Upload className="w-8 h-8 mx-auto" />
                  <p className="font-medium">Drop a CSV here, or click to browse</p>
                  <p className="text-sm">Up to 20 MB</p>
                </div>
              )}
            </div>
          </section>

          {/* ② Prompt */}
          <section className="p-6 space-y-3">
            <h2 className="font-semibold text-gray-800 flex items-center gap-2">
              <FileText className="w-4 h-4 text-brand-700" />
              Describe your report
            </h2>
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              rows={4}
              placeholder="e.g. Create a board-level Q1 sales summary, highlight top-performing regions and products."
              className="w-full rounded-lg border border-gray-300 px-4 py-3 text-sm text-gray-900 placeholder-gray-400
                         focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent resize-none"
            />
            {/* Example prompts */}
            <div className="space-y-1">
              <p className="text-xs text-gray-400 font-medium uppercase tracking-wide">
                Try an example
              </p>
              <div className="flex flex-wrap gap-2">
                {EXAMPLE_PROMPTS.map((ex, i) => (
                  <button
                    key={i}
                    onClick={() => setPrompt(ex)}
                    className="text-xs bg-gray-100 hover:bg-brand-100 hover:text-brand-700 text-gray-600
                               px-2.5 py-1 rounded-full transition-colors"
                  >
                    {ex.slice(0, 45)}…
                  </button>
                ))}
              </div>
            </div>
          </section>

          {/* ③ Format + API key */}
          <section className="p-6 space-y-5">
            <div className="grid sm:grid-cols-2 gap-5">
              {/* Format toggle */}
              <div className="space-y-2">
                <label className="font-semibold text-gray-800 text-sm block">
                  Output format
                </label>
                <div className="flex rounded-lg border border-gray-300 overflow-hidden">
                  {(["pptx", "pdf"] as Format[]).map((f) => (
                    <button
                      key={f}
                      onClick={() => setFormat(f)}
                      className={`flex-1 py-2.5 text-sm font-medium transition-colors
                        ${format === f
                          ? "bg-brand-700 text-white"
                          : "bg-white text-gray-600 hover:bg-gray-50"
                        }`}
                    >
                      {f === "pptx" ? "PowerPoint (.pptx)" : "PDF (LaTeX)"}
                    </button>
                  ))}
                </div>
              </div>

              {/* API key */}
              <div className="space-y-2">
                <label className="font-semibold text-gray-800 text-sm block">
                  OpenAI API key
                </label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-..."
                  className="w-full rounded-lg border border-gray-300 px-4 py-2.5 text-sm
                             focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
                />
                <p className="text-xs text-gray-400">
                  Used only for this request. Never stored.
                </p>
              </div>
            </div>
          </section>

          {/* ④ Action / Status */}
          <section className="p-6">
            {job.phase === "idle" && (
              <button
                onClick={handleGenerate}
                disabled={!canSubmit}
                className="w-full py-3.5 rounded-xl font-semibold text-white bg-brand-700
                           hover:bg-brand-800 disabled:opacity-40 disabled:cursor-not-allowed
                           transition-colors flex items-center justify-center gap-2 text-base"
              >
                <Presentation className="w-5 h-5" />
                Generate Report
              </button>
            )}

            {job.phase === "generating" && (
              <div className="flex flex-col items-center gap-4 py-4">
                <Loader2 className="w-10 h-10 text-brand-700 animate-spin" />
                <div className="text-center">
                  <p className="font-semibold text-gray-900">Generating your report…</p>
                  <p className="text-sm text-gray-400 mt-1">
                    This usually takes 15–45 seconds depending on your data.
                  </p>
                </div>
                {/* Animated progress bar */}
                <div className="w-full max-w-sm h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div className="h-full bg-brand-600 rounded-full animate-[progress_30s_ease-in-out_forwards]" />
                </div>
              </div>
            )}

            {job.phase === "done" && (
              <div className="flex flex-col items-center gap-4 py-4">
                <CheckCircle2 className="w-10 h-10 text-green-500" />
                <div className="text-center">
                  <p className="font-semibold text-gray-900">Your report is ready!</p>
                  <p className="text-sm text-gray-400 mt-1">{job.filename}</p>
                </div>
                <div className="flex gap-3">
                  <a
                    href={job.downloadUrl!}
                    download={job.filename!}
                    className="flex items-center gap-2 px-6 py-2.5 rounded-xl bg-brand-700 text-white
                               font-semibold hover:bg-brand-800 transition-colors"
                  >
                    <Download className="w-4 h-4" />
                    Download
                  </a>
                  <button
                    onClick={reset}
                    className="px-6 py-2.5 rounded-xl border border-gray-300 text-gray-600
                               hover:bg-gray-50 font-medium transition-colors"
                  >
                    New report
                  </button>
                </div>
              </div>
            )}

            {job.phase === "error" && (
              <div className="flex flex-col items-center gap-4 py-4">
                <AlertCircle className="w-10 h-10 text-red-500" />
                <div className="text-center">
                  <p className="font-semibold text-gray-900">Something went wrong</p>
                  <p className="text-sm text-red-500 mt-1 max-w-md">{job.errorMsg}</p>
                </div>
                <button
                  onClick={reset}
                  className="px-6 py-2.5 rounded-xl border border-gray-300 text-gray-600
                             hover:bg-gray-50 font-medium transition-colors"
                >
                  Try again
                </button>
              </div>
            )}
          </section>
        </div>

        {/* Footer note */}
        <p className="text-center text-xs text-gray-400">
          Your data is processed on your own infrastructure and never stored.
          API keys are sent directly to OpenAI and not logged.
        </p>
      </main>

      <style jsx global>{`
        @keyframes progress {
          0%   { width: 0%; }
          50%  { width: 70%; }
          90%  { width: 88%; }
          100% { width: 92%; }
        }
      `}</style>
    </div>
  );
}
