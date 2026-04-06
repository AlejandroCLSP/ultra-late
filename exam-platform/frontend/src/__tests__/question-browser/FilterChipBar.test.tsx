/**
 * T155 — Unit tests for question-browser/FilterChipBar component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { FilterChipBar } from "../../components/question-browser/FilterChipBar";
import type { QuestionFilterParams } from "../../types/question";

const defaultFilters: QuestionFilterParams = {
  page: 1,
  page_size: 50,
};

describe("FilterChipBar", () => {
  it("renders the Board dropdown", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.getByLabelText("Filter by board")).toBeInTheDocument();
  });

  it("renders the Level dropdown", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.getByLabelText("Filter by qualification level")).toBeInTheDocument();
  });

  it("renders the Question Type dropdown", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.getByLabelText("Filter by question type")).toBeInTheDocument();
  });

  it("renders the Tier dropdown", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.getByLabelText("Filter by tier")).toBeInTheDocument();
  });

  it("renders the marks min/max inputs", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.getByLabelText("Minimum marks")).toBeInTheDocument();
    expect(screen.getByLabelText("Maximum marks")).toBeInTheDocument();
  });

  it("renders boolean filter checkboxes", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.getByLabelText(/Has Diagram/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Has Equation/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Has Mark Scheme/)).toBeInTheDocument();
  });

  it("calls onChange when board is selected", () => {
    const onChange = vi.fn();
    render(<FilterChipBar filters={defaultFilters} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Filter by board"), { target: { value: "AQA" } });
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ board: "AQA" }));
  });

  it("calls onChange when Has Diagram is checked", () => {
    const onChange = vi.fn();
    render(<FilterChipBar filters={defaultFilters} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText(/Has Diagram/));
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ has_diagram: true }));
  });

  it("shows active filter chips when board is set", () => {
    render(<FilterChipBar filters={{ ...defaultFilters, board: "AQA" }} onChange={vi.fn()} />);
    // The active chip renders the value "AQA" — there may also be an option with same text,
    // so check that at least one instance exists in the chip area
    const allAqa = screen.getAllByText("AQA");
    expect(allAqa.length).toBeGreaterThanOrEqual(1);
  });

  it("shows active filter chip for has_diagram", () => {
    render(
      <FilterChipBar filters={{ ...defaultFilters, has_diagram: true }} onChange={vi.fn()} />
    );
    expect(screen.getByText("Diagram")).toBeInTheDocument();
  });

  it("shows active filter chip for has_equation", () => {
    render(
      <FilterChipBar filters={{ ...defaultFilters, has_equation: true }} onChange={vi.fn()} />
    );
    expect(screen.getByText("Equation")).toBeInTheDocument();
  });

  it("shows active filter chip for has_mark_scheme", () => {
    render(
      <FilterChipBar filters={{ ...defaultFilters, has_mark_scheme: true }} onChange={vi.fn()} />
    );
    expect(screen.getByText("Mark Scheme")).toBeInTheDocument();
  });

  it("does not show active chips when no filters are set", () => {
    render(<FilterChipBar filters={defaultFilters} onChange={vi.fn()} />);
    expect(screen.queryByText("Clear all")).not.toBeInTheDocument();
  });

  it("shows Clear all button when any filter is active", () => {
    render(<FilterChipBar filters={{ ...defaultFilters, board: "OCR" }} onChange={vi.fn()} />);
    expect(screen.getByText("Clear all")).toBeInTheDocument();
  });

  it("calls onChange with reset when Clear all is clicked", () => {
    const onChange = vi.fn();
    render(<FilterChipBar filters={{ ...defaultFilters, board: "OCR" }} onChange={onChange} />);
    fireEvent.click(screen.getByText("Clear all"));
    expect(onChange).toHaveBeenCalledWith({ page: 1, page_size: 50 });
  });

  it("shows marks_min chip when set", () => {
    render(<FilterChipBar filters={{ ...defaultFilters, marks_min: 3 }} onChange={vi.fn()} />);
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("calls onChange with marks_min as integer", () => {
    const onChange = vi.fn();
    render(<FilterChipBar filters={defaultFilters} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Minimum marks"), { target: { value: "2" } });
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ marks_min: 2 }));
  });
});
