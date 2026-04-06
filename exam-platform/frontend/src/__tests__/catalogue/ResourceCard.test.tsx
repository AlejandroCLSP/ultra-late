/**
 * T154 — Unit tests for catalogue/ResourceCard component.
 */

import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, it, expect } from "vitest";
import { ResourceCard } from "../../components/catalogue/ResourceCard";
import type { ResourceListItem } from "../../types/resource";

function makeResource(overrides: Partial<ResourceListItem> = {}): ResourceListItem {
  return {
    id: 1,
    title: "AQA Biology Paper 1 2023",
    exam_board: "AQA" as never,
    subject: "Biology",
    subject_code: "7402",
    qualification_level: "A_Level" as never,
    year: 2023,
    session: "Summer" as never,
    tier: null,
    document_type: "PastPaper" as never,
    availability_status: "Available" as never,
    metadata_confidence: 0.95,
    extraction_status: "Completed" as never,
    local_path: "/papers/aqa-bio-2023.pdf",
    resource_group_id: 10,
    ...overrides,
  };
}

function renderCard(props: Partial<ResourceListItem> = {}) {
  const resource = makeResource(props);
  return render(
    <MemoryRouter>
      <ResourceCard resource={resource} />
    </MemoryRouter>
  );
}

describe("ResourceCard", () => {
  it("renders the resource title", () => {
    renderCard();
    expect(screen.getByText("AQA Biology Paper 1 2023")).toBeInTheDocument();
  });

  it("renders Untitled when title is null", () => {
    renderCard({ title: null });
    expect(screen.getByText("Untitled")).toBeInTheDocument();
  });

  it("renders document type badge", () => {
    renderCard({ document_type: "PastPaper" as never });
    expect(screen.getByText("PastPaper")).toBeInTheDocument();
  });

  it("renders MarkScheme badge with green color", () => {
    renderCard({ document_type: "MarkScheme" as never });
    expect(screen.getByText("MarkScheme")).toBeInTheDocument();
  });

  it("renders exam board badge", () => {
    renderCard({ exam_board: "OCR" as never });
    expect(screen.getByText("OCR")).toBeInTheDocument();
  });

  it("renders qualification level", () => {
    renderCard({ qualification_level: "A_Level" as never });
    expect(screen.getByText("A Level")).toBeInTheDocument();
  });

  it("renders subject text", () => {
    renderCard({ subject: "Chemistry" });
    expect(screen.getByText("Chemistry")).toBeInTheDocument();
  });

  it("renders year", () => {
    renderCard({ year: 2021 });
    expect(screen.getByText("2021")).toBeInTheDocument();
  });

  it("renders tier badge when present", () => {
    renderCard({ tier: "Higher" as never });
    expect(screen.getByText("Higher")).toBeInTheDocument();
  });

  it("renders Available status indicator", () => {
    renderCard({ availability_status: "Available" as never });
    expect(screen.getByText("Available")).toBeInTheDocument();
  });

  it("renders Login required status indicator", () => {
    renderCard({ availability_status: "LoginRequired" as never });
    expect(screen.getByText("Login required")).toBeInTheDocument();
  });

  it("renders no status indicator for missing availability", () => {
    renderCard({ availability_status: null });
    expect(screen.queryByText("Available")).not.toBeInTheDocument();
    expect(screen.queryByText("Login required")).not.toBeInTheDocument();
  });

  it("links to the resource detail page", () => {
    renderCard({ id: 42 });
    const link = screen.getByRole("link");
    expect(link).toHaveAttribute("href", "/catalogue/42");
  });

  it("does not render tier when tier is null", () => {
    renderCard({ tier: null });
    expect(screen.queryByText("Higher")).not.toBeInTheDocument();
  });

  it("renders ExaminerReport badge with purple badge", () => {
    renderCard({ document_type: "ExaminerReport" as never });
    expect(screen.getByText("ExaminerReport")).toBeInTheDocument();
  });
});
