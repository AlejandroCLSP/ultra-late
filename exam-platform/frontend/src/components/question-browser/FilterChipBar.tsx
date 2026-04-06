/**
 * components/question-browser/FilterChipBar.tsx — Filter chips for question browser.
 *
 * Shows active filters as dismissible chips with a "Clear all" button.
 * Filter dropdowns are inline for quick access.
 */


import type { QuestionFilterParams } from "../../types/question";
import { FilterChip } from "../shared/FilterChip";
import {
  ExamBoard,
  QualificationLevel,
  QuestionType,
  Tier,
} from "../../types/enums";

interface FilterChipBarProps {
  filters: QuestionFilterParams;
  onChange: (filters: QuestionFilterParams) => void;
}

export function FilterChipBar({ filters, onChange }: FilterChipBarProps) {
  const update = (key: keyof QuestionFilterParams, value: unknown) => {
    onChange({ ...filters, [key]: value || undefined });
  };

  const remove = (key: keyof QuestionFilterParams) => {
    const { [key]: _, ...rest } = filters as Record<string, unknown>;
    onChange(rest as QuestionFilterParams);
  };

  const clearAll = () => {
    onChange({ page: 1, page_size: filters.page_size ?? 50 });
  };

  const activeCount = Object.entries(filters).filter(
    ([k, v]) => v !== undefined && v !== "" && k !== "page" && k !== "page_size"
  ).length;

  return (
    <div className="bg-white border-b border-gray-200 px-4 py-3">
      {/* Quick filter dropdowns */}
      <div className="flex flex-wrap gap-2 mb-2">
        <select
          value={filters.board ?? ""}
          onChange={(e) => update("board", e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1 focus:ring-2 focus:ring-blue-500"
          aria-label="Filter by board"
        >
          <option value="">Board</option>
          {Object.values(ExamBoard).map((b) => <option key={b} value={b}>{b}</option>)}
        </select>

        <select
          value={filters.qualification_level ?? ""}
          onChange={(e) => update("qualification_level", e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1 focus:ring-2 focus:ring-blue-500"
          aria-label="Filter by qualification level"
        >
          <option value="">Level</option>
          {Object.values(QualificationLevel).map((l) => (
            <option key={l} value={l}>{l.replace("_", " ")}</option>
          ))}
        </select>

        <select
          value={filters.question_type ?? ""}
          onChange={(e) => update("question_type", e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1 focus:ring-2 focus:ring-blue-500"
          aria-label="Filter by question type"
        >
          <option value="">Question Type</option>
          {Object.values(QuestionType).map((t) => <option key={t} value={t}>{t}</option>)}
        </select>

        <select
          value={filters.tier ?? ""}
          onChange={(e) => update("tier", e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1 focus:ring-2 focus:ring-blue-500"
          aria-label="Filter by tier"
        >
          <option value="">Tier</option>
          {Object.values(Tier).map((t) => <option key={t} value={t}>{t}</option>)}
        </select>

        <div className="flex items-center gap-1">
          <label className="text-xs text-gray-500">Marks:</label>
          <input
            type="number"
            value={filters.marks_min ?? ""}
            onChange={(e) => update("marks_min", e.target.value ? parseInt(e.target.value) : undefined)}
            placeholder="Min"
            min={0}
            className="w-14 text-sm border border-gray-300 rounded px-1 py-1 focus:ring-2 focus:ring-blue-500"
            aria-label="Minimum marks"
          />
          <span className="text-gray-400 text-xs">-</span>
          <input
            type="number"
            value={filters.marks_max ?? ""}
            onChange={(e) => update("marks_max", e.target.value ? parseInt(e.target.value) : undefined)}
            placeholder="Max"
            min={0}
            className="w-14 text-sm border border-gray-300 rounded px-1 py-1 focus:ring-2 focus:ring-blue-500"
            aria-label="Maximum marks"
          />
        </div>

        {/* Phase 12 — Not Used in Last N Months filter chip */}
        <select
          value={filters.not_used_months ?? ""}
          onChange={(e) => update("not_used_months", e.target.value ? parseInt(e.target.value) : undefined)}
          className="text-sm border border-gray-300 rounded px-2 py-1 focus:ring-2 focus:ring-blue-500"
          aria-label="Not used in last N months"
        >
          <option value="">Any usage</option>
          <option value="3">Not used: 3 months</option>
          <option value="6">Not used: 6 months</option>
          <option value="12">Not used: 1 year</option>
          <option value="24">Not used: 2 years</option>
        </select>

        {/* Boolean filters */}
        <label className="flex items-center gap-1 text-sm text-gray-600 cursor-pointer">
          <input
            type="checkbox"
            checked={filters.has_diagram === true}
            onChange={(e) => update("has_diagram", e.target.checked ? true : undefined)}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Has Diagram
        </label>
        <label className="flex items-center gap-1 text-sm text-gray-600 cursor-pointer">
          <input
            type="checkbox"
            checked={filters.has_equation === true}
            onChange={(e) => update("has_equation", e.target.checked ? true : undefined)}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Has Equation
        </label>
        <label className="flex items-center gap-1 text-sm text-gray-600 cursor-pointer">
          <input
            type="checkbox"
            checked={filters.has_mark_scheme === true}
            onChange={(e) => update("has_mark_scheme", e.target.checked ? true : undefined)}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Has Mark Scheme
        </label>
      </div>

      {/* Active filter chips */}
      {activeCount > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-2">
          {filters.board && (
            <FilterChip label="Board" value={filters.board} onRemove={() => remove("board")} />
          )}
          {filters.subject && (
            <FilterChip label="Subject" value={filters.subject} onRemove={() => remove("subject")} />
          )}
          {filters.qualification_level && (
            <FilterChip label="Level" value={filters.qualification_level} onRemove={() => remove("qualification_level")} />
          )}
          {filters.year && (
            <FilterChip label="Year" value={String(filters.year)} onRemove={() => remove("year")} />
          )}
          {filters.topic && (
            <FilterChip label="Topic" value={filters.topic} onRemove={() => remove("topic")} />
          )}
          {filters.question_type && (
            <FilterChip label="Type" value={filters.question_type} onRemove={() => remove("question_type")} />
          )}
          {filters.tier && (
            <FilterChip label="Tier" value={filters.tier} onRemove={() => remove("tier")} />
          )}
          {filters.marks_min !== undefined && (
            <FilterChip label="Min Marks" value={String(filters.marks_min)} onRemove={() => remove("marks_min")} />
          )}
          {filters.marks_max !== undefined && (
            <FilterChip label="Max Marks" value={String(filters.marks_max)} onRemove={() => remove("marks_max")} />
          )}
          {filters.has_diagram && (
            <FilterChip label="Has" value="Diagram" onRemove={() => remove("has_diagram")} />
          )}
          {filters.has_equation && (
            <FilterChip label="Has" value="Equation" onRemove={() => remove("has_equation")} />
          )}
          {filters.has_mark_scheme && (
            <FilterChip label="Has" value="Mark Scheme" onRemove={() => remove("has_mark_scheme")} />
          )}
          {filters.not_used_months && (
            <FilterChip
              label="Not used"
              value={filters.not_used_months >= 12
                ? `${Math.floor(filters.not_used_months / 12)}yr`
                : `${filters.not_used_months}mo`}
              onRemove={() => remove("not_used_months")}
            />
          )}
          <button
            onClick={clearAll}
            className="text-xs text-gray-500 hover:text-red-600 ml-1 underline"
          >
            Clear all
          </button>
        </div>
      )}
    </div>
  );
}
