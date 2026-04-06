/**
 * Phase 13 — Unit tests for CoverageReport admin component.
 *
 * Tests:
 * - Renders form with selectors
 * - Shows prompt state before any load
 * - Load button disabled when fields not filled
 * - Shows stats cards after data loaded
 * - Shows section bars in overview tab
 * - Switches to gaps tab
 * - Gap table renders correctly
 * - No-gaps message when all covered
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import CoverageReport from "../../components/admin/CoverageReport";

// Mock heatmap service
vi.mock("../../services/heatmap", () => ({
  fetchBankHeatmap: vi.fn().mockResolvedValue({
    board: "AQA",
    subject: "Economics",
    level: "A_Level",
    paper_build_id: null,
    rows: [
      {
        section_code: "4",
        section_title: "Markets and Market Failure",
        cells: [
          {
            spec_point_id: 1,
            code: "4.1",
            description: "Demand",
            state: "in_bank",
            question_count: 3,
            on_paper_count: 0,
            question_ids: [10, 11, 12],
          },
          {
            spec_point_id: 2,
            code: "4.2",
            description: "Supply (missing)",
            state: "not_in_bank",
            question_count: 0,
            on_paper_count: 0,
            question_ids: [],
          },
          {
            spec_point_id: 3,
            code: "4.3",
            description: "Pre-reform topic",
            state: "pre_reform",
            question_count: 1,
            on_paper_count: 0,
            question_ids: [20],
          },
        ],
        covered_count: 1,
        total_count: 3,
      },
    ],
    total_spec_points: 3,
    covered_on_paper: 0,
    covered_in_bank: 1,
    pre_reform_only: 1,
    not_in_bank: 1,
  }),
}));

describe("CoverageReport", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders without crashing", () => {
    render(<CoverageReport />);
    expect(screen.getByTestId("coverage-report")).toBeTruthy();
  });

  it("shows board/subject/level selectors", () => {
    render(<CoverageReport />);
    expect(screen.getByTestId("report-board")).toBeTruthy();
    expect(screen.getByTestId("report-subject")).toBeTruthy();
    expect(screen.getByTestId("report-level")).toBeTruthy();
  });

  it("shows prompt state before loading", () => {
    render(<CoverageReport />);
    expect(screen.getByTestId("report-prompt")).toBeTruthy();
  });

  it("load button is disabled when fields are empty", () => {
    render(<CoverageReport />);
    const btn = screen.getByTestId("load-report-btn") as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
  });

  it("load button is enabled when all fields filled", () => {
    render(<CoverageReport />);
    fireEvent.change(screen.getByTestId("report-board"), { target: { value: "AQA" } });
    fireEvent.change(screen.getByTestId("report-subject"), { target: { value: "Economics" } });
    fireEvent.change(screen.getByTestId("report-level"), { target: { value: "A_Level" } });
    const btn = screen.getByTestId("load-report-btn") as HTMLButtonElement;
    expect(btn.disabled).toBe(false);
  });

  it("shows stats cards after loading report", async () => {
    render(<CoverageReport />);
    fireEvent.change(screen.getByTestId("report-board"), { target: { value: "AQA" } });
    fireEvent.change(screen.getByTestId("report-subject"), { target: { value: "Economics" } });
    fireEvent.change(screen.getByTestId("report-level"), { target: { value: "A_Level" } });
    fireEvent.click(screen.getByTestId("load-report-btn"));

    await waitFor(() => {
      expect(screen.getByTestId("stats-cards")).toBeTruthy();
    });
  });

  it("shows overview tab content after loading", async () => {
    render(<CoverageReport />);
    fireEvent.change(screen.getByTestId("report-board"), { target: { value: "AQA" } });
    fireEvent.change(screen.getByTestId("report-subject"), { target: { value: "Economics" } });
    fireEvent.change(screen.getByTestId("report-level"), { target: { value: "A_Level" } });
    fireEvent.click(screen.getByTestId("load-report-btn"));

    await waitFor(() => {
      expect(screen.getByTestId("overview-tab")).toBeTruthy();
    });

    // Section bar for "4" should be present
    const rowBar = screen.getByTestId("row-bar-4");
    expect(rowBar).toBeTruthy();
  });

  it("switches to gaps tab when clicked", async () => {
    render(<CoverageReport />);
    fireEvent.change(screen.getByTestId("report-board"), { target: { value: "AQA" } });
    fireEvent.change(screen.getByTestId("report-subject"), { target: { value: "Economics" } });
    fireEvent.change(screen.getByTestId("report-level"), { target: { value: "A_Level" } });
    fireEvent.click(screen.getByTestId("load-report-btn"));

    await waitFor(() => screen.getByTestId("stats-cards"));

    fireEvent.click(screen.getByTestId("tab-gaps"));
    expect(screen.getByTestId("gaps-tab")).toBeTruthy();
  });

  it("gap table shows not_in_bank and pre_reform cells", async () => {
    render(<CoverageReport />);
    fireEvent.change(screen.getByTestId("report-board"), { target: { value: "AQA" } });
    fireEvent.change(screen.getByTestId("report-subject"), { target: { value: "Economics" } });
    fireEvent.change(screen.getByTestId("report-level"), { target: { value: "A_Level" } });
    fireEvent.click(screen.getByTestId("load-report-btn"));

    await waitFor(() => screen.getByTestId("stats-cards"));
    fireEvent.click(screen.getByTestId("tab-gaps"));

    await waitFor(() => {
      expect(screen.getByTestId("gap-table")).toBeTruthy();
      // spec point 2 and 3 are gaps
      expect(screen.getByTestId("gap-row-2")).toBeTruthy();
      expect(screen.getByTestId("gap-row-3")).toBeTruthy();
    });
  });

  it("shows no-gaps message when all covered", async () => {
    const { fetchBankHeatmap } = await import("../../services/heatmap");
    (fetchBankHeatmap as ReturnType<typeof vi.fn>).mockResolvedValueOnce({
      board: "AQA",
      subject: "Economics",
      level: "A_Level",
      paper_build_id: null,
      rows: [
        {
          section_code: "4",
          section_title: "Markets",
          cells: [
            {
              spec_point_id: 1,
              code: "4.1",
              description: "Demand",
              state: "in_bank",
              question_count: 1,
              on_paper_count: 0,
              question_ids: [10],
            },
          ],
          covered_count: 1,
          total_count: 1,
        },
      ],
      total_spec_points: 1,
      covered_on_paper: 0,
      covered_in_bank: 1,
      pre_reform_only: 0,
      not_in_bank: 0,
    });

    render(<CoverageReport />);
    fireEvent.change(screen.getByTestId("report-board"), { target: { value: "AQA" } });
    fireEvent.change(screen.getByTestId("report-subject"), { target: { value: "Economics" } });
    fireEvent.change(screen.getByTestId("report-level"), { target: { value: "A_Level" } });
    fireEvent.click(screen.getByTestId("load-report-btn"));

    await waitFor(() => screen.getByTestId("stats-cards"));
    fireEvent.click(screen.getByTestId("tab-gaps"));

    await waitFor(() => {
      expect(screen.getByTestId("no-gaps-msg")).toBeTruthy();
    });
  });
});
