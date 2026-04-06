/**
 * SectionHeader.tsx — Editable section header for the paper canvas.
 *
 * Displays the section title and per-section marks.
 * Title is inline-editable on click.
 */

import React, { useState, useRef, useEffect } from "react";

interface SectionHeaderProps {
  sectionId: number;
  title: string;
  marks: number;
  onRename: (sectionId: number, newTitle: string) => void;
  onDelete: (sectionId: number) => void;
  dragHandleProps?: Record<string, unknown>;
}

const SectionHeader: React.FC<SectionHeaderProps> = ({
  sectionId,
  title,
  marks,
  onRename,
  onDelete,
  dragHandleProps,
}) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState(title);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isEditing]);

  const handleCommit = () => {
    const trimmed = editValue.trim();
    if (trimmed && trimmed !== title) {
      onRename(sectionId, trimmed);
    } else {
      setEditValue(title);
    }
    setIsEditing(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") handleCommit();
    if (e.key === "Escape") {
      setEditValue(title);
      setIsEditing(false);
    }
  };

  return (
    <div
      className="group flex items-center gap-2 py-2 px-3 bg-indigo-600 text-white rounded-lg"
      data-testid={`section-header-${sectionId}`}
    >
      {/* Section drag handle */}
      <div
        {...(dragHandleProps ?? {})}
        className="cursor-grab active:cursor-grabbing text-indigo-300 hover:text-white"
        aria-label="Drag section to reorder"
      >
        <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
          <path d="M7 2a2 2 0 1 0 .001 4.001A2 2 0 0 0 7 2zm0 6a2 2 0 1 0 .001 4.001A2 2 0 0 0 7 8zm0 6a2 2 0 1 0 .001 4.001A2 2 0 0 0 7 14zm6-8a2 2 0 1 0-.001-4.001A2 2 0 0 0 13 6zm0 2a2 2 0 1 0 .001 4.001A2 2 0 0 0 13 8zm0 6a2 2 0 1 0 .001 4.001A2 2 0 0 0 13 14z" />
        </svg>
      </div>

      {/* Title (inline editable) */}
      {isEditing ? (
        <input
          ref={inputRef}
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={handleCommit}
          onKeyDown={handleKeyDown}
          className="flex-1 bg-indigo-700 text-white text-sm font-semibold rounded px-2 py-0.5 border border-indigo-400 focus:outline-none focus:border-white"
          data-testid="section-title-input"
        />
      ) : (
        <button
          type="button"
          className="flex-1 text-left text-sm font-semibold hover:text-indigo-200 transition-colors"
          onClick={() => setIsEditing(true)}
          data-testid="section-title"
        >
          {title}
        </button>
      )}

      {/* Section marks */}
      <span
        className="text-xs font-medium bg-indigo-700 rounded-full px-2 py-0.5"
        data-testid="section-marks"
      >
        {marks}m
      </span>

      {/* Delete section */}
      <button
        type="button"
        onClick={() => onDelete(sectionId)}
        className="opacity-0 group-hover:opacity-100 p-1 text-indigo-300 hover:text-white transition-all rounded"
        aria-label="Delete section"
        data-testid="delete-section-btn"
      >
        <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
          <path d="M3.72 3.72a.75.75 0 011.06 0L8 6.94l3.22-3.22a.75.75 0 111.06 1.06L9.06 8l3.22 3.22a.75.75 0 11-1.06 1.06L8 9.06l-3.22 3.22a.75.75 0 01-1.06-1.06L6.94 8 3.72 4.78a.75.75 0 010-1.06z" />
        </svg>
      </button>
    </div>
  );
};

export default SectionHeader;
