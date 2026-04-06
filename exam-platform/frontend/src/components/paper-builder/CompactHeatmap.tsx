/**
 * CompactHeatmap.tsx — Collapsed coverage heatmap panel in the builder right panel.
 *
 * Behaviour:
 *   - Collapsed by default: shows coverage percentage badge + "View Full Heatmap" button
 *   - Expands to show a compact grid of all spec points (small cells, colour only)
 *   - Re-fetches coverage stats on every render when paperId/board/subject/level change
 *     so the panel stays live as questions are added/removed
 *
 * Props:
 *   paperId      — PaperBuild.id
 *   board        — ExamBoard string
 *   subject      — subject name
 *   level        — QualificationLevel string
 *   onViewFull   — called when the "View Full Heatmap" button is clicked
 */

import React, { useCallback, useEffect, useState } from "react";
import type { CoverageStats, HeatmapResponse } from "../../types/heatmap";
import { fetchCoverageStats, fetchPaperHeatmap } from "../../services/heatmap";
import SpecHeatmap from "../heatmap/SpecHeatmap";

// ---------------------------------------------------------------------------
// Coverage percentage ring (simple CSS circle)
// ---------------------------------------------------------------------------

interface CoverageRingProps {
  percentage: number;
}

const CoverageRing: React.FC<CoverageRingProps> = ({ percentage }) => {
  const clamped = Math.min(100, Math.max(0, percentage));
  const color =
    clamped >= 70
      ? "text-green-600"
      : clamped >= 40
      ? "text-amber-500"
      : "text-red-400";
  return (
    <div
      className={`relative flex items-center justify-center w-12 h-12 rounded-full border-4 ${
        clamped >= 70 ? "border-green-200" : clamped >= 40 ? "border-amber-200" : "border-red-100"
      }`}
      data-testid="coverage-ring"
    >
      <span className={`text-xs font-bold ${color}`} data-testid="coverage-ring-pct">
        {Math.round(clamped)}%
      </span>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export interface CompactHeatmapProps {
  paperId: number;
  board: string;
  subject: string;
  level: string;
  onViewFull?: () => void;
}

const CompactHeatmap: React.FC<CompactHeatmapProps> = ({
  paperId,
  board,
  subject,
  level,
  onViewFull,
}) => {
  const [expanded, setExpanded] = useState(false);
  const [stats, setStats] = useState<CoverageStats | null>(null);
  const [heatmapData, setHeatmapData] = useState<HeatmapResponse | null>(null);
  const [loadingStats, setLoadingStats] = useState(false);
  const [loadingGrid, setLoadingGrid] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const hasBoardInfo = board && subject && level;

  const loadStats = useCallback(async () => {
    if (!hasBoardInfo) return;
    setLoadingStats(true);
    setError(null);
    try {
      const result = await fetchCoverageStats(paperId, board, subject, level);
      setStats(result);
    } catch (err) {
      setError("Could not load coverage stats.");
    } finally {
      setLoadingStats(false);
    }
  }, [paperId, board, subject, level, hasBoardInfo]);

  const loadGrid = useCallback(async () => {
    if (!hasBoardInfo) return;
    setLoadingGrid(true);
    try {
      const result = await fetchPaperHeatmap(paperId, board, subject, level);
      setHeatmapData(result);
    } catch {
      // Grid load failure is non-critical — stats still show
    } finally {
      setLoadingGrid(false);
    }
  }, [paperId, board, subject, level, hasBoardInfo]);

  // Always load stats (used in collapsed view too)
  useEffect(() => {
    loadStats();
  }, [loadStats]);

  // Load full grid only when expanded
  useEffect(() => {
    if (expanded && !heatmapData) {
      loadGrid();
    }
  }, [expanded, heatmapData, loadGrid]);

  // Refresh stats when paper changes (live updates)
  useEffect(() => {
    // Reset heatmap grid so it reloads fresh when expanded again
    setHeatmapData(null);
    loadStats();
  }, [paperId, board, subject, level]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!hasBoardInfo) {
    return (
      <div className="text-xs text-gray-400 italic" data-testid="compact-heatmap-no-info">
        Set board, subject, and level to view coverage.
      </div>
    );
  }

  return (
    <div className="space-y-2" data-testid="compact-heatmap">
      {/* Collapsed header row */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {loadingStats ? (
            <div className="w-12 h-12 rounded-full border-4 border-gray-100 flex items-center justify-center">
              <span className="text-xs text-gray-400">...</span>
            </div>
          ) : stats ? (
            <CoverageRing percentage={stats.coverage_percentage} />
          ) : (
            <div className="w-12 h-12 rounded-full border-4 border-gray-100" />
          )}
          <div className="text-xs space-y-0.5">
            {stats && (
              <>
                <p className="text-gray-700 font-medium">
                  {stats.covered_on_paper}/{stats.total_spec_points} spec points covered
                </p>
                {stats.uncovered_gap_count > 0 && (
                  <p className="text-red-500" data-testid="gap-count">
                    {stats.uncovered_gap_count} gap{stats.uncovered_gap_count !== 1 ? "s" : ""} — no questions in bank
                  </p>
                )}
              </>
            )}
            {error && <p className="text-red-400">{error}</p>}
          </div>
        </div>

        <div className="flex flex-col items-end gap-1">
          <button
            onClick={() => setExpanded((e) => !e)}
            className="text-xs text-blue-600 hover:text-blue-800 hover:underline"
            data-testid="toggle-grid-btn"
            aria-expanded={expanded}
          >
            {expanded ? "Hide grid" : "Show grid"}
          </button>
          {onViewFull && (
            <button
              onClick={onViewFull}
              className="text-xs text-indigo-600 hover:text-indigo-800 hover:underline whitespace-nowrap"
              data-testid="view-full-heatmap-btn"
            >
              View Full Heatmap
            </button>
          )}
        </div>
      </div>

      {/* Expanded compact grid */}
      {expanded && (
        <div
          className="border border-gray-100 rounded-lg p-2 bg-gray-50"
          data-testid="compact-heatmap-grid"
        >
          {loadingGrid ? (
            <div className="flex items-center justify-center py-4">
              <span className="text-xs text-gray-400 animate-pulse">Loading heatmap...</span>
            </div>
          ) : heatmapData ? (
            <SpecHeatmap
              data={heatmapData}
              compact={true}
              showLegend={false}
              showSummary={false}
            />
          ) : (
            <p className="text-xs text-gray-400 text-center py-2">No data available.</p>
          )}
        </div>
      )}
    </div>
  );
};

export default CompactHeatmap;
