/**
 * components/paper-builder/AddToCollection.tsx — Add question(s) to a collection.
 *
 * Used from:
 *   - Context menu / right-click on a question in the canvas
 *   - Bulk action on selected questions
 *
 * Shows a dropdown of existing collections (with option to create a new one).
 * Calls collectionsService.addQuestions() to persist.
 */

import { useState, useEffect, useRef } from "react";
import { collectionsService, type CollectionListItem } from "../../services/collections";

interface AddToCollectionProps {
  /** IDs of questions to add to the selected collection */
  questionIds: number[];
  /** Called after successfully adding questions */
  onComplete?: () => void;
  /** Called when panel is dismissed without action */
  onCancel?: () => void;
}

export function AddToCollection({ questionIds, onComplete, onCancel }: AddToCollectionProps) {
  const [collections, setCollections] = useState<CollectionListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState<number | "new" | "">("");
  const [newName, setNewName] = useState("");
  const [adding, setAdding] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    collectionsService
      .list()
      .then(setCollections)
      .catch(() => setError("Failed to load collections."))
      .finally(() => setLoading(false));
  }, []);

  // Close on click outside
  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        onCancel?.();
      }
    };
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [onCancel]);

  const handleAdd = async () => {
    if (adding) return;
    if (!selectedId) return;

    setAdding(true);
    setError(null);

    try {
      let collectionId: number;

      if (selectedId === "new") {
        if (!newName.trim()) {
          setError("Collection name is required.");
          setAdding(false);
          return;
        }
        const created = await collectionsService.create({ name: newName.trim() });
        collectionId = created.id;
      } else {
        collectionId = Number(selectedId);
      }

      await collectionsService.addQuestions(collectionId, questionIds);
      setSuccess(true);
      setTimeout(() => {
        onComplete?.();
      }, 800);
    } catch {
      setError("Failed to add to collection.");
    } finally {
      setAdding(false);
    }
  };

  if (success) {
    return (
      <div
        ref={panelRef}
        className="bg-white border border-green-200 rounded-lg shadow-lg p-4 min-w-48"
        role="status"
      >
        <div className="flex items-center gap-2 text-green-700">
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
          </svg>
          <span className="text-sm font-medium">
            Added {questionIds.length} question{questionIds.length !== 1 ? "s" : ""}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div
      ref={panelRef}
      className="bg-white border border-gray-200 rounded-lg shadow-lg p-4 min-w-56"
      role="dialog"
      aria-label="Add to collection"
    >
      <h3 className="text-sm font-semibold text-gray-800 mb-3">
        Add {questionIds.length} question{questionIds.length !== 1 ? "s" : ""} to collection
      </h3>

      {loading ? (
        <div className="text-xs text-gray-400 py-2">Loading collections...</div>
      ) : (
        <>
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value === "new" ? "new" : e.target.value ? Number(e.target.value) : "")}
            className="w-full text-sm border border-gray-300 rounded px-2 py-1.5 mb-2 focus:ring-2 focus:ring-blue-500"
            aria-label="Select collection"
            autoFocus
          >
            <option value="">Select collection...</option>
            {collections.map((col) => (
              <option key={col.id} value={col.id}>
                {col.name} ({col.question_count} questions)
              </option>
            ))}
            <option value="new">+ Create new collection</option>
          </select>

          {selectedId === "new" && (
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Collection name"
              className="w-full text-sm border border-gray-300 rounded px-2 py-1.5 mb-2 focus:ring-2 focus:ring-blue-500"
              onKeyDown={(e) => e.key === "Enter" && handleAdd()}
              aria-label="New collection name"
            />
          )}

          {error && (
            <p className="text-xs text-red-600 mb-2">{error}</p>
          )}

          <div className="flex gap-2">
            <button
              onClick={handleAdd}
              disabled={adding || !selectedId || (selectedId === "new" && !newName.trim())}
              className="flex-1 text-sm bg-blue-600 text-white rounded px-3 py-1.5 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {adding ? "Adding..." : "Add"}
            </button>
            <button
              onClick={onCancel}
              className="text-sm text-gray-500 hover:text-gray-700 px-2"
            >
              Cancel
            </button>
          </div>
        </>
      )}
    </div>
  );
}
