/**
 * VersionHistory.tsx — Version history panel for the paper builder.
 *
 * Displays all versions of a paper in reverse chronological order.
 * Each row shows: version number, label, timestamp, trigger type.
 * Actions per row: "Restore" (with confirmation dialog).
 * Header action: "Save Version" to create an explicitly named snapshot.
 *
 * Props:
 *   paperId        — ID of the current PaperBuild
 *   onRestore      — called after a version is restored (to refresh the canvas)
 *   className      — optional CSS classes
 */

import React, { useState, useEffect, useCallback } from "react";
import type { PaperVersionListItem } from "../../types/paper_build";
import { paperBuilderService } from "../../services/paperBuilder";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface VersionHistoryProps {
  paperId: number;
  onRestore?: () => void;
  className?: string;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatDate(isoString?: string | null): string {
  if (!isoString) return "—";
  const d = new Date(isoString);
  return d.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function triggerLabel(trigger?: string | null): string {
  const map: Record<string, string> = {
    auto: "Auto-save",
    manual: "Manual save",
    export: "Export",
    final: "Marked final",
    restore_checkpoint: "Before restore",
  };
  return map[trigger ?? ""] ?? trigger ?? "Unknown";
}

// ---------------------------------------------------------------------------
// Save version dialog
// ---------------------------------------------------------------------------

interface SaveDialogProps {
  onSave: (label: string) => void;
  onCancel: () => void;
  saving: boolean;
}

function SaveDialog({ onSave, onCancel, saving }: SaveDialogProps) {
  const [label, setLabel] = useState("");

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      role="dialog"
      aria-modal="true"
      aria-label="Save version"
    >
      <div className="bg-white rounded-lg shadow-xl w-80 p-5">
        <h3 className="text-sm font-semibold text-gray-900 mb-3">Save Version</h3>
        <input
          type="text"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="e.g. v1 — First Draft"
          maxLength={300}
          autoFocus
          className="w-full px-3 py-2 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500 mb-4"
          data-testid="version-label-input"
          onKeyDown={(e) => {
            if (e.key === "Enter" && label.trim()) onSave(label.trim());
            if (e.key === "Escape") onCancel();
          }}
        />
        <div className="flex justify-end gap-2">
          <button
            onClick={onCancel}
            className="px-3 py-1.5 text-xs text-gray-600 hover:text-gray-900"
            data-testid="version-save-cancel"
          >
            Cancel
          </button>
          <button
            onClick={() => label.trim() && onSave(label.trim())}
            disabled={!label.trim() || saving}
            className="px-4 py-1.5 text-xs font-medium rounded bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-60"
            data-testid="version-save-confirm"
          >
            {saving ? "Saving..." : "Save"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Restore confirmation
// ---------------------------------------------------------------------------

interface RestoreConfirmProps {
  version: PaperVersionListItem;
  onConfirm: () => void;
  onCancel: () => void;
  restoring: boolean;
}

function RestoreConfirm({ version, onConfirm, onCancel, restoring }: RestoreConfirmProps) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      role="dialog"
      aria-modal="true"
    >
      <div className="bg-white rounded-lg shadow-xl w-96 p-5">
        <h3 className="text-sm font-semibold text-gray-900 mb-2">Restore Version?</h3>
        <p className="text-xs text-gray-600 mb-4">
          Your current paper will be saved as a checkpoint before restoring{" "}
          <strong>{version.version_label || `Version ${version.version_number}`}</strong>.
          You can undo the restore by reverting to that checkpoint.
        </p>
        <div className="flex justify-end gap-2">
          <button
            onClick={onCancel}
            className="px-3 py-1.5 text-xs text-gray-600 hover:text-gray-900"
            data-testid="restore-cancel-btn"
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            disabled={restoring}
            className="px-4 py-1.5 text-xs font-medium rounded bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-60"
            data-testid="restore-confirm-btn"
          >
            {restoring ? "Restoring..." : "Restore"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Version row
// ---------------------------------------------------------------------------

interface VersionRowProps {
  version: PaperVersionListItem;
  onRestoreClick: (version: PaperVersionListItem) => void;
  isSelected: boolean;
  onSelect: (version: PaperVersionListItem) => void;
}

function VersionRow({ version, onRestoreClick, isSelected, onSelect }: VersionRowProps) {
  const isAutoSave = version.trigger === "auto";
  const isCheckpoint = version.trigger === "restore_checkpoint";

  return (
    <div
      className={`flex items-center gap-3 px-4 py-3 border-b last:border-b-0 cursor-pointer hover:bg-gray-50 transition-colors ${
        isSelected ? "bg-indigo-50" : ""
      }`}
      onClick={() => onSelect(version)}
      data-testid={`version-row-${version.id}`}
    >
      {/* Version number + label */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-gray-700">
            v{version.version_number}
          </span>
          {version.version_label && (
            <span className="text-xs text-gray-600 truncate">
              {version.version_label}
            </span>
          )}
          {isAutoSave && (
            <span className="text-xs px-1.5 py-0.5 rounded bg-gray-100 text-gray-500">
              Auto
            </span>
          )}
          {isCheckpoint && (
            <span className="text-xs px-1.5 py-0.5 rounded bg-blue-50 text-blue-600">
              Checkpoint
            </span>
          )}
        </div>
        <div className="flex items-center gap-3 mt-0.5">
          <span className="text-xs text-gray-400">{formatDate(version.created_at)}</span>
          {version.question_count !== undefined && version.question_count !== null && (
            <span className="text-xs text-gray-400">
              {version.question_count} Q
            </span>
          )}
          {version.total_marks !== undefined && version.total_marks !== null && (
            <span className="text-xs text-gray-400">
              {version.total_marks} marks
            </span>
          )}
        </div>
      </div>

      {/* Restore action */}
      <button
        onClick={(e) => {
          e.stopPropagation();
          onRestoreClick(version);
        }}
        className="shrink-0 px-2 py-1 text-xs text-indigo-600 hover:text-indigo-800 hover:bg-indigo-50 rounded"
        data-testid={`restore-version-btn-${version.id}`}
      >
        Restore
      </button>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function VersionHistory({ paperId, onRestore, className = "" }: VersionHistoryProps) {
  const [versions, setVersions] = useState<PaperVersionListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [saving, setSaving] = useState(false);
  const [restoreTarget, setRestoreTarget] = useState<PaperVersionListItem | null>(null);
  const [restoring, setRestoring] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState<PaperVersionListItem | null>(null);

  const loadVersions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await paperBuilderService.listVersions(paperId);
      setVersions(result);
    } catch {
      setError("Failed to load version history.");
    } finally {
      setLoading(false);
    }
  }, [paperId]);

  useEffect(() => {
    loadVersions();
  }, [loadVersions]);

  const handleSave = useCallback(
    async (label: string) => {
      setSaving(true);
      try {
        await paperBuilderService.saveVersion(paperId, label);
        setShowSaveDialog(false);
        await loadVersions();
      } catch {
        setError("Failed to save version.");
      } finally {
        setSaving(false);
      }
    },
    [paperId, loadVersions]
  );

  const handleRestoreConfirm = useCallback(async () => {
    if (!restoreTarget) return;
    setRestoring(true);
    try {
      await paperBuilderService.restoreVersion(paperId, restoreTarget.id);
      setRestoreTarget(null);
      await loadVersions();
      onRestore?.();
    } catch {
      setError("Restore failed. Please try again.");
    } finally {
      setRestoring(false);
    }
  }, [paperId, restoreTarget, loadVersions, onRestore]);

  return (
    <div
      className={`bg-white border border-gray-200 rounded-lg shadow-sm ${className}`}
      data-testid="version-history-panel"
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
        <h3 className="text-sm font-semibold text-gray-900">Version History</h3>
        <div className="flex items-center gap-2">
          <button
            onClick={loadVersions}
            disabled={loading}
            className="text-xs text-gray-400 hover:text-gray-600"
            title="Refresh"
            data-testid="version-refresh-btn"
          >
            Refresh
          </button>
          <button
            onClick={() => setShowSaveDialog(true)}
            className="px-3 py-1.5 text-xs font-medium rounded bg-indigo-600 text-white hover:bg-indigo-700"
            data-testid="save-version-btn"
          >
            Save Version
          </button>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="px-4 py-2 text-xs text-red-700 bg-red-50" role="alert">
          {error}
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="px-4 py-6 text-center text-xs text-gray-400" data-testid="version-loading">
          Loading versions...
        </div>
      )}

      {/* Empty state */}
      {!loading && versions.length === 0 && (
        <div className="px-4 py-6 text-center text-xs text-gray-400" data-testid="version-empty">
          No versions saved yet. Click "Save Version" to create the first snapshot.
        </div>
      )}

      {/* Version list */}
      {!loading && versions.length > 0 && (
        <div className="divide-y divide-gray-100" role="list" aria-label="Version history">
          {versions.map((v) => (
            <VersionRow
              key={v.id}
              version={v}
              isSelected={selectedVersion?.id === v.id}
              onSelect={setSelectedVersion}
              onRestoreClick={setRestoreTarget}
            />
          ))}
        </div>
      )}

      {/* Dialogs */}
      {showSaveDialog && (
        <SaveDialog
          onSave={handleSave}
          onCancel={() => setShowSaveDialog(false)}
          saving={saving}
        />
      )}
      {restoreTarget && (
        <RestoreConfirm
          version={restoreTarget}
          onConfirm={handleRestoreConfirm}
          onCancel={() => setRestoreTarget(null)}
          restoring={restoring}
        />
      )}
    </div>
  );
}

export default VersionHistory;
