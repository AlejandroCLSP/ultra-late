/**
 * Phase 12 — Unit tests for AddToCollection component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { AddToCollection } from "../../components/paper-builder/AddToCollection";

vi.mock("../../services/collections", () => ({
  collectionsService: {
    list: vi.fn().mockResolvedValue([
      { id: 1, name: "Year 11 Mock", description: null, question_count: 5, updated_at: "2026-04-04T00:00:00Z" },
      { id: 2, name: "Calculus", description: null, question_count: 3, updated_at: "2026-04-03T00:00:00Z" },
    ]),
    create: vi.fn().mockResolvedValue({ id: 3, name: "New Collection", question_ids: [], question_count: 0, updated_at: "2026-04-04T00:00:00Z" }),
    addQuestions: vi.fn().mockResolvedValue({ id: 1, question_ids: [10, 11], question_count: 2 }),
  },
}));

describe("AddToCollection", () => {
  const mockComplete = vi.fn();
  const mockCancel = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the heading with question count", async () => {
    render(
      <AddToCollection
        questionIds={[10, 11]}
        onComplete={mockComplete}
        onCancel={mockCancel}
      />
    );
    await waitFor(() => {
      expect(screen.getByText(/add 2 questions to collection/i)).toBeInTheDocument();
    });
  });

  it("renders loading state initially", () => {
    render(
      <AddToCollection questionIds={[10]} onComplete={mockComplete} onCancel={mockCancel} />
    );
    expect(screen.getByText(/loading collections/i)).toBeInTheDocument();
  });

  it("renders collection options after loading", async () => {
    render(
      <AddToCollection questionIds={[10]} onComplete={mockComplete} onCancel={mockCancel} />
    );
    await waitFor(() => {
      expect(screen.getByText(/year 11 mock/i)).toBeInTheDocument();
      expect(screen.getByText(/calculus/i)).toBeInTheDocument();
    });
  });

  it("renders 'Create new collection' option", async () => {
    render(
      <AddToCollection questionIds={[10]} onComplete={mockComplete} onCancel={mockCancel} />
    );
    await waitFor(() => {
      expect(screen.getByText(/\+ create new collection/i)).toBeInTheDocument();
    });
  });

  it("renders Add and Cancel buttons", async () => {
    render(
      <AddToCollection questionIds={[10]} onComplete={mockComplete} onCancel={mockCancel} />
    );
    await waitFor(() => {
      expect(screen.getByText("Add")).toBeInTheDocument();
      expect(screen.getByText("Cancel")).toBeInTheDocument();
    });
  });

  it("Cancel button calls onCancel", async () => {
    render(
      <AddToCollection questionIds={[10]} onComplete={mockComplete} onCancel={mockCancel} />
    );
    await waitFor(() => screen.getByText("Cancel"));
    screen.getByText("Cancel").click();
    expect(mockCancel).toHaveBeenCalled();
  });

  it("singular question count is grammatically correct", async () => {
    render(
      <AddToCollection questionIds={[10]} onComplete={mockComplete} onCancel={mockCancel} />
    );
    await waitFor(() => {
      expect(screen.getByText(/add 1 question to collection/i)).toBeInTheDocument();
    });
  });
});
