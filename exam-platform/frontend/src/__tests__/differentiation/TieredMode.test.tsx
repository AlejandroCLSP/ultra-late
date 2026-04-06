/**
 * TieredMode.test.tsx — Unit tests for TieredMode component.
 *
 * Tests:
 *   - Toggle activates/deactivates tiered mode
 *   - Colour overlay: tier colours are applied per question
 *   - Marks breakdown: Foundation and Higher totals computed correctly
 *   - TierBadge: renders three options (Foundation, Shared, Higher)
 *   - TierBadge: clicking an option calls onChange
 *   - computeTierBreakdown: correct maths for mixed tier assignments
 *   - TieredModePanel: shows export note when active
 *   - TieredModePanel: empty paper renders without error
 */

import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";

import {
  TierBadge,
  TieredModePanel,
  computeTierBreakdown,
  TIER_COLORS,
  TIER_BG_COLORS,
  TIER_BORDER_COLORS,
  type TierAssignment,
} from "../../components/paper-builder/TieredMode";
import type { PaperBuildResponse } from "../../types/paper_build";

// ---------------------------------------------------------------------------
// Test helpers
// ---------------------------------------------------------------------------

function makePaperQuestion(
  id: number,
  tier: TierAssignment | null = "Shared",
  marks = 4
) {
  return {
    id,
    paper_section_id: 1,
    question_id: id,
    order_index: id - 1,
    tier_assignment: tier,
    custom_marks: null as number | null,
  };
}

function makeSection(
  id: number,
  questions: ReturnType<typeof makePaperQuestion>[]
) {
  return {
    id,
    paper_build_id: 1,
    title: `Section ${id}`,
    instructions: null,
    question_type_descriptor: null,
    order_index: id - 1,
    marks: questions.reduce((s, q) => s + (q.custom_marks ?? 4), 0),
    questions,
  };
}

