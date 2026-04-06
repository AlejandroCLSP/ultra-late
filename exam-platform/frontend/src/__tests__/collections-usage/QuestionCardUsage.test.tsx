/**
 * Phase 12 — Unit tests for usage display in QuestionCard.
 */

import { render, screen } from "@testing-library/react";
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
    session: null,
    tier: null,
    component: null,
    qualification_level: null,
    is_pre_reform: false,
    topic_tags: [],
    spec_point_ids: [],
    extraction_confidence: 0.9,
    review_status: "AdminApproved" as never,
    is_flagged_for_review: false,
    mark_scheme_status: "Paired" as never,
    has_diagram: false,
    has_equation: false,
    has_mark_scheme: true,
    thumbnail_url: null,
    question_stem: "Describe osmosis.",
    is_favourite: false,
    usage_count: 0,
    last_used_at: null,
    ...overrides,
  };
}

describe("QuestionCard — usage display (Phase 12)", () => {
  it("does not show usage count badge when usage_count is 0", () => {
    render(
      <QuestionCard question={makeQuestion({ usage_count: 0 })} />
    );
    // The '0x' badge should not appear
    expect(screen.queryByText(/0x/)).not.toBeInTheDocument();
  });

  it("shows usage count badge when usage_count > 0", () => {
    render(
      <QuestionCard question={makeQuestion({ usage_count: 5 })} />
    );
    expect(screen.getByText("5x")).toBeInTheDocument();
  });

  it("shows 'last used' date when last_used_at is set", () => {
    const twoMonthsAgo = new Date(Date.now() - 60 * 24 * 60 * 60 * 1000).toISOString();
    render(
      <QuestionCard question={makeQuestion({ usage_count: 3, last_used_at: twoMonthsAgo })} />
    );
    // Should show some relative date text
    const lastUsed = screen.getByText(/last used/i);
    expect(lastUsed).toBeInTheDocument();
  });

  it("does not show last used when last_used_at is null", () => {
    render(
      <QuestionCard question={makeQuestion({ last_used_at: null, usage_count: 0 })} />
    );
    expect(screen.queryByText(/last used/i)).not.toBeInTheDocument();
  });

  it("shows 'Already seen by' indicator when student context is active", () => {
    render(
      <QuestionCard
        question={makeQuestion()}
        isAlreadyUsed={true}
        studentName="Alice Smith"
      />
    );
    expect(screen.getByText(/already seen by alice smith/i)).toBeInTheDocument();
  });

  it("shows 'Used' badge when isAlreadyUsed is true", () => {
    render(
      <QuestionCard question={makeQuestion()} isAlreadyUsed={true} />
    );
    expect(screen.getByText("Used")).toBeInTheDocument();
  });

  it("shows star icon for favourites", () => {
    const toggleFav = vi.fn();
    render(
      <QuestionCard
        question={makeQuestion({ is_favourite: true })}
        onToggleFavourite={toggleFav}
      />
    );
    const starBtn = screen.getByRole("button", { name: /remove from favourites/i });
    expect(starBtn).toBeInTheDocument();
  });

  it("usage_count title attribute shows usage count text", () => {
    render(
      <QuestionCard
        question={makeQuestion({ usage_count: 7, last_used_at: "2026-03-01T00:00:00Z" })}
      />
    );
    const badge = screen.getByText("7x");
    expect(badge).toHaveAttribute("title");
    expect(badge.getAttribute("title")).toMatch(/7 time/i);
  });
});
