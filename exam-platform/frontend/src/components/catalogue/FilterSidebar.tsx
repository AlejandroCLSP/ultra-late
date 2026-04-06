/**
 * components/catalogue/FilterSidebar.tsx — Catalogue filter sidebar.
 */


import type { CatalogueFilterParams } from "../../types/resource";
import { ExamBoard, QualificationLevel, DocumentType, Tier, Session } from "../../types/enums";

interface FilterSidebarProps {
  filters: CatalogueFilterParams;
  onChange: (filters: CatalogueFilterParams) => void;
  resultCount: number;
}

export function FilterSidebar({ filters, onChange, resultCount }: FilterSidebarProps) {
  const update = (key: keyof CatalogueFilterParams, value: string | number | undefined) => {
    onChange({ ...filters, [key]: value || undefined, page: 1 });
  };

  return (
    <aside className="w-64 flex-shrink-0 bg-white border-r border-gray-200 p-4">
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-semibold text-gray-900">Filters</h2>
        <span className="text-sm text-gray-500">{resultCount} results</span>
      </div>

      {/* Board */}
      <div className="mb-4">
        <label htmlFor="filter-board" className="block text-sm font-medium text-gray-700 mb-1">Exam Board</label>
        <select
          id="filter-board"
          value={filters.board ?? ""}
          onChange={(e) => update("board", e.target.value)}
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All boards</option>
          {Object.values(ExamBoard).map((b) => (
            <option key={b} value={b}>{b}</option>
          ))}
        </select>
      </div>

      {/* Subject */}
      <div className="mb-4">
        <label htmlFor="filter-subject" className="block text-sm font-medium text-gray-700 mb-1">Subject</label>
        <input
          id="filter-subject"
          type="text"
          value={filters.subject ?? ""}
          onChange={(e) => update("subject", e.target.value)}
          placeholder="e.g. Biology"
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        />
      </div>

      {/* Qualification Level */}
      <div className="mb-4">
        <label htmlFor="filter-level" className="block text-sm font-medium text-gray-700 mb-1">Level</label>
        <select
          id="filter-level"
          value={filters.qualification_level ?? ""}
          onChange={(e) => update("qualification_level", e.target.value)}
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All levels</option>
          {Object.values(QualificationLevel).map((l) => (
            <option key={l} value={l}>{l.replace("_", " ")}</option>
          ))}
        </select>
      </div>

      {/* Year */}
      <div className="mb-4">
        <label htmlFor="filter-year" className="block text-sm font-medium text-gray-700 mb-1">Year</label>
        <input
          id="filter-year"
          type="number"
          value={filters.year ?? ""}
          onChange={(e) => update("year", e.target.value ? parseInt(e.target.value) : undefined)}
          placeholder="e.g. 2023"
          min={2000}
          max={2026}
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        />
      </div>

      {/* Document Type */}
      <div className="mb-4">
        <label htmlFor="filter-doctype" className="block text-sm font-medium text-gray-700 mb-1">Document Type</label>
        <select
          id="filter-doctype"
          value={filters.document_type ?? ""}
          onChange={(e) => update("document_type", e.target.value)}
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All types</option>
          {Object.values(DocumentType).map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
      </div>

      {/* Tier */}
      <div className="mb-4">
        <label htmlFor="filter-tier" className="block text-sm font-medium text-gray-700 mb-1">Tier</label>
        <select
          id="filter-tier"
          value={filters.tier ?? ""}
          onChange={(e) => update("tier", e.target.value)}
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All tiers</option>
          {Object.values(Tier).map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </div>

      {/* Session */}
      <div className="mb-4">
        <label htmlFor="filter-session" className="block text-sm font-medium text-gray-700 mb-1">Session</label>
        <select
          id="filter-session"
          value={filters.session ?? ""}
          onChange={(e) => update("session", e.target.value)}
          className="w-full border border-gray-300 rounded text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All sessions</option>
          {Object.values(Session).map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {/* Clear filters */}
      <button
        onClick={() => onChange({ page: 1, page_size: 50 })}
        className="w-full mt-2 text-sm text-blue-600 hover:underline text-center"
      >
        Clear all filters
      </button>
    </aside>
  );
}
