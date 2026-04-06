/**
 * QAReview.tsx — QA mode panel for the paper builder.
 *
 * Displays a "Run QA Check" button. When clicked, fetches the QA report
 * from the backend and shows:
 *   - Summary bar: N pass / N warn / N fail
 *   - Per-check row with status icon, severity badge, and message
 *
 * Export is blocked when any BLOCKING check fails (button disabled with tooltip).
 * "Export Anyway" is available when only warnings are present.
 *
 * Props:
 *   paperId       — ID of the current PaperBuild
 *   onExport      — callback when export is confirmed (passes forceExport flag)
 *   className     — optional additional CSS classes
 */

import React, { useState, useCallback } from "react";
import type { QAReport, QACheckResult, QACheckStatus } from "../../types/paper_build";
import { paperBuilderService } from "../../services/paperBuilder";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface QAReviewProps {
  paperId: number;
  onExport: (forceExport: boolean) => void;
  className?: string;
}

// ---------------------------------------------------------------------------
// Status icon helper
// ---------------------------------------------------------------------------

function StatusIcon({ status }: { status: QACheckStatus }) {
  if (status === "pass") {
    return (
      <span
        className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-green-100 text-green-700"
        aria-label="Passed"
      >
        <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
          <path
            fillRule="evenodd"
            d="M16.707 5.293a1 1 0 010 1.414L8.414 15l-4.121-4.121a1 1 0 011.414-1.414L8.414 12.172l7.879-7.879a1 1 0 011.414 0z"
            clipRule="evenodd"
          />
        </svg>
      </span>
    );
  }
  if (status === "warn") {
    return (
      <span
        className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-amber-100 text-amber-700"
        aria-label="Warning"
      >
        <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
          <path
            fillRule="evenodd"
            d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z"
            clipRule="evenodd"
          />
        </svg>
      </span>
    );
  }
  // fail
  return (
    <span
      className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-red-100 text-red-700"
      aria-label="Failed"
    >
      <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
        <path
          fillRule="evenodd"
          d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
          clipRule="evenodd"
        />
      </svg>
    </span>
  );
}

// ---------------------------------------------------------------------------
// Severity badge
// ---------------------------------------------------------------------------

