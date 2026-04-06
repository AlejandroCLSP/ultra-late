/**
 * store/builderStore.ts — Paper builder state management with Zustand.
 *
 * The builder store is the single source of truth for the three-panel
 * paper builder UI.  It synchronises with the backend API on save/load
 * but maintains local optimistic state for instant UI updates.
 */

import { create } from "zustand";
import type {
  PaperBuildCreate,
  PaperBuildResponse,
  PaperBuildUpdate,
  PaperQuestionAdd,
  PaperSectionCreate,
  PaperSectionUpdate,
  SmartSuggestResponse,
  DuplicateWarning,
} from "../types/paper_build";
import { paperBuilderService } from "../services/paperBuilder";

// ---------------------------------------------------------------------------
// State shape
// ---------------------------------------------------------------------------

interface BuilderState {
  // Current paper being edited
  currentPaper: PaperBuildResponse | null;

  // Derived state (computed from currentPaper)
  totalMarks: number;
  estimatedDurationMinutes: number;
  specCoveredCount: number;

  // UI state
  isDirty: boolean;
  isSaving: boolean;
  isLoading: boolean;
  error: string | null;

  // Duplicate warning (shown when adding a question)
  duplicateWarning: DuplicateWarning | null;

  // Smart suggestions
  smartSuggestions: SmartSuggestResponse | null;
  isSuggestionsLoading: boolean;

  // Actions — paper lifecycle
  loadPaper: (paperId: number) => Promise<void>;
  createPaper: (data: PaperBuildCreate) => Promise<PaperBuildResponse | null>;
  updateMetadata: (data: PaperBuildUpdate) => Promise<void>;
  save: () => Promise<void>;
  reset: () => void;

  // Actions — sections
  addSection: (data: PaperSectionCreate) => Promise<void>;
  updateSection: (sectionId: number, data: PaperSectionUpdate) => Promise<void>;
  removeSection: (sectionId: number) => Promise<void>;
  reorderSections: (orderedIds: number[]) => Promise<void>;

  // Actions — questions
  addQuestion: (sectionId: number, data: PaperQuestionAdd) => Promise<void>;
  removeQuestion: (sectionId: number, paperQuestionId: number) => Promise<void>;
  reorderQuestions: (sectionId: number, orderedIds: number[]) => Promise<void>;

  // Actions — smart suggest
  loadSuggestions: () => Promise<void>;
  dismissDuplicateWarning: () => void;

  // Actions — duplicate check
  checkDuplicate: (questionId: number) => Promise<DuplicateWarning>;
}

// ---------------------------------------------------------------------------
// Helper: compute derived marks total from paper data
// ---------------------------------------------------------------------------

function computeMarks(paper: PaperBuildResponse): number {
  return paper.total_marks;
}

function computeEstimatedDuration(marks: number): number {
  // Standard UK heuristic: 1 mark per minute
  return marks;
}

// ---------------------------------------------------------------------------
// Store implementation
// ---------------------------------------------------------------------------

