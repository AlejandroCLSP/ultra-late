/**
 * BuilderQuestionBrowser.tsx — Question browser integrated into the paper builder.
 *
 * Reuses question filtering logic from Phase 6.
 * Additional features:
 * - "Already on paper" badge for questions already in the current paper
 * - "+" button to add a question to the active section
 * - Drag handle to drag questions onto the canvas (future drag-from-browser)
 * - "Not used recently" filter (months)
 */

import React, { useEffect, useState, useCallback, useMemo } from "react";
import { questionsService } from "../../services/questions";
import { useBuilderStore } from "../../store/builderStore";
import type { QuestionListItem, QuestionFilterParams } from "../../types/question";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function buildQuestionOnPaperSet(paper: ReturnType<typeof useBuilderStore.getState>["currentPaper"]): Set<number> {
  if (!paper) return new Set();
  const ids = new Set<number>();
  for (const section of paper.sections) {
    for (const pq of section.questions) {
      ids.add(pq.question_id);
    }
  }
  return ids;
}

// ---------------------------------------------------------------------------
// Filter bar
// ---------------------------------------------------------------------------

interface BrowserFiltersProps {
  params: QuestionFilterParams;
  onParamChange: (key: keyof QuestionFilterParams, value: string | number | undefined) => void;
}

const BrowserFilters: React.FC<BrowserFiltersProps> = ({ params, onParamChange }) => (
  <div className="p-3 space-y-2 border-b border-gray-100" data-testid="browser-filters">
    {/* Search */}
    <input
      type="text"
      placeholder="Search question text..."
      value={params.q ?? ""}
      onChange={(e) => onParamChange("q", e.target.value || undefined)}
      className="w-full text-sm px-3 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400"
      data-testid="browser-search"
    />

    <div className="grid grid-cols-2 gap-2">
      {/* Board */}
      <select
        value={params.board ?? ""}
        onChange={(e) => onParamChange("board", e.target.value || undefined)}
        className="text-sm px-2 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
        data-testid="filter-board"
      >
        <option value="">Board</option>
        <option value="AQA">AQA</option>
        <option value="OCR">OCR</option>
        <option value="Edexcel">Edexcel</option>
        <option value="WJEC">WJEC</option>
        <option value="CCEA">CCEA</option>
      </select>

      {/* Level */}
      <select
        value={params.qualification_level ?? ""}
        onChange={(e) => onParamChange("qualification_level", e.target.value || undefined)}
        className="text-sm px-2 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
        data-testid="filter-level"
      >
        <option value="">Level</option>
        <option value="GCSE">GCSE</option>
        <option value="A_Level">A Level</option>
        <option value="AS_Level">AS Level</option>
      </select>

      {/* Question type */}
      <select
        value={params.question_type ?? ""}
        onChange={(e) => onParamChange("question_type", e.target.value || undefined)}
        className="text-sm px-2 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
        data-testid="filter-type"
      >
        <option value="">Type</option>
        <option value="MCQ">MCQ</option>
        <option value="Structured">Structured</option>
        <option value="ExtendedWriting">Extended Writing</option>
        <option value="Calculation">Calculation</option>
        <option value="DiagramBased">Diagram Based</option>
        <option value="DataResponse">Data Response</option>
      </select>

      {/* Tier */}
      <select
        value={params.tier ?? ""}
        onChange={(e) => onParamChange("tier", e.target.value || undefined)}
        className="text-sm px-2 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white"
        data-testid="filter-tier"
      >
        <option value="">Tier</option>
        <option value="Foundation">Foundation</option>
        <option value="Higher">Higher</option>
        <option value="Shared">Shared</option>
      </select>
    </div>

    {/* Marks range */}
    <div className="flex items-center gap-2">
      <input
        type="number"
        placeholder="Min marks"
        min={1}
        value={params.marks_min ?? ""}
        onChange={(e) => onParamChange("marks_min", e.target.value ? Number(e.target.value) : undefined)}
        className="w-full text-sm px-2 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400"
        data-testid="filter-marks-min"
      />
      <span className="text-gray-400 text-xs">–</span>
      <input
        type="number"
        placeholder="Max marks"
        min={1}
        value={params.marks_max ?? ""}
        onChange={(e) => onParamChange("marks_max", e.target.value ? Number(e.target.value) : undefined)}
        className="w-full text-sm px-2 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400"
        data-testid="filter-marks-max"
      />
    </div>

    {/* Not used recently */}
    <label className="flex items-center gap-2 text-xs text-gray-600">
      <input
        type="checkbox"
        className="rounded text-indigo-600"
        data-testid="filter-not-used"
        onChange={(e) =>
          onParamChange("not_used_months" as keyof QuestionFilterParams, e.target.checked ? 12 : undefined)
        }
      />
      Not used in last 12 months
    </label>
  </div>
);

// ---------------------------------------------------------------------------
// Single question card in browser
// ---------------------------------------------------------------------------

