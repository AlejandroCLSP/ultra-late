/**
 * SpecHeatmap.tsx — Full spec coverage heatmap grid.
 *
 * Displays a grid of all spec points for a selected subject/qualification level.
 * Cell states:
 *   - dark green  (on_paper)    : covered in the current paper
 *   - light green (in_bank)     : in the question bank but not on the paper
 *   - amber       (pre_reform)  : only pre-reform questions available
 *   - red/grey    (not_in_bank) : not in the question bank at all
 *
 * Grid is organised by top-level spec sections (rows), with individual spec
 * points as cells within each row.
 *
 * Clicking a cell:
 *   - Shows which questions cover this spec point (via onCellClick callback)
 *   - Can navigate to filtered question browser
 *
 * Props:
 *   data          — HeatmapResponse from API
 *   onCellClick   — called with cell data when a cell is clicked
 *   compact       — renders in compact mode (smaller cells, no labels)
 */

import React, { useState } from "react";
import type { HeatmapCell, HeatmapResponse, HeatmapRow } from "../../types/heatmap";

// ---------------------------------------------------------------------------
// Cell colour mapping
// ---------------------------------------------------------------------------

const CELL_CLASSES: Record<string, string> = {
  on_paper: "bg-green-600 hover:bg-green-500 border-green-700",
  in_bank: "bg-green-200 hover:bg-green-300 border-green-300",
  pre_reform: "bg-amber-300 hover:bg-amber-400 border-amber-400",
  not_in_bank: "bg-gray-100 hover:bg-gray-200 border-gray-200",
};

const CELL_LABEL_CLASSES: Record<string, string> = {
  on_paper: "text-white",
  in_bank: "text-green-800",
  pre_reform: "text-amber-900",
  not_in_bank: "text-gray-400",
};

const STATE_LABELS: Record<string, string> = {
  on_paper: "On paper",
  in_bank: "In bank",
  pre_reform: "Pre-reform only",
  not_in_bank: "Not in bank",
};

// ---------------------------------------------------------------------------
// Tooltip component
// ---------------------------------------------------------------------------

interface TooltipProps {
  cell: HeatmapCell;
  onClose: () => void;
  onNavigateToQuestion?: (questionIds: number[]) => void;
}

