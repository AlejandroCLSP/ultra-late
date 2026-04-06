/**
 * T187 — Unit tests for DraftManager component.
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import DraftManager from "../../components/paper-builder/DraftManager";

vi.mock("../../store/builderStore", () => ({
  useBuilderStore: vi.fn(),
}));

import { useBuilderStore } from "../../store/builderStore";

const mockStore = vi.mocked(useBuilderStore);

const samplePaper = {
  id: 1,
  title: "Test Paper",
  sections: [],
  total_marks: 0,
  status: "Draft",
};

function mockBuilderStore(opts: {
  paper?: object | null;
  isDirty?: boolean;
  isSaving?: boolean;
  save?: () => Promise<void>;
}) {
  const {
    paper = samplePaper,
    isDirty = false,
    isSaving = false,
    save = vi.fn().mockResolvedValue(undefined),
  } = opts;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  mockStore.mockImplementation(((selector: (state: any) => any) => selector({
    currentPaper: paper,
    isDirty,
    isSaving,
    save,
  })) as typeof useBuilderStore);
}

describe("DraftManager", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders nothing when no paper is loaded", () => {
    mockBuilderStore({ paper: null });
    const { container } = render(<DraftManager />);
    expect(container.firstChild).toBeNull();
  });

  it("renders draft-manager container", () => {
    mockBuilderStore({});
    render(<DraftManager />);
    expect(screen.getByTestId("draft-manager")).toBeInTheDocument();
  });

  it("shows Up to date when not dirty and not saving", () => {
    mockBuilderStore({ isDirty: false, isSaving: false });
    render(<DraftManager />);
    expect(screen.getByTestId("up-to-date-indicator")).toBeInTheDocument();
  });

  it("shows Unsaved changes when isDirty is true", () => {
    mockBuilderStore({ isDirty: true, isSaving: false });
    render(<DraftManager />);
    expect(screen.getByTestId("unsaved-indicator")).toBeInTheDocument();
  });

  it("shows Saving when isSaving is true", () => {
    mockBuilderStore({ isSaving: true });
    render(<DraftManager />);
    expect(screen.getByTestId("saving-indicator")).toBeInTheDocument();
  });

  it("renders Save button", () => {
    mockBuilderStore({});
    render(<DraftManager />);
    expect(screen.getByTestId("save-draft-btn")).toBeInTheDocument();
  });

  it("calls save when Save button clicked", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    mockBuilderStore({ save });
    render(<DraftManager />);
    fireEvent.click(screen.getByTestId("save-draft-btn"));
    await waitFor(() => {
      expect(save).toHaveBeenCalledOnce();
    });
  });

  it("shows Saved indicator after successful save", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    mockBuilderStore({ save });
    render(<DraftManager />);
    fireEvent.click(screen.getByTestId("save-draft-btn"));
    await waitFor(() => {
      expect(screen.getByTestId("saved-indicator")).toBeInTheDocument();
    });
  });

  it("renders My Drafts link", () => {
    mockBuilderStore({});
    render(<DraftManager />);
    expect(screen.getByTestId("my-drafts-link")).toBeInTheDocument();
    expect(screen.getByTestId("my-drafts-link")).toHaveAttribute("href", "/builder/drafts");
  });
});
