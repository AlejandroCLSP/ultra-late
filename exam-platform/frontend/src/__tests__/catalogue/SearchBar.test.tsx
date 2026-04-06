/**
 * T154 — Unit tests for catalogue/SearchBar component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { SearchBar } from "../../components/catalogue/SearchBar";

describe("SearchBar", () => {
  it("renders the search input", () => {
    render(<SearchBar value="" onChange={vi.fn()} />);
    expect(screen.getByRole("searchbox")).toBeInTheDocument();
  });

  it("displays the current value", () => {
    render(<SearchBar value="biology" onChange={vi.fn()} />);
    expect(screen.getByRole("searchbox")).toHaveValue("biology");
  });

  it("calls onChange when user types", () => {
    const onChange = vi.fn();
    render(<SearchBar value="" onChange={onChange} />);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "aqa" } });
    expect(onChange).toHaveBeenCalledWith("aqa");
  });

  it("renders the default placeholder", () => {
    render(<SearchBar value="" onChange={vi.fn()} />);
    expect(screen.getByPlaceholderText("Search by subject, board, year...")).toBeInTheDocument();
  });

  it("renders a custom placeholder", () => {
    render(<SearchBar value="" onChange={vi.fn()} placeholder="Search questions..." />);
    expect(screen.getByPlaceholderText("Search questions...")).toBeInTheDocument();
  });

  it("has aria-label for accessibility", () => {
    render(<SearchBar value="" onChange={vi.fn()} />);
    expect(screen.getByRole("searchbox", { name: "Search" })).toBeInTheDocument();
  });

  it("applies className to container", () => {
    const { container } = render(<SearchBar value="" onChange={vi.fn()} className="max-w-lg" />);
    expect(container.firstChild).toHaveClass("max-w-lg");
  });
});
