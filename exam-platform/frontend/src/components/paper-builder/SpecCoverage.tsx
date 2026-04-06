/**
 * SpecCoverage.tsx — Spec point coverage display in the right panel.
 *
 * Phase 7: shows estimated coverage based on question count.
 * Phase 13 (this version): integrates with heatmap API for accurate, live coverage.
 *
 * Shows:
 * - Coverage percentage (covered / total spec points from heatmap)
 * - Number of uncovered spec points (gaps)
 * - Compact heatmap panel that updates live as questions are added/removed
 * - "View Full Heatmap" button linking to the standalone heatmap page
 *
 * Coverage data is fetched from /api/builder/papers/{id}/coverage-stats whenever
 * paperId/board/subject/level change (live updates in the builder).
 */

import React, { useCallback, useEffect, useState } from "react";
import { useBuilderStore } from "../../store/builderStore";
import type { CoverageStats } from "../../types/heatmap";
import { fetchCoverageStats } from "../../services/heatmap";
import CompactHeatmap from "./CompactHeatmap";

// ---------------------------------------------------------------------------
// Coverage bar (unchanged from Phase 7)
// ---------------------------------------------------------------------------

interface CoverageBarProps {
  percentage: number;
}

const CoverageBar: React.FC<CoverageBarProps> = ({ percentage }) => {
  const clamped = Math.min(100, Math.max(0, percentage));
  const color =
    clamped >= 80 ? "bg-green-500" : clamped >= 50 ? "bg-amber-500" : "bg-red-400";

  return (
    <div className="w-full bg-gray-100 rounded-full h-2" data-testid="coverage-bar">
      <div
        className={`h-2 rounded-full transition-all duration-300 ${color}`}
        style={{ width: `${clamped}%` }}
        data-testid="coverage-bar-fill"
      />
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

interface SpecCoverageProps {
  /** Called when "View Full Heatmap" is clicked — navigate to HeatmapPage */
  onViewFullHeatmap?: () => void;
}

const SpecCoverage: React.FC<SpecCoverageProps> = ({ onViewFullHeatmap }) => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);

  // Live coverage stats from the API
  const [stats, setStats] = useState<CoverageStats | null>(null);
  const [loadingStats, setLoadingStats] = useState(false);
  const [statsError, setStatsError] = useState<string | null>(null);

  // Derive board/subject/level from the paper
  const paperId = currentPaper?.id ?? null;
  const board: string = (currentPaper as any)?.board_attribution ?? "";
  const subject: string = currentPaper?.subject ?? "";
  const level: string = currentPaper?.qualification_level ?? "";
  const hasInfo = Boolean(paperId && board && subject && level);

  const totalQuestionsOnPaper = currentPaper
    ? currentPaper.sections.reduce((acc, s) => acc + s.questions.length, 0)
    : 0;

  const loadStats = useCallback(async () => {
    if (!hasInfo || !paperId) return;
    setLoadingStats(true);
    setStatsError(null);
    try {
      const result = await fetchCoverageStats(paperId, board, subject, level);
      setStats(result);
    } catch {
      setStatsError("Could not fetch coverage stats.");
    } finally {
      setLoadingStats(false);
    }
  }, [paperId, board, subject, level, hasInfo]);

  // Reload stats whenever questions on the paper change
  useEffect(() => {
    if (hasInfo) {
      loadStats();
    }
  }, [loadStats, totalQuestionsOnPaper]); // re-run when question count changes

  if (!currentPaper) {
    return (
      <p className="text-sm text-gray-400 italic" data-testid="coverage-no-paper">
        No paper loaded.
      </p>
    );
  }

  // Fallback: estimated coverage (Phase 7 behaviour) when API data not available
  const percentage = stats
    ? stats.coverage_percentage
    : loadingStats
    ? 0
    : 0;

  const coveredCount = stats?.covered_on_paper ?? 0;
  const totalCount = stats?.total_spec_points ?? 0;
  const gapCount = stats?.uncovered_gap_count ?? 0;

  return (
    <div className="space-y-3" data-testid="spec-coverage">
      {/* Coverage percentage */}
      <div className="flex items-center justify-between">
        <span className="text-sm font-semibold text-gray-700" data-testid="coverage-percentage">
          {loadingStats ? "..." : `${Math.round(percentage)}%`}
        </span>
        {stats && (
          <span className="text-xs text-gray-400">
            {coveredCount} of {totalCount} spec points
          </span>
        )}
      </div>

      <CoverageBar percentage={percentage} />

      {/* Question count */}
      <div className="text-xs text-gray-500">
        <span className="font-medium text-gray-700">{totalQuestionsOnPaper}</span> question
        {totalQuestionsOnPaper !== 1 ? "s" : ""} on paper
      </div>

      {/* Stats error */}
      {statsError && (
        <p className="text-xs text-gray-400 italic">{statsError}</p>
      )}

      {/* Gap indicator */}
      {gapCount > 0 && (
        <div
          className="flex items-center gap-2 px-2 py-1.5 rounded-md bg-red-50 border border-red-200"
          data-testid="coverage-gap-indicator"
        >
          <svg className="h-4 w-4 text-red-400 flex-shrink-0" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495zM10 5a.75.75 0 01.75.75v3.5a.75.75 0 01-1.5 0v-3.5A.75.75 0 0110 5zm0 9a1 1 0 100-2 1 1 0 000 2z" clipRule="evenodd" />
          </svg>
          <span className="text-xs text-red-700" data-testid="gap-count-text">
            {gapCount} spec point{gapCount !== 1 ? "s" : ""} with no questions in bank
          </span>
        </div>
      )}

      {/* Heatmap grid panel (if board info available) */}
      {hasInfo && paperId && (
        <div className="pt-1 border-t border-gray-100">
          <p className="text-xs font-medium text-gray-600 mb-2">Heatmap</p>
          <CompactHeatmap
            paperId={paperId}
            board={board}
            subject={subject}
            level={level}
            onViewFull={onViewFullHeatmap}
          />
        </div>
      )}

      {/* No heatmap when paper has no board info */}
      {!hasInfo && totalQuestionsOnPaper === 0 && (
        <p className="text-xs text-gray-400 italic">
          Add questions to see coverage.
        </p>
      )}

      {!hasInfo && totalQuestionsOnPaper > 0 && (
        <p className="text-xs text-gray-400 italic">
          Set board, subject, and level to see spec coverage.
        </p>
      )}
    </div>
  );
};

export default SpecCoverage;