function makePaper(overrides: Partial<PaperBuildResponse> = {}): PaperBuildResponse {
  return {
    id: 1,
    title: "Test Paper",
    subject: "Mathematics",
    board_attribution: "AQA",
    qualification_level: "GCSE",
    tier: null,
    tiered_mode: false,
    date: "2026-06-01",
    duration_minutes: 90,
    instructions: "Answer all questions.",
    total_marks: 20,
    status: "Draft",
    watermark_text: null,
    cover_page_config: null,
    reference_supplement_id: null,
    created_by: 1,
    current_version_id: null,
    created_at: null,
    updated_at: null,
    sections: [],
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Tests: computeTierBreakdown
// ---------------------------------------------------------------------------

describe("computeTierBreakdown", () => {
  const getMarks = (pq: { custom_marks: number | null; question_id: number }) =>
    pq.custom_marks ?? 4;

  it("returns zeros for empty paper", () => {
    const result = computeTierBreakdown([], getMarks);
    expect(result.foundation).toBe(0);
    expect(result.higher).toBe(0);
    expect(result.shared).toBe(0);
    expect(result.foundationTotal).toBe(0);
    expect(result.higherTotal).toBe(0);
  });

  it("correctly counts Foundation, Higher, Shared questions", () => {
    const section = makeSection(1, [
      makePaperQuestion(1, "Foundation"),
      makePaperQuestion(2, "Higher"),
      makePaperQuestion(3, "Shared"),
    ]);
    const result = computeTierBreakdown([section], getMarks);
    expect(result.foundation).toBe(1);
    expect(result.higher).toBe(1);
    expect(result.shared).toBe(1);
  });

  it("adds shared marks to both Foundation and Higher totals", () => {
    const section = makeSection(1, [
      makePaperQuestion(1, "Foundation"),  // 4 marks
      makePaperQuestion(2, "Shared"),      // 4 marks
      makePaperQuestion(3, "Higher"),      // 4 marks
    ]);
    const result = computeTierBreakdown([section], getMarks);
    expect(result.foundationTotal).toBe(8);  // Foundation(4) + Shared(4)
    expect(result.higherTotal).toBe(8);      // Higher(4) + Shared(4)
  });

  it("handles questions with null tier_assignment as Shared", () => {
    const section = makeSection(1, [
      makePaperQuestion(1, null),
    ]);
    const result = computeTierBreakdown([section], getMarks);
    expect(result.shared).toBe(1);
    expect(result.foundationTotal).toBe(4);
    expect(result.higherTotal).toBe(4);
  });

  it("accumulates marks across multiple sections", () => {
    const section1 = makeSection(1, [makePaperQuestion(1, "Foundation")]);
    const section2 = makeSection(2, [makePaperQuestion(2, "Foundation")]);
    const result = computeTierBreakdown([section1, section2], getMarks);
    expect(result.foundation).toBe(2);
    expect(result.foundationTotal).toBe(8);
  });

  it("uses getQuestionMarks callback for marks lookup", () => {
    const pq = makePaperQuestion(1, "Shared");
    const section = makeSection(1, [pq]);
    const customGetMarks = () => 10; // override to 10 marks
    const result = computeTierBreakdown([section], customGetMarks);
    expect(result.foundationTotal).toBe(10);
    expect(result.higherTotal).toBe(10);
  });
});

// ---------------------------------------------------------------------------
// Tests: TierBadge
// ---------------------------------------------------------------------------

describe("TierBadge", () => {
  it("renders three option buttons", () => {
    const onChange = vi.fn();
    render(<TierBadge tier="Shared" onChange={onChange} />);
    expect(screen.getByTestId("tier-option-foundation")).toBeInTheDocument();
    expect(screen.getByTestId("tier-option-shared")).toBeInTheDocument();
    expect(screen.getByTestId("tier-option-higher")).toBeInTheDocument();
  });

  it("active tier button has aria-pressed=true", () => {
    render(<TierBadge tier="Foundation" onChange={vi.fn()} />);
    expect(screen.getByTestId("tier-option-foundation")).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByTestId("tier-option-shared")).toHaveAttribute(
      "aria-pressed",
      "false"
    );
    expect(screen.getByTestId("tier-option-higher")).toHaveAttribute(
      "aria-pressed",
      "false"
    );
  });

  it("calls onChange when a different tier is clicked", async () => {
    const onChange = vi.fn();
    render(<TierBadge tier="Shared" onChange={onChange} />);
    await userEvent.click(screen.getByTestId("tier-option-foundation"));
    expect(onChange).toHaveBeenCalledWith("Foundation");
  });

  it("calls onChange with 'Higher' when Higher clicked", async () => {
    const onChange = vi.fn();
    render(<TierBadge tier="Shared" onChange={onChange} />);
    await userEvent.click(screen.getByTestId("tier-option-higher"));
    expect(onChange).toHaveBeenCalledWith("Higher");
  });

  it("does not call onChange when disabled", async () => {
    const onChange = vi.fn();
    render(<TierBadge tier="Shared" onChange={onChange} disabled />);
    await userEvent.click(screen.getByTestId("tier-option-foundation"));
    expect(onChange).not.toHaveBeenCalled();
  });

  it("renders correct tier data attribute", () => {
    render(<TierBadge tier="Higher" onChange={vi.fn()} />);
    const badge = screen.getByTestId("tier-badge");
    expect(badge).toHaveAttribute("data-tier", "Higher");
  });

  it("has accessible role=group", () => {
    render(<TierBadge tier="Shared" onChange={vi.fn()} questionLabel="Q1" />);
    const badge = screen.getByTestId("tier-badge");
    expect(badge).toHaveAttribute("role", "group");
    expect(badge).toHaveAttribute(
      "aria-label",
      "Tier assignment for Q1"
    );
  });

  it("clicking active tier still calls onChange", async () => {
    const onChange = vi.fn();
    render(<TierBadge tier="Shared" onChange={onChange} />);
    // Clicking the already-active option should still fire onChange
    await userEvent.click(screen.getByTestId("tier-option-shared"));
    expect(onChange).toHaveBeenCalledWith("Shared");
  });
});

// ---------------------------------------------------------------------------
// Tests: tier colour constants
// ---------------------------------------------------------------------------

describe("Tier colour constants", () => {
  it("Foundation colour is blue", () => {
    expect(TIER_COLORS.Foundation).toBe("#3B82F6");
  });

  it("Higher colour is orange", () => {
    expect(TIER_COLORS.Higher).toBe("#F97316");
  });

  it("Shared colour is grey", () => {
    expect(TIER_COLORS.Shared).toBe("#6B7280");
  });

  it("all tiers have BG and border colours", () => {
    const tiers: TierAssignment[] = ["Foundation", "Higher", "Shared"];
    for (const tier of tiers) {
      expect(TIER_BG_COLORS[tier]).toBeTruthy();
      expect(TIER_BORDER_COLORS[tier]).toBeTruthy();
    }
  });
});

// ---------------------------------------------------------------------------
// Tests: TieredModePanel
// ---------------------------------------------------------------------------

describe("TieredModePanel", () => {
  const noopToggle = vi.fn();
  const noopTierChange = vi.fn();

  beforeEach(() => {
    noopToggle.mockReset();
    noopTierChange.mockReset();
  });

  it("renders the tiered mode toggle button", () => {
    const paper = makePaper();
    render(
      <TieredModePanel
        paper={paper}
        onToggle={noopToggle}
        onTierChange={noopTierChange}
      />
    );
    expect(screen.getByTestId("tiered-mode-toggle")).toBeInTheDocument();
    expect(screen.getByTestId("tiered-mode-panel")).toBeInTheDocument();
  });

  it("toggle shows aria-pressed=false when tiered_mode is false", () => {
    const paper = makePaper({ tiered_mode: false });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.getByTestId("tiered-mode-toggle")).toHaveAttribute(
      "aria-pressed",
      "false"
    );
  });

  it("toggle shows aria-pressed=true when tiered_mode is true", () => {
    const paper = makePaper({ tiered_mode: true });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.getByTestId("tiered-mode-toggle")).toHaveAttribute(
      "aria-pressed",
      "true"
    );
  });

  it("clicking toggle calls onToggle with opposite value", async () => {
    const paper = makePaper({ tiered_mode: false });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    await userEvent.click(screen.getByTestId("tiered-mode-toggle"));
    expect(noopToggle).toHaveBeenCalledWith(true);
  });

  it("clicking toggle when active calls onToggle(false)", async () => {
    const paper = makePaper({ tiered_mode: true });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    await userEvent.click(screen.getByTestId("tiered-mode-toggle"));
    expect(noopToggle).toHaveBeenCalledWith(false);
  });

  it("marks breakdown not shown when tiered_mode is false", () => {
    const paper = makePaper({ tiered_mode: false });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.queryByTestId("tier-marks-breakdown")).not.toBeInTheDocument();
  });

  it("marks breakdown shown when tiered_mode is true", () => {
    const paper = makePaper({ tiered_mode: true });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.getByTestId("tier-marks-breakdown")).toBeInTheDocument();
    expect(screen.getByTestId("foundation-marks")).toBeInTheDocument();
    expect(screen.getByTestId("higher-marks")).toBeInTheDocument();
  });

  it("colour key shown when tiered_mode is true", () => {
    const paper = makePaper({ tiered_mode: true });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.getByTestId("tier-colour-key")).toBeInTheDocument();
  });

  it("export note shown when tiered_mode is true", () => {
    const paper = makePaper({ tiered_mode: true });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.getByTestId("tiered-export-note")).toBeInTheDocument();
    expect(screen.getByTestId("tiered-export-note")).toHaveTextContent("four PDFs");
  });

  it("shows correct Foundation marks total in breakdown", () => {
    const section = makeSection(1, [
      makePaperQuestion(1, "Foundation"),
      makePaperQuestion(2, "Shared"),
      makePaperQuestion(3, "Higher"),
    ]);
    const paper = makePaper({
      tiered_mode: true,
      sections: [section],
    });
    render(
      <TieredModePanel
        paper={paper}
        onToggle={noopToggle}
        onTierChange={noopTierChange}
        questionMarks={{ 1: 4, 2: 4, 3: 4 }}
      />
    );
    const foundationBox = screen.getByTestId("foundation-marks");
    // Foundation total = Foundation(4) + Shared(4) = 8
    expect(foundationBox.textContent).toContain("8");
  });

  it("shows correct Higher marks total in breakdown", () => {
    const section = makeSection(1, [
      makePaperQuestion(1, "Foundation"),
      makePaperQuestion(2, "Shared"),
      makePaperQuestion(3, "Higher"),
    ]);
    const paper = makePaper({
      tiered_mode: true,
      sections: [section],
    });
    render(
      <TieredModePanel
        paper={paper}
        onToggle={noopToggle}
        onTierChange={noopTierChange}
        questionMarks={{ 1: 4, 2: 4, 3: 4 }}
      />
    );
    const higherBox = screen.getByTestId("higher-marks");
    // Higher total = Higher(4) + Shared(4) = 8
    expect(higherBox.textContent).toContain("8");
  });

  it("renders per-question tier rows when tiered_mode is active", () => {
    const section = makeSection(1, [
      makePaperQuestion(1, "Foundation"),
      makePaperQuestion(2, "Higher"),
    ]);
    const paper = makePaper({
      tiered_mode: true,
      sections: [section],
    });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );
    expect(screen.getByTestId("tier-row-1")).toBeInTheDocument();
    expect(screen.getByTestId("tier-row-2")).toBeInTheDocument();
  });

  it("tier row calls onTierChange with correct args when TierBadge clicked", async () => {
    const section = makeSection(1, [makePaperQuestion(1, "Shared")]);
    const paper = makePaper({ tiered_mode: true, sections: [section] });
    render(
      <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
    );

    // Find Foundation option in first tier row
    const foundationBtn = screen
      .getByTestId("tier-row-1")
      .querySelector("[data-testid='tier-option-foundation']");
    expect(foundationBtn).toBeInTheDocument();

    await userEvent.click(foundationBtn!);
    expect(noopTierChange).toHaveBeenCalledWith(1, 1, "Foundation");
  });

  it("disabled when isSaving=true", () => {
    const paper = makePaper({ tiered_mode: false });
    render(
      <TieredModePanel
        paper={paper}
        onToggle={noopToggle}
        onTierChange={noopTierChange}
        isSaving
      />
    );
    expect(screen.getByTestId("tiered-mode-toggle")).toBeDisabled();
  });

  it("renders without error for empty paper", () => {
    const paper = makePaper({ tiered_mode: true, sections: [] });
    expect(() =>
      render(
        <TieredModePanel paper={paper} onToggle={noopToggle} onTierChange={noopTierChange} />
      )
    ).not.toThrow();
  });
});