export const useBuilderStore = create<BuilderState>((set, get) => ({
  currentPaper: null,
  totalMarks: 0,
  estimatedDurationMinutes: 0,
  specCoveredCount: 0,
  isDirty: false,
  isSaving: false,
  isLoading: false,
  error: null,
  duplicateWarning: null,
  smartSuggestions: null,
  isSuggestionsLoading: false,

  // ---------------------------------------------------------------------------
  // Paper lifecycle
  // ---------------------------------------------------------------------------

  loadPaper: async (paperId: number) => {
    set({ isLoading: true, error: null });
    try {
      const paper = await paperBuilderService.getPaper(paperId);
      const marks = computeMarks(paper);
      set({
        currentPaper: paper,
        totalMarks: marks,
        estimatedDurationMinutes: computeEstimatedDuration(marks),
        isDirty: false,
        isLoading: false,
      });
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to load paper",
        isLoading: false,
      });
    }
  },

  createPaper: async (data: PaperBuildCreate) => {
    set({ isLoading: true, error: null });
    try {
      const paper = await paperBuilderService.createPaper(data);
      const marks = computeMarks(paper);
      set({
        currentPaper: paper,
        totalMarks: marks,
        estimatedDurationMinutes: computeEstimatedDuration(marks),
        isDirty: false,
        isLoading: false,
      });
      return paper;
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to create paper",
        isLoading: false,
      });
      return null;
    }
  },

  updateMetadata: async (data: PaperBuildUpdate) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    set({ isSaving: true });
    try {
      const updated = await paperBuilderService.updatePaper(currentPaper.id, data);
      set({ currentPaper: updated, isDirty: false, isSaving: false });
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to update paper",
        isSaving: false,
      });
    }
  },

  save: async () => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    set({ isSaving: true });
    try {
      // Reload the paper to sync with backend
      const fresh = await paperBuilderService.getPaper(currentPaper.id);
      const marks = computeMarks(fresh);
      set({
        currentPaper: fresh,
        totalMarks: marks,
        estimatedDurationMinutes: computeEstimatedDuration(marks),
        isDirty: false,
        isSaving: false,
      });
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to save paper",
        isSaving: false,
      });
    }
  },

  reset: () => {
    set({
      currentPaper: null,
      totalMarks: 0,
      estimatedDurationMinutes: 0,
      specCoveredCount: 0,
      isDirty: false,
      isSaving: false,
      isLoading: false,
      error: null,
      duplicateWarning: null,
      smartSuggestions: null,
    });
  },

  // ---------------------------------------------------------------------------
  // Section management
  // ---------------------------------------------------------------------------

  addSection: async (data: PaperSectionCreate) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    await paperBuilderService.addSection(currentPaper.id, data);
    // Reload to get updated state
    const fresh = await paperBuilderService.getPaper(currentPaper.id);
    set({ currentPaper: fresh, isDirty: true });
  },

  updateSection: async (sectionId: number, data: PaperSectionUpdate) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    await paperBuilderService.updateSection(currentPaper.id, sectionId, data);
    const fresh = await paperBuilderService.getPaper(currentPaper.id);
    set({ currentPaper: fresh, isDirty: true });
  },

  removeSection: async (sectionId: number) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    await paperBuilderService.removeSection(currentPaper.id, sectionId);
    const fresh = await paperBuilderService.getPaper(currentPaper.id);
    const marks = computeMarks(fresh);
    set({
      currentPaper: fresh,
      totalMarks: marks,
      estimatedDurationMinutes: computeEstimatedDuration(marks),
      isDirty: true,
    });
  },

  reorderSections: async (orderedIds: number[]) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    // Optimistic update
    if (currentPaper) {
      const sectionMap = Object.fromEntries(
        currentPaper.sections.map((s) => [s.id, s])
      );
      const reordered = orderedIds
        .map((id) => sectionMap[id])
        .filter(Boolean)
        .map((s, idx) => ({ ...s, order_index: idx }));
      set({
        currentPaper: { ...currentPaper, sections: reordered },
        isDirty: true,
      });
    }
    await paperBuilderService.reorderSections(currentPaper.id, orderedIds);
  },

  // ---------------------------------------------------------------------------
  // Question management
  // ---------------------------------------------------------------------------

  addQuestion: async (sectionId: number, data: PaperQuestionAdd) => {
    const { currentPaper } = get();
    if (!currentPaper) return;

    // Check for duplicates first
    const warning = await paperBuilderService.checkDuplicate(
      currentPaper.id,
      data.question_id
    );
    if (warning.is_duplicate) {
      set({ duplicateWarning: warning });
      // Don't block — caller can decide to "add anyway" by calling addQuestion with a flag
    }

    await paperBuilderService.addQuestion(currentPaper.id, sectionId, data);
    const fresh = await paperBuilderService.getPaper(currentPaper.id);
    const marks = computeMarks(fresh);
    set({
      currentPaper: fresh,
      totalMarks: marks,
      estimatedDurationMinutes: computeEstimatedDuration(marks),
      isDirty: true,
    });
  },

  removeQuestion: async (sectionId: number, paperQuestionId: number) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    await paperBuilderService.removeQuestion(
      currentPaper.id,
      sectionId,
      paperQuestionId
    );
    const fresh = await paperBuilderService.getPaper(currentPaper.id);
    const marks = computeMarks(fresh);
    set({
      currentPaper: fresh,
      totalMarks: marks,
      estimatedDurationMinutes: computeEstimatedDuration(marks),
      isDirty: true,
    });
  },

  reorderQuestions: async (sectionId: number, orderedIds: number[]) => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    await paperBuilderService.reorderQuestions(
      currentPaper.id,
      sectionId,
      orderedIds
    );
    const fresh = await paperBuilderService.getPaper(currentPaper.id);
    set({ currentPaper: fresh, isDirty: true });
  },

  // ---------------------------------------------------------------------------
  // Smart suggest
  // ---------------------------------------------------------------------------

  loadSuggestions: async () => {
    const { currentPaper } = get();
    if (!currentPaper) return;
    set({ isSuggestionsLoading: true });
    try {
      const suggestions = await paperBuilderService.getSmartSuggestions(
        currentPaper.id
      );
      set({ smartSuggestions: suggestions, isSuggestionsLoading: false });
    } catch (err) {
      set({ isSuggestionsLoading: false });
    }
  },

  dismissDuplicateWarning: () => {
    set({ duplicateWarning: null });
  },

  // ---------------------------------------------------------------------------
  // Duplicate check
  // ---------------------------------------------------------------------------

  checkDuplicate: async (questionId: number): Promise<DuplicateWarning> => {
    const { currentPaper } = get();
    if (!currentPaper) {
      return {
        is_duplicate: false,
        similarity_score: 0,
        duplicate_type: "none",
        message: "No paper loaded",
      };
    }
    return paperBuilderService.checkDuplicate(currentPaper.id, questionId);
  },
}));