interface BrowserQuestionCardProps {
  question: QuestionListItem;
  isOnPaper: boolean;
  onAdd: (questionId: number) => void;
}

const BrowserQuestionCard: React.FC<BrowserQuestionCardProps> = ({
  question,
  isOnPaper,
  onAdd,
}) => (
  <div
    className={`relative p-3 border-b border-gray-100 hover:bg-gray-50 transition-colors ${isOnPaper ? "opacity-60" : ""}`}
    data-testid={`browser-question-${question.id}`}
  >
    {/* Already on paper badge */}
    {isOnPaper && (
      <span
        className="absolute top-2 right-2 text-xs px-1.5 py-0.5 rounded-full bg-green-100 text-green-700 font-medium"
        data-testid="already-on-paper-badge"
      >
        On paper
      </span>
    )}

    {/* Question number + marks */}
    <div className="flex items-center gap-2 mb-1">
      {question.question_number && (
        <span className="text-xs font-mono text-gray-500">Q{question.question_number}</span>
      )}
      <span className="text-xs text-indigo-600 font-medium">{question.marks ?? 0}m</span>
      {question.question_type && (
        <span className="text-xs text-gray-400">{question.question_type}</span>
      )}
    </div>

    {/* Stem (truncated) */}
    <p className="text-xs text-gray-700 line-clamp-2 pr-6" data-testid="browser-question-stem">
      {question.question_stem ?? "No question text available"}
    </p>

    {/* Meta: board / year */}
    <div className="mt-1 flex items-center gap-2 text-xs text-gray-400">
      {question.exam_board && <span>{question.exam_board}</span>}
      {question.year && <span>{question.year}</span>}
      {question.subject && <span className="truncate">{question.subject}</span>}
    </div>

    {/* Add button */}
    {!isOnPaper && (
      <button
        type="button"
        onClick={() => onAdd(question.id)}
        className="mt-2 w-full text-xs font-medium px-2 py-1.5 rounded-md bg-indigo-600 text-white hover:bg-indigo-700 transition-colors"
        data-testid="add-to-paper-btn"
      >
        + Add to Paper
      </button>
    )}
  </div>
);

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const BuilderQuestionBrowser: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const addQuestion = useBuilderStore((s) => s.addQuestion);

  const [questions, setQuestions] = useState<QuestionListItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filterParams, setFilterParams] = useState<QuestionFilterParams>({
    page_size: 50,
  });

  const questionsOnPaper = useMemo(() => buildQuestionOnPaperSet(currentPaper), [currentPaper]);

  // Determine target section (first section of paper, or null)
  const targetSectionId = useMemo(() => {
    if (!currentPaper || currentPaper.sections.length === 0) return null;
    return [...currentPaper.sections].sort((a, b) => a.order_index - b.order_index)[0].id;
  }, [currentPaper]);

  const fetchQuestions = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const results = await questionsService.list(filterParams);
      setQuestions(results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load questions");
    } finally {
      setIsLoading(false);
    }
  }, [filterParams]);

  useEffect(() => {
    fetchQuestions();
  }, [fetchQuestions]);

  const handleParamChange = (key: keyof QuestionFilterParams, value: string | number | undefined) => {
    setFilterParams((prev) => ({ ...prev, [key]: value }));
  };

  const handleAdd = async (questionId: number) => {
    if (!currentPaper) {
      alert("No paper loaded. Create a paper first.");
      return;
    }
    if (!targetSectionId) {
      alert("No sections on paper. Add a section first.");
      return;
    }
    await addQuestion(targetSectionId, { question_id: questionId });
  };

  return (
    <div className="flex flex-col h-full" data-testid="builder-question-browser">
      <BrowserFilters params={filterParams} onParamChange={handleParamChange} />

      {/* Question list */}
      <div className="flex-1 overflow-y-auto">
        {isLoading && (
          <div className="flex items-center justify-center py-8 text-gray-400 text-sm" data-testid="browser-loading">
            Loading...
          </div>
        )}
        {error && (
          <div className="p-3 text-sm text-red-600" data-testid="browser-error">
            {error}
          </div>
        )}
        {!isLoading && !error && questions.length === 0 && (
          <div className="py-8 text-center text-gray-400 text-sm" data-testid="browser-empty">
            No questions match your filters.
          </div>
        )}
        {!isLoading && questions.map((q) => (
          <BrowserQuestionCard
            key={q.id}
            question={q}
            isOnPaper={questionsOnPaper.has(q.id)}
            onAdd={handleAdd}
          />
        ))}
      </div>

      {/* Count */}
      {!isLoading && questions.length > 0 && (
        <div className="px-3 py-2 text-xs text-gray-400 border-t border-gray-100">
          {questions.length} question{questions.length !== 1 ? "s" : ""}
        </div>
      )}
    </div>
  );
};

export default BuilderQuestionBrowser;
