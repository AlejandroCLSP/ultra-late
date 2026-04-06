/**
 * CoverageReport.tsx — Bank-wide spec coverage report for admins.
 *
 * Standalone admin view (not tied to a specific paper) showing:
 *   - Per-subject/board/level statistics
 *   - Table/grid of which spec points have questions and how many
 *   - Gap identification (spec points with no questions at all)
 *   - Simple CSS bar charts for coverage overview
 *
 * This is an internal operator view, not student-facing.
 * No heavy charting library — uses CSS bar/grid rendering.
 */

import React, { useCallback, useState } from "react";
import type { HeatmapCell, HeatmapResponse, HeatmapRow } from "../../types/heatmap";
import { fetchBankHeatmap } from "../../services/heatmap";

// ---------------------------------------------------------------------------
// Board/subject/level selectors (reused from HeatmapPage)
// ---------------------------------------------------------------------------

const BOARDS = ["AQA", "OCR", "Edexcel", "WJEC", "CCEA", "CAIE"];
const LEVELS = ["GCSE", "AS_Level", "A_Level", "IGCSE"];

// ---------------------------------------------------------------------------
// CSS bar chart cell for a single row
// ---------------------------------------------------------------------------

interface RowBarProps {
  row: HeatmapRow;
}

const RowBar: React.FC<RowBarProps> = ({ row }) => {
  const total = row.total_count;
  if (total === 0) return null;

  const covered = row.covered_count;
  const notCovered = total - covered;
  const pct = Math.round((covered / total) * 100);

  return (
    <div
      className="flex items-center gap-3 py-1.5 border-b border-gray-50 last:border-0"
      data-testid={`row-bar-${row.section_code}`}
    >
      {/* Section code + title */}
      <div className="w-48 flex-shrink-0">
        <span className="text-xs font-mono text-gray-500">{row.section_code}</span>
        {row.section_title !== row.section_code && (
          <span className="text-xs text-gray-700 ml-1 truncate block" title={row.section_title}>
            {row.section_title}
          </span>
        )}
      </div>

      {/* Bar */}
      <div className="flex-1 h-4 bg-gray-100 rounded overflow-hidden flex">
        <div
          className="bg-green-400 h-full transition-all duration-300"
          style={{ width: `${pct}%` }}
          title={`${covered} covered`}
        />
        <div
          className="bg-gray-100 h-full flex-1"
          title={`${notCovered} not covered`}
        />
      </div>

      {/* Counts */}
      <div className="text-xs text-gray-500 whitespace-nowrap w-24 text-right">
        <span className="text-green-700 font-medium">{covered}</span>
        <span className="text-gray-400">/{total}</span>
        <span className="ml-1 text-gray-400">({pct}%)</span>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Gap table — spec points with no questions
// ---------------------------------------------------------------------------

interface GapTableProps {
  gaps: HeatmapCell[];
}

const GapTable: React.FC<GapTableProps> = ({ gaps }) => {
  if (gaps.length === 0) {
    return (
      <div className="text-sm text-green-600 py-4 text-center" data-testid="no-gaps-msg">
        No gaps — all spec points have at least one question in the bank.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto" data-testid="gap-table">
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-gray-500 border-b border-gray-100">
            <th className="pb-2 font-medium">Code</th>
            <th className="pb-2 font-medium">Description</th>
            <th className="pb-2 font-medium text-right">State</th>
          </tr>
        </thead>
        <tbody>
          {gaps.map((cell) => (
            <tr
              key={cell.spec_point_id}
              className="border-b border-gray-50 hover:bg-gray-50"
              data-testid={`gap-row-${cell.spec_point_id}`}
            >
              <td className="py-1.5 font-mono text-gray-600 pr-3 whitespace-nowrap">
                {cell.code}
              </td>
              <td className="py-1.5 text-gray-700 pr-3">{cell.description}</td>
              <td className="py-1.5 text-right whitespace-nowrap">
                <span
                  className={`inline-block px-1.5 py-0.5 rounded text-xs ${
                    cell.state === "pre_reform"
                      ? "bg-amber-100 text-amber-700"
                      : "bg-red-100 text-red-600"
                  }`}
                >
                  {cell.state === "pre_reform" ? "Pre-reform only" : "No questions"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Summary stats cards
// ---------------------------------------------------------------------------

interface StatsCardsProps {
  data: HeatmapResponse;
}

const StatsCards: React.FC<StatsCardsProps> = ({ data }) => {
  const total = data.total_spec_points;
  const inBank = data.covered_in_bank;
  const notInBank = data.not_in_bank;
  const preReform = data.pre_reform_only;
  const covPct = total > 0 ? Math.round((inBank / total) * 100) : 0;

  const cards = [
    { label: "Total spec points", value: total, color: "text-gray-700" },
    { label: "Have questions in bank", value: inBank, color: "text-green-700" },
    { label: "Coverage", value: `${covPct}%`, color: "text-indigo-600" },
    { label: "Gaps (no questions)", value: notInBank, color: "text-red-600" },
    { label: "Pre-reform only", value: preReform, color: "text-amber-600" },
  ];

  return (
    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3" data-testid="stats-cards">
      {cards.map(({ label, value, color }) => (
        <div key={label} className="bg-white border border-gray-200 rounded-lg p-3 text-center">
          <p className={`text-xl font-bold ${color}`}>{value}</p>
          <p className="text-xs text-gray-500 mt-0.5">{label}</p>
        </div>
      ))}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main CoverageReport component
// ---------------------------------------------------------------------------

const CoverageReport: React.FC = () => {
  const [board, setBoard] = useState("");
  const [subject, setSubject] = useState("");
  const [level, setLevel] = useState("");
  const [data, setData] = useState<HeatmapResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"overview" | "gaps">("overview");

  const loadReport = useCallback(async () => {
    if (!board || !subject || !level) return;
    setLoading(true);
    setError(null);
    try {
      const result = await fetchBankHeatmap(board, subject, level);
      setData(result);
    } catch (err: any) {
      setError(err?.message ?? "Failed to load coverage report.");
    } finally {
      setLoading(false);
    }
  }, [board, subject, level]);

  // Compute gaps: cells with not_in_bank or pre_reform state
  const gaps = data
    ? data.rows.flatMap((r) =>
        r.cells.filter((c) => c.state === "not_in_bank" || c.state === "pre_reform"),
      )
    : [];

  return (
    <div className="space-y-6" data-testid="coverage-report">
      <div>
        <h2 className="text-lg font-semibold text-gray-800">Bank-wide Coverage Report</h2>
        <p className="text-sm text-gray-500 mt-0.5">
          Shows which specification points have questions in the question bank.
        </p>
      </div>

      {/* Selectors */}
      <div className="bg-gray-50 border border-gray-200 rounded-xl p-4 space-y-3">
        <div className="grid grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-gray-500 block mb-1">Board</label>
            <select
              className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
              value={board}
              onChange={(e) => setBoard(e.target.value)}
              data-testid="report-board"
            >
              <option value="">Select board</option>
              {BOARDS.map((b) => <option key={b} value={b}>{b}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Subject</label>
            <input
              type="text"
              className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
              placeholder="e.g. Economics"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              data-testid="report-subject"
            />
          </div>
          <div>
            <label className="text-xs text-gray-500 block mb-1">Level</label>
            <select
              className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              data-testid="report-level"
            >
              <option value="">Select level</option>
              {LEVELS.map((l) => <option key={l} value={l}>{l.replace("_", "-")}</option>)}
            </select>
          </div>
        </div>
        <button
          onClick={loadReport}
          disabled={loading || !board || !subject || !level}
          className="px-4 py-1.5 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
          data-testid="load-report-btn"
        >
          {loading ? "Loading..." : "Generate Report"}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-3 text-sm" data-testid="report-error">
          {error}
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="flex items-center justify-center py-10" data-testid="report-loading">
          <div className="w-6 h-6 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin" />
        </div>
      )}

      {/* Report content */}
      {data && !loading && (
        <div className="space-y-5">
          {/* Stats cards */}
          <StatsCards data={data} />

          {/* Tab bar */}
          <div className="flex gap-2 border-b border-gray-200">
            <button
              className={`px-3 py-1.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === "overview"
                  ? "border-indigo-500 text-indigo-700"
                  : "border-transparent text-gray-500 hover:text-gray-700"
              }`}
              onClick={() => setActiveTab("overview")}
              data-testid="tab-overview"
            >
              Section overview
            </button>
            <button
              className={`px-3 py-1.5 text-sm font-medium border-b-2 transition-colors flex items-center gap-1 ${
                activeTab === "gaps"
                  ? "border-red-500 text-red-700"
                  : "border-transparent text-gray-500 hover:text-gray-700"
              }`}
              onClick={() => setActiveTab("gaps")}
              data-testid="tab-gaps"
            >
              Gaps
              {gaps.length > 0 && (
                <span className="bg-red-100 text-red-700 text-xs px-1.5 py-0.5 rounded-full">
                  {gaps.length}
                </span>
              )}
            </button>
          </div>

          {/* Overview tab — bar chart per section */}
          {activeTab === "overview" && (
            <div className="bg-white border border-gray-200 rounded-xl p-4" data-testid="overview-tab">
              <h3 className="text-sm font-semibold text-gray-700 mb-3">Coverage by section</h3>
              {data.rows.length === 0 ? (
                <p className="text-sm text-gray-400 text-center py-4">No spec points found.</p>
              ) : (
                data.rows.map((row) => <RowBar key={row.section_code} row={row} />)
              )}
            </div>
          )}

          {/* Gaps tab */}
          {activeTab === "gaps" && (
            <div className="bg-white border border-gray-200 rounded-xl p-4" data-testid="gaps-tab">
              <h3 className="text-sm font-semibold text-gray-700 mb-3">
                {gaps.length > 0
                  ? `${gaps.length} spec point${gaps.length !== 1 ? "s" : ""} with no questions`
                  : "No gaps found"}
              </h3>
              <GapTable gaps={gaps} />
            </div>
          )}
        </div>
      )}

      {/* Prompt state */}
      {!data && !loading && !error && (
        <div
          className="flex flex-col items-center justify-center py-14 text-gray-400"
          data-testid="report-prompt"
        >
          <svg className="h-10 w-10 mb-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
          </svg>
          <p className="text-sm">Select board, subject, and level, then generate the report.</p>
        </div>
      )}
    </div>
  );
};

export default CoverageReport;
