/**
 * TimeEstimate.tsx — Time estimate display for the paper builder right panel.
 *
 * Shows the auto-estimated duration (1 minute per mark) and allows the teacher
 * to override it. Warns if the override differs > 20% from the auto-estimate.
 *
 * Props:
 *   totalMarks        — current total marks on the paper (drives auto-estimate)
 *   durationMinutes   — current override value from the paper metadata (nullable)
 *   onChange          — called when the user commits a new override value
 *   showOnCoverPage   — controlled checkbox: whether to print the duration on cover
 *   onToggleCoverPage — called when the checkbox changes
 */

import React, { useState, useEffect, useCallback } from "react";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface TimeEstimateProps {
  totalMarks: number;
  durationMinutes: number | null;
  onChange: (minutes: number | null) => void;
  showOnCoverPage?: boolean;
  onToggleCoverPage?: (show: boolean) => void;
  className?: string;
}

// ---------------------------------------------------------------------------
// Helper: compute deviation %
// ---------------------------------------------------------------------------

function computeDeviation(auto: number, override: number): number {
  if (auto === 0) return 0;
  return Math.abs(override - auto) / auto;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function TimeEstimate({
  totalMarks,
  durationMinutes,
  onChange,
  showOnCoverPage = false,
  onToggleCoverPage,
  className = "",
}: TimeEstimateProps) {
  const autoEstimate = totalMarks; // 1 minute per mark
  const [inputValue, setInputValue] = useState<string>(
    durationMinutes !== null && durationMinutes !== undefined
      ? String(durationMinutes)
      : ""
  );
  const [showWarning, setShowWarning] = useState(false);

  // Sync input when external value changes
  useEffect(() => {
    if (durationMinutes !== null && durationMinutes !== undefined) {
      setInputValue(String(durationMinutes));
      const dev = computeDeviation(autoEstimate, durationMinutes);
      setShowWarning(dev > 0.2);
    } else {
      setInputValue("");
      setShowWarning(false);
    }
  }, [durationMinutes, autoEstimate]);

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const raw = e.target.value;
      setInputValue(raw);

      const num = parseInt(raw, 10);
      if (!raw || isNaN(num) || num <= 0) {
        setShowWarning(false);
        return;
      }

      const dev = computeDeviation(autoEstimate, num);
      setShowWarning(dev > 0.2);
    },
    [autoEstimate]
  );

  const handleBlur = useCallback(() => {
    const num = parseInt(inputValue, 10);
    if (!inputValue || isNaN(num) || num <= 0) {
      onChange(null);
    } else {
      onChange(num);
    }
  }, [inputValue, onChange]);

  const handleClear = useCallback(() => {
    setInputValue("");
    setShowWarning(false);
    onChange(null);
  }, [onChange]);

  const displayDuration =
    durationMinutes !== null && durationMinutes !== undefined
      ? durationMinutes
      : autoEstimate;

  return (
    <div
      className={`space-y-3 ${className}`}
      data-testid="time-estimate-panel"
    >
      {/* Auto-estimate display */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-gray-500">Auto-estimate</span>
        <span className="text-sm font-medium text-gray-700" data-testid="auto-estimate-value">
          {autoEstimate} min
        </span>
      </div>

      {/* Effective duration */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-gray-500">Estimated duration</span>
        <span
          className="text-sm font-semibold text-gray-900"
          data-testid="effective-duration-value"
        >
          {displayDuration} min
        </span>
      </div>

      {/* Override input */}
      <div>
        <label
          htmlFor="duration-override"
          className="block text-xs text-gray-500 mb-1"
        >
          Override duration (min)
        </label>
        <div className="flex items-center gap-2">
          <input
            id="duration-override"
            type="number"
            min={1}
            max={480}
            value={inputValue}
            onChange={handleChange}
            onBlur={handleBlur}
            placeholder={String(autoEstimate)}
            className="w-24 px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
            data-testid="duration-override-input"
          />
          {inputValue && (
            <button
              onClick={handleClear}
              className="text-xs text-gray-400 hover:text-gray-600"
              title="Clear override (use auto-estimate)"
              data-testid="duration-clear-btn"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Warning */}
      {showWarning && (
        <div
          className="flex items-start gap-2 px-3 py-2 bg-amber-50 border border-amber-200 rounded text-xs text-amber-800"
          role="alert"
          data-testid="duration-warning"
        >
          <svg className="w-3.5 h-3.5 mt-0.5 shrink-0 text-amber-600" fill="currentColor" viewBox="0 0 20 20">
            <path
              fillRule="evenodd"
              d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z"
              clipRule="evenodd"
            />
          </svg>
          Duration differs by more than 20% from auto-estimate ({autoEstimate} min). Double-check this is intentional.
        </div>
      )}

      {/* Show on cover page toggle */}
      {onToggleCoverPage && (
        <label className="flex items-center gap-2 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={showOnCoverPage}
            onChange={(e) => onToggleCoverPage(e.target.checked)}
            className="w-4 h-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
            data-testid="show-on-cover-checkbox"
          />
          <span className="text-xs text-gray-600">Show duration on cover page</span>
        </label>
      )}
    </div>
  );
}

export default TimeEstimate;
