/**
 * BatchGenerate.tsx — Batch paper generation modal.
 *
 * Two modes:
 *   Mode A (Variant): generate N copies with randomised question order
 *     within sections (anti-cheating). Params: num_variants (1–10), seed.
 *
 *   Mode B (Distinct): generate N distinct papers from filter criteria.
 *     Params: num_papers (1–5), marks_per_paper, board, subject, topic.
 *
 * Shows progress indicator during generation.
 * Generated papers appear in "My Drafts" via the onComplete callback.
 *
 * Props:
 *   paperId         — ID of the current PaperBuild (needed for Mode A)
 *   onComplete      — called when generation completes with generated paper IDs
 *   onClose         — called to close the modal
 *   defaultSubject  — pre-fill subject from current paper
 *   defaultBoard    — pre-fill board from current paper
 */

import React, { useState, useCallback } from "react";
import type { BatchStatus } from "../../types/paper_build";
import { paperBuilderService } from "../../services/paperBuilder";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type BatchMode = "variants" | "distinct";

interface BatchGenerateProps {
  paperId: number;
  onComplete: (paperIds: number[]) => void;
  onClose: () => void;
  defaultSubject?: string | null;
  defaultBoard?: string | null;
}

// ---------------------------------------------------------------------------
// Progress bar
// ---------------------------------------------------------------------------

