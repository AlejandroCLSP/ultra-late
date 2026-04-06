/**
 * components/setup/SubjectSelector.tsx — Board/subject/level checkbox selector.
 *
 * Used in the setup wizard (Step 2) and the admin crawl dashboard.
 */

import React from "react";
import type { SubjectSelection } from "../../store/setupStore";

interface SubjectSelectorProps {
  selectedSubjects: SubjectSelection[];
  onChange: (subjects: SubjectSelection[]) => void;
}

// Pre-defined board/subject/level combinations
export const SUBJECT_OPTIONS: { board: string; subject: string; level: string }[] = [
  { board: "aqa", subject: "mathematics", level: "gcse" },
  { board: "aqa", subject: "mathematics", level: "a-level" },
  { board: "ocr", subject: "computer-science", level: "gcse" },
  { board: "ocr", subject: "computer-science", level: "a-level" },
  { board: "ocr", subject: "economics", level: "gcse" },
  { board: "ocr", subject: "economics", level: "a-level" },
];

// Group options by board
const BOARDS: Record<string, Record<string, string[]>> = {
  AQA: {
    Mathematics: ["GCSE", "A-Level"],
  },
  OCR: {
    "Computer Science": ["GCSE", "A-Level"],
    Economics: ["GCSE", "A-Level"],
  },
};

function optionKey(board: string, subject: string, level: string) {
  return `${board.toLowerCase()}-${subject.toLowerCase().replace(/\s+/g, "-")}-${level.toLowerCase().replace(/\s+/g, "-")}`;
}

function toSelection(board: string, subject: string, level: string): SubjectSelection {
  return {
    board: board.toLowerCase(),
    subject: subject.toLowerCase().replace(/\s+/g, "-"),
    level: level.toLowerCase().replace(/\s+/g, "-"),
  };
}

function isSelected(selected: SubjectSelection[], board: string, subject: string, level: string) {
  const key = toSelection(board, subject, level);
  return selected.some(
    (s) => s.board === key.board && s.subject === key.subject && s.level === key.level
  );
}

export function SubjectSelector({ selectedSubjects, onChange }: SubjectSelectorProps) {
  const allOptions = Object.entries(BOARDS).flatMap(([board, subjects]) =>
    Object.entries(subjects).flatMap(([subject, levels]) =>
      levels.map((level) => ({ board, subject, level }))
    )
  );

  const allSelected = allOptions.every(({ board, subject, level }) =>
    isSelected(selectedSubjects, board, subject, level)
  );

  const handleSelectAll = () => {
    if (allSelected) {
      onChange([]);
    } else {
      onChange(allOptions.map(({ board, subject, level }) => toSelection(board, subject, level)));
    }
  };

  const handleToggle = (board: string, subject: string, level: string) => {
    const sel = toSelection(board, subject, level);
    const exists = isSelected(selectedSubjects, board, subject, level);
    if (exists) {
      onChange(
        selectedSubjects.filter(
          (s) => !(s.board === sel.board && s.subject === sel.subject && s.level === sel.level)
        )
      );
    } else {
      onChange([...selectedSubjects, sel]);
    }
  };

  return (
    <div className="space-y-4">
      {/* Select All toggle */}
      <label className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg cursor-pointer border border-gray-200 hover:bg-gray-100">
        <input
          type="checkbox"
          checked={allSelected}
          onChange={handleSelectAll}
          className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          id="select-all"
        />
        <span className="text-sm font-medium text-gray-700">Select All</span>
      </label>

      {/* Board groups */}
      {Object.entries(BOARDS).map(([board, subjects]) => (
        <div key={board} className="border border-gray-200 rounded-lg overflow-hidden">
          <div className="bg-gray-100 px-4 py-2 border-b border-gray-200">
            <span className="text-sm font-semibold text-gray-700">{board}</span>
          </div>
          <div className="divide-y divide-gray-100">
            {Object.entries(subjects).map(([subject, levels]) => (
              <div key={subject} className="px-4 py-3">
                <div className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                  {subject}
                </div>
                <div className="flex flex-wrap gap-4">
                  {levels.map((level) => {
                    const id = optionKey(board, subject, level);
                    const checked = isSelected(selectedSubjects, board, subject, level);
                    return (
                      <label
                        key={id}
                        htmlFor={id}
                        className="flex items-center gap-2 cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          id={id}
                          checked={checked}
                          onChange={() => handleToggle(board, subject, level)}
                          className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                        />
                        <span className="text-sm text-gray-700">{level}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
