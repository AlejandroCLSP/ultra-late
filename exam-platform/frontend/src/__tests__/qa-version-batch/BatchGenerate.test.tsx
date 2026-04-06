/**
 * BatchGenerate.test.tsx — Unit tests for the BatchGenerate component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BatchGenerate } from "../../components/paper-builder/BatchGenerate";

// ---------------------------------------------------------------------------
// Mock
// ---------------------------------------------------------------------------

vi.mock("../../services/paperBuilder", () => ({
  paperBuilderService: {
    createBatchVariants: vi.fn(),
    createBatchDifferentPapers: vi.fn(),
    getBatchStatus: vi.fn(),
  },
}));

import { paperBuilderService } from "../../services/paperBuilder";
const mockCreateBatchVariants = vi.mocked(paperBuilderService.createBatchVariants);
const mockCreateBatchDifferentPapers = vi.mocked(paperBuilderService.createBatchDifferentPapers);
const mockGetBatchStatus = vi.mocked(paperBuilderService.getBatchStatus);

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const COMPLETE_STATUS = {
  task_id: "abc-123",
  status: "complete" as const,
  progress: 100,
  papers_generated: 2,
  total_requested: 2,
  paper_ids: [101, 102],
  error: null,
};

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("BatchGenerate", () => {
  const onComplete = vi.fn();
  const onClose = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the batch generation modal", () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    expect(screen.getByTestId("batch-generate-modal")).toBeInTheDocument();
  });

  it("shows mode A tab by default", () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    expect(screen.getByTestId("mode-a-fields")).toBeInTheDocument();
  });

  it("switches to mode B when 'Distinct Papers' tab clicked", async () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );

    await userEvent.click(screen.getByTestId("mode-distinct-tab"));
    expect(screen.getByTestId("mode-b-fields")).toBeInTheDocument();
  });

  it("shows num_variants input in mode A", () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    expect(screen.getByTestId("num-variants-input")).toBeInTheDocument();
  });

  it("shows randomise scope selector in mode A", () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    expect(screen.getByTestId("randomise-scope-select")).toBeInTheDocument();
  });

  it("shows seed input in mode A", () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    expect(screen.getByTestId("seed-input")).toBeInTheDocument();
  });

  it("shows num_papers input in mode B", async () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    await userEvent.click(screen.getByTestId("mode-distinct-tab"));
    expect(screen.getByTestId("num-papers-input")).toBeInTheDocument();
  });

  it("shows marks_per_paper input in mode B", async () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    await userEvent.click(screen.getByTestId("mode-distinct-tab"));
    expect(screen.getByTestId("marks-per-paper-input")).toBeInTheDocument();
  });

  it("pre-fills subject and board from props in mode B", async () => {
    render(
      <BatchGenerate
        paperId={1}
        onComplete={onComplete}
        onClose={onClose}
        defaultSubject="Mathematics"
        defaultBoard="AQA"
      />
    );
    await userEvent.click(screen.getByTestId("mode-distinct-tab"));

    expect((screen.getByTestId("subject-input") as HTMLInputElement).value).toBe("Mathematics");
    expect((screen.getByTestId("board-input") as HTMLInputElement).value).toBe("AQA");
  });

  it("calls createBatchVariants when generate clicked in mode A", async () => {
    mockCreateBatchVariants.mockResolvedValue(COMPLETE_STATUS);
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );

    await userEvent.click(screen.getByTestId("generate-btn"));
    await waitFor(() => expect(mockCreateBatchVariants).toHaveBeenCalledWith(1, {
      num_variants: 2,
      randomise_scope: "within_sections",
      seed: undefined,
    }));
  });

  it("calls onComplete with paper IDs when generation succeeds", async () => {
    mockCreateBatchVariants.mockResolvedValue(COMPLETE_STATUS);
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );

    await userEvent.click(screen.getByTestId("generate-btn"));
    await waitFor(() => expect(onComplete).toHaveBeenCalledWith([101, 102]));
  });

  it("shows success message after generation completes", async () => {
    mockCreateBatchVariants.mockResolvedValue(COMPLETE_STATUS);
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );

    await userEvent.click(screen.getByTestId("generate-btn"));
    await waitFor(() =>
      expect(screen.getByTestId("batch-complete-msg")).toBeInTheDocument()
    );
  });

  it("shows error when generation fails", async () => {
    mockCreateBatchVariants.mockRejectedValue(new Error("Server error"));
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );

    await userEvent.click(screen.getByTestId("generate-btn"));
    await waitFor(() =>
      expect(screen.getByText(/Failed to start batch generation/i)).toBeInTheDocument()
    );
  });

  it("calls onClose when Cancel clicked", async () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );
    await userEvent.click(screen.getByText("Cancel"));
    expect(onClose).toHaveBeenCalled();
  });

  it("caps num_variants input at 10", async () => {
    render(
      <BatchGenerate paperId={1} onComplete={onComplete} onClose={onClose} />
    );

    const input = screen.getByTestId("num-variants-input") as HTMLInputElement;
    await userEvent.clear(input);
    await userEvent.type(input, "15");

    // The component clamps to 10
    expect(parseInt(input.value)).toBeLessThanOrEqual(10);
  });
});