function ProgressBar({ value }: { value: number }) {
  return (
    <div className="w-full h-2 bg-gray-200 rounded-full overflow-hidden" role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
      <div
        className="h-full bg-indigo-600 transition-all duration-300"
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function BatchGenerate({
  paperId,
  onComplete,
  onClose,
  defaultSubject,
  defaultBoard,
}: BatchGenerateProps) {
  const [mode, setMode] = useState<BatchMode>("variants");

  // Mode A fields
  const [numVariants, setNumVariants] = useState(2);
  const [randomiseScope, setRandomiseScope] = useState<"within_sections" | "across_paper">(
    "within_sections"
  );
  const [seed, setSeed] = useState<string>("");

  // Mode B fields
  const [numPapers, setNumPapers] = useState(2);
  const [marksPerPaper, setMarksPerPaper] = useState(60);
  const [board, setBoard] = useState(defaultBoard ?? "");
  const [subject, setSubject] = useState(defaultSubject ?? "");
  const [topic, setTopic] = useState("");

  // Generation state
  const [generating, setGenerating] = useState(false);
  const [taskStatus, setTaskStatus] = useState<BatchStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  // ---------------------------------------------------------------------------
  // Poll task status
  // ---------------------------------------------------------------------------

  const pollStatus = useCallback(
    async (taskId: string) => {
      const maxAttempts = 120; // 2 min at 1 s interval
      for (let i = 0; i < maxAttempts; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        try {
          const status = await paperBuilderService.getBatchStatus(taskId);
          setTaskStatus(status);

          if (status.status === "complete") {
            setGenerating(false);
            onComplete(status.paper_ids);
            return;
          }
          if (status.status === "failed") {
            setGenerating(false);
            setError(status.error ?? "Generation failed.");
            return;
          }
        } catch {
          // Transient network error — keep polling
        }
      }
      setGenerating(false);
      setError("Generation timed out.");
    },
    [onComplete]
  );

  // ---------------------------------------------------------------------------
  // Submit
  // ---------------------------------------------------------------------------

  const handleGenerate = useCallback(async () => {
    setGenerating(true);
    setError(null);
    setTaskStatus(null);

    try {
      let status: BatchStatus;

      if (mode === "variants") {
        status = await paperBuilderService.createBatchVariants(paperId, {
          num_variants: numVariants,
          randomise_scope: randomiseScope,
          seed: seed ? parseInt(seed, 10) : undefined,
        });
      } else {
        status = await paperBuilderService.createBatchDifferentPapers({
          num_papers: numPapers,
          marks_per_paper: marksPerPaper,
          board: board || undefined,
          subject: subject || undefined,
          topic: topic || undefined,
        });
      }

      setTaskStatus(status);

      // If already complete (sync execution), finish immediately
      if (status.status === "complete") {
        setGenerating(false);
        onComplete(status.paper_ids);
        return;
      }

      // Otherwise poll
      await pollStatus(status.task_id);
    } catch (err) {
      setGenerating(false);
      setError("Failed to start batch generation.");
      console.error("Batch generate error:", err);
    }
  }, [
    mode, paperId, numVariants, randomiseScope, seed,
    numPapers, marksPerPaper, board, subject, topic,
    pollStatus, onComplete,
  ]);

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  const isComplete = taskStatus?.status === "complete";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      role="dialog"
      aria-modal="true"
      aria-label="Batch generation"
      data-testid="batch-generate-modal"
    >
      <div className="bg-white rounded-xl shadow-2xl w-[480px] max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <h2 className="text-base font-semibold text-gray-900">Batch Generation</h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600"
            aria-label="Close"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="px-6 py-4 space-y-5">
          {/* Mode selector */}
          <div className="flex rounded-lg border border-gray-200 overflow-hidden" role="tablist">
            <button
              role="tab"
              aria-selected={mode === "variants"}
              onClick={() => setMode("variants")}
              className={`flex-1 px-4 py-2.5 text-sm font-medium transition-colors ${
                mode === "variants"
                  ? "bg-indigo-600 text-white"
                  : "bg-white text-gray-600 hover:bg-gray-50"
              }`}
              data-testid="mode-variants-tab"
            >
              Randomised Variants
            </button>
            <button
              role="tab"
              aria-selected={mode === "distinct"}
              onClick={() => setMode("distinct")}
              className={`flex-1 px-4 py-2.5 text-sm font-medium transition-colors ${
                mode === "distinct"
                  ? "bg-indigo-600 text-white"
                  : "bg-white text-gray-600 hover:bg-gray-50"
              }`}
              data-testid="mode-distinct-tab"
            >
              Distinct Papers
            </button>
          </div>

          {/* Mode A fields */}
          {mode === "variants" && (
            <div className="space-y-4" data-testid="mode-a-fields">
              <p className="text-xs text-gray-500">
                Generate multiple copies of this paper with questions in a randomised order within each
                section — ideal for anti-cheating.
              </p>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Number of variants (max 10)
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={numVariants}
                  onChange={(e) => setNumVariants(Math.min(10, Math.max(1, parseInt(e.target.value) || 1)))}
                  className="w-24 px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  data-testid="num-variants-input"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Randomise scope
                </label>
                <select
                  value={randomiseScope}
                  onChange={(e) => setRandomiseScope(e.target.value as typeof randomiseScope)}
                  className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  data-testid="randomise-scope-select"
                >
                  <option value="within_sections">Within sections (preserves section structure)</option>
                  <option value="across_paper">Across entire paper</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Seed (optional — for reproducible shuffling)
                </label>
                <input
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                  placeholder="Leave blank for random"
                  className="w-40 px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  data-testid="seed-input"
                />
              </div>
            </div>
          )}

          {/* Mode B fields */}
          {mode === "distinct" && (
            <div className="space-y-4" data-testid="mode-b-fields">
              <p className="text-xs text-gray-500">
                Generate distinct papers from the question bank. Each paper draws from the
                question pool without repeating questions across papers.
              </p>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">
                    Number of papers (max 5)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={numPapers}
                    onChange={(e) => setNumPapers(Math.min(5, Math.max(1, parseInt(e.target.value) || 1)))}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    data-testid="num-papers-input"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">
                    Marks per paper
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={marksPerPaper}
                    onChange={(e) => setMarksPerPaper(Math.max(1, parseInt(e.target.value) || 60))}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    data-testid="marks-per-paper-input"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Board (optional)</label>
                <input
                  type="text"
                  value={board}
                  onChange={(e) => setBoard(e.target.value)}
                  placeholder="e.g. AQA"
                  className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  data-testid="board-input"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Subject (optional)</label>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g. Mathematics"
                  className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  data-testid="subject-input"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Topic (optional)</label>
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g. Algebra"
                  className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  data-testid="topic-input"
                />
              </div>
            </div>
          )}

          {/* Progress */}
          {generating && (
            <div className="space-y-2" data-testid="batch-progress">
              <div className="flex items-center justify-between text-xs text-gray-600">
                <span>Generating papers...</span>
                {taskStatus && (
                  <span>
                    {taskStatus.papers_generated} / {taskStatus.total_requested}
                  </span>
                )}
              </div>
              <ProgressBar value={taskStatus?.progress ?? 0} />
            </div>
          )}

          {/* Complete */}
          {isComplete && taskStatus && (
            <div
              className="flex items-center gap-2 px-3 py-2 bg-green-50 border border-green-200 rounded text-xs text-green-800"
              data-testid="batch-complete-msg"
            >
              <svg className="w-4 h-4 text-green-600" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414L8.414 15l-4.121-4.121a1 1 0 011.414-1.414L8.414 12.172l7.879-7.879a1 1 0 011.414 0z" clipRule="evenodd" />
              </svg>
              {taskStatus.papers_generated} paper{taskStatus.papers_generated !== 1 ? "s" : ""} generated successfully.
              They appear in your Drafts list.
            </div>
          )}

          {/* Error */}
          {error && (
            <div className="px-3 py-2 bg-red-50 border border-red-200 rounded text-xs text-red-700" role="alert">
              {error}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-200 bg-gray-50">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm text-gray-600 hover:text-gray-900"
          >
            {isComplete ? "Close" : "Cancel"}
          </button>
          {!isComplete && (
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="px-5 py-2 text-sm font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-60 disabled:cursor-not-allowed transition-colors"
              data-testid="generate-btn"
            >
              {generating ? "Generating..." : "Generate"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default BatchGenerate;
