/**
 * SectionManager.tsx — Section management UI for the paper canvas.
 *
 * Provides:
 * - "Add Section" button with auto-naming (Section A, Section B, ...)
 * - Per-section: name (editable), instructions, marks (auto-calculated)
 * - Section reordering via drag
 * - Question numbering sequential across all sections
 */

import React from "react";
import { useBuilderStore } from "../../store/builderStore";

interface SectionManagerProps {
  onAddSection: () => void;
}

const SECTION_NAMES = [
  "Section A",
  "Section B",
  "Section C",
  "Section D",
  "Section E",
  "Section F",
];

function getNextSectionName(existingTitles: string[]): string {
  for (const name of SECTION_NAMES) {
    if (!existingTitles.includes(name)) {
      return name;
    }
  }
  return `Section ${existingTitles.length + 1}`;
}

const SectionManager: React.FC<SectionManagerProps> = ({ onAddSection }) => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const addSection = useBuilderStore((s) => s.addSection);

  const handleAddSection = async () => {
    const existingTitles =
      currentPaper?.sections.map((s) => s.title) ?? [];
    const name = getNextSectionName(existingTitles);
    await addSection({ title: name });
    onAddSection?.();
  };

  return (
    <button
      type="button"
      onClick={handleAddSection}
      className="w-full flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium text-indigo-700 bg-indigo-50 border border-dashed border-indigo-300 rounded-lg hover:bg-indigo-100 hover:border-indigo-400 transition-colors"
      data-testid="add-section-btn"
    >
      <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
        <path d="M8 4a.5.5 0 01.5.5v3h3a.5.5 0 010 1h-3v3a.5.5 0 01-1 0v-3h-3a.5.5 0 010-1h3v-3A.5.5 0 018 4z" />
      </svg>
      Add Section
    </button>
  );
};

export default SectionManager;
export { getNextSectionName };
