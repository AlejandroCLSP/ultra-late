/**
 * T187 — Unit tests for PaperSettings component.
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import PaperSettings from "../../components/paper-builder/PaperSettings";

vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

const samplePaper = {
  id: 1,
  title: "Mock Paper",
  subject: "Biology",
  board_attribution: "AQA",
  qualification_level: "A_Level",
  tier: "Higher",
  date: "2024-06-01",
  duration_minutes: null,
  instructions: "Answer all questions.",
  tiered_mode: false,
  watermark_text: "",
  status: "Draft",
  total_marks: 40,
  sections: [],
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnySelector = (state: any) => any;

function mockBuilderStore(paper: typeof samplePaper | null, updateMetadata = vi.fn()) {
  mockStore.mockImplementation(((selector: AnySelector) => selector({
    currentPaper: paper,
    updateMetadata,
    estimatedDurationMinutes: 40,
  })) as typeof useBuilderStore);
}

describe("PaperSettings", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows 'No paper loaded' when no paper", () => {
    mockBuilderStore(null);
    render(<PaperSettings />);
    expect(screen.getByTestId("settings-no-paper")).toBeInTheDocument();
  });

  it("renders settings form when paper is loaded", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByTestId("paper-settings-form")).toBeInTheDocument();
  });

  it("displays paper title in title field", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByTestId("settings-title")).toHaveValue("Mock Paper");
  });

  it("displays subject in subject field", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByTestId("settings-subject")).toHaveValue("Biology");
  });

  it("displays board in board select", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByTestId("settings-board")).toHaveValue("AQA");
  });

  it("displays qualification level in level select", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByTestId("settings-level")).toHaveValue("A_Level");
  });

  it("calls updateMetadata on title field blur", async () => {
    const updateMetadata = vi.fn().mockResolvedValue(undefined);
    mockBuilderStore(samplePaper, updateMetadata);
    render(<PaperSettings />);
    const input = screen.getByTestId("settings-title");
    fireEvent.change(input, { target: { value: "Updated Title" } });
    fireEvent.blur(input);
    await waitFor(() => {
      expect(updateMetadata).toHaveBeenCalledWith(
        expect.objectContaining({ title: "Updated Title" })
      );
    });
  });

  it("toggles tiered mode on toggle click", async () => {
    const updateMetadata = vi.fn().mockResolvedValue(undefined);
    mockBuilderStore(samplePaper, updateMetadata);
    render(<PaperSettings />);
    const toggle = screen.getByTestId("settings-tiered-mode-toggle");
    fireEvent.click(toggle);
    await waitFor(() => {
      expect(updateMetadata).toHaveBeenCalledWith(
        expect.objectContaining({ tiered_mode: true })
      );
    });
  });

  it("shows auto duration note when not overridden", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByText(/Auto:/)).toBeInTheDocument();
  });

  it("renders status select with default Draft", () => {
    mockBuilderStore(samplePaper);
    render(<PaperSettings />);
    expect(screen.getByTestId("settings-status")).toHaveValue("Draft");
  });
});
