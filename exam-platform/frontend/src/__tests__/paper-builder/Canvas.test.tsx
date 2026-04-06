/**
 * T187 — Unit tests for Canvas component.
 */

import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import Canvas from "../../components/paper-builder/Canvas";

// Mock all child components and dnd-kit to simplify testing
vi.mock("@dnd-kit/core", () => ({
  DndContext: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  closestCenter: vi.fn(),
  KeyboardSensor: vi.fn(),
  PointerSensor: vi.fn(),
  useSensor: vi.fn(),
  useSensors: vi.fn(() => []),
}));

vi.mock("@dnd-kit/sortable", () => ({
  SortableContext: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  sortableKeyboardCoordinates: vi.fn(),
  useSortable: vi.fn(() => ({
    attributes: {},
    listeners: {},
    setNodeRef: vi.fn(),
    transform: null,
    transition: null,
    isDragging: false,
  })),
  verticalListSortingStrategy: vi.fn(),
  arrayMove: vi.fn(),
}));

vi.mock("@dnd-kit/utilities", () => ({
  CSS: {
    Transform: { toString: vi.fn(() => "") },
  },
}));

vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

vi.mock("../../components/paper-builder/CanvasQuestion", () => ({
  default: ({ paperQuestion, questionNumber }: { paperQuestion: { id: number }, questionNumber: number }) => (
    <div data-testid={`canvas-question-${paperQuestion.id}`}>Q{questionNumber}</div>
  ),
}));

vi.mock("../../components/paper-builder/SectionHeader", () => ({
  default: ({ title }: { title: string }) => (
    <div data-testid="section-header">{title}</div>
  ),
}));

vi.mock("../../components/paper-builder/SectionManager", () => ({
  default: () => <button data-testid="add-section-btn">Add Section</button>,
}));

vi.mock("../../components/paper-builder/MarksCounter", () => ({
  default: () => <div data-testid="marks-counter">Marks</div>,
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnySelector = (state: any) => any;

function mockPaper(paper: Record<string, unknown> | null) {
  mockStore.mockImplementation(((selector: AnySelector) => selector({
    currentPaper: paper,
    removeQuestion: vi.fn(),
    reorderQuestions: vi.fn(),
    removeSection: vi.fn(),
    updateSection: vi.fn(),
  })) as typeof useBuilderStore);
}

const samplePaper = {
  id: 1,
  title: "AQA Biology Mock",
  board_attribution: "AQA",
  total_marks: 40,
  sections: [
    {
      id: 10,
      paper_build_id: 1,
      title: "Section A",
      order_index: 0,
      marks: 20,
      questions: [
        { id: 101, paper_section_id: 10, question_id: 1, order_index: 0, custom_marks: null, tier_assignment: null },
        { id: 102, paper_section_id: 10, question_id: 2, order_index: 1, custom_marks: null, tier_assignment: null },
      ],
    },
    {
      id: 11,
      paper_build_id: 1,
      title: "Section B",
      order_index: 1,
      marks: 20,
      questions: [],
    },
  ],
};

describe("Canvas", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows empty state when no paper loaded", () => {
    mockPaper(null);
    render(<Canvas />);
    expect(screen.getByTestId("canvas-empty")).toBeInTheDocument();
  });

  it("shows No paper loaded text", () => {
    mockPaper(null);
    render(<Canvas />);
    expect(screen.getByText("No paper loaded")).toBeInTheDocument();
  });

  it("renders paper title when paper is loaded", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByText("AQA Biology Mock")).toBeInTheDocument();
  });

  it("renders board attribution", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByText("AQA")).toBeInTheDocument();
  });

  it("renders the paper canvas container", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByTestId("paper-canvas")).toBeInTheDocument();
  });

  it("renders sections", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByTestId("section-10")).toBeInTheDocument();
    expect(screen.getByTestId("section-11")).toBeInTheDocument();
  });

  it("renders question cards in section", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByTestId("canvas-question-101")).toBeInTheDocument();
    expect(screen.getByTestId("canvas-question-102")).toBeInTheDocument();
  });

  it("shows empty section placeholder when section has no questions", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByTestId("section-empty")).toBeInTheDocument();
  });

  it("shows no sections placeholder when paper has no sections", () => {
    mockPaper({ ...samplePaper, sections: [] });
    render(<Canvas />);
    expect(screen.getByTestId("canvas-no-sections")).toBeInTheDocument();
  });

  it("renders marks counter component", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByTestId("marks-counter")).toBeInTheDocument();
  });

  it("renders add section button", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    expect(screen.getByTestId("add-section-btn")).toBeInTheDocument();
  });

  it("assigns sequential question numbers across sections", () => {
    mockPaper(samplePaper);
    render(<Canvas />);
    // Q1 and Q2 in section A
    expect(screen.getByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("Q2")).toBeInTheDocument();
  });
});