const CellTooltip: React.FC<TooltipProps> = ({ cell, onClose, onNavigateToQuestion }) => (
  <div
    className="absolute z-50 bg-white border border-gray-200 rounded-lg shadow-xl p-3 w-72 text-sm"
    data-testid="cell-tooltip"
    role="tooltip"
  >
    <button
      onClick={onClose}
      className="absolute top-2 right-2 text-gray-400 hover:text-gray-600"
      aria-label="Close tooltip"
    >
      <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
      </svg>
    </button>
    <p className="font-semibold text-gray-800 pr-6">{cell.code}</p>
    <p className="text-gray-600 mt-1 text-xs leading-relaxed">{cell.description}</p>
    <div className="mt-2 flex items-center gap-2">
      <span
        className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
          cell.state === "on_paper" ? "bg-green-100 text-green-800" :
          cell.state === "in_bank" ? "bg-green-50 text-green-700" :
          cell.state === "pre_reform" ? "bg-amber-100 text-amber-800" :
          "bg-gray-100 text-gray-500"
        }`}
      >
        {STATE_LABELS[cell.state] ?? cell.state}
      </span>
      {cell.question_count > 0 && (
        <span className="text-gray-500 text-xs">
          {cell.question_count} question{cell.question_count !== 1 ? "s" : ""}
        </span>
      )}
    </div>
    {cell.question_ids.length > 0 && onNavigateToQuestion && (
      <button
        onClick={() => onNavigateToQuestion(cell.question_ids)}
        className="mt-2 w-full text-xs text-blue-600 hover:text-blue-800 hover:underline text-left"
        data-testid="view-questions-btn"
      >
        View {cell.question_ids.length} question{cell.question_ids.length !== 1 ? "s" : ""} in browser
      </button>
    )}
  </div>
);

// ---------------------------------------------------------------------------
// Single cell
// ---------------------------------------------------------------------------

interface HeatmapCellProps {
  cell: HeatmapCell;
  compact: boolean;
  onClick: (cell: HeatmapCell) => void;
  isSelected: boolean;
}

const HeatmapCellComponent: React.FC<HeatmapCellProps> = ({
  cell,
  compact,
  onClick,
  isSelected,
}) => {
  const stateClass = CELL_CLASSES[cell.state] ?? CELL_CLASSES.not_in_bank;
  const labelClass = CELL_LABEL_CLASSES[cell.state] ?? CELL_LABEL_CLASSES.not_in_bank;
  const size = compact ? "w-5 h-5" : "w-8 h-8";
  const ringClass = isSelected ? "ring-2 ring-blue-500 ring-offset-1" : "";

  return (
    <button
      className={`
        ${size} border rounded flex items-center justify-center cursor-pointer
        transition-colors duration-150 relative focus:outline-none focus:ring-2
        focus:ring-blue-400 ${stateClass} ${ringClass}
      `}
      onClick={() => onClick(cell)}
      data-testid={`heatmap-cell-${cell.spec_point_id}`}
      data-state={cell.state}
      aria-label={`${cell.code}: ${cell.description} — ${STATE_LABELS[cell.state] ?? cell.state}`}
      title={compact ? `${cell.code}: ${STATE_LABELS[cell.state]}` : undefined}
    >
      {!compact && (
        <span className={`text-xs font-mono truncate px-0.5 ${labelClass}`}>
          {cell.code.split(".").pop() ?? cell.code}
        </span>
      )}
    </button>
  );
};

// ---------------------------------------------------------------------------
// Row
// ---------------------------------------------------------------------------

interface HeatmapRowProps {
  row: HeatmapRow;
  compact: boolean;
  onCellClick: (cell: HeatmapCell) => void;
  selectedCellId: number | null;
}

const HeatmapRowComponent: React.FC<HeatmapRowProps> = ({
  row,
  compact,
  onCellClick,
  selectedCellId,
}) => (
  <div className="flex items-start gap-2" data-testid={`heatmap-row-${row.section_code}`}>
    {!compact && (
      <div className="w-40 flex-shrink-0 text-xs font-medium text-gray-700 pt-1 truncate" title={row.section_title}>
        <span className="font-mono text-gray-400 mr-1">{row.section_code}</span>
        {row.section_title !== row.section_code ? row.section_title : ""}
      </div>
    )}
    <div className="flex flex-wrap gap-1">
      {row.cells.map((cell) => (
        <HeatmapCellComponent
          key={cell.spec_point_id}
          cell={cell}
          compact={compact}
          onClick={onCellClick}
          isSelected={selectedCellId === cell.spec_point_id}
        />
      ))}
    </div>
    {!compact && (
      <div className="text-xs text-gray-400 pt-1 whitespace-nowrap ml-1">
        {row.covered_count}/{row.total_count}
      </div>
    )}
  </div>
);

// ---------------------------------------------------------------------------
// Legend
// ---------------------------------------------------------------------------

const HeatmapLegend: React.FC<{ compact?: boolean }> = ({ compact }) => {
  if (compact) return null;
  const items = [
    { state: "on_paper", bg: "bg-green-600", label: "On paper" },
    { state: "in_bank", bg: "bg-green-200 border border-green-300", label: "In bank" },
    { state: "pre_reform", bg: "bg-amber-300", label: "Pre-reform only" },
    { state: "not_in_bank", bg: "bg-gray-100 border border-gray-200", label: "Not in bank" },
  ];
  return (
    <div className="flex flex-wrap gap-4 text-xs text-gray-600" data-testid="heatmap-legend">
      {items.map(({ state, bg, label }) => (
        <div key={state} className="flex items-center gap-1.5">
          <div className={`w-4 h-4 rounded ${bg} flex-shrink-0`} />
          <span>{label}</span>
        </div>
      ))}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Summary bar
// ---------------------------------------------------------------------------

interface SummaryBarProps {
  data: HeatmapResponse;
}

const SummaryBar: React.FC<SummaryBarProps> = ({ data }) => {
  const total = data.total_spec_points;
  if (total === 0) return null;

  const onPaperPct = Math.round((data.covered_on_paper / total) * 100);
  const inBankPct = Math.round((data.covered_in_bank / total) * 100);
  const preReformPct = Math.round((data.pre_reform_only / total) * 100);
  const notInBankPct = 100 - onPaperPct - inBankPct - preReformPct;

  return (
    <div className="space-y-1" data-testid="heatmap-summary-bar">
      <div className="flex gap-0.5 h-3 rounded overflow-hidden">
        <div
          className="bg-green-600 transition-all"
          style={{ width: `${onPaperPct}%` }}
          title={`On paper: ${data.covered_on_paper}`}
        />
        <div
          className="bg-green-200 transition-all"
          style={{ width: `${inBankPct}%` }}
          title={`In bank: ${data.covered_in_bank}`}
        />
        <div
          className="bg-amber-300 transition-all"
          style={{ width: `${preReformPct}%` }}
          title={`Pre-reform: ${data.pre_reform_only}`}
        />
        <div
          className="bg-gray-100 flex-1 transition-all"
          style={{ width: `${Math.max(0, notInBankPct)}%` }}
          title={`Not in bank: ${data.not_in_bank}`}
        />
      </div>
      <div className="flex items-center justify-between text-xs text-gray-500">
        <span data-testid="summary-on-paper">
          <strong className="text-green-700">{data.covered_on_paper}</strong> on paper
        </span>
        <span data-testid="summary-in-bank">
          <strong className="text-green-600">{data.covered_in_bank}</strong> in bank
        </span>
        <span data-testid="summary-gap">
          <strong className="text-red-500">{data.not_in_bank}</strong> gaps
        </span>
        <span className="text-gray-400">{total} total</span>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main SpecHeatmap component
// ---------------------------------------------------------------------------

export interface SpecHeatmapProps {
  /** Heatmap data from the API */
  data: HeatmapResponse;
  /** Whether to render in compact mode (smaller cells, no section labels) */
  compact?: boolean;
  /** Called when a cell is clicked — receives the cell data */
  onCellClick?: (cell: HeatmapCell) => void;
  /** Called when "View questions" is clicked in the tooltip */
  onNavigateToQuestions?: (questionIds: number[]) => void;
  /** Show the legend beneath the grid */
  showLegend?: boolean;
  /** Show the summary coverage bar */
  showSummary?: boolean;
  className?: string;
}

const SpecHeatmap: React.FC<SpecHeatmapProps> = ({
  data,
  compact = false,
  onCellClick,
  onNavigateToQuestions,
  showLegend = true,
  showSummary = true,
  className = "",
}) => {
  const [selectedCell, setSelectedCell] = useState<HeatmapCell | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number } | null>(null);

  const handleCellClick = (cell: HeatmapCell, evt: React.MouseEvent) => {
    if (selectedCell?.spec_point_id === cell.spec_point_id) {
      setSelectedCell(null);
      setTooltipPos(null);
    } else {
      setSelectedCell(cell);
      setTooltipPos({ x: evt.clientX, y: evt.clientY });
      onCellClick?.(cell);
    }
  };

  const handleCellClickWrapper = (cell: HeatmapCell) => {
    // Used when we don't have the event (from child component)
    if (selectedCell?.spec_point_id === cell.spec_point_id) {
      setSelectedCell(null);
      setTooltipPos(null);
    } else {
      setSelectedCell(cell);
      onCellClick?.(cell);
    }
  };

  if (data.rows.length === 0) {
    return (
      <div
        className={`flex flex-col items-center justify-center py-10 text-gray-400 ${className}`}
        data-testid="heatmap-empty"
      >
        <svg className="h-10 w-10 mb-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        <p className="text-sm">No specification points found for {data.board} {data.subject} {data.level}</p>
      </div>
    );
  }

  return (
    <div className={`space-y-4 ${className}`} data-testid="spec-heatmap">
      {/* Summary bar */}
      {showSummary && <SummaryBar data={data} />}

      {/* Grid */}
      <div className="space-y-2 relative" data-testid="heatmap-grid">
        {data.rows.map((row) => (
          <HeatmapRowComponent
            key={row.section_code}
            row={row}
            compact={compact}
            onCellClick={handleCellClickWrapper}
            selectedCellId={selectedCell?.spec_point_id ?? null}
          />
        ))}

        {/* Tooltip */}
        {selectedCell && (
          <div
            className="fixed"
            style={{
              top: tooltipPos ? Math.min(tooltipPos.y + 10, window.innerHeight - 200) : "50%",
              left: tooltipPos ? Math.min(tooltipPos.x + 10, window.innerWidth - 300) : "50%",
            }}
          >
            <CellTooltip
              cell={selectedCell}
              onClose={() => { setSelectedCell(null); setTooltipPos(null); }}
              onNavigateToQuestion={onNavigateToQuestions}
            />
          </div>
        )}
      </div>

      {/* Legend */}
      {showLegend && <HeatmapLegend />}
    </div>
  );
};

export default SpecHeatmap;
