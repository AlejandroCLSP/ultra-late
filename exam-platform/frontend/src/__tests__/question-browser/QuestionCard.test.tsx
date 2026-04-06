/**
 * T155 — Unit tests for question-browser/QuestionCard component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { QuestionCard } from "../../components/question-browser/QuestionCard";
import type { QuestionListItem } from "../../types/question";

function makeQuestion(overrides: Partial<QuestionListItem> = {}): QuestionListItem {
  return {
    id: 1,
    question_number: "1a",
    question_type: "Structured" as never,
    marks: 4,
    exam_board: "AQA" as never,
    subject: "Biology",
    year: 2023,
    session: "Summer" as never,
    tier: null,
    component: "Paper 1",
    qualification_level: "A_Level" as never,
    is_pre_reform: false,
    topic_tags: ["Cell Biology", "Osmosis"],
    spec_point_ids: [101],
    extraction_confidence: 0.9,
    review_status: "Pending" as never,
    is_flagged_for_review: false,
    mark_scheme_status: "Present" as never,
    has_diagram: false,
    has_equation: false,
    has_mark_scheme: true,
    thumbnail_url: null,
    question_stem: "Describe the process of osmosis.",
    is_favourite: false,
    usage_count: 0,
    last_used_at: null,
    ...overrides,
  };
}

describe("QuestionCard", () => {
  it("renders the marks badge", () => {
    render(<QuestionCard question={makeQuestion({ marks: 6 })} />);
    expect(screen.getByText("6 mk")).toBeInTheDocument();
  });

  it("renders question not found marks as ?", () => {
    render(<QuestionCard question={makeQuestion({ marks: null })} />);
    expect(screen.getByText("? mk")).toBeInTheDocument();
  });

  it("renders the exam board badge", () => {
    render(<QuestionCard question={makeQuestion({ exam_board: "OCR" as never })} />);
    expect(screen.getByText("OCR")).toBeInTheDocument();
  });

  it("renders the year", () => {
    render(<QuestionCard question={makeQuestion({ year: 2021 })} />);
    expect(screen.getByText("2021")).toBeInTheDocument();
  });

  it("renders the question stem preview", () => {
    render(<QuestionCard question={makeQuestion()} />);
    expect(screen.getByText("Describe the process of osmosis.")).toBeInTheDocument();
  });

  it("renders no preview placeholder when stem is null", () => {
    render(<QuestionCard question={makeQuestion({ question_stem: null })} />);
    expect(screen.getByText("No preview available")).toBeInTheDocument();
  });

  it("renders the type icon S for Structured", () => {
    render(<QuestionCard question={makeQuestion({ question_type: "Structured" as never })} />);
    expect(screen.getByText("S")).toBeInTheDocument();
  });

  it("renders the type icon M for MCQ", () => {
    render(<QuestionCard question={makeQuestion({ question_type: "MCQ" as never })} />);
    expect(screen.getByText("M")).toBeInTheDocument();
  });

  it("renders the type icon ? for unknown type", () => {
    render(<QuestionCard question={makeQuestion({ question_type: null })} />);
    expect(screen.getByText("?")).toBeInTheDocument();
  });

  it("renders topic tags (up to 2)", () => {
    render(<QuestionCard question={makeQuestion({ topic_tags: ["Genetics", "DNA", "Evolution"] })} />);
    expect(screen.getByText("Genetics")).toBeInTheDocument();
    expect(screen.getByText("DNA")).toBeInTheDocument();
    expect(screen.queryByText("Evolution")).not.toBeInTheDocument();
  });

  it("shows Diagram tag when has_diagram is true", () => {
    render(<QuestionCard question={makeQuestion({ has_diagram: true })} />);
    expect(screen.getByText("Diagram")).toBeInTheDocument();
  });

  it("shows Equation tag when has_equation is true", () => {
    render(<QuestionCard question={makeQuestion({ has_equation: true })} />);
    expect(screen.getByText("Equation")).toBeInTheDocument();
  });

  it("shows Mark Scheme tag when has_mark_scheme is true", () => {
    render(<QuestionCard question={makeQuestion({ has_mark_scheme: true })} />);
    expect(screen.getByText("Mark Scheme")).toBeInTheDocument();
  });

  it("hides diagram/equation/mark scheme tags when false", () => {
    render(
      <QuestionCard
        question={makeQuestion({ has_diagram: false, has_equation: false, has_mark_scheme: false })}
      />
    );
    expect(screen.queryByText("Diagram")).not.toBeInTheDocument();
    expect(screen.queryByText("Equation")).not.toBeInTheDocument();
    expect(screen.queryByText("Mark Scheme")).not.toBeInTheDocument();
  });

  it("shows Used badge when isAlreadyUsed is true", () => {
    render(<QuestionCard question={makeQuestion()} isAlreadyUsed />);
    expect(screen.getByText("Used")).toBeInTheDocument();
  });

  it("does not show Used badge by default", () => {
    render(<QuestionCard question={makeQuestion()} />);
    expect(screen.queryByText("Used")).not.toBeInTheDocument();
  });

  it("calls onToggleFavourite when star is clicked", () => {
    const onToggle = vi.fn();
    render(<QuestionCard question={makeQuestion({ id: 7 })} onToggleFavourite={onToggle} />);
    fireEvent.click(screen.getByLabelText("Add to favourites"));
    expect(onToggle).toHaveBeenCalledWith(7);
  });

  it("shows Remove from favourites label when is_favourite is true", () => {
    render(<QuestionCard question={makeQuestion({ is_favourite: true })} onToggleFavourite={vi.fn()} />);
    expect(screen.getByLabelText("Remove from favourites")).toBeInTheDocument();
  });

  it("opens expanded modal on card click", () => {
    render(<QuestionCard question={makeQuestion()} />);
    // Card is the role="button" element
    fireEvent.click(screen.getByRole("button", { name: /Question:/i }));
    // Modal should now be visible - check for modal title format
    expect(screen.getByText(/1a — 4 marks/)).toBeInTheDocument();
  });

  it("opens expanded modal on Enter key", () => {
    render(<QuestionCard question={makeQuestion()} />);
    fireEvent.keyDown(screen.getByRole("button", { name: /Question:/i }), { key: "Enter" });
    expect(screen.getByText(/1a — 4 marks/)).toBeInTheDocument();
  });
});
