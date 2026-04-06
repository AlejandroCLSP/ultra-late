/**
 * Phase 12 — Unit tests for CollectionDetail component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { CollectionDetail } from "../../components/collections/CollectionDetail";

// Mock the services
vi.mock("../../services/collections", () => ({
  collectionsService: {
    get: vi.fn().mockResolvedValue({
      id: 1,
      name: "Year 11 Mock Bank",
      description: "Test description",
      question_ids: [10, 11],
      question_count: 2,
      created_at: "2026-04-01T00:00:00Z",
      updated_at: "2026-04-04T00:00:00Z",
    }),
    update: vi.fn().mockResolvedValue({}),
    delete: vi.fn().mockResolvedValue(undefined),
    removeQuestion: vi.fn().mockResolvedValue({}),
  },
}));

vi.mock("../../services/questions", () => ({
  questionsService: {
    get: vi.fn().mockResolvedValue({
      id: 10,
      question_stem: "Sample question stem",
      question_type: "Structured",
      marks: 4,
      exam_board: "AQA",
      year: 2023,
      topic_tags: [],
      spec_point_ids: [],
      is_favourite: false,
      usage_count: 0,
      last_used_at: null,
    }),
  },
}));

describe("CollectionDetail", () => {
  const mockOnBack = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders loading state initially", () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    expect(screen.getByText(/loading collection/i)).toBeInTheDocument();
  });

  it("renders collection name after loading", async () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    await waitFor(() => {
      expect(screen.getByText("Year 11 Mock Bank")).toBeInTheDocument();
    });
  });

  it("renders back button linking to collections list", async () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /back to collections list/i })).toBeInTheDocument();
    });
  });

  it("shows description when present", async () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    await waitFor(() => {
      expect(screen.getByText("Test description")).toBeInTheDocument();
    });
  });

  it("shows Rename and Delete actions", async () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    await waitFor(() => {
      expect(screen.getByText(/rename/i)).toBeInTheDocument();
      expect(screen.getByText(/delete collection/i)).toBeInTheDocument();
    });
  });

  it("does NOT render a Share button (sharing is deferred)", async () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: /share/i })).not.toBeInTheDocument();
    });
  });

  it("calls onBack when back button clicked", async () => {
    render(<CollectionDetail collectionId={1} onBack={mockOnBack} />);
    await waitFor(() => {
      const backBtn = screen.getByRole("button", { name: /back to collections list/i });
      backBtn.click();
    });
    expect(mockOnBack).toHaveBeenCalled();
  });
});
