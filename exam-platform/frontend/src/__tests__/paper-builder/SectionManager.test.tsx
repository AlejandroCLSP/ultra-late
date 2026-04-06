/**
 * T187 — Unit tests for SectionManager component and helpers.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import SectionManager, { getNextSectionName } from "../../components/paper-builder/SectionManager";

// Mock the builderStore
vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

describe("getNextSectionName", () => {
  it("returns Section A when no sections exist", () => {
    expect(getNextSectionName([])).toBe("Section A");
  });

  it("returns Section B when Section A exists", () => {
    expect(getNextSectionName(["Section A"])).toBe("Section B");
  });

  it("returns Section C when A and B exist", () => {
    expect(getNextSectionName(["Section A", "Section B"])).toBe("Section C");
  });

  it("falls back to numeric name when all letters used", () => {
    const allSections = ["Section A", "Section B", "Section C", "Section D", "Section E", "Section F"];
    const result = getNextSectionName(allSections);
    expect(result).toMatch(/Section \d+/);
  });

  it("skips a used letter and picks the next available", () => {
    expect(getNextSectionName(["Section A", "Section C"])).toBe("Section B");
  });
});

describe("SectionManager", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the Add Section button", () => {
    const addSection = vi.fn();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mockStore.mockImplementation(((selector: (state: any) => any) => selector({
      currentPaper: { sections: [] },
      addSection,
    })) as typeof useBuilderStore);
    render(<SectionManager onAddSection={vi.fn()} />);
    expect(screen.getByTestId("add-section-btn")).toBeInTheDocument();
  });

  it("calls addSection with auto-generated name on click", async () => {
    const addSection = vi.fn().mockResolvedValue(undefined);
    const onAddSection = vi.fn();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mockStore.mockImplementation(((selector: (state: any) => any) => selector({
      currentPaper: { sections: [] },
      addSection,
    })) as typeof useBuilderStore);
    render(<SectionManager onAddSection={onAddSection} />);
    fireEvent.click(screen.getByTestId("add-section-btn"));
    await vi.waitFor(() => {
      expect(addSection).toHaveBeenCalledWith({ title: "Section A" });
    });
  });

  it("uses Section B when Section A already exists", async () => {
    const addSection = vi.fn().mockResolvedValue(undefined);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    mockStore.mockImplementation(((selector: (state: any) => any) => selector({
      currentPaper: { sections: [{ title: "Section A" }] },
      addSection,
    })) as typeof useBuilderStore);
    render(<SectionManager onAddSection={vi.fn()} />);
    fireEvent.click(screen.getByTestId("add-section-btn"));
    await vi.waitFor(() => {
      expect(addSection).toHaveBeenCalledWith({ title: "Section B" });
    });
  });
});
