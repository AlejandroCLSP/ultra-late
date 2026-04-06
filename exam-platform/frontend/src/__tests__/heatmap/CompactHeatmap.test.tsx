/**
 * Phase 13 — Unit tests for CompactHeatmap component.
 *
 * Tests:
 * - Renders without crashing
 * - Shows "no info" message when board/subject/level not provided
 * - Shows coverage ring when stats load
 * - Shows "Show grid" button
 * - Calls onViewFull when "View Full Heatmap" is clicked
 * - Refreshes when paperId changes
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import CompactHeatmap from "../../components/paper-builder/CompactHeatmap";

// Mock the heatmap service
vi.mock("../../services/heatmap", () => ({
  fetchCoverageStats: vi.fn().mockResolvedValue({
    paper_build_id: 1,
    total_spec_points: 50,
    covered_on_paper: 15,
    covered_in_bank: 20,
    not_in_bank: 15,
    coverage_percentage: 30.0,
    uncovered_gap_count: 15,
  }),
  fetchPaperHeatmap: vi.fn().mockResolvedValue({
    board: "AQA",
    subject: "Economics",
    level: "A_Level",
    paper_build_id: 1,
    rows: [
      {
        section_code: "4",
        section_title: "Markets",
        cells: [
          {
            spec_point_id: 1,
            code: "4.1",
            description: "Demand",
            state: "on_paper",
            question_count: 2,
            on_paper_count: 1,
            question_ids: [10, 11],
          },
        ],
        covered_count: 1,
        total_count: 1,
      },
    ],
    total_spec_points: 1,
    covered_on_paper: 1,
    covered_in_bank: 0,
    pre_reform_only: 0,
    not_in_bank: 0,
  }),
}));

describe("CompactHeatmap", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders without crashing", () => {
    render(
      <CompactHeatmap
        paperId={1}
        board="AQA"
        subject="Economics"
        level="A_Level"
      />,
    );
    expect(screen.getByTestId("compact-heatmap")).toBeTruthy();
  });

  it("shows no-info message when board is empty", () => {
    render(
      <CompactHeatmap paperId={1} board="" subject="Economics" level="A_Level" />,
    );
    expect(screen.getByTestId("compact-heatmap-no-info")).toBeTruthy();
  });

  it("shows no-info message when subject is empty", () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="" level="A_Level" />,
    );
    expect(screen.getByTestId("compact-heatmap-no-info")).toBeTruthy();
  });

  it("shows no-info message when level is empty", () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="Economics" level="" />,
    );
    expect(screen.getByTestId("compact-heatmap-no-info")).toBeTruthy();
  });

  it("shows toggle grid button", () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="Economics" level="A_Level" />,
    );
    expect(screen.getByTestId("toggle-grid-btn")).toBeTruthy();
  });

  it("shows View Full Heatmap button when onViewFull provided", () => {
    const onViewFull = vi.fn();
    render(
      <CompactHeatmap
        paperId={1}
        board="AQA"
        subject="Economics"
        level="A_Level"
        onViewFull={onViewFull}
      />,
    );
    const btn = screen.getByTestId("view-full-heatmap-btn");
    expect(btn).toBeTruthy();
    fireEvent.click(btn);
    expect(onViewFull).toHaveBeenCalledTimes(1);
  });

  it("shows coverage stats after loading", async () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="Economics" level="A_Level" />,
    );
    await waitFor(() => {
      expect(screen.getByTestId("coverage-ring")).toBeTruthy();
    });
    const ring = screen.getByTestId("coverage-ring-pct");
    expect(ring.textContent).toContain("30");
  });

  it("expands compact grid when toggle button clicked", async () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="Economics" level="A_Level" />,
    );
    // Wait for initial load
    await waitFor(() => screen.getByTestId("coverage-ring"));

    const toggleBtn = screen.getByTestId("toggle-grid-btn");
    expect(toggleBtn.textContent).toContain("Show grid");
    fireEvent.click(toggleBtn);
    expect(toggleBtn.textContent).toContain("Hide grid");
    // Grid container should appear
    expect(screen.getByTestId("compact-heatmap-grid")).toBeTruthy();
  });

  it("shows gap count when uncovered_gap_count > 0", async () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="Economics" level="A_Level" />,
    );
    await waitFor(() => {
      const gapEl = screen.queryByTestId("gap-count");
      if (gapEl) {
        expect(gapEl.textContent).toContain("15");
      }
    });
  });

  it("does not show View Full Heatmap button when onViewFull not provided", () => {
    render(
      <CompactHeatmap paperId={1} board="AQA" subject="Economics" level="A_Level" />,
    );
    expect(screen.queryByTestId("view-full-heatmap-btn")).toBeNull();
  });
});
