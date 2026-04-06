/**
 * VersionDiff.test.tsx — Unit tests for the VersionDiff component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { VersionDiff } from "../../components/paper-builder/VersionDiff";

// ---------------------------------------------------------------------------
// Mock
// ---------------------------------------------------------------------------

vi.mock("../../services/paperBuilder", () => ({
  paperBuilderService: {
    diffVersions: vi.fn(),
  },
}));

import { paperBuilderService } from "../../services/paperBuilder";
const mockDiffVersions = vi.mocked(paperBuilderService.diffVersions);

// ---------------------------------------------------------------------------
// Test data
// ---------------------------------------------------------------------------

const EMPTY_DIFF = {
  version_a_id: 1,
  version_b_id: 2,
  added: [],
  removed: [],
  reordered: [],
  metadata_changes: {},
};

const RICH_DIFF = {
  version_a_id: 1,
  version_b_id: 2,
  added: [{ question_id: 42, change_type: "added", to_position: 2 }],
  removed: [{ question_id: 17, change_type: "removed", from_position: 0 }],
  reordered: [
    { question_id: 5, change_type: "reordered", from_position: 0, to_position: 1 },
  ],
  metadata_changes: {
    title: { from: "Old Title", to: "New Title" },
  },
};

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("VersionDiff", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the diff panel", () => {
    mockDiffVersions.mockResolvedValue(EMPTY_DIFF);
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);
    expect(screen.getByTestId("version-diff-panel")).toBeInTheDocument();
  });

  it("shows loading state then renders no changes message", async () => {
    mockDiffVersions.mockResolvedValue(EMPTY_DIFF);
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);

    await waitFor(() =>
      expect(screen.getByTestId("diff-no-changes")).toBeInTheDocument()
    );
  });

  it("shows added questions in green rows", async () => {
    mockDiffVersions.mockResolvedValue(RICH_DIFF);
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);

    await waitFor(() =>
      expect(screen.getByTestId("diff-added-42")).toBeInTheDocument()
    );
  });

  it("shows removed questions in red rows", async () => {
    mockDiffVersions.mockResolvedValue(RICH_DIFF);
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);

    await waitFor(() =>
      expect(screen.getByTestId("diff-removed-17")).toBeInTheDocument()
    );
  });

  it("shows reordered questions", async () => {
    mockDiffVersions.mockResolvedValue(RICH_DIFF);
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);

    await waitFor(() =>
      expect(screen.getByTestId("diff-reordered-5")).toBeInTheDocument()
    );
  });

  it("shows metadata changes", async () => {
    mockDiffVersions.mockResolvedValue(RICH_DIFF);
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);

    await waitFor(() =>
      expect(screen.getByTestId("diff-metadata")).toBeInTheDocument()
    );
    expect(screen.getByText("Old Title")).toBeInTheDocument();
    expect(screen.getByText("New Title")).toBeInTheDocument();
  });

  it("shows error when diff fails", async () => {
    mockDiffVersions.mockRejectedValue(new Error("Server error"));
    render(<VersionDiff paperId={1} versionIdA={1} versionIdB={2} />);

    await waitFor(() =>
      expect(screen.getByText(/Failed to load diff/i)).toBeInTheDocument()
    );
  });

  it("calls diffVersions with correct arguments", async () => {
    mockDiffVersions.mockResolvedValue(EMPTY_DIFF);
    render(<VersionDiff paperId={5} versionIdA={10} versionIdB={20} />);

    await waitFor(() => expect(mockDiffVersions).toHaveBeenCalledWith(5, 10, 20));
  });
});
