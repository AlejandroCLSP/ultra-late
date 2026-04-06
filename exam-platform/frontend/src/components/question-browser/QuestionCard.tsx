/**
 * components/question-browser/QuestionCard.tsx — Question card in browser grid.
 *
 * Shows: question preview (stem truncated), marks badge, type icon,
 * year/board badge, spec point tags, star icon for favourites.
 * Click to expand (QuestionExpanded).
 */


import { useState } from "react";
import type { QuestionListItem } from "../../types/question";
import { Badge } from "../shared/Badge";
import { QuestionExpanded } from "./QuestionExpanded";

interface QuestionCardProps {
  question: QuestionListItem;
  isAlreadyUsed?: boolean;
  onToggleFavourite?: (id: number) => void;
  studentName?: string | null;
}

const typeIcons: Record<string, string> = {
  MCQ: "M",
  Structured: "S",
  ExtendedWriting: "E",
  DiagramBased: "D",
  Calculation: "C",
  DataResponse: "R",
};

const typeColors: Record<string, "blue" | "green" | "purple" | "yellow" | "red" | "gray"> = {
  MCQ: "blue",
  Structured: "green",
  ExtendedWriting: "purple",
  DiagramBased: "yellow",
  Calculation: "red",
  DataResponse: "gray",
};

/** Format a date string to "N months ago" / "N days ago" etc. */
function formatRelativeDate(dateStr: string | null): string | null {
  if (!dateStr) return null;
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  if (diffDays < 1) return "today";
  if (diffDays < 30) return `${diffDays}d ago`;
  const months = Math.floor(diffDays / 30);
  if (months < 12) return `${months}mo ago`;
  return `${Math.floor(months / 12)}yr ago`;
}

export function QuestionCard({ question, isAlreadyUsed = false, onToggleFavourite, studentName }: QuestionCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const typeColor = typeColors[question.question_type ?? ""] ?? "gray";
  const typeIcon = typeIcons[question.question_type ?? ""] ?? "?";

  return (
    <>
      <div
        className={[
          "bg-white border border-gray-200 rounded-lg p-4 cursor-pointer",
          "hover:border-blue-300 hover:shadow-sm transition-all duration-150",
          isAlreadyUsed ? "opacity-60" : "",
        ].join(" ")}
        onClick={() => setIsExpanded(true)}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && setIsExpanded(true)}
        aria-label={`Question: ${question.question_stem?.slice(0, 80) ?? "Unknown"}`}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-2 mb-2">
          <div className="flex items-center gap-1.5 flex-wrap">
            {/* Type badge */}
            <Badge color={typeColor} className="font-mono">
              {typeIcon}
            </Badge>
            {/* Marks */}
            <Badge color="gray" className="font-semibold">
              {question.marks ?? "?"} mk
            </Badge>
            {/* Board & Year */}
            {question.exam_board && (
              <Badge color="indigo">{question.exam_board}</Badge>
            )}
            {question.year && (
              <span className="text-xs text-gray-500">{question.year}</span>
            )}
            {isAlreadyUsed && (
              <Badge color="yellow">Used</Badge>
            )}
            {/* Phase 12 — usage count badge (subtle, shown on hover) */}
            {question.usage_count > 0 && (
              <span
                className="text-xs text-gray-400 bg-gray-50 px-1.5 py-0.5 rounded border border-gray-100"
                title={`Used ${question.usage_count} time${question.usage_count !== 1 ? "s" : ""}${question.last_used_at ? ` — last: ${new Date(question.last_used_at).toLocaleDateString()}` : ""}`}
              >
                {question.usage_count}x
              </span>
            )}
          </div>

          {/* Star button */}
          <button
            className={[
              "flex-shrink-0 p-1 rounded transition-colors",
              question.is_favourite
                ? "text-yellow-500 hover:text-yellow-600"
                : "text-gray-300 hover:text-yellow-400",
            ].join(" ")}
            onClick={(e) => {
              e.stopPropagation();
              onToggleFavourite?.(question.id);
            }}
            aria-label={question.is_favourite ? "Remove from favourites" : "Add to favourites"}
          >
            <svg className="h-4 w-4" fill={question.is_favourite ? "currentColor" : "none"} viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
            </svg>
          </button>
        </div>

        {/* Question stem preview */}
        <p className="text-sm text-gray-700 line-clamp-3 mb-2">
          {question.question_stem ?? <span className="text-gray-400 italic">No preview available</span>}
        </p>

        {/* Tags row */}
        <div className="flex flex-wrap gap-1 mt-1">
          {question.has_diagram && <span className="text-xs text-gray-500 bg-gray-100 px-1.5 py-0.5 rounded">Diagram</span>}
          {question.has_equation && <span className="text-xs text-gray-500 bg-gray-100 px-1.5 py-0.5 rounded">Equation</span>}
          {question.has_mark_scheme && <span className="text-xs text-green-700 bg-green-50 px-1.5 py-0.5 rounded">Mark Scheme</span>}
          {question.topic_tags?.slice(0, 2).map((tag) => (
            <span key={tag} className="text-xs text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">{tag}</span>
          ))}
          {/* Phase 12 — last used date (shown when hovered via title attribute above) */}
          {question.last_used_at && (
            <span className="text-xs text-gray-400 ml-auto" title="Last used in a built paper">
              Last used: {formatRelativeDate(question.last_used_at)}
            </span>
          )}
          {/* Student context indicator */}
          {studentName && isAlreadyUsed && (
            <span className="text-xs text-amber-600 bg-amber-50 px-1.5 py-0.5 rounded">
              Already seen by {studentName}
            </span>
          )}
        </div>
      </div>

      {/* Expanded modal */}
      {isExpanded && (
        <QuestionExpanded
          question={question}
          onClose={() => setIsExpanded(false)}
          onToggleFavourite={onToggleFavourite}
        />
      )}
    </>
  );
}
