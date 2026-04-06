/**
 * AnswerSpace.tsx — Answer space rendering component.
 *
 * Renders the appropriate answer space for a question type based on
 * the constants from backend/app/constants/answer_space.py:
 *   - Structured:       6 ruled lines per mark
 *   - ExtendedWriting:  proportional (full page for >= 8 marks)
 *   - MCQ:              no answer lines
 *   - Calculation:      boxed grid area
 *   - DiagramBased:     half-page annotation area
 *
 * User can override via the right-click settings panel.
 */

import React from "react";
import type { AnswerSpaceConfig } from "../../types/paper_build";

// Mirror of backend/app/constants/answer_space.py
const LINES_PER_MARK_STRUCTURED = 6;
const EXTENDED_WRITING_FULL_PAGE_THRESHOLD = 8;

interface AnswerSpaceProps {
  questionType: string;
  marks: number;
  override?: AnswerSpaceConfig | null;
}

function computeDefaultConfig(
  questionType: string,
  marks: number
): AnswerSpaceConfig {
  switch (questionType.toLowerCase()) {
    case "mcq":
      return { type: "none" };
    case "calculation":
      return { type: "boxed_grid" };
    case "diagrambased":
      return { type: "half_page" };
    case "extendedwriting":
      if (marks >= EXTENDED_WRITING_FULL_PAGE_THRESHOLD) {
        return { type: "full_page" };
      }
      return { type: "ruled_lines", lines: marks * LINES_PER_MARK_STRUCTURED };
    case "structured":
    default:
      return { type: "ruled_lines", lines: marks * LINES_PER_MARK_STRUCTURED };
  }
}

const AnswerSpace: React.FC<AnswerSpaceProps> = ({
  questionType,
  marks,
  override,
}) => {
  const config = override ?? computeDefaultConfig(questionType, marks);

  if (config.type === "none") {
    return null;
  }

  if (config.type === "ruled_lines") {
    const lineCount = config.lines ?? marks * LINES_PER_MARK_STRUCTURED;
    return (
      <div
        className="mt-2 space-y-1"
        data-testid="answer-space-ruled"
        aria-label={`${lineCount} answer lines`}
      >
        {Array.from({ length: lineCount }).map((_, i) => (
          <div
            key={i}
            className="border-b border-gray-300"
            style={{ height: "1.5rem" }}
          />
        ))}
      </div>
    );
  }

  if (config.type === "boxed_grid") {
    return (
      <div
        className="mt-2 border-2 border-gray-400 bg-gray-50"
        style={{ height: "8rem" }}
        data-testid="answer-space-boxed-grid"
        aria-label="Calculation working area"
      />
    );
  }

  if (config.type === "half_page") {
    return (
      <div
        className="mt-2 border-2 border-dashed border-gray-300 bg-gray-50"
        style={{ height: "12rem" }}
        data-testid="answer-space-half-page"
        aria-label="Diagram annotation area"
      />
    );
  }

  if (config.type === "full_page") {
    return (
      <div
        className="mt-2 border-2 border-dashed border-gray-300 bg-gray-50"
        style={{ height: "24rem" }}
        data-testid="answer-space-full-page"
        aria-label="Extended writing space"
      />
    );
  }

  return null;
};

export default AnswerSpace;
