/**
 * T187 — Unit tests for SectionHeader component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import SectionHeader from "../../components/paper-builder/SectionHeader";

describe("SectionHeader", () => {
  const defaultProps = {
    sectionId: 1,
    title: "Section A",
    marks: 20,
    onRename: vi.fn(),
    onDelete: vi.fn(),
  };

  it("renders section title", () => {
    render(<SectionHeader {...defaultProps} />);
    expect(screen.getByTestId("section-title")).toHaveTextContent("Section A");
  });

  it("renders section marks", () => {
    render(<SectionHeader {...defaultProps} marks={15} />);
    expect(screen.getByTestId("section-marks")).toHaveTextContent("15m");
  });

  it("shows input on title click", () => {
    render(<SectionHeader {...defaultProps} />);
    fireEvent.click(screen.getByTestId("section-title"));
    expect(screen.getByTestId("section-title-input")).toBeInTheDocument();
  });

  it("calls onRename on Enter with changed value", () => {
    const onRename = vi.fn();
    render(<SectionHeader {...defaultProps} onRename={onRename} />);
    fireEvent.click(screen.getByTestId("section-title"));
    const input = screen.getByTestId("section-title-input");
    fireEvent.change(input, { target: { value: "Section B" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onRename).toHaveBeenCalledWith(1, "Section B");
  });

  it("does not call onRename when title unchanged", () => {
    const onRename = vi.fn();
    render(<SectionHeader {...defaultProps} onRename={onRename} />);
    fireEvent.click(screen.getByTestId("section-title"));
    const input = screen.getByTestId("section-title-input");
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onRename).not.toHaveBeenCalled();
  });

  it("cancels edit on Escape key", () => {
    render(<SectionHeader {...defaultProps} />);
    fireEvent.click(screen.getByTestId("section-title"));
    const input = screen.getByTestId("section-title-input");
    fireEvent.change(input, { target: { value: "Changed" } });
    fireEvent.keyDown(input, { key: "Escape" });
    expect(screen.getByTestId("section-title")).toHaveTextContent("Section A");
  });

  it("calls onDelete when delete button is clicked", () => {
    const onDelete = vi.fn();
    render(<SectionHeader {...defaultProps} onDelete={onDelete} />);
    fireEvent.click(screen.getByTestId("delete-section-btn"));
    expect(onDelete).toHaveBeenCalledWith(1);
  });

  it("commits edit on blur", () => {
    const onRename = vi.fn();
    render(<SectionHeader {...defaultProps} onRename={onRename} />);
    fireEvent.click(screen.getByTestId("section-title"));
    const input = screen.getByTestId("section-title-input");
    fireEvent.change(input, { target: { value: "New Title" } });
    fireEvent.blur(input);
    expect(onRename).toHaveBeenCalledWith(1, "New Title");
  });
});
