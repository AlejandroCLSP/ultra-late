/**
 * components/collections/CollectionDetail.tsx — Collection detail view.
 *
 * Shows a single collection: name, description, question list.
 * Actions: rename, delete, remove questions, add from browser.
 *
 * No sharing UI in this phase — sharing is a deferred feature.
 * // TODO (deferred): sharing — ShareModal would appear here when sharing is enabled.
 */

import { useState, useEffect, useCallback } from "react";
import { collectionsService, type CollectionDetail as CollectionDetailType } from "../../services/collections";
import { questionsService } from "../../services/questions";
import type { QuestionListItem } from "../../types/question";
import { Button } from "../shared/Button";
import { Badge } from "../shared/Badge";

interface CollectionDetailProps {
  collectionId: number;
  onBack: () => void;
}

export function CollectionDetail({ collectionId, onBack }: CollectionDetailProps) {
  const [collection, setCollection] = useState<CollectionDetailType | null>(null);
  const [questions, setQuestions] = useState<QuestionListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isRenaming, setIsRenaming] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");

  const loadCollection = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const col = await collectionsService.get(collectionId);
      setCollection(col);
      setNewName(col.name);
      setNewDescription(col.description ?? "");

      // Load question details if collection has questions
      if (col.question_ids.length > 0) {
        const questionDetails: QuestionListItem[] = [];
        // Fetch each question (batching would be better but works for now)
        for (const qid of col.question_ids) {
          try {
            const q = await questionsService.get(qid);
            questionDetails.push(q as unknown as QuestionListItem);
          } catch {
            // Question may have been deleted — skip silently
          }
        }
        setQuestions(questionDetails);
      } else {
        setQuestions([]);
      }
    } catch {
      setError("Failed to load collection.");
    } finally {
      setLoading(false);
    }
  }, [collectionId]);

  useEffect(() => {
    loadCollection();
  }, [loadCollection]);

  const handleRename = async () => {
    if (!newName.trim()) return;
    try {
      await collectionsService.update(collectionId, {
        name: newName.trim(),
        description: newDescription.trim() || undefined,
      });
      setIsRenaming(false);
      await loadCollection();
    } catch {
      setError("Failed to update collection.");
    }
  };

  const handleRemoveQuestion = async (questionId: number) => {
    if (!window.confirm("Remove this question from the collection?")) return;
    try {
      await collectionsService.removeQuestion(collectionId, questionId);
      await loadCollection();
    } catch {
      setError("Failed to remove question.");
    }
  };

  const handleDelete = async () => {
    if (!collection) return;
    if (!window.confirm(`Delete collection "${collection.name}"? This cannot be undone.`)) return;
    try {
      await collectionsService.delete(collectionId);
      onBack();
    } catch {
      setError("Failed to delete collection.");
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16">
        <div className="animate-spin h-6 w-6 border-2 border-blue-600 border-t-transparent rounded-full" />
        <span className="ml-2 text-gray-500">Loading collection...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600 mb-4">{error}</p>
        <Button onClick={loadCollection}>Retry</Button>
      </div>
    );
  }

  if (!collection) return null;

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="flex items-start justify-between mb-6">
        <button
          onClick={onBack}
          className="text-sm text-blue-600 hover:text-blue-800 flex items-center gap-1 mb-2"
          aria-label="Back to collections list"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          All Collections
        </button>
      </div>

      {isRenaming ? (
        <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 mb-6">
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Collection Name
          </label>
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2 text-sm mb-3 focus:ring-2 focus:ring-blue-500"
            autoFocus
            aria-label="Collection name"
          />
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Description (optional)
          </label>
          <textarea
            value={newDescription}
            onChange={(e) => setNewDescription(e.target.value)}
            className="w-full border border-gray-300 rounded px-3 py-2 text-sm mb-3 focus:ring-2 focus:ring-blue-500"
            rows={2}
            aria-label="Collection description"
          />
          <div className="flex gap-2">
            <Button onClick={handleRename} disabled={!newName.trim()}>
              Save
            </Button>
            <Button
              onClick={() => setIsRenaming(false)}
              className="bg-white border-gray-300 text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <div className="mb-6">
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-2xl font-bold text-gray-900">{collection.name}</h1>
            <Badge color="gray">
              {collection.question_count} question{collection.question_count !== 1 ? "s" : ""}
            </Badge>
          </div>
          {collection.description && (
            <p className="text-sm text-gray-500">{collection.description}</p>
          )}
          <p className="text-xs text-gray-400 mt-1">
            Last modified: {new Date(collection.updated_at).toLocaleDateString()}
          </p>

          {/* Actions */}
          <div className="flex gap-2 mt-3">
            <button
              onClick={() => setIsRenaming(true)}
              className="text-sm text-gray-500 hover:text-blue-600 underline"
            >
              Rename
            </button>
            <button
              onClick={handleDelete}
              className="text-sm text-gray-500 hover:text-red-600 underline"
            >
              Delete Collection
            </button>
          </div>

          {/* TODO (deferred): sharing — ShareModal would appear here */}
        </div>
      )}

      {/* Question list */}
      <div>
        <h2 className="text-lg font-semibold text-gray-800 mb-3">Questions</h2>

        {questions.length === 0 ? (
          <div className="text-center py-12 border-2 border-dashed border-gray-200 rounded-lg">
            <p className="text-gray-500">No questions in this collection yet.</p>
            <p className="text-sm text-gray-400 mt-1">
              Add questions from the Question Browser or Paper Builder.
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {questions.map((q) => (
              <div
                key={q.id}
                className="flex items-start justify-between bg-white border border-gray-200 rounded-lg px-4 py-3 gap-3"
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    {q.question_type && (
                      <Badge color="blue">{q.question_type}</Badge>
                    )}
                    {q.marks && (
                      <Badge color="gray">{q.marks} mk</Badge>
                    )}
                    {q.exam_board && (
                      <Badge color="indigo">{q.exam_board}</Badge>
                    )}
                    {q.year && (
                      <span className="text-xs text-gray-400">{q.year}</span>
                    )}
                  </div>
                  <p className="text-sm text-gray-700 line-clamp-2">
                    {q.question_stem ?? (
                      <span className="text-gray-400 italic">No preview</span>
                    )}
                  </p>
                </div>
                <button
                  onClick={() => handleRemoveQuestion(q.id)}
                  className="flex-shrink-0 text-xs text-gray-400 hover:text-red-600 transition-colors px-2 py-1 rounded"
                  aria-label={`Remove question ${q.id} from collection`}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
