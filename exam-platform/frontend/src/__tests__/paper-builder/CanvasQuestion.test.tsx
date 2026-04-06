/**
 * T187 — Unit tests for CanvasQuestion component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import CanvasQuestion from "../../components/paper-builder/CanvasQuestion";
import type { PaperQuestionResponse } from "../../types/paper_build";

function makePaperQuestion(overrides: Partial<PaperQuestionResponse> = {}): PaperQuestionResponse {
  return {
    id: 1,
    paper_section_id: 10,
    question_id: 100,
    order_index: 0,
    answer_space_override: null,
    tier_assignment: null,
    custom_marks: null,
    ...overrides,
  };
}

describe("CanvasQuestion", () => {
  it("renders the question number", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion()}
        questionNumber={3}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("question-number")).toHaveTextContent("3");
  });

  it("renders the question stem", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion()}
        questionNumber={1}
        questionStem="What is osmosis?"
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("question-stem")).toHaveTextContent("What is osmosis?");
  });

  it("renders default stem when not provided", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion()}
        questionNumber={1}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("question-stem")).toHaveTextContent("Question text unavailable");
  });

  it("renders marks badge using custom_marks when set", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion({ custom_marks: 8 })}
        questionNumber={1}
        marks={4}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("marks-badge")).toHaveTextContent("8m");
  });

  it("renders marks badge using marks prop when custom_marks is null", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion({ custom_marks: null })}
        questionNumber={1}
        marks={5}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("marks-badge")).toHaveTextContent("5m");
  });

  it("calls onRemove directly for non-group questions", () => {
    const onRemove = vi.fn();
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion({ id: 42 })}
        questionNumber={1}
        onRemove={onRemove}
      />
    );
    fireEvent.click(screen.getByTestId("remove-question-btn"));
    expect(onRemove).toHaveBeenCalledWith(42);
  });

  it("shows confirmation modal for multi-part group removal", () => {
    const onRemove = vi.fn();
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion()}
        questionNumber={1}
        isGroupMember
        groupSize={3}
        onRemove={onRemove}
      />
    );
    fireEvent.click(screen.getByTestId("remove-question-btn"));
    expect(screen.getByTestId("remove-group-modal")).toBeInTheDocument();
    expect(onRemove).not.toHaveBeenCalled();
  });

  it("calls onRemove after confirming group removal", () => {
    const onRemove = vi.fn();
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion({ id: 5 })}
        questionNumber={1}
        isGroupMember
        groupSize={2}
        onRemove={onRemove}
      />
    );
    fireEvent.click(screen.getByTestId("remove-question-btn"));
    fireEvent.click(screen.getByTestId("confirm-remove-group-btn"));
    expect(onRemove).toHaveBeenCalledWith(5);
  });

  it("renders drag handle", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion()}
        questionNumber={1}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("drag-handle")).toBeInTheDocument();
  });

  it("renders group lock icon for group members", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion()}
        questionNumber={1}
        isGroupMember
        groupSize={3}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByTestId("group-lock-icon")).toBeInTheDocument();
  });

  it("renders tier badge when tier_assignment is set", () => {
    render(
      <CanvasQuestion
        paperQuestion={makePaperQuestion({ tier_assignment: "Higher" })}
        questionNumber={1}
        onRemove={vi.fn()}
      />
    );
    expect(screen.getByText("Higher")).toBeInTheDocument();
  });
});