function SeverityBadge({ severity }: { severity: string }) {
  const isBlocking = severity === "blocking";
  return (
    <span
      className={`inline-flex px-1.5 py-0.5 text-xs font-semibold rounded ${
        isBlocking
          ? "bg-red-100 text-red-800"
          : "bg-amber-100 text-amber-800"
      }`}
    >
      {isBlocking ? "BLOCKING" : "WARNING"}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Check row
// ---------------------------------------------------------------------------

function CheckRow({ check }: { check: QACheckResult }) {
  return (
    <div
      className={`flex items-start gap-3 px-4 py-3 border-b last:border-b-0 ${
        check.status === "fail"
          ? "bg-red-50"
          : check.status === "warn"
          ? "bg-amber-50"
          : "bg-white"
      }`}
      data-testid={`qa-check-${check.name}`}
    >
      <div className="mt-0.5 shrink-0">
        <StatusIcon status={check.status} />
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-sm font-medium text-gray-800">
            {_formatCheckName(check.name)}
          </span>
          {check.status !== "pass" && (
            <SeverityBadge severity={check.severity} />
          )}
        </div>
        <p className="text-xs text-gray-600 mt-0.5">{check.message}</p>
      </div>
    </div>
  );
}

/** Convert snake_case check name to a readable label. */
function _formatCheckName(name: string): string {
  const labels: Record<string, string> = {
    total_marks: "Total Marks",
    multipart_groups_intact: "Multi-part Question Groups",
    no_duplicates: "Duplicate Questions",
    images_valid: "Image References",
    mark_scheme_available: "Mark Scheme Coverage",
    equations_valid: "Equation Rendering",
    time_estimate_reasonable: "Time Estimate",
    sections_have_questions: "Section Content",
    cover_page_complete: "Cover Page",
  };
  return labels[name] ?? name.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function QAReview({ paperId, onExport, className = "" }: QAReviewProps) {
  const [report, setReport] = useState<QAReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runQACheck = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await paperBuilderService.getQAReport(paperId);
      setReport(result);
    } catch (err) {
      setError("Failed to run QA check. Please try again.");
      console.error("QA check failed:", err);
    } finally {
      setLoading(false);
    }
  }, [paperId]);

  const handleExport = useCallback(() => {
    if (!report) return;
    onExport(false);
  }, [report, onExport]);

  const handleForceExport = useCallback(() => {
    onExport(true);
  }, [onExport]);

  return (
    <div className={`bg-white border border-gray-200 rounded-lg shadow-sm ${className}`} data-testid="qa-review-panel">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
        <h3 className="text-sm font-semibold text-gray-900">QA Review</h3>
        <button
          onClick={runQACheck}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-60 disabled:cursor-not-allowed transition-colors"
          data-testid="run-qa-btn"
        >
          {loading ? (
            <>
              <svg className="animate-spin w-3 h-3" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Checking...
            </>
          ) : (
            "Run QA Check"
          )}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="px-4 py-3 bg-red-50 text-red-700 text-xs" role="alert">
          {error}
        </div>
      )}

      {/* Report */}
      {report && (
        <>
          {/* Summary bar */}
          <div
            className="flex items-center gap-4 px-4 py-3 bg-gray-50 border-b border-gray-200 text-xs"
            data-testid="qa-summary-bar"
          >
            <span className="flex items-center gap-1 text-green-700 font-medium">
              <span className="w-4 h-4 rounded-full bg-green-100 inline-flex items-center justify-center text-green-600">
                {report.pass_count}
              </span>
              Pass
            </span>
            <span className="flex items-center gap-1 text-amber-700 font-medium">
              <span className="w-4 h-4 rounded-full bg-amber-100 inline-flex items-center justify-center text-amber-600">
                {report.warn_count}
              </span>
              Warn
            </span>
            <span className="flex items-center gap-1 text-red-700 font-medium">
              <span className="w-4 h-4 rounded-full bg-red-100 inline-flex items-center justify-center text-red-600">
                {report.fail_count}
              </span>
              Fail
            </span>
            {report.export_blocked && (
              <span className="ml-auto text-red-700 font-semibold">
                Export blocked
              </span>
            )}
            {!report.export_blocked && report.has_warnings && (
              <span className="ml-auto text-amber-700">
                Warnings present
              </span>
            )}
            {!report.export_blocked && !report.has_warnings && (
              <span className="ml-auto text-green-700 font-medium">
                Ready to export
              </span>
            )}
          </div>

          {/* Check rows */}
          <div className="divide-y divide-gray-100" role="list" aria-label="QA check results">
            {report.checks.map((check) => (
              <CheckRow key={check.name} check={check} />
            ))}
          </div>

          {/* Export actions */}
          <div className="flex items-center justify-end gap-2 px-4 py-3 border-t border-gray-200 bg-gray-50">
            {report.export_blocked ? (
              <button
                disabled
                title="Fix all blocking issues before exporting."
                className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded bg-gray-200 text-gray-500 cursor-not-allowed"
                data-testid="export-blocked-btn"
              >
                Export PDF
              </button>
            ) : (
              <>
                {report.has_warnings && (
                  <button
                    onClick={handleForceExport}
                    className="text-xs text-amber-700 hover:underline"
                    data-testid="export-anyway-btn"
                  >
                    Export anyway
                  </button>
                )}
                <button
                  onClick={handleExport}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded bg-indigo-600 text-white hover:bg-indigo-700 transition-colors"
                  data-testid="export-btn"
                >
                  Export PDF
                </button>
              </>
            )}
          </div>
        </>
      )}

      {/* Empty state */}
      {!report && !loading && !error && (
        <div className="px-4 py-8 text-center text-gray-400 text-sm">
          Run a QA check before exporting to catch any issues.
        </div>
      )}
    </div>
  );
}

export default QAReview;
