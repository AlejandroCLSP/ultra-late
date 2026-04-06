/**
 * DuplicateWarning.tsx — Duplicate/similar question warning banner.
 *
 * Shown when a question being added is detected as a near-duplicate
 * of one already on the paper.  Provides "Add Anyway" and "Cancel" actions.
 */

import React from "react";
import type { DuplicateWarning as DuplicateWarningType } from "../../types/paper_build";
import { useBuilderStore } from "../../store/builderStore";

interface DuplicateWarningProps {
  warning: DuplicateWarningType;
  onAddAnyway: () => void;
  onCancel: () => void;
}

const DuplicateWarningBanner: React.FC<DuplicateWarningProps> = ({
  warning,
  onAddAnyway,
  onCancel,
}) => {
  const dismiss = useBuilderStore((s) => s.dismissDuplicateWarning);

  const handleCancel = () => {
    dismiss();
    onCancel();
  };

  const handleAddAnyway = () => {
    dismiss();
    onAddAnyway();
  };

  const isExact = warning.duplicate_type === "exact";
  const bgColor = isExact ? "bg-red-50 border-red-200" : "bg-amber-50 border-amber-200";
  const textColor = isExact ? "text-red-800" : "text-amber-800";
  const iconColor = isExact ? "text-red-500" : "text-amber-500";

  return (
    <div
      className={`rounded-lg border p-4 ${bgColor}`}
      data-testid="duplicate-warning"
      role="alert"
    >
      <div className="flex items-start gap-3">
        <div className={`mt-0.5 ${iconColor}`}>
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path
              fillRule="evenodd"
              d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495zM10 5a.75.75 0 01.75.75v3.5a.75.75 0 01-1.5 0v-3.5A.75.75 0 0110 5zm0 9a1 1 0 100-2 1 1 0 000 2z"
              clipRule="evenodd"
            />
          </svg>
        </div>
        <div className="flex-1">
          <h3 className={`text-sm font-semibold ${textColor}`}>
            {isExact ? "Duplicate question" : "Similar question detected"}
          </h3>
          <p className={`mt-1 text-sm ${textColor}`}>{warning.message}</p>
          <span className="hidden" data-testid="duplicate-type">{warning.duplicate_type}</span>
          {!isExact && (
            <p className={`mt-1 text-xs ${textColor} opacity-75`} data-testid="similarity-score">
              Similarity: {Math.round(warning.similarity_score * 100)}%
            </p>
          )}
        </div>
      </div>
      <div className="mt-3 flex gap-3">
        <button
          type="button"
          onClick={handleCancel}
          className="px-3 py-1.5 text-sm font-medium rounded-md bg-white border border-gray-300 hover:bg-gray-50 transition-colors"
          data-testid="cancel-duplicate-btn"
        >
          Cancel
        </button>
        {!isExact && (
          <button
            type="button"
            onClick={handleAddAnyway}
            className="px-3 py-1.5 text-sm font-medium rounded-md bg-amber-600 text-white hover:bg-amber-700 transition-colors"
            data-testid="add-anyway-btn"
          >
            Add anyway
          </button>
        )}
      </div>
    </div>
  );
};

export { DuplicateWarningBanner as DuplicateWarning };
export default DuplicateWarningBanner;
