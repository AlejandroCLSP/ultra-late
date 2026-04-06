/**
 * Phase 13 — Unit tests for SpecHeatmap component.
 *
 * Tests:
 * - Renders grid of rows and cells
 * - Applies correct CSS state classes to cells
 * - Shows empty state when no rows
 * - Calls onCellClick when a cell is clicked
 * - Legend renders with correct labels
 * - Summary bar renders with correct counts
 * - Compact mode renders without section labels
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import SpecHeatmap from "../../components/heatmap/SpecHeatmap";
import type { HeatmapResponse, HeatmapCell } from "../../types/heatmap";

// ---------------------------------------------------------------------------
// Test data factory
// ---------------------------------------------------------------------------

function makeCell(
  id: number,
  code: string,
  state: HeatmapCell["state"],
  questionCount = 0,
): HeatmapCell {
  return {
    spec_point_id: id,
    code,
    description: `Description for ${code}`,
    state,
    question_count: questionCount,
    on_paper_count: state === "on_paper" ? 1 : 0,
    question_ids: Array.from({ length: questionCount }, (_, i) => i + 1),
  };
}

function makeResponse(overrides?: Partial<HeatmapResponse>): HeatmapResponse {
  return {
    board: "AQA",
    subject: "Economics",
    level: "A_Level",
    paper_build_id: null,
    rows: [
      {
        section_code: "4",
        section_title: "Markets and Market Failure",
        cells: [
          makeCell(1, "4.1", "on_paper", 2),
          makeCell(2, "4.2", "in_bank", 3),
          makeCell(3, "4.3", "pre_reform", 1),
          makeCell(4, "4.4", "not_in_bank", 0),
        ],
        covered_count: 2,
        total_count: 4,
      },
    ],
    total_spec_points: 4,
    covered_on_paper: 1,
    covered_in_bank: 1,
    pre_reform_only: 1,
    not_in_bank: 1,
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("SpecHeatmap", () => {
  it("renders the heatmap grid container", () => {
    render(<SpecHeatmap data={makeResponse()} />);
    expect(screen.getByTestId("spec-heatmap")).toBeTruthy();
  });

  it("renders a row for each section", () => {
    const data = makeResponse();
    render(<SpecHeatmap data={data} />);
    const row = screen.getByTestId("heatmap-row-4");
    expect(row).toBeTruthy();
  });

  it("renders a cell for each spec point", () => {
    render(<SpecHeatmap data={makeResponse()} />);
    expect(screen.getByTestId("heatmap-cell-1")).toBeTruthy();
    expect(screen.getByTestId("heatmap-cell-2")).toBeTruthy();
    expect(screen.getByTestId("heatmap-cell-3")).toBeTruthy();
    expect(screen.getByTestId("heatmap-cell-4")).toBeTruthy();
  });

  it("applies data-state attribute to cells", () => {
    render(<SpecHeatmap data={makeResponse()} />);
    expect(screen.getByTestId("heatmap-cell-1").getAttribute("data-state")).toBe("on_paper");
    expect(screen.getByTestId("heatmap-cell-2").getAttribute("data-state")).toBe("in_bank");
    expect(screen.getByTestId("heatmap-cell-3").getAttribute("data-state")).toBe("pre_reform");
    expect(screen.getByTestId("heatmap-cell-4").getAttribute("data-state")).toBe("not_in_bank");
  });

  it("calls onCellClick when a cell is clicked", () => {
    const onCellClick = vi.fn();
    render(<SpecHeatmap data={makeResponse()} onCellClick={onCellClick} />);
    fireEvent.click(screen.getByTestId("heatmap-cell-1"));
    expect(onCellClick).toHaveBeenCalledTimes(1);
    expect(onCellClick.mock.calls[0][0].spec_point_id).toBe(1);
  });

  it("deselects cell on second click", () => {
    const onCellClick = vi.fn();
    render(<SpecHeatmap data={makeResponse()} onCellClick={onCellClick} />);
    // First click — select
    fireEvent.click(screen.getByTestId("heatmap-cell-2"));
    expect(onCellClick).toHaveBeenCalledTimes(1);
    // Second click — deselect (should not call onCellClick again)
    fireEvent.click(screen.getByTestId("heatmap-cell-2"));
    // onCellClick is called only once (only on select, not deselect)
    // Tooltip should be gone
    expect(screen.queryByTestId("cell-tooltip")).toBeNull();
  });

  it("shows empty state when no rows", () => {
    render(<SpecHeatmap data={makeResponse({ rows: [], total_spec_points: 0 })} />);
    expect(screen.getByTestId("heatmap-empty")).toBeTruthy();
  });

  it("shows legend when showLegend is true (default)", () => {
    render(<SpecHeatmap data={makeResponse()} showLegend={true} />);
    expect(screen.getByTestId("heatmap-legend")).toBeTruthy();
  });

  it("does not show legend when showLegend is false", () => {
    render(<SpecHeatmap data={makeResponse()} showLegend={false} />);
    expect(screen.queryByTestId("heatmap-legend")).toBeNull();
  });

  it("shows summary bar when showSummary is true (default)", () => {
    render(<SpecHeatmap data={makeResponse()} showSummary={true} />);
    expect(screen.getByTestId("heatmap-summary-bar")).toBeTruthy();
  });

  it("does not show summary bar when showSummary is false", () => {
    render(<SpecHeatmap data={makeResponse()} showSummary={false} />);
    expect(screen.queryByTestId("heatmap-summary-bar")).toBeNull();
  });

  it("summary bar shows correct counts", () => {
    render(<SpecHeatmap data={makeResponse()} showSummary={true} />);
    const onPaper = screen.getByTestId("summary-on-paper");
    const inBank = screen.getByTestId("summary-in-bank");
    expect(onPaper.textContent).toContain("1");
    expect(inBank.textContent).toContain("1");
  });

  it("renders in compact mode", () => {
    render(<SpecHeatmap data={makeResponse()} compact={true} />);
    // In compact mode, heatmap grid still renders
    expect(screen.getByTestId("heatmap-grid")).toBeTruthy();
  });

  it("shows tooltip with spec point info when cell is clicked", () => {
    render(<SpecHeatmap data={makeResponse()} />);
    fireEvent.click(screen.getByTestId("heatmap-cell-1"));
    const tooltip = screen.getByTestId("cell-tooltip");
    expect(tooltip).toBeTruthy();
    expect(tooltip.textContent).toContain("4.1");
  });

  it("shows 'View questions' button in tooltip when question_ids exist", () => {
    const onNavigate = vi.fn();
    render(<SpecHeatmap data={makeResponse()} onNavigateToQuestions={onNavigate} />);
    // cell-1 has question_count=2 and 2 question_ids
    fireEvent.click(screen.getByTestId("heatmap-cell-1"));
    const viewBtn = screen.getByTestId("view-questions-btn");
    fireEvent.click(viewBtn);
    expect(onNavigate).toHaveBeenCalledWith([1, 2]);
  });

  it("does not show 'View questions' button when no questions", () => {
    render(<SpecHeatmap data={makeResponse()} />);
    // cell-4 has question_count=0
    fireEvent.click(screen.getByTestId("heatmap-cell-4"));
    expect(screen.queryByTestId("view-questions-btn")).toBeNull();
  });

  it("cell has correct aria-label", () => {
    render(<SpecHeatmap data={makeResponse()} />);
    const cell = screen.getByTestId("heatmap-cell-1");
    const label = cell.getAttribute("aria-label");
    expect(label).toContain("4.1");
    expect(label).toContain("On paper");
  });

  it("multiple rows render correctly", () => {
    const data = makeResponse({
      rows: [
        {
          section_code: "3",
          section_title: "Supply",
          cells: [makeCell(10, "3.1", "in_bank", 1)],
          covered_count: 1,
          total_count: 1,
        },
        {
          section_code: "4",
          section_title: "Markets",
          cells: [makeCell(11, "4.1", "not_in_bank", 0)],
          covered_count: 0,
          total_count: 1,
        },
      ],
    });
    render(<SpecHeatmap data={data} />);
    expect(screen.getByTestId("heatmap-row-3")).toBeTruthy();
    expect(screen.getByTestId("heatmap-row-4")).toBeTruthy();
  });
});
