/**
 * QAReview.test.tsx — Unit tests for the QAReview component.
 */

import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { QAReview } from "../../components/paper-builder/QAReview";

// ---------------------------------------------------------------------------
// Mock the paperBuilderService
// ---------------------------------------------------------------------------

vi.mock("../../services/paperBuilder", () => ({
  paperBuilderService: {
    getQAReport: vi.fn(),
  },
}));

// Import the mocked service AFTER vi.mock so we get the mocked version
import { paperBuilderService } from "../../services/paperBuilder";
const mockGetQAReport = vi.mocked(paperBuilderService.getQAReport);

// ---------------------------------------------------------------------------
// Test data
// ---------------------------------------------------------------------------

const CLEAN_REPORT = {
  paper_id: 1,
  export_blocked: false,
  has_warnings: false,
  pass_count: 9,
  warn_count: 0,
  fail_count: 0,
  checks: [
    { name: "total_marks", status: "pass", severity: "blocking", message: "Total marks: 60." },
    { name: "no_duplicates", status: "pass", severity: "blocking", message: "No duplicate questions." },
    { name: "images_valid", status: "pass", severity: "blocking", message: "All image references are valid." },
    { name: "multipart_groups_intact", status: "pass", severity: "blocking", message: "All groups intact." },
    { name: "mark_scheme_available", status: "pass", severity: "warning", message: "All questions have a mark scheme." },
    { name: "equations_valid", status: "pass", severity: "warning", message: "All equations render as LaTeX." },
    { name: "time_estimate_reasonable", status: "pass", severity: "warning", message: "Duration OK." },
    { name: "sections_have_questions", status: "pass", severity: "warning", message: "All sections have questions." },
    { name: "cover_page_complete", status: "pass", severity: "warning", message: "Cover page present." },
  ],
};

const BLOCKED_REPORT = {
  ...CLEAN_REPORT,
  export_blocked: true,
  fail_count: 1,
  checks: [
    { name: "total_marks", status: "fail", severity: "blocking", message: "Total marks is 0." },
    ...CLEAN_REPORT.checks.slice(1),
  ],
};

const WARNINGS_REPORT = {
  ...CLEAN_REPORT,
  has_warnings: true,
  warn_count: 1,
  checks: [
    ...CLEAN_REPORT.checks.slice(0, 4),
    { name: "mark_scheme_available", status: "warn", severity: "warning", message: "2 questions missing mark scheme." },
    ...CLEAN_REPORT.checks.slice(5),
  ],
};

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("QAReview", () => {
  const onExport = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the panel with a 'Run QA Check' button", () => {
    render(<QAReview paperId={1} onExport={onExport} />);
    expect(screen.getByTestId("run-qa-btn")).toBeInTheDocument();
  });

  it("shows empty state before running a check", () => {
    render(<QAReview paperId={1} onExport={onExport} />);
    expect(screen.queryByTestId("qa-summary-bar")).not.toBeInTheDocument();
  });

  it("calls getQAReport on button click", async () => {
    mockGetQAReport.mockResolvedValue(CLEAN_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    expect(mockGetQAReport).toHaveBeenCalledWith(1);
  });

  it("displays the summary bar after report loads", async () => {
    mockGetQAReport.mockResolvedValue(CLEAN_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("qa-summary-bar"));

    const bar = screen.getByTestId("qa-summary-bar");
    expect(bar).toBeInTheDocument();
  });

  it("shows 'export blocked' when blocking failures exist", async () => {
    mockGetQAReport.mockResolvedValue(BLOCKED_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("export-blocked-btn"));

    const btn = screen.getByTestId("export-blocked-btn");
    expect(btn).toBeDisabled();
  });

  it("shows enabled export button when no failures", async () => {
    mockGetQAReport.mockResolvedValue(CLEAN_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("export-btn"));

    const btn = screen.getByTestId("export-btn");
    expect(btn).not.toBeDisabled();
  });

  it("shows 'Export anyway' when only warnings present", async () => {
    mockGetQAReport.mockResolvedValue(WARNINGS_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("export-anyway-btn"));
    expect(screen.getByTestId("export-anyway-btn")).toBeInTheDocument();
  });

  it("calls onExport(false) when export button clicked normally", async () => {
    mockGetQAReport.mockResolvedValue(CLEAN_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("export-btn"));
    await userEvent.click(screen.getByTestId("export-btn"));

    expect(onExport).toHaveBeenCalledWith(false);
  });

  it("calls onExport(true) when 'Export anyway' clicked", async () => {
    mockGetQAReport.mockResolvedValue(WARNINGS_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("export-anyway-btn"));
    await userEvent.click(screen.getByTestId("export-anyway-btn"));

    expect(onExport).toHaveBeenCalledWith(true);
  });

  it("renders a check row for each check result", async () => {
    mockGetQAReport.mockResolvedValue(CLEAN_REPORT);
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() => screen.getByTestId("qa-check-total_marks"));

    CLEAN_REPORT.checks.forEach((check) => {
      expect(screen.getByTestId(`qa-check-${check.name}`)).toBeInTheDocument();
    });
  });

  it("shows error message when API call fails", async () => {
    mockGetQAReport.mockRejectedValue(new Error("Network error"));
    render(<QAReview paperId={1} onExport={onExport} />);

    await userEvent.click(screen.getByTestId("run-qa-btn"));
    await waitFor(() =>
      expect(screen.getByText(/Failed to run QA check/i)).toBeInTheDocument()
    );
  });
});
