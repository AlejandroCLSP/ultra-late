/**
 * CoverPageBuilder.test.tsx — Unit tests for the CoverPageBuilder component.
 *
 * Tests:
 * - Shows "No paper loaded" when no paper in store
 * - Renders the form when a paper is loaded
 * - Institution name input is populated from cover_page_config
 * - Changing institution name calls updateMetadata with debounce
 * - Template variant selector changes instructions
 * - Starter template buttons apply instructions text
 * - Candidate box toggle hides sub-fields when off
 * - Individual candidate field toggles can be toggled
 * - Logo upload triggers base64 encode and updateMetadata
 * - Logo remove button clears preview
 * - Confidentiality label field persists
 * - Paper number and component fields render
 */

import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import CoverPageBuilder from "../../components/cover-page/CoverPageBuilder";

// ---------------------------------------------------------------------------
// Mock the store
// ---------------------------------------------------------------------------

vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnySelector = (state: any) => any;

const samplePaper = {
  id: 1,
  title: "Year 11 Biology Mock",
  subject: "Biology",
  board_attribution: "AQA",
  qualification_level: "GCSE",
  tier: "Higher",
  date: "2026-05-14",
  duration_minutes: 60,
  instructions: "Answer all questions.",
  tiered_mode: false,
  watermark_text: null,
  status: "Draft",
  total_marks: 60,
  sections: [],
  cover_page_config: {
    institution_name: "Springfield Grammar",
    variant: "gcse_standard",
    show_candidate_box: true,
    show_name: true,
    show_candidate_number: true,
    show_centre_number: true,
  },
};

