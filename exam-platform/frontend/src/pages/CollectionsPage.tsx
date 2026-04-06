/**
 * pages/CollectionsPage.tsx — Named collections page.
 *
 * Phase 12: full backend persistence. Single-user collections only.
 *
 * Sharing is a deferred feature — no sharing UI present.
 * // TODO (deferred): sharing — ShareModal and sharing controls would appear here.
 */

import { useState, useEffect, useCallback } from "react";
import { collectionsService, type CollectionListItem } from "../services/collections";
import { CollectionDetail } from "../components/collections/CollectionDetail";
import { Button } from "../components/shared/Button";
import { Badge } from "../components/shared/Badge";
import { EmptyState } from "../components/shared/EmptyState";

type View = { type: "list" } | { type: "detail"; collectionId: number };

export function CollectionsPage() {
  const [view, setView] = useState<View>({ type: "list" });
  const [collections, setCollections] = useState<CollectionListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCollections = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await collectionsService.list();
      setCollections(data);
    } catch {
      setError("Failed to load collections.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (view.type === "list") {
      loadCollections();
    }
  }, [view, loadCollections]);

  const handleCreate = async () => {
    const name = window.prompt("Collection name:");
    if (!name?.trim()) return;
    const description = window.prompt("Description (optional):") ?? undefined;
    try {
      const created = await collectionsService.create({
        name: name.trim(),
        description: description?.trim() || undefined,
      });
      setView({ type: "detail", collectionId: created.id });
    } catch {
      setError("Failed to create collection.");
    }
  };

  const handleDelete = async (id: number, name: string) => {
    if (!window.confirm(`Delete collection "${name}"? This cannot be undone.`)) return;
    try {
      await collectionsService.delete(id);
      await loadCollections();
    } catch {
      setError("Failed to delete collection.");
    }
  };

  const handleRename = async (id: number, currentName: string) => {
    const newName = window.prompt("New name:", currentName);
    if (!newName?.trim() || newName.trim() === currentName) return;
    try {
      await collectionsService.update(id, { name: newName.trim() });
      await loadCollections();
    } catch {
      setError("Failed to rename collection.");
    }
  };

  // Detail view
  if (view.type === "detail") {
    return (
      <CollectionDetail
        collectionId={view.collectionId}
        onBack={() => setView({ type: "list" })}
      />
    );
  }

  // List view
  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Collections</h1>
          <p className="text-sm text-gray-500 mt-1">
            Organise questions by topic, class, or any grouping you choose.
          </p>
        </div>
        <Button onClick={handleCreate}>New Collection</Button>
      </div>

      {/* TODO (deferred): sharing — sharing controls would appear here when enabled */}

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded mb-4 text-sm">
          {error}
          <button onClick={() => setError(null)} className="ml-2 underline">
            Dismiss
          </button>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <div className="animate-spin h-6 w-6 border-2 border-blue-600 border-t-transparent rounded-full" />
          <span className="ml-2 text-gray-500">Loading collections...</span>
        </div>
      ) : collections.length === 0 ? (
        <EmptyState
          icon="collection"
          title="No collections yet"
          description="Create a collection to organise related questions or papers together for easy reference."
          actionLabel="Browse Questions"
          actionHref="/questions"
        />
      ) : (
        <div className="space-y-2">
          {collections.map((col) => (
            <div
              key={col.id}
              className="flex items-center justify-between bg-white border border-gray-200 rounded-lg px-4 py-3 hover:border-blue-200 hover:shadow-sm transition-all"
            >
              <button
                className="flex-1 text-left min-w-0"
                onClick={() => setView({ type: "detail", collectionId: col.id })}
              >
                <div className="flex items-center gap-2">
                  <span className="font-medium text-gray-900 truncate">{col.name}</span>
                  <Badge color="gray">
                    {col.question_count} q{col.question_count !== 1 ? "s" : ""}
                  </Badge>
                </div>
                {col.description && (
                  <p className="text-xs text-gray-500 mt-0.5 truncate">{col.description}</p>
                )}
                <p className="text-xs text-gray-400 mt-0.5">
                  Modified {new Date(col.updated_at).toLocaleDateString()}
                </p>
              </button>

              <div className="flex gap-2 ml-4 flex-shrink-0">
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleRename(col.id, col.name);
                  }}
                  className="text-xs text-gray-500 hover:text-blue-600 px-2 py-1 rounded hover:bg-gray-50"
                >
                  Rename
                </button>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDelete(col.id, col.name);
                  }}
                  className="text-xs text-gray-500 hover:text-red-600 px-2 py-1 rounded hover:bg-gray-50"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
