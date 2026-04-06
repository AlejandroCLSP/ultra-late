/**
 * T187 — Unit tests for DuplicateWarning component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { DuplicateWarning } from "../../components/paper-builder/DuplicateWarning";
import type { DuplicateWarning as DuplicateWarningType } from "../../types/paper_build";

// Mock the builderStore (DuplicateWarning calls dismissDuplicateWarning)
vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnySelector = (state: any) => any;

function mockDismiss() {
  const dismiss = vi.fn();
  mockStore.mockImplementation(((selector: AnySelector) =>
    selector({ dismissDuplicateWarning: dismiss })) as typeof useBuilderStore);
  return dismiss;
}

function makeSimilarWarning(overrides: Partial<DuplicateWarningType> = {}): DuplicateWarningType {
  return {
    is_duplicate: true,
    similarity_score: 0.85,
    duplicate_type: "similar",
    message: "A similar question is already on the paper.",
    existing_question_id: 42,
    ...overrides,
  };
}

function makeExactWarning(): DuplicateWarningType {
  return {
    is_duplicate: true,
    similarity_score: 1.0,
    duplicate_type: "exact",
    message: "This question is already on the paper.",
    existing_question_id: 42,
  };
}

describe("DuplicateWarning (similar)", () => {
  beforeEach(() => {
    mockDismiss();
  });

  it("renders warning container", () => {
    render(<DuplicateWarning warning={makeSimilarWarning()} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByTestId("duplicate-warning")).toBeInTheDocument();
  });

  it("has role=alert for accessibility", () => {
    render(<DuplicateWarning warning={makeSimilarWarning()} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("displays the warning message text", () => {
    render(<DuplicateWarning warning={makeSimilarWarning({ message: "Very similar question found." })} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByText("Very similar question found.")).toBeInTheDocument();
  });

  it("shows similarity score for similar type", () => {
    render(<DuplicateWarning warning={makeSimilarWarning({ similarity_score: 0.85 })} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByTestId("similarity-score")).toBeInTheDocument();
    expect(screen.getByTestId("similarity-score")).toHaveTextContent("85%");
  });

  it("calls onAddAnyway when Add anyway clicked", () => {
    const onAddAnyway = vi.fn();
    render(<DuplicateWarning warning={makeSimilarWarning()} onAddAnyway={onAddAnyway} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByTestId("add-anyway-btn"));
    expect(onAddAnyway).toHaveBeenCalledOnce();
  });

  it("calls onCancel when Cancel clicked", () => {
    const onCancel = vi.fn();
    render(<DuplicateWarning warning={makeSimilarWarning()} onAddAnyway={vi.fn()} onCancel={onCancel} />);
    fireEvent.click(screen.getByTestId("cancel-duplicate-btn"));
    expect(onCancel).toHaveBeenCalledOnce();
  });
});

describe("DuplicateWarning (exact)", () => {
  beforeEach(() => { mockDismiss(); });

  it("shows exact duplicate type in testid element", () => {
    render(<DuplicateWarning warning={makeExactWarning()} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByTestId("duplicate-type")).toHaveTextContent("exact");
  });

  it("does not show Add Anyway for exact duplicates", () => {
    render(<DuplicateWarning warning={makeExactWarning()} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.queryByTestId("add-anyway-btn")).not.toBeInTheDocument();
  });

  it("does not show similarity score for exact duplicates", () => {
    render(<DuplicateWarning warning={makeExactWarning()} onAddAnyway={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.queryByTestId("similarity-score")).not.toBeInTheDocument();
  });
});
