/**
 * VersionHistory.test.tsx — Unit tests for the VersionHistory component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { VersionHistory } from "../../components/paper-builder/VersionHistory";

// ---------------------------------------------------------------------------
// Mock the paperBuilderService
// ---------------------------------------------------------------------------

vi.mock("../../services/paperBuilder", () => ({
  paperBuilderService: {
    listVersions: vi.fn(),
    saveVersion: vi.fn(),
    restoreVersion: vi.fn(),
  },
}));

import { paperBuilderService } from "../../services/paperBuilder";
const mockListVersions = vi.mocked(paperBuilderService.listVersions);
const mockSaveVersion = vi.mocked(paperBuilderService.saveVersion);
const mockRestoreVersion = vi.mocked(paperBuilderService.restoreVersion);

// ---------------------------------------------------------------------------
// Test data
// ---------------------------------------------------------------------------

const VERSIONS = [
  {
    id: 3,
    paper_build_id: 1,
    version_number: 3,
    version_label: "V2 - Second draft",
    trigger: "manual",
    question_count: 12,
    total_marks: 60,
    created_at: "2026-04-04T10:30:00Z",
  },
  {
    id: 2,
    paper_build_id: 1,
    version_number: 2,
    version_label: null,
    trigger: "auto",
    question_count: 10,
    total_marks: 50,
    created_at: "2026-04-04T10:00:00Z",
  },
  {
    id: 1,
    paper_build_id: 1,
    version_number: 1,
    version_label: "V1 - First draft",
    trigger: "manual",
    question_count: 8,
    total_marks: 40,
    created_at: "2026-04-04T09:00:00Z",
  },
];

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("VersionHistory", () => {
  const onRestore = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    mockListVersions.mockResolvedValue(VERSIONS);
  });

  it("renders the version history panel", async () => {
    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("version-history-panel"));
    expect(screen.getByTestId("version-history-panel")).toBeInTheDocument();
  });

  it("shows a loading state then renders versions", async () => {
    render(<VersionHistory paperId={1} onRestore={onRestore} />);

    await waitFor(() =>
      expect(screen.getByTestId("version-row-3")).toBeInTheDocument()
    );

    expect(screen.getByTestId("version-row-3")).toBeInTheDocument();
    expect(screen.getByTestId("version-row-2")).toBeInTheDocument();
    expect(screen.getByTestId("version-row-1")).toBeInTheDocument();
  });

  it("shows empty state when no versions exist", async () => {
    mockListVersions.mockResolvedValue([]);
    render(<VersionHistory paperId={1} onRestore={onRestore} />);

    await waitFor(() =>
      expect(screen.getByTestId("version-empty")).toBeInTheDocument()
    );
  });

  it("opens save dialog when 'Save Version' clicked", async () => {
    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("save-version-btn"));

    await userEvent.click(screen.getByTestId("save-version-btn"));
    expect(screen.getByTestId("version-label-input")).toBeInTheDocument();
  });

  it("closes save dialog on cancel", async () => {
    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("save-version-btn"));

    await userEvent.click(screen.getByTestId("save-version-btn"));
    await userEvent.click(screen.getByTestId("version-save-cancel"));

    await waitFor(() =>
      expect(screen.queryByTestId("version-label-input")).not.toBeInTheDocument()
    );
  });

  it("saves a version with a label", async () => {
    mockSaveVersion.mockResolvedValue({
      id: 4,
      paper_build_id: 1,
      version_number: 4,
      version_label: "V3 - Final",
      created_at: new Date().toISOString(),
    });
    mockListVersions.mockResolvedValue([
      ...VERSIONS,
      {
        id: 4,
        paper_build_id: 1,
        version_number: 4,
        version_label: "V3 - Final",
        trigger: "manual",
        created_at: new Date().toISOString(),
      },
    ]);

    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("save-version-btn"));

    await userEvent.click(screen.getByTestId("save-version-btn"));
    await userEvent.type(screen.getByTestId("version-label-input"), "V3 - Final");
    await userEvent.click(screen.getByTestId("version-save-confirm"));

    await waitFor(() => expect(mockSaveVersion).toHaveBeenCalledWith(1, "V3 - Final"));
  });

  it("shows restore confirmation dialog when restore clicked", async () => {
    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("version-row-1"));

    await userEvent.click(screen.getByTestId("restore-version-btn-1"));
    expect(screen.getByTestId("restore-confirm-btn")).toBeInTheDocument();
  });

  it("cancels restore when cancel button clicked", async () => {
    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("version-row-1"));

    await userEvent.click(screen.getByTestId("restore-version-btn-1"));
    await userEvent.click(screen.getByTestId("restore-cancel-btn"));

    await waitFor(() =>
      expect(screen.queryByTestId("restore-confirm-btn")).not.toBeInTheDocument()
    );
  });

  it("calls restoreVersion and onRestore callback after confirm", async () => {
    mockRestoreVersion.mockResolvedValue({
      id: 10,
      paper_build_id: 1,
      version_number: 4,
      version_label: "Before restore",
      trigger: "restore_checkpoint",
      created_at: new Date().toISOString(),
    });

    render(<VersionHistory paperId={1} onRestore={onRestore} />);
    await waitFor(() => screen.getByTestId("version-row-1"));

    await userEvent.click(screen.getByTestId("restore-version-btn-1"));
    await userEvent.click(screen.getByTestId("restore-confirm-btn"));

    await waitFor(() => expect(mockRestoreVersion).toHaveBeenCalledWith(1, 1));
    await waitFor(() => expect(onRestore).toHaveBeenCalled());
  });

  it("shows error when listVersions fails", async () => {
    mockListVersions.mockRejectedValue(new Error("Network error"));
    render(<VersionHistory paperId={1} onRestore={onRestore} />);

    await waitFor(() =>
      expect(screen.getByText(/Failed to load version history/i)).toBeInTheDocument()
    );
  });
});
