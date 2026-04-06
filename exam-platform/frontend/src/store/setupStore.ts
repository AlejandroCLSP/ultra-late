/**
 * store/setupStore.ts — Setup wizard state management with Zustand.
 *
 * Tracks wizard progress: current step, admin created flag,
 * selected subjects, crawl ID, and crawl completion.
 */

import { create } from "zustand";

export interface SubjectSelection {
  board: string;
  subject: string;
  level: string;
}

interface SetupState {
  currentStep: 1 | 2 | 3 | 4;
  adminCreated: boolean;
  selectedSubjects: SubjectSelection[];
  crawlId: number | null;
  crawlComplete: boolean;

  nextStep: () => void;
  prevStep: () => void;
  setAdminCreated: (value: boolean) => void;
  setSelectedSubjects: (subjects: SubjectSelection[]) => void;
  setCrawlId: (id: number) => void;
  setCrawlComplete: (value: boolean) => void;
  reset: () => void;
}

const initialState = {
  currentStep: 1 as const,
  adminCreated: false,
  selectedSubjects: [],
  crawlId: null,
  crawlComplete: false,
};

export const useSetupStore = create<SetupState>((set, get) => ({
  ...initialState,

  nextStep: () => {
    const { currentStep } = get();
    if (currentStep < 4) {
      set({ currentStep: (currentStep + 1) as 1 | 2 | 3 | 4 });
    }
  },

  prevStep: () => {
    const { currentStep } = get();
    if (currentStep > 1) {
      set({ currentStep: (currentStep - 1) as 1 | 2 | 3 | 4 });
    }
  },

  setAdminCreated: (value: boolean) => set({ adminCreated: value }),

  setSelectedSubjects: (subjects: SubjectSelection[]) =>
    set({ selectedSubjects: subjects }),

  setCrawlId: (id: number) => set({ crawlId: id }),

  setCrawlComplete: (value: boolean) => set({ crawlComplete: value }),

  reset: () => set(initialState),
}));
