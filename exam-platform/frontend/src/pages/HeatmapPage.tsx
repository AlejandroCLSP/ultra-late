/**
 * HeatmapPage.tsx — Full-page spec coverage heatmap view.
 *
 * Available as a standalone page accessible from:
 *   - Paper builder "View Full Heatmap" button (paper-specific mode)
 *   - Admin navigation (bank-wide mode)
 *
 * Features:
 *   - Board / subject / level selector dropdowns
 *   - Paper selector (select a specific paper, or view bank-wide)
 *   - Full heatmap grid with legend and summary bar
 *   - Click a cell to view questions covering that spec point
 *
 * Route: /heatmap (bank-wide) or /heatmap?paper_id=N (paper-specific)
 */

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import type { HeatmapCell, HeatmapResponse } from "../types/heatmap";
import { fetchBankHeatmap, fetchPaperHeatmap } from "../services/heatmap";
import SpecHeatmap from "../components/heatmap/SpecHeatmap";

// ---------------------------------------------------------------------------
// Known options (boards/levels) — extend when more data is seeded
// ---------------------------------------------------------------------------

const BOARDS = ["AQA", "OCR", "Edexcel", "WJEC", "CCEA", "CAIE"];
const LEVELS = ["GCSE", "AS_Level", "A_Level", "IGCSE"];

// ---------------------------------------------------------------------------
// Selector panel
// ---------------------------------------------------------------------------

interface SelectorPanelProps {
  board: string;
  setBoard: (v: string) => void;
  subject: string;
  setSubject: (v: string) => void;
  level: string;
  setLevel: (v: string) => void;
  paperId: string;
  setPaperId: (v: string) => void;
  onLoad: () => void;
  loading: boolean;
}

const SelectorPanel: React.FC<SelectorPanelProps> = ({
  board, setBoard, subject, setSubject, level, setLevel,
  paperId, setPaperId, onLoad, loading,
}) => (
  <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm space-y-3">
    <h3 className="text-sm font-semibold text-gray-700">Coverage settings</h3>
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {/* Board */}
      <div>
        <label className="text-xs text-gray-500 block mb-1">Board</label>
        <select
          className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400"
          value={board}
          onChange={(e) => setBoard(e.target.value)}
          data-testid="selector-board"
        >
          <option value="">Select board</option>
          {BOARDS.map((b) => <option key={b} value={b}>{b}</option>)}
        </select>
      </div>

      {/* Subject */}
      <div>
        <label className="text-xs text-gray-500 block mb-1">Subject</label>
        <input
          type="text"
          className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400"
          placeholder="e.g. Economics"
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
          data-testid="selector-subject"
        />
      </div>

      {/* Level */}
      <div>
        <label className="text-xs text-gray-500 block mb-1">Level</label>
        <select
          className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400"
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          data-testid="selector-level"
        >
          <option value="">Select level</option>
          {LEVELS.map((l) => <option key={l} value={l}>{l.replace("_", "-")}</option>)}
        </select>
      </div>

      {/* Paper ID (optional) */}
      <div>
        <label className="text-xs text-gray-500 block mb-1">Paper ID (optional)</label>
        <input
          type="number"
          className="w-full border border-gray-200 rounded-md px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-400"
          placeholder="Bank-wide if blank"
          value={paperId}
          onChange={(e) => setPaperId(e.target.value)}
          data-testid="selector-paper-id"
          min="1"
        />
      </div>
    </div>

    <button
      onClick={onLoad}
      disabled={loading || !board || !subject || !level}
      className="
        px-4 py-1.5 rounded-lg text-sm font-medium
        bg-indigo-600 text-white
        hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed
        transition-colors
      "
      data-testid="load-heatmap-btn"
    >
      {loading ? "Loading..." : "Load Heatmap"}
    </button>
  </div>
);

// ---------------------------------------------------------------------------
// Cell detail panel (shown when a cell is clicked)
// ---------------------------------------------------------------------------

interface CellDetailProps {
  cell: HeatmapCell;
  onNavigateToQuestions?: (ids: number[]) => void;
  onClose: () => void;
}

const CellDetail: React.FC<CellDetailProps> = ({ cell, onNavigateToQuestions, onClose }) => (
  <div
    className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm"
    data-testid="cell-detail-panel"
  >
    <div className="flex items-start justify-between">
      <div>
        <h3 className="font-semibold text-gray-800 font-mono">{cell.code}</h3>
        <p className="text-sm text-gray-600 mt-1">{cell.description}</p>
      </div>
      <button
        onClick={onClose}
        className="text-gray-400 hover:text-gray-600 ml-2"
        aria-label="Close detail panel"
      >
        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>
    <div className="mt-2 flex items-center gap-3 text-sm text-gray-500">
      <span>{cell.question_count} question{cell.question_count !== 1 ? "s" : ""} in bank</span>
      {cell.on_paper_count > 0 && (
        <span className="text-green-600">{cell.on_paper_count} on paper</span>
      )}
    </div>
    {cell.question_ids.length > 0 && onNavigateToQuestions && (
      <button
        onClick={() => onNavigateToQuestions(cell.question_ids)}
        className="mt-3 text-sm text-indigo-600 hover:text-indigo-800 hover:underline"
        data-testid="detail-view-questions-btn"
      >
        Browse {cell.question_ids.length} question{cell.question_ids.length !== 1 ? "s" : ""}
      </button>
    )}
  </div>
);

