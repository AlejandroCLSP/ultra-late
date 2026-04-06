/**
 * VersionDiff.tsx — Visual diff between two paper versions.
 *
 * Given two version IDs, fetches the diff from the API and renders:
 *   - Added questions (green)
 *   - Removed questions (red)
 *   - Reordered questions (blue, shows from/to position)
 *   - Metadata changes (grey, key:value pairs)
 *
 * Props:
 *   paperId       — ID of the PaperBuild
 *   versionIdA    — "from" version ID
 *   versionIdB    — "to" version ID
 *   className     — optional CSS classes
 */

import React, { useState, useEffect, useCallback } from "react";
import type { VersionDiff, VersionDiffItem } from "../../types/paper_build";
import { paperBuilderService } from "../../services/paperBuilder";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface VersionDiffProps {
  paperId: number;
  versionIdA: number;
  versionIdB: number;
  className?: string;
}

// ---------------------------------------------------------------------------
// Diff row components
// ---------------------------------------------------------------------------

interface DiffRowProps {
  item: VersionDiffItem;
}

function AddedRow({ item }: DiffRowProps) {
  return (
    <div
      className="flex items-center gap-3 px-4 py-2 bg-green-50 border-b border-green-100"
      data-testid={`diff-added-${item.question_id}`}
    >
      <span className="shrink-0 w-5 h-5 rounded-full bg-green-200 text-green-800 inline-flex items-center justify-center text-xs font-bold">
        +
      </span>
      <div className="flex-1 min-w-0">
        <span className="text-xs font-medium text-green-900">
          Q{item.question_id}
        </span>
        {item.to_position !== undefined && item.to_position !== null && (
          <span className="ml-2 text-xs text-green-600">
            at position {item.to_position + 1}
          </span>
        )}
      </div>
      <span className="shrink-0 text-xs px-1.5 py-0.5 rounded bg-green-100 text-green-700">
        Added
      </span>
    </div>
  );
}

function RemovedRow({ item }: DiffRowProps) {
  return (
    <div
      className="flex items-center gap-3 px-4 py-2 bg-red-50 border-b border-red-100"
      data-testid={`diff-removed-${item.question_id}`}
    >
      <span className="shrink-0 w-5 h-5 rounded-full bg-red-200 text-red-800 inline-flex items-center justify-center text-xs font-bold">
        −
      </span>
      <div className="flex-1 min-w-0">
        <span className="text-xs font-medium text-red-900">
          Q{item.question_id}
        </span>
        {item.from_position !== undefined && item.from_position !== null && (
          <span className="ml-2 text-xs text-red-600">
            was at position {item.from_position + 1}
          </span>
        )}
      </div>
      <span className="shrink-0 text-xs px-1.5 py-0.5 rounded bg-red-100 text-red-700">
        Removed
      </span>
    </div>
  );
}

function ReorderedRow({ item }: DiffRowProps) {
  return (
    <div
      className="flex items-center gap-3 px-4 py-2 bg-blue-50 border-b border-blue-100"
      data-testid={`diff-reordered-${item.question_id}`}
    >
      <span className="shrink-0 w-5 h-5 rounded-full bg-blue-200 text-blue-800 inline-flex items-center justify-center text-xs font-bold">
        ↕
      </span>
      <div className="flex-1 min-w-0">
        <span className="text-xs font-medium text-blue-900">
          Q{item.question_id}
        </span>
        {item.from_position !== undefined && item.to_position !== undefined &&
          item.from_position !== null && item.to_position !== null && (
          <span className="ml-2 text-xs text-blue-600">
            {item.from_position + 1} → {item.to_position + 1}
          </span>
        )}
      </div>
      <span className="shrink-0 text-xs px-1.5 py-0.5 rounded bg-blue-100 text-blue-700">
        Reordered
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Metadata changes
// ---------------------------------------------------------------------------

function MetadataChanges({ changes }: { changes: Record<string, { from: unknown; to: unknown }> }) {
  const entries = Object.entries(changes);
  if (entries.length === 0) return null;

  return (
    <div className="border-t border-gray-200 pt-2" data-testid="diff-metadata">
      <p className="px-4 py-2 text-xs font-semibold text-gray-500 uppercase tracking-wide">
        Metadata changes
      </p>
      {entries.map(([key, { from, to }]) => (
        <div key={key} className="flex items-center gap-2 px-4 py-1.5 text-xs text-gray-700">
          <span className="font-medium text-gray-800 capitalize">
            {key.replace(/_/g, " ")}:
          </span>
          <span className="text-red-600 line-through">{String(from)}</span>
          <span className="text-gray-400">→</span>
          <span className="text-green-600">{String(to)}</span>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function VersionDiff({
  paperId,
  versionIdA,
  versionIdB,
  className = "",
}: VersionDiffProps) {
  const [diff, setDiff] = useState<VersionDiff | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDiff = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await paperBuilderService.diffVersions(paperId, versionIdA, versionIdB);
      setDiff(result);
    } catch {
      setError("Failed to load diff.");
    } finally {
      setLoading(false);
    }
  }, [paperId, versionIdA, versionIdB]);

  useEffect(() => {
    if (versionIdA && versionIdB) {
      loadDiff();
    }
  }, [loadDiff, versionIdA, versionIdB]);

  const totalChanges = diff
    ? diff.added.length + diff.removed.length + diff.reordered.length
    : 0;

  return (
    <div
      className={`bg-white border border-gray-200 rounded-lg shadow-sm overflow-hidden ${className}`}
      data-testid="version-diff-panel"
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 bg-gray-50">
        <div>
          <h3 className="text-sm font-semibold text-gray-900">Version Diff</h3>
          <p className="text-xs text-gray-500 mt-0.5">
            v{versionIdA} → v{versionIdB}
          </p>
        </div>
        {diff && totalChanges === 0 && (
          <span className="text-xs text-green-700 font-medium">No changes</span>
        )}
        {diff && totalChanges > 0 && (
          <div className="flex items-center gap-3 text-xs">
            {diff.added.length > 0 && (
              <span className="text-green-700">+{diff.added.length} added</span>
            )}
            {diff.removed.length > 0 && (
              <span className="text-red-700">−{diff.removed.length} removed</span>
            )}
            {diff.reordered.length > 0 && (
              <span className="text-blue-700">{diff.reordered.length} reordered</span>
            )}
          </div>
        )}
      </div>

      {/* Loading */}
      {loading && (
        <div className="px-4 py-6 text-center text-xs text-gray-400" data-testid="diff-loading">
          Computing diff...
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="px-4 py-3 text-xs text-red-700 bg-red-50" role="alert">
          {error}
        </div>
      )}

      {/* Diff content */}
      {diff && (
        <div>
          {/* Added */}
          {diff.added.map((item) => (
            <AddedRow key={`added-${item.question_id}`} item={item} />
          ))}

          {/* Removed */}
          {diff.removed.map((item) => (
            <RemovedRow key={`removed-${item.question_id}`} item={item} />
          ))}

          {/* Reordered */}
          {diff.reordered.map((item) => (
            <ReorderedRow key={`reordered-${item.question_id}`} item={item} />
          ))}

          {/* No question changes */}
          {totalChanges === 0 && Object.keys(diff.metadata_changes).length === 0 && (
            <div className="px-4 py-6 text-center text-xs text-gray-400" data-testid="diff-no-changes">
              These two versions are identical.
            </div>
          )}

          {/* Metadata changes */}
          <MetadataChanges changes={diff.metadata_changes} />
        </div>
      )}
    </div>
  );
}

export default VersionDiff;
