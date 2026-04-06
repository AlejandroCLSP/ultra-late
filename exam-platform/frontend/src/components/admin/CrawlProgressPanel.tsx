/**
 * components/admin/CrawlProgressPanel.tsx — Live crawl progress stepper.
 *
 * Polls the crawl progress endpoint every 3 seconds and renders a four-phase
 * stepper (Discovery, Download, Extraction, Indexing) with live status.
 */

import { useEffect, useRef, useState } from "react";
import { api } from "../../services/api";

interface CrawlProgressStep {
  phase: string;
  status: "pending" | "running" | "completed" | "failed";
  message: string;
  detail: Record<string, unknown>;
}

interface CrawlProgressSummary {
  pdfs_found: number;
  pdfs_downloaded: number;
  pdfs_failed: number;
  questions_extracted: number;
  errors: string[];
}

interface CrawlProgressData {
  crawl_id: number;
  board: string;
  status: string;
  elapsed_seconds: number;
  steps: CrawlProgressStep[];
  summary: CrawlProgressSummary;
}

interface CrawlProgressPanelProps {
  crawlId: number;
  onComplete?: () => void;
}

const PHASE_LABELS: Record<string, string> = {
  discovery: "Discovery",
  download: "Download",
  extraction: "Extraction",
  indexing: "Indexing",
};

const POLL_INTERVAL_MS = 3000;

function PhaseIcon({ status }: { status: string }) {
  if (status === "completed") {
    return (
      <div className="w-8 h-8 rounded-full bg-green-100 flex items-center justify-center flex-shrink-0">
        <svg className="w-5 h-5 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
        </svg>
      </div>
    );
  }
  if (status === "running") {
    return (
      <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center flex-shrink-0">
        <svg className="animate-spin w-5 h-5 text-blue-600" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
      </div>
    );
  }
  if (status === "failed") {
    return (
      <div className="w-8 h-8 rounded-full bg-red-100 flex items-center justify-center flex-shrink-0">
        <svg className="w-5 h-5 text-red-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
        </svg>
      </div>
    );
  }
  // pending
  return (
    <div className="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center flex-shrink-0">
      <div className="w-3 h-3 rounded-full bg-gray-300" />
    </div>
  );
}

export function CrawlProgressPanel({ crawlId, onComplete }: CrawlProgressPanelProps) {
  const [data, setData] = useState<CrawlProgressData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [errorsExpanded, setErrorsExpanded] = useState(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const completedRef = useRef(false);

  const isTerminal = (status: string) =>
    status === "Completed" || status === "Failed" || status === "Partial";

  const poll = async () => {
    try {
      const result = await api.get<CrawlProgressData>(
        `/admin/crawl/${crawlId}/progress`
      );
      setData(result);
      setError(null);

      if (isTerminal(result.status) && !completedRef.current) {
        completedRef.current = true;
        if (intervalRef.current) clearInterval(intervalRef.current);
        onComplete?.();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load progress");
    }
  };

  useEffect(() => {
    poll();
    intervalRef.current = setInterval(poll, POLL_INTERVAL_MS);

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [crawlId]);

  if (error) {
    return (
      <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
        {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex items-center gap-3 p-4 text-gray-500">
        <svg className="animate-spin w-5 h-5" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
        Loading progress...
      </div>
    );
  }

  const defaultPhases = ["discovery", "download", "extraction", "indexing"];
  const steps = defaultPhases.map((phase) => {
    const step = data.steps.find((s) => s.phase === phase);
    return step || { phase, status: "pending" as const, message: "", detail: {} };
  });

  const crawlComplete = data.status === "Completed";
  const crawlFailed = data.status === "Failed";
  const summary = data.summary || {
    pdfs_found: 0,
    pdfs_downloaded: 0,
    pdfs_failed: 0,
    questions_extracted: 0,
    errors: [],
  };

  return (
    <div className="space-y-4">
      {/* Completion/failure banner */}
      {crawlComplete && (
        <div className="p-4 bg-green-50 border border-green-200 rounded-lg text-green-700 font-medium">
          Crawl completed successfully
        </div>
      )}
      {crawlFailed && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 font-medium">
          Crawl failed with {summary.errors.length} error{summary.errors.length !== 1 ? "s" : ""}
        </div>
      )}

      {/* Phase stepper */}
      <div className="space-y-3" role="status">
        {steps.map((step, i) => (
          <div key={step.phase} className="flex items-start gap-3">
            <PhaseIcon status={step.status} />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className={`text-sm font-medium ${
                  step.status === "completed" ? "text-green-700" :
                  step.status === "running" ? "text-blue-700" :
                  step.status === "failed" ? "text-red-700" :
                  "text-gray-400"
                }`}>
                  {PHASE_LABELS[step.phase] || step.phase}
                </span>
                <span className={`text-xs px-1.5 py-0.5 rounded-full ${
                  step.status === "completed" ? "bg-green-100 text-green-600" :
                  step.status === "running" ? "bg-blue-100 text-blue-600" :
                  step.status === "failed" ? "bg-red-100 text-red-600" :
                  "bg-gray-100 text-gray-400"
                }`}>
                  {step.status}
                </span>
              </div>
              {step.message && (
                <p className="text-xs text-gray-500 mt-0.5">{step.message}</p>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Summary line */}
      <div
        className="text-sm text-gray-600 bg-gray-50 rounded-lg px-4 py-3"
        aria-live="polite"
      >
        {summary.pdfs_found} PDFs found &bull;{" "}
        {summary.pdfs_downloaded} downloaded &bull;{" "}
        {summary.questions_extracted} questions extracted
      </div>

      {/* Error details (collapsible) */}
      {summary.errors && summary.errors.length > 0 && (
        <div className="border border-red-200 rounded-lg overflow-hidden">
          <button
            type="button"
            className="w-full flex items-center justify-between px-4 py-2 bg-red-50 text-sm text-red-700 font-medium"
            onClick={() => setErrorsExpanded((e) => !e)}
          >
            <span>{summary.errors.length} error{summary.errors.length !== 1 ? "s" : ""}</span>
            <svg
              className={`w-4 h-4 transition-transform ${errorsExpanded ? "rotate-180" : ""}`}
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </button>
          {errorsExpanded && (
            <div className="px-4 py-3 bg-white space-y-1">
              {summary.errors.map((err, i) => (
                <p key={i} className="text-xs text-red-600 font-mono">{err}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
