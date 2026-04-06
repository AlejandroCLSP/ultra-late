/**
 * T187 — Unit tests for SmartSuggest component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import SmartSuggest from "../../components/paper-builder/SmartSuggest";

vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

const sampleSection = {
  id: 10,
  order_index: 0,
  title: "Section A",
  marks: 0,
  paper_build_id: 1,
  questions: [],
};

const sampleSuggestions = {
  suggestions: [
    { question_id: 1, reason: "Covers spec point 4.3.2", spec_point_code: "4.3.2", marks: 4, question_type: "Structured" },
    { question_id: 2, reason: "Balances difficulty", spec_point_code: null, marks: 6, question_type: "ExtendedWriting" },
  ],
  total_suggestions: 2,
};

function mockBuilderStore(opts: {
  paper?: object | null;
  suggestions?: typeof sampleSuggestions | null;
  isLoading?: boolean;
  loadSuggestions?: () => void;
  addQuestion?: () => Promise<void>;
}) {
  const {
    paper = { id: 1, sections: [sampleSection] },
    suggestions = null,
    isLoading = false,
    loadSuggestions = vi.fn(),
    addQuestion = vi.fn().mockResolvedValue(undefined),
  } = opts;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  mockStore.mockImplementation(((selector: (state: any) => any) => selector({
    currentPaper: paper,
    smartSuggestions: suggestions,
    isSuggestionsLoading: isLoading,
    loadSuggestions,
    addQuestion,
  })) as typeof useBuilderStore);
}

describe("SmartSuggest", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders smart-suggest container", () => {
    mockBuilderStore({});
    render(<SmartSuggest />);
    expect(screen.getByTestId("smart-suggest")).toBeInTheDocument();
  });

  it("shows Suggest Questions button when no suggestions loaded", () => {
    mockBuilderStore({});
    render(<SmartSuggest />);
    expect(screen.getByTestId("suggest-questions-btn")).toBeInTheDocument();
  });

  it("disables Suggest Questions button when no paper", () => {
    mockBuilderStore({ paper: null });
    render(<SmartSuggest />);
    expect(screen.getByTestId("suggest-questions-btn")).toBeDisabled();
  });

  it("calls loadSuggestions when button clicked", () => {
    const loadSuggestions = vi.fn();
    mockBuilderStore({ loadSuggestions });
    render(<SmartSuggest />);
    fireEvent.click(screen.getByTestId("suggest-questions-btn"));
    expect(loadSuggestions).toHaveBeenCalledOnce();
  });

  it("shows loading state when fetching", () => {
    mockBuilderStore({ isLoading: true });
    render(<SmartSuggest />);
    expect(screen.getByTestId("suggestions-loading")).toBeInTheDocument();
  });

  it("renders suggestion cards when suggestions are loaded", () => {
    mockBuilderStore({ suggestions: sampleSuggestions });
    render(<SmartSuggest />);
    expect(screen.getByTestId("suggestions-list")).toBeInTheDocument();
    expect(screen.getByTestId("suggestion-card-1")).toBeInTheDocument();
    expect(screen.getByTestId("suggestion-card-2")).toBeInTheDocument();
  });

  it("shows suggestion reason text", () => {
    mockBuilderStore({ suggestions: sampleSuggestions });
    render(<SmartSuggest />);
    expect(screen.getByText("Covers spec point 4.3.2")).toBeInTheDocument();
  });

  it("shows spec point code", () => {
    mockBuilderStore({ suggestions: sampleSuggestions });
    render(<SmartSuggest />);
    expect(screen.getByText("4.3.2")).toBeInTheDocument();
  });

  it("shows Add All button when suggestions exist", () => {
    mockBuilderStore({ suggestions: sampleSuggestions });
    render(<SmartSuggest />);
    expect(screen.getByTestId("add-all-suggestions-btn")).toBeInTheDocument();
  });

  it("shows empty message when suggestions list is empty", () => {
    mockBuilderStore({ suggestions: { suggestions: [], total_suggestions: 0 } });
    render(<SmartSuggest />);
    expect(screen.getByText(/good coverage/i)).toBeInTheDocument();
  });

  it("shows refresh button when suggestions loaded", () => {
    mockBuilderStore({ suggestions: sampleSuggestions });
    render(<SmartSuggest />);
    expect(screen.getByTestId("refresh-suggestions-btn")).toBeInTheDocument();
  });
});