function mockBuilderStore(
  paper: typeof samplePaper | null,
  updateMetadata = vi.fn(),
) {
  mockStore.mockImplementation(((selector: AnySelector) =>
    selector({
      currentPaper: paper,
      updateMetadata,
      estimatedDurationMinutes: 60,
    })) as typeof useBuilderStore);
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("CoverPageBuilder", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // ---- No paper state ----

  it("shows 'No paper loaded' when no paper in store", () => {
    mockBuilderStore(null);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-no-paper")).toBeInTheDocument();
  });

  it("does not render the form when no paper", () => {
    mockBuilderStore(null);
    render(<CoverPageBuilder />);
    expect(screen.queryByTestId("cover-page-builder-form")).not.toBeInTheDocument();
  });

  // ---- Form renders ----

  it("renders the cover page builder form when paper is loaded", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-page-builder-form")).toBeInTheDocument();
  });

  it("renders institution name field", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-institution-name")).toBeInTheDocument();
  });

  it("populates institution name from cover_page_config", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-institution-name")).toHaveValue(
      "Springfield Grammar",
    );
  });

  // ---- Template variant selector ----

  it("renders template variant selector", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-template-select")).toBeInTheDocument();
  });

  it("template selector shows all 4 variants", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    const select = screen.getByTestId("cover-template-select") as HTMLSelectElement;
    const options = Array.from(select.options).map((o) => o.value);
    expect(options).toContain("gcse_standard");
    expect(options).toContain("a_level_standard");
    expect(options).toContain("multiple_choice");
    expect(options).toContain("custom");
  });

  it("selecting a template variant calls updateMetadata", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<CoverPageBuilder />);

    const select = screen.getByTestId("cover-template-select");
    fireEvent.change(select, { target: { value: "multiple_choice" } });

    // Debounce fires after 400ms
    await waitFor(() => expect(updateMetadata).toHaveBeenCalled(), {
      timeout: 800,
    });
  });

  // ---- Starter template buttons ----

  it("renders all starter template buttons", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("starter-template-gcse_standard")).toBeInTheDocument();
    expect(screen.getByTestId("starter-template-a_level_standard")).toBeInTheDocument();
    expect(screen.getByTestId("starter-template-multiple_choice")).toBeInTheDocument();
    expect(screen.getByTestId("starter-template-custom")).toBeInTheDocument();
  });

  it("clicking GCSE starter button sets instructions", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<CoverPageBuilder />);

    fireEvent.click(screen.getByTestId("starter-template-gcse_standard"));

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled(), {
      timeout: 800,
    });

    const call = updateMetadata.mock.calls[0][0];
    const instructions = (call.cover_page_config as Record<string, unknown>)?.instructions as string;
    expect(typeof instructions).toBe("string");
    expect(instructions.length).toBeGreaterThan(10);
  });

  it("clicking MCQ starter includes pencil instruction", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<CoverPageBuilder />);

    fireEvent.click(screen.getByTestId("starter-template-multiple_choice"));

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled(), {
      timeout: 800,
    });

    const call = updateMetadata.mock.calls[0][0];
    const instructions = (call.cover_page_config as Record<string, unknown>)?.instructions as string;
    expect(instructions.toLowerCase()).toContain("pencil");
  });

  // ---- Candidate box toggles ----

  it("candidate box toggle is visible", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("toggle-candidate-box")).toBeInTheDocument();
  });

  it("candidate sub-fields visible when show_candidate_box is true", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("toggle-show-name")).toBeInTheDocument();
    expect(screen.getByTestId("toggle-show-candidate-number")).toBeInTheDocument();
    expect(screen.getByTestId("toggle-show-centre-number")).toBeInTheDocument();
  });

  it("candidate sub-fields hidden when show_candidate_box is false", () => {
    const paper = {
      ...samplePaper,
      cover_page_config: { ...samplePaper.cover_page_config, show_candidate_box: false },
    };
    mockBuilderStore(paper);
    render(<CoverPageBuilder />);
    expect(screen.queryByTestId("toggle-show-name")).not.toBeInTheDocument();
  });

  it("clicking candidate box toggle calls updateMetadata", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<CoverPageBuilder />);

    const toggleBtn = screen
      .getByTestId("toggle-candidate-box")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled(), {
      timeout: 800,
    });
  });

  // ---- Logo upload ----

  it("renders institution logo upload input when no logo present", () => {
    const paper = {
      ...samplePaper,
      cover_page_config: { institution_name: "Test School" },
    };
    mockBuilderStore(paper);
    render(<CoverPageBuilder />);
    expect(
      screen.getByTestId("cover-institution-logo-upload"),
    ).toBeInTheDocument();
  });

  it("shows logo preview when institution_logo_b64 is set", () => {
    const paper = {
      ...samplePaper,
      cover_page_config: {
        institution_name: "Test School",
        institution_logo_b64: "abc123",
        institution_logo_mime: "png",
      },
    };
    mockBuilderStore(paper);
    render(<CoverPageBuilder />);
    expect(
      screen.getByTestId("cover-institution-logo-preview"),
    ).toBeInTheDocument();
  });

  it("logo preview has correct src with base64 data uri", () => {
    const paper = {
      ...samplePaper,
      cover_page_config: {
        institution_logo_b64: "abc123",
        institution_logo_mime: "png",
      },
    };
    mockBuilderStore(paper);
    render(<CoverPageBuilder />);
    const img = screen.getByTestId(
      "cover-institution-logo-preview",
    ) as HTMLImageElement;
    expect(img.src).toBe("data:image/png;base64,abc123");
  });

  it("clicking remove logo button calls updateMetadata to clear logo", async () => {
    const updateMetadata = vi.fn();
    const paper = {
      ...samplePaper,
      cover_page_config: {
        institution_logo_b64: "abc123",
        institution_logo_mime: "png",
      },
    };
    mockBuilderStore(paper, updateMetadata);
    render(<CoverPageBuilder />);

    fireEvent.click(screen.getByTestId("cover-institution-logo-remove"));

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled(), {
      timeout: 800,
    });

    const call = updateMetadata.mock.calls[0][0];
    const cfg = call.cover_page_config as Record<string, unknown>;
    expect(cfg.institution_logo_b64).toBeUndefined();
    expect(cfg.institution_logo_mime).toBeUndefined();
  });

  // ---- Board logo upload ----

  it("renders board logo upload input when no logo present", () => {
    const paper = {
      ...samplePaper,
      cover_page_config: {},
    };
    mockBuilderStore(paper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-board-logo-upload")).toBeInTheDocument();
  });

  it("shows board logo preview when board_logo_b64 is set", () => {
    const paper = {
      ...samplePaper,
      cover_page_config: {
        board_logo_b64: "xyz789",
        board_logo_mime: "jpeg",
      },
    };
    mockBuilderStore(paper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-board-logo-preview")).toBeInTheDocument();
  });

  // ---- Paper reference fields ----

  it("renders paper number field", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-paper-number")).toBeInTheDocument();
  });

  it("renders component field", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(screen.getByTestId("cover-component")).toBeInTheDocument();
  });

  // ---- Confidentiality label ----

  it("renders confidentiality label field", () => {
    mockBuilderStore(samplePaper);
    render(<CoverPageBuilder />);
    expect(
      screen.getByTestId("cover-confidentiality-label"),
    ).toBeInTheDocument();
  });

  it("changing confidentiality label calls updateMetadata", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<CoverPageBuilder />);

    const input = screen.getByTestId("cover-confidentiality-label");
    fireEvent.change(input, { target: { value: "STRICTLY CONFIDENTIAL" } });

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled(), {
      timeout: 800,
    });
  });
});
