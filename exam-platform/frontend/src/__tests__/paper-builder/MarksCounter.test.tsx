/**
 * T187 — Unit tests for MarksCounter component.
 */

import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import MarksCounter from "../../components/paper-builder/MarksCounter";

// Mock the builderStore
vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnySelector = (state: any) => any;

function mockBuilderState(totalMarks: number, estimatedDurationMinutes: number) {
  mockStore.mockImplementation(((selector: AnySelector) =>
    selector({ totalMarks, estimatedDurationMinutes })) as typeof useBuilderStore);
}

describe("MarksCounter", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders marks-counter container", () => {
    mockBuilderState(40, 40);
    render(<MarksCounter />);
    expect(screen.getByTestId("marks-counter")).toBeInTheDocument();
  });

  it("displays total marks value", () => {
    mockBuilderState(60, 60);
    render(<MarksCounter />);
    expect(screen.getByTestId("total-marks")).toHaveTextContent("60");
  });

  it("displays estimated duration in minutes", () => {
    mockBuilderState(45, 45);
    render(<MarksCounter />);
    expect(screen.getByTestId("estimated-duration")).toHaveTextContent("45 min");
  });

  it("shows 0 when no questions added", () => {
    mockBuilderState(0, 0);
    render(<MarksCounter />);
    expect(screen.getByTestId("total-marks")).toHaveTextContent("0");
    expect(screen.getByTestId("estimated-duration")).toHaveTextContent("0 min");
  });

  it("accepts a className prop", () => {
    mockBuilderState(10, 10);
    const { container } = render(<MarksCounter className="custom-class" />);
    expect(container.firstChild).toHaveClass("custom-class");
  });
});
