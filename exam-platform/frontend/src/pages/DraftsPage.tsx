/**
 * DraftsPage.tsx — "My Drafts" page listing saved paper builds.
 *
 * Features:
 * - List of saved papers (title, subject, board, marks, status, last modified)
 * - "Open" button to continue editing
 * - "Delete" button with confirmation
 * - "New Paper" button
 */

import React, { useEffect, useState } from "react";
import { paperBuilderService } from "../services/paperBuilder";
import { useBuilderStore } from "../store/builderStore";
import type { PaperBuildList } from "../types/paper_build";
import { EmptyState } from "../components/shared/EmptyState";

// ---------------------------------------------------------------------------
// New paper modal
// ---------------------------------------------------------------------------

interface NewPaperModalProps {
  onClose: () => void;
  onCreate: (title: string, subject: string) => Promise<void>;
}

const NewPaperModal: React.FC<NewPaperModalProps> = ({ onClose, onCreate }) => {
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setIsCreating(true);
    try {
      await onCreate(title.trim(), subject.trim());
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      data-testid="new-paper-modal"
    >
      <div className="bg-white rounded-xl shadow-2xl max-w-md w-full mx-4 p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">New Paper</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Title <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full text-sm px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-indigo-400"
              placeholder="e.g. AQA Biology Paper 1 Mock"
              required
              autoFocus
              data-testid="new-paper-title"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Subject</label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full text-sm px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-indigo-400"
              placeholder="e.g. Biology"
              data-testid="new-paper-subject"
            />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isCreating || !title.trim()}
              className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
              data-testid="create-paper-btn"
            >
              {isCreating ? "Creating..." : "Create Paper"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Draft card
// ---------------------------------------------------------------------------

interface DraftCardProps {
  paper: PaperBuildList;
  onOpen: (id: number) => void;
  onDelete: (id: number) => void;
}

const DraftCard: React.FC<DraftCardProps> = ({ paper, onOpen, onDelete }) => {
  const [confirmDelete, setConfirmDelete] = useState(false);

  const statusColor: Record<string, string> = {
    Draft: "bg-amber-100 text-amber-700",
    Final: "bg-green-100 text-green-700",
    Archived: "bg-gray-100 text-gray-600",
  };

  const updatedAt = paper.updated_at
    ? new Date(paper.updated_at).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : null;

  return (
    <div
      className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm hover:shadow-md transition-shadow"
      data-testid={`draft-card-${paper.id}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <h3 className="font-semibold text-gray-900 truncate" data-testid="draft-title">
            {paper.title}
          </h3>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-gray-500">
            {paper.subject && <span>{paper.subject}</span>}
            {paper.board_attribution && <span>{paper.board_attribution}</span>}
            {paper.qualification_level && <span>{paper.qualification_level}</span>}
            <span className="font-medium text-gray-700">{paper.total_marks}m</span>
          </div>
          {updatedAt && (
            <p className="mt-1 text-xs text-gray-400">Last modified {updatedAt}</p>
          )}
        </div>

        {/* Status badge */}
        <span
          className={`flex-shrink-0 text-xs font-medium px-2 py-0.5 rounded-full ${statusColor[paper.status] ?? "bg-gray-100 text-gray-600"}`}
          data-testid="draft-status"
        >
          {paper.status}
        </span>
      </div>

      {/* Actions */}
      <div className="mt-3 flex items-center gap-2">
        <button
          type="button"
          onClick={() => onOpen(paper.id)}
          className="flex-1 text-sm font-medium px-3 py-1.5 rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 transition-colors"
          data-testid="open-draft-btn"
        >
          Open
        </button>

        {confirmDelete ? (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => onDelete(paper.id)}
              className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-red-600 text-white hover:bg-red-700"
              data-testid="confirm-delete-btn"
            >
              Delete
            </button>
            <button
              type="button"
              onClick={() => setConfirmDelete(false)}
              className="text-xs px-2.5 py-1.5 rounded-lg border border-gray-300 text-gray-600 hover:bg-gray-50"
            >
              Cancel
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            className="p-1.5 text-gray-400 hover:text-red-500 transition-colors rounded-lg"
            aria-label="Delete draft"
            data-testid="delete-draft-btn"
          >
            <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
              <path d="M5.5 5.5A.5.5 0 016 6v6a.5.5 0 01-1 0V6a.5.5 0 01.5-.5zm2.5 0a.5.5 0 01.5.5v6a.5.5 0 01-1 0V6a.5.5 0 01.5-.5zm3 .5a.5.5 0 00-1 0v6a.5.5 0 001 0V6z" />
              <path fillRule="evenodd" d="M14.5 3a1 1 0 01-1 1H13v9a2 2 0 01-2 2H5a2 2 0 01-2-2V4h-.5a1 1 0 01-1-1V2a1 1 0 011-1H6a1 1 0 011-1h2a1 1 0 011 1h3.5a1 1 0 011 1v1zM4.118 4L4 4.059V13a1 1 0 001 1h6a1 1 0 001-1V4.059L11.882 4H4.118zM2.5 3V2h11v1h-11z" clipRule="evenodd" />
            </svg>
          </button>
        )}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

const DraftsPage: React.FC = () => {
  const [papers, setPapers] = useState<PaperBuildList[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showNewModal, setShowNewModal] = useState(false);
  const createPaper = useBuilderStore((s) => s.createPaper);
  const loadPaper = useBuilderStore((s) => s.loadPaper);

  const fetchPapers = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await paperBuilderService.listPapers();
      setPapers(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load papers");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchPapers();
  }, []);

  const handleCreate = async (title: string, subject: string) => {
    const paper = await createPaper({ title, subject: subject || undefined });
    if (paper) {
      // Navigate to builder (simple redirect — router integration in Phase 8)
      window.location.href = `/builder/${paper.id}`;
    }
  };

  const handleOpen = async (id: number) => {
    await loadPaper(id);
    window.location.href = `/builder/${id}`;
  };

  const handleDelete = async (id: number) => {
    try {
      await paperBuilderService.deletePaper(id);
      setPapers((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete paper");
    }
  };

  return (
    <div className="min-h-screen bg-gray-50" data-testid="drafts-page">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="max-w-4xl mx-auto flex items-center justify-between">
          <h1 className="text-2xl font-bold text-gray-900">My Drafts</h1>
          <button
            type="button"
            onClick={() => setShowNewModal(true)}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 transition-colors"
            data-testid="new-paper-btn"
          >
            <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
              <path d="M8 4a.5.5 0 01.5.5v3h3a.5.5 0 010 1h-3v3a.5.5 0 01-1 0v-3h-3a.5.5 0 010-1h3v-3A.5.5 0 018 4z" />
            </svg>
            New Paper
          </button>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-4xl mx-auto px-6 py-8">
        {isLoading && (
          <div className="text-center py-16 text-gray-400" data-testid="drafts-loading">
            Loading your papers...
          </div>
        )}

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700" data-testid="drafts-error">
            {error}
          </div>
        )}

        {!isLoading && papers.length === 0 && !error && (
          <EmptyState
            icon="document"
            title="No drafts yet"
            description="Start building a paper in the Paper Builder. Your work-in-progress papers will appear here."
            actionLabel="Open Builder"
            actionHref="/builder"
          />
        )}

        {!isLoading && papers.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2" data-testid="drafts-grid">
            {papers.map((paper) => (
              <DraftCard
                key={paper.id}
                paper={paper}
                onOpen={handleOpen}
                onDelete={handleDelete}
              />
            ))}
          </div>
        )}
      </main>

      {/* New paper modal */}
      {showNewModal && (
        <NewPaperModal
          onClose={() => setShowNewModal(false)}
          onCreate={async (title, subject) => {
            await handleCreate(title, subject);
            setShowNewModal(false);
          }}
        />
      )}
    </div>
  );
};

export { DraftsPage };
export default DraftsPage;
