/**
 * CanvasQuestion.tsx — A single question row on the paper canvas.
 *
 * Displays:
 * - Drag handle (for drag-and-drop reordering)
 * - Auto-assigned question number
 * - Question stem (truncated)
 * - Marks badge (right-aligned)
 * - Delete button with confirmation for multi-part groups
 * - Group lock icon if question is part of a group
 */

import React, { useState } from "react";
import type { PaperQuestionResponse } from "../../types/paper_build";
import AnswerSpace from "./AnswerSpace";
import { GroupLockIcon, RemoveGroupModal } from "./GroupIntegrityHandler";

interface CanvasQuestionProps {
  paperQuestion: PaperQuestionResponse;
  questionNumber: number;
  questionStem?: string;
  questionType?: string;
  marks?: number;
  isGroupMember?: boolean;
  groupSize?: number;
  onRemove: (paperQuestionId: number) => void;
  dragHandleProps?: Record<string, unknown>;
}

const CanvasQuestion: React.FC<CanvasQuestionProps> = ({
  paperQuestion,
  questionNumber,
  questionStem = "Question text unavailable",
  questionType = "Structured",
  marks = 0,
  isGroupMember = false,
  groupSize = 1,
  onRemove,
  dragHandleProps,
}) => {
  const [showRemoveModal, setShowRemoveModal] = useState(false);

  const handleDeleteClick = () => {
    if (isGroupMember && groupSize > 1) {
      setShowRemoveModal(true);
    } else {
      onRemove(paperQuestion.id);
    }
  };

  const effectiveMarks = paperQuestion.custom_marks ?? marks;

  return (
    <>
      <div
        className="group flex items-start gap-3 p-3 bg-white border border-gray-200 rounded-lg hover:border-indigo-300 hover:shadow-sm transition-all"
        data-testid={`canvas-question-${paperQuestion.id}`}
      >
        {/* Drag handle */}
        <div
          {...(dragHandleProps ?? {})}
          className="flex-shrink-0 mt-0.5 cursor-grab text-gray-400 hover:text-gray-600 active:cursor-grabbing"
          aria-label="Drag to reorder"
          data-testid="drag-handle"
        >
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path d="M7 2a2 2 0 1 0 .001 4.001A2 2 0 0 0 7 2zm0 6a2 2 0 1 0 .001 4.001A2 2 0 0 0 7 8zm0 6a2 2 0 1 0 .001 4.001A2 2 0 0 0 7 14zm6-8a2 2 0 1 0-.001-4.001A2 2 0 0 0 13 6zm0 2a2 2 0 1 0 .001 4.001A2 2 0 0 0 13 8zm0 6a2 2 0 1 0 .001 4.001A2 2 0 0 0 13 14z" />
          </svg>
        </div>

        {/* Question number */}
        <div
          className="flex-shrink-0 w-8 h-8 flex items-center justify-center rounded-full bg-indigo-100 text-indigo-800 text-sm font-bold"
          data-testid="question-number"
        >
          {questionNumber}
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <p
            className="text-sm text-gray-800 line-clamp-2"
            data-testid="question-stem"
          >
            {questionStem}
          </p>
          {isGroupMember && (
            <div className="mt-1 flex items-center gap-1.5">
              <GroupLockIcon />
              <span className="text-xs text-gray-500">Part of multi-part group</span>
            </div>
          )}
          {/* Answer space (print-only visible in preview) */}
          <div className="hidden print:block">
            <AnswerSpace
              questionType={questionType}
              marks={effectiveMarks}
              override={
                paperQuestion.answer_space_override as Parameters<
                  typeof AnswerSpace
                >[0]["override"]
              }
            />
          </div>
        </div>

        {/* Marks badge + delete */}
        <div className="flex-shrink-0 flex items-center gap-2">
          {/* Tier badge */}
          {paperQuestion.tier_assignment && (
            <span className="text-xs px-2 py-0.5 rounded-full bg-purple-100 text-purple-700 font-medium">
              {paperQuestion.tier_assignment}
            </span>
          )}
          <span
            className="text-sm font-semibold text-gray-700 bg-gray-100 rounded-full px-2.5 py-0.5"
            data-testid="marks-badge"
          >
            {effectiveMarks}m
          </span>
          <button
            type="button"
            onClick={handleDeleteClick}
            className="opacity-0 group-hover:opacity-100 p-1 text-gray-400 hover:text-red-500 transition-all rounded"
            aria-label="Remove question"
            data-testid="remove-question-btn"
          >
            <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
              <path d="M5.5 5.5A.5.5 0 016 6v6a.5.5 0 01-1 0V6a.5.5 0 01.5-.5zm2.5 0a.5.5 0 01.5.5v6a.5.5 0 01-1 0V6a.5.5 0 01.5-.5zm3 .5a.5.5 0 00-1 0v6a.5.5 0 001 0V6z" />
              <path
                fillRule="evenodd"
                d="M14.5 3a1 1 0 01-1 1H13v9a2 2 0 01-2 2H5a2 2 0 01-2-2V4h-.5a1 1 0 01-1-1V2a1 1 0 011-1H6a1 1 0 011-1h2a1 1 0 011 1h3.5a1 1 0 011 1v1zM4.118 4L4 4.059V13a1 1 0 001 1h6a1 1 0 001-1V4.059L11.882 4H4.118zM2.5 3V2h11v1h-11z"
                clipRule="evenodd"
              />
            </svg>
          </button>
        </div>
      </div>

      {/* Group removal confirmation modal */}
      {showRemoveModal && (
        <RemoveGroupModal
          groupSize={groupSize}
          onConfirm={() => {
            setShowRemoveModal(false);
            onRemove(paperQuestion.id);
          }}
          onCancel={() => setShowRemoveModal(false)}
        />
      )}
    </>
  );
};

export default CanvasQuestion;
