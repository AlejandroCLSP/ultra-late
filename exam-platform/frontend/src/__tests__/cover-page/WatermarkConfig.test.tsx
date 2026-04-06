/**
 * WatermarkConfig.test.tsx — Unit tests for the WatermarkConfig component.
 *
 * Tests:
 * - Shows "No paper loaded" when no paper in store
 * - Renders form when paper is loaded
 * - Watermark option dropdown renders all options
 * - Selecting DRAFT shows DRAFT in preview
 * - Selecting none shows no-watermark preview
 * - Selecting Custom shows custom text input
 * - Custom text input blur triggers updateMetadata
 * - Header show toggle reveals institution name input
 * - Footer show toggle reveals footer fields
 * - Page number toggle visible when footer shown
 * - Paper title in footer field renders
 * - Confidentiality note in footer field renders
 * - Header alignment selector shows left/center/right
 * - Selecting watermark option immediately calls updateMetadata
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import WatermarkConfig from "../../components/paper-builder/WatermarkConfig";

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
  total_marks: 60,
  tiered_mode: false,
  watermark_text: null,
  status: "Draft",
  sections: [],
  cover_page_config: {},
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

describe("WatermarkConfig", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // ---- No paper state ----

  it("shows 'No paper loaded' when no paper in store", () => {
    mockBuilderStore(null);
    render(<WatermarkConfig />);
    expect(screen.getByTestId("watermark-no-paper")).toBeInTheDocument();
  });

  it("does not render form when no paper", () => {
    mockBuilderStore(null);
    render(<WatermarkConfig />);
    expect(
      screen.queryByTestId("watermark-config-form"),
    ).not.toBeInTheDocument();
  });

  // ---- Form renders ----

  it("renders watermark config form when paper is loaded", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    expect(screen.getByTestId("watermark-config-form")).toBeInTheDocument();
  });

  it("renders watermark option select", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    expect(screen.getByTestId("watermark-option-select")).toBeInTheDocument();
  });

  // ---- Watermark options ----

  it("watermark select contains all required options", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    const select = screen.getByTestId(
      "watermark-option-select",
    ) as HTMLSelectElement;
    const options = Array.from(select.options).map((o) => o.value);
    expect(options).toContain("none");
    expect(options).toContain("DRAFT");
    expect(options).toContain("MOCK EXAM");
    expect(options).toContain("NOT FOR DISTRIBUTION");
    expect(options).toContain("CONFIDENTIAL");
    expect(options).toContain("school_name");
    expect(options).toContain("custom");
  });

  it("Draft paper defaults to DRAFT option from store state", () => {
    const paper = { ...samplePaper, status: "Draft", watermark_text: null };
    mockBuilderStore(paper);
    render(<WatermarkConfig />);
    const select = screen.getByTestId(
      "watermark-option-select",
    ) as HTMLSelectElement;
    expect(select.value).toBe("DRAFT");
  });

  it("Final paper with no watermark_text defaults to none", () => {
    const paper = {
      ...samplePaper,
      status: "Final",
      watermark_text: null,
      cover_page_config: {},
    };
    mockBuilderStore(paper);
    render(<WatermarkConfig />);
    const select = screen.getByTestId(
      "watermark-option-select",
    ) as HTMLSelectElement;
    expect(select.value).toBe("none");
  });

  // ---- Preview tests ----

  it("none option shows no-watermark preview", () => {
    const paper = { ...samplePaper, status: "Final" };
    mockBuilderStore(paper);
    render(<WatermarkConfig />);

    const select = screen.getByTestId("watermark-option-select");
    fireEvent.change(select, { target: { value: "none" } });

    expect(screen.getByTestId("watermark-preview-none")).toBeInTheDocument();
  });

  it("DRAFT option shows active watermark preview with DRAFT text", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const select = screen.getByTestId("watermark-option-select");
    fireEvent.change(select, { target: { value: "DRAFT" } });

    const preview = screen.getByTestId("watermark-preview-active");
    expect(preview).toBeInTheDocument();
    expect(preview).toHaveTextContent("DRAFT");
  });

  it("MOCK EXAM option shows MOCK EXAM in preview", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    fireEvent.change(screen.getByTestId("watermark-option-select"), {
      target: { value: "MOCK EXAM" },
    });

    expect(screen.getByTestId("watermark-preview-active")).toHaveTextContent(
      "MOCK EXAM",
    );
  });

  it("CONFIDENTIAL option shows CONFIDENTIAL in preview", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    fireEvent.change(screen.getByTestId("watermark-option-select"), {
      target: { value: "CONFIDENTIAL" },
    });

    expect(screen.getByTestId("watermark-preview-active")).toHaveTextContent(
      "CONFIDENTIAL",
    );
  });

  // ---- Custom watermark ----

  it("selecting custom option reveals custom text input", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    fireEvent.change(screen.getByTestId("watermark-option-select"), {
      target: { value: "custom" },
    });

    expect(screen.getByTestId("custom-watermark-input")).toBeInTheDocument();
  });

  it("custom option not selected: no custom text input shown", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    // DRAFT selected, not custom
    fireEvent.change(screen.getByTestId("watermark-option-select"), {
      target: { value: "DRAFT" },
    });

    expect(
      screen.queryByTestId("custom-watermark-input"),
    ).not.toBeInTheDocument();
  });

  it("custom text appears in preview after input", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    fireEvent.change(screen.getByTestId("watermark-option-select"), {
      target: { value: "custom" },
    });

    const input = screen.getByTestId("custom-watermark-input");
    fireEvent.change(input, { target: { value: "PRACTICE ONLY" } });
    fireEvent.blur(input);

    expect(screen.getByTestId("watermark-preview-active")).toHaveTextContent(
      "PRACTICE ONLY",
    );
  });

  it("selecting watermark option calls updateMetadata", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<WatermarkConfig />);

    fireEvent.change(screen.getByTestId("watermark-option-select"), {
      target: { value: "MOCK EXAM" },
    });

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled());
    const call = updateMetadata.mock.calls[0][0];
    expect(call.watermark_text).toBe("MOCK EXAM");
  });

  // ---- Header branding ----

  it("header show toggle is visible", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    expect(screen.getByTestId("toggle-header-show")).toBeInTheDocument();
  });

  it("header institution name input hidden when header toggle is off", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    expect(
      screen.queryByTestId("header-institution-name-input"),
    ).not.toBeInTheDocument();
  });

  it("header institution name input visible when header toggle is on", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-header-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    expect(
      screen.getByTestId("header-institution-name-input"),
    ).toBeInTheDocument();
  });

  it("header alignment selector visible when header shown", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-header-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    expect(screen.getByTestId("header-alignment-select")).toBeInTheDocument();
  });

  it("header alignment has left, center, right options", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-header-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    const select = screen.getByTestId(
      "header-alignment-select",
    ) as HTMLSelectElement;
    const options = Array.from(select.options).map((o) => o.value);
    expect(options).toContain("left");
    expect(options).toContain("center");
    expect(options).toContain("right");
  });

  // ---- Footer branding ----

  it("footer show toggle is visible", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    expect(screen.getByTestId("toggle-footer-show")).toBeInTheDocument();
  });

  it("footer fields hidden when footer toggle is off", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);
    expect(
      screen.queryByTestId("footer-paper-title-input"),
    ).not.toBeInTheDocument();
  });

  it("footer paper title input visible when footer toggle is on", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-footer-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    expect(screen.getByTestId("footer-paper-title-input")).toBeInTheDocument();
  });

  it("footer page number toggle visible when footer shown", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-footer-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    expect(screen.getByTestId("toggle-footer-page-num")).toBeInTheDocument();
  });

  it("footer confidentiality note input visible when footer shown", () => {
    mockBuilderStore(samplePaper);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-footer-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    expect(screen.getByTestId("footer-conf-note-input")).toBeInTheDocument();
  });

  it("enabling header calls updateMetadata", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-header-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled());
    const call = updateMetadata.mock.calls[0][0];
    const cfg = call.cover_page_config as Record<string, unknown>;
    const branding = cfg.branding_config as Record<string, unknown>;
    expect(branding.header_show).toBe(true);
  });

  it("enabling footer calls updateMetadata", async () => {
    const updateMetadata = vi.fn();
    mockBuilderStore(samplePaper, updateMetadata);
    render(<WatermarkConfig />);

    const toggleBtn = screen
      .getByTestId("toggle-footer-show")
      .querySelector("button")!;
    fireEvent.click(toggleBtn);

    await waitFor(() => expect(updateMetadata).toHaveBeenCalled());
    const call = updateMetadata.mock.calls[0][0];
    const cfg = call.cover_page_config as Record<string, unknown>;
    const branding = cfg.branding_config as Record<string, unknown>;
    expect(branding.footer_show).toBe(true);
  });
});
