/**
 * T154 — Unit tests for catalogue/FilterSidebar component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { FilterSidebar } from "../../components/catalogue/FilterSidebar";
import type { CatalogueFilterParams } from "../../types/resource";

const defaultFilters: CatalogueFilterParams = {
  page: 1,
  page_size: 50,
};

describe("FilterSidebar", () => {
  it("renders the Filters heading", () => {
    render(<FilterSidebar filters={defaultFilters} onChange={vi.fn()} resultCount={0} />);
    expect(screen.getByText("Filters")).toBeInTheDocument();
  });

  it("displays the result count", () => {
    render(<FilterSidebar filters={defaultFilters} onChange={vi.fn()} resultCount={42} />);
    expect(screen.getByText("42 results")).toBeInTheDocument();
  });

  it("renders all filter sections", () => {
    render(<FilterSidebar filters={defaultFilters} onChange={vi.fn()} resultCount={0} />);
    expect(screen.getByText("Exam Board")).toBeInTheDocument();
    expect(screen.getByText("Subject")).toBeInTheDocument();
    expect(screen.getByText("Level")).toBeInTheDocument();
    expect(screen.getByText("Year")).toBeInTheDocument();
    expect(screen.getByText("Document Type")).toBeInTheDocument();
    expect(screen.getByText("Tier")).toBeInTheDocument();
    expect(screen.getByText("Session")).toBeInTheDocument();
  });

  it("calls onChange when board is selected", () => {
    const onChange = vi.fn();
    render(<FilterSidebar filters={defaultFilters} onChange={onChange} resultCount={0} />);
    // Use the select by its id since htmlFor associates the label
    const boardSelect = screen.getByRole("combobox", { name: "Exam Board" });
    fireEvent.change(boardSelect, { target: { value: "AQA" } });
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ board: "AQA", page: 1 })
    );
  });

  it("calls onChange when subject is typed", () => {
    const onChange = vi.fn();
    render(<FilterSidebar filters={defaultFilters} onChange={onChange} resultCount={0} />);
    const subjectInput = screen.getByPlaceholderText("e.g. Biology");
    fireEvent.change(subjectInput, { target: { value: "Chemistry" } });
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ subject: "Chemistry", page: 1 })
    );
  });

  it("calls onChange with reset filters when Clear all is clicked", () => {
    const onChange = vi.fn();
    render(<FilterSidebar filters={{ ...defaultFilters, board: "AQA" }} onChange={onChange} resultCount={5} />);
    fireEvent.click(screen.getByText("Clear all filters"));
    expect(onChange).toHaveBeenCalledWith({ page: 1, page_size: 50 });
  });

  it("shows current filter values", () => {
    render(
      <FilterSidebar
        filters={{ ...defaultFilters, board: "AQA" }}
        onChange={vi.fn()}
        resultCount={0}
      />
    );
    const boardSelect = screen.getByRole("combobox", { name: "Exam Board" }) as HTMLSelectElement;
    expect(boardSelect.value).toBe("AQA");
  });

  it("calls onChange with year as integer", () => {
    const onChange = vi.fn();
    render(<FilterSidebar filters={defaultFilters} onChange={onChange} resultCount={0} />);
    const yearInput = screen.getByRole("spinbutton", { name: "Year" });
    fireEvent.change(yearInput, { target: { value: "2022" } });
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ year: 2022 })
    );
  });

  it("clears year filter when input is cleared", () => {
    const onChange = vi.fn();
    render(
      <FilterSidebar filters={{ ...defaultFilters, year: 2022 }} onChange={onChange} resultCount={0} />
    );
    const yearInput = screen.getByRole("spinbutton", { name: "Year" });
    fireEvent.change(yearInput, { target: { value: "" } });
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ year: undefined })
    );
  });
});
