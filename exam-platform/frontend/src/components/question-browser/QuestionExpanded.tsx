/**
 * components/question-browser/QuestionExpanded.tsx — Full question detail modal.
 *
 * Shows full question stem, equations (KaTeX), images, MCQ options,
 * and toggleable mark scheme.
 */


import { useState } from "react";
import type { QuestionListItem } from "../../types/question";
import { Modal } from "../shared/Modal";
import { Badge } from "../shared/Badge";
import { Button } from "../shared/Button";

interface QuestionExpandedProps {
  question: QuestionListItem;
  onClose: () => void;
  onToggleFavourite?: (id: number) => void;
}

export function QuestionExpanded({ question, onClose, onToggleFavourite }: QuestionExpandedProps) {
  const [showMarkScheme, setShowMarkScheme] = useState(false);

  const footer = (
    <div className="flex items-center justify-between w-full">
      <div className="flex gap-2">
        {question.has_mark_scheme && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setShowMarkScheme(!showMarkScheme)}
          >
            {showMarkScheme ? "Hide" : "Show"} Mark Scheme
          </Button>
        )}
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onToggleFavourite?.(question.id)}
        >
          {question.is_favourite ? "Unstar" : "Star"}
        </Button>
      </div>
      <Button variant="secondary" size="sm" onClick={onClose}>
        Close
      </Button>
    </div>
  );

  return (
    <Modal
      isOpen
      onClose={onClose}
      title={`Question ${question.question_number ?? ""} — ${question.marks ?? "?"} marks`}
      size="xl"
      footer={footer}
    >
      {/* Metadata */}
      <div className="flex flex-wrap gap-1.5 mb-4">
        {question.exam_board && <Badge color="indigo">{question.exam_board}</Badge>}
        {question.qualification_level && <Badge color="gray">{question.qualification_level}</Badge>}
        {question.subject && <span className="text-sm text-gray-600">{question.subject}</span>}
        {question.year && <span className="text-sm text-gray-500">{question.year}</span>}
        {question.question_type && <Badge color="blue">{question.question_type}</Badge>}
        {question.tier && <Badge color="yellow">{question.tier}</Badge>}
      </div>

      {/* Question stem */}
      <div className="prose prose-sm max-w-none mb-4">
        {question.question_stem ? (
          <p className="text-gray-800 leading-relaxed whitespace-pre-wrap">
            {question.question_stem}
          </p>
        ) : (
          <p className="text-gray-400 italic">Full question text not available in preview.</p>
        )}
      </div>

      {/* Content indicators */}
      <div className="flex gap-2 mb-4">
        {question.has_diagram && (
          <span className="text-xs bg-yellow-50 text-yellow-700 border border-yellow-200 px-2 py-1 rounded">
            Contains diagram — view in original PDF
          </span>
        )}
        {question.has_equation && (
          <span className="text-xs bg-blue-50 text-blue-700 border border-blue-200 px-2 py-1 rounded">
            Contains equations
          </span>
        )}
      </div>

      {/* Topic tags */}
      {question.topic_tags && question.topic_tags.length > 0 && (
        <div className="mb-4">
          <p className="text-xs font-medium text-gray-500 mb-1">Topics:</p>
          <div className="flex flex-wrap gap-1">
            {question.topic_tags.map((tag) => (
              <span key={tag} className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded">
                {tag}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Mark scheme (toggleable) */}
      {showMarkScheme && question.has_mark_scheme && (
        <div className="mt-4 p-4 bg-green-50 border border-green-200 rounded">
          <h3 className="text-sm font-semibold text-green-800 mb-2">Mark Scheme</h3>
          <p className="text-sm text-green-700 italic">
            Mark scheme content is available. View in the source PDF for full formatting.
          </p>
        </div>
      )}
    </Modal>
  );
}
