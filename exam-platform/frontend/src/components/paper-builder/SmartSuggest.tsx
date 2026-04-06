/**
 * SmartSuggest.tsx — Smart question suggestions panel in the right sidebar.
 *
 * Analyses the current paper's spec coverage and suggests questions that
 * cover uncovered spec points or balance the marks distribution.
 *
 * Features:
 * - "Suggest Questions" button fetches suggestions from the backend
 * - Each suggestion shows question info + reason (e.g., "Covers spec point 4.3.2")
 * - "Add" button per suggestion
 * - "Add All" bulk action
 */

import React, { useState } from "react";
import { useBuilderStore } from "../../store/builderStore";
import type { SmartSuggestItem } from "../../types/paper_build";

// ---------------------------------------------------------------------------
// Single suggestion card
// ---------------------------------------------------------------------------

interface SuggestionCardProps {
  item: SmartSuggestItem;
  sectionId: number | null;
  onAdd: (questionId: number) => Promise<void>;
}

const SuggestionCard: React.FC<SuggestionCardProps> = ({ item, sectionId, onAdd }) => {
  const [isAdding, setIsAdding] = useState(false);
  const [added, setAdded] = useState(false);

  const handleAdd = async () => {
    if (!sectionId) return;
    setIsAdding(true);
    try {
      await onAdd(item.question_id);
      setAdded(true);
    } finally {
      setIsAdding(false);
    }
  };

  return (
    <div
      className={`p-3 rounded-lg border text-sm transition-colors ${added ? "border-green-300 bg-green-50" : "border-gray-200 bg-white"}`}
      data-testid={`suggestion-card-${item.question_id}`}
    >
      {/* Marks + type */}
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2">
          {item.marks != null && (
            <span className="text-xs font-semibold text-indigo-700 bg-indigo-100 rounded-full px-2 py-0.5">
              {item.marks}m
            </span>
          )}
          {item.question_type && (
            <span className="text-xs text-gray-500">{item.question_type}</span>
          )}
        </div>
        {added ? (
          <span className="text-xs text-green-600 font-medium">Added</span>
        ) : (
          <button
            type="button"
            onClick={handleAdd}
            disabled={isAdding || !sectionId}
            className="text-xs font-medium px-2 py-1 rounded bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50 transition-colors"
            data-testid="suggestion-add-btn"
          >
            {isAdding ? "Adding..." : "Add"}
          </button>
        )}
      </div>

      {/* Reason */}
      <p className="text-xs text-gray-600 italic">{item.reason}</p>

      {/* Spec point code */}
      {item.spec_point_code && (
        <span className="mt-1 inline-block text-xs text-purple-600 font-mono">
          {item.spec_point_code}
        </span>
      )}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const SmartSuggest: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const smartSuggestions = useBuilderStore((s) => s.smartSuggestions);
  const isSuggestionsLoading = useBuilderStore((s) => s.isSuggestionsLoading);
  const loadSuggestions = useBuilderStore((s) => s.loadSuggestions);
  const addQuestion = useBuilderStore((s) => s.addQuestion);

  // Use first section as target
  const targetSectionId = currentPaper && currentPaper.sections.length > 0
    ? [...currentPaper.sections].sort((a, b) => a.order_index - b.order_index)[0].id
    : null;

  const handleAddSuggestion = async (questionId: number) => {
    if (!targetSectionId) return;
    await addQuestion(targetSectionId, { question_id: questionId });
  };

  const handleAddAll = async () => {
    if (!targetSectionId || !smartSuggestions) return;
    for (const item of smartSuggestions.suggestions) {
      await addQuestion(targetSectionId, { question_id: item.question_id });
    }
  };

  return (
    <div data-testid="smart-suggest">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">
          Smart Suggest
        </h2>
        {smartSuggestions && smartSuggestions.suggestions.length > 0 && (
          <button
            type="button"
            onClick={handleAddAll}
            disabled={!targetSectionId}
            className="text-xs font-medium text-indigo-700 hover:text-indigo-900 disabled:opacity-50"
            data-testid="add-all-suggestions-btn"
          >
            Add All ({smartSuggestions.total_suggestions})
          </button>
        )}
      </div>

      {/* Trigger button */}
      {!smartSuggestions && !isSuggestionsLoading && (
        <button
          type="button"
          onClick={loadSuggestions}
          disabled={!currentPaper}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 text-sm font-medium text-indigo-700 bg-indigo-50 border border-dashed border-indigo-300 rounded-lg hover:bg-indigo-100 hover:border-indigo-400 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          data-testid="suggest-questions-btn"
        >
          <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M11.3 1.046A1 1 0 0112 2v5h4a1 1 0 01.82 1.573l-7 10A1 1 0 018 18v-5H4a1 1 0 01-.82-1.573l7-10a1 1 0 011.12-.38z" clipRule="evenodd" />
          </svg>
          Suggest Questions
        </button>
      )}

      {/* Loading */}
      {isSuggestionsLoading && (
        <div className="text-center py-4 text-sm text-gray-400" data-testid="suggestions-loading">
          Analysing paper coverage...
        </div>
      )}

      {/* Suggestions list */}
      {smartSuggestions && !isSuggestionsLoading && (
        <div className="space-y-2" data-testid="suggestions-list">
          {smartSuggestions.suggestions.length === 0 ? (
            <p className="text-sm text-gray-500 text-center py-3">
              No suggestions — your paper already has good coverage.
            </p>
          ) : (
            smartSuggestions.suggestions.map((item) => (
              <SuggestionCard
                key={item.question_id}
                item={item}
                sectionId={targetSectionId}
                onAdd={handleAddSuggestion}
              />
            ))
          )}
          <button
            type="button"
            onClick={loadSuggestions}
            className="w-full text-xs text-gray-400 hover:text-gray-600 py-1 transition-colors"
            data-testid="refresh-suggestions-btn"
          >
            Refresh suggestions
          </button>
        </div>
      )}
    </div>
  );
};

export default SmartSuggest;