// ---------------------------------------------------------------------------
// HeatmapPage
// ---------------------------------------------------------------------------

interface HeatmapPageProps {
  /** Pre-populate paper ID from URL param */
  initialPaperId?: number;
  /** Pre-populate board from URL param or paper metadata */
  initialBoard?: string;
  /** Pre-populate subject */
  initialSubject?: string;
  /** Pre-populate level */
  initialLevel?: string;
  /** Called when user clicks "Browse questions" for a cell */
  onNavigateToQuestions?: (questionIds: number[]) => void;
}

const HeatmapPage: React.FC<HeatmapPageProps> = ({
  initialPaperId,
  initialBoard = "",
  initialSubject = "",
  initialLevel = "",
  onNavigateToQuestions,
}) => {
  const [searchParams] = useSearchParams();
  const paperIdFromUrl = searchParams.get("paper_id");

  const [board, setBoard] = useState(initialBoard);
  const [subject, setSubject] = useState(initialSubject);
  const [level, setLevel] = useState(initialLevel);
  const [paperId, setPaperId] = useState(
    paperIdFromUrl ?? (initialPaperId ? String(initialPaperId) : ""),
  );

  const [heatmapData, setHeatmapData] = useState<HeatmapResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedCell, setSelectedCell] = useState<HeatmapCell | null>(null);

  const loadHeatmap = useCallback(async () => {
    if (!board || !subject || !level) return;
    setLoading(true);
    setError(null);
    setSelectedCell(null);
    try {
      let data: HeatmapResponse;
      if (paperId) {
        data = await fetchPaperHeatmap(Number(paperId), board, subject, level);
      } else {
        data = await fetchBankHeatmap(board, subject, level);
      }
      setHeatmapData(data);
    } catch (err: any) {
      setError(err?.message ?? "Failed to load heatmap data.");
    } finally {
      setLoading(false);
    }
  }, [board, subject, level, paperId]);

  // Auto-load if initial params are provided
  useEffect(() => {
    if (initialBoard && initialSubject && initialLevel) {
      loadHeatmap();
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const title = useMemo(() => {
    if (!board || !subject || !level) return "Spec Coverage Heatmap";
    const ctx = paperId ? `Paper #${paperId}` : "Bank-wide";
    return `${subject} ${board} ${level.replace("_", "-")} — ${ctx}`;
  }, [board, subject, level, paperId]);

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6" data-testid="heatmap-page">
      {/* Page header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Spec Coverage Heatmap</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            View which specification points are covered in your question bank or on a specific paper.
          </p>
        </div>
        {heatmapData && (
          <div className="text-right text-xs text-gray-400">
            <p>{heatmapData.total_spec_points} spec points</p>
            {heatmapData.paper_build_id && (
              <p className="text-indigo-500">Paper #{heatmapData.paper_build_id}</p>
            )}
          </div>
        )}
      </div>

      {/* Selectors */}
      <SelectorPanel
        board={board}
        setBoard={setBoard}
        subject={subject}
        setSubject={setSubject}
        level={level}
        setLevel={setLevel}
        paperId={paperId}
        setPaperId={setPaperId}
        onLoad={loadHeatmap}
        loading={loading}
      />

      {/* Error state */}
      {error && (
        <div
          className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-3 text-sm"
          data-testid="heatmap-error"
        >
          {error}
        </div>
      )}

      {/* Cell detail panel */}
      {selectedCell && (
        <CellDetail
          cell={selectedCell}
          onNavigateToQuestions={onNavigateToQuestions}
          onClose={() => setSelectedCell(null)}
        />
      )}

      {/* Loading state */}
      {loading && (
        <div className="flex items-center justify-center py-16" data-testid="heatmap-loading">
          <div className="text-center space-y-2">
            <div className="w-8 h-8 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto" />
            <p className="text-sm text-gray-400">Loading heatmap...</p>
          </div>
        </div>
      )}

      {/* Heatmap grid */}
      {!loading && heatmapData && (
        <div className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-gray-700 mb-4" data-testid="heatmap-title">
            {title}
          </h2>
          <SpecHeatmap
            data={heatmapData}
            compact={false}
            showLegend={true}
            showSummary={true}
            onCellClick={(cell) => setSelectedCell(cell)}
            onNavigateToQuestions={onNavigateToQuestions}
          />
        </div>
      )}

      {/* Empty state — no data loaded yet */}
      {!loading && !heatmapData && !error && (
        <div
          className="flex flex-col items-center justify-center py-20 text-gray-400"
          data-testid="heatmap-prompt"
        >
          <svg className="h-12 w-12 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <p className="text-sm">Select board, subject, and level above, then click Load Heatmap.</p>
        </div>
      )}
    </div>
  );
};

export { HeatmapPage };
export default HeatmapPage;
