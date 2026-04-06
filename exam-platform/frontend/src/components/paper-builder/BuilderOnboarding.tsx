/**
 * BuilderOnboarding.tsx — Paper builder tooltip onboarding sequence.
 *
 * Shows a 4-step tooltip walkthrough highlighting key builder areas.
 * Persists completion to localStorage. Supports Skip and keyboard Escape.
 * Skips automatically on viewports narrower than 1024px.
 */

import { useEffect, useCallback, useState } from "react";

const STORAGE_KEY = "builder_onboarding_complete";

interface TooltipStep {
  title: string;
  body: string;
  /** CSS selector used to get position hint (best-effort; fallback to center) */
  targetSelector: string;
  /** Rough position label for aria description */
  position: "left" | "center" | "right";
}

const STEPS: TooltipStep[] = [
  {
    title: "Question Browser",
    body: "Search and filter past exam questions here. Drag or click 'Add' to place them on your paper.",
    targetSelector: "[data-onboarding='question-browser']",
    position: "left",
  },
  {
    title: "Paper Canvas",
    body: "Your paper takes shape here. Drag to reorder questions, adjust marks, and group by topic.",
    targetSelector: "[data-onboarding='canvas']",
    position: "center",
  },
  {
    title: "Paper Settings",
    body: "Set the exam board, subject, total marks, and paper title before you export.",
    targetSelector: "[data-onboarding='settings-panel']",
    position: "right",
  },
  {
    title: "Export",
    body: "When you're happy, export to PDF or print directly. You can also save a draft to return later.",
    targetSelector: "[data-onboarding='export-button']",
    position: "right",
  },
];

interface BuilderOnboardingProps {
  onComplete: () => void;
}

export function BuilderOnboarding({ onComplete }: BuilderOnboardingProps) {
  const [step, setStep] = useState(0);

  const complete = useCallback(() => {
    localStorage.setItem(STORAGE_KEY, "true");
    onComplete();
  }, [onComplete]);

  // Skip on narrow viewports
  useEffect(() => {
    if (window.innerWidth < 1024) {
      complete();
    }
  }, [complete]);

  // Escape key dismisses
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") complete();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [complete]);

  const handleNext = () => {
    if (step < STEPS.length - 1) {
      setStep((s) => s + 1);
    } else {
      complete();
    }
  };

  const current = STEPS[step];
  const isLast = step === STEPS.length - 1;

  // Determine tooltip horizontal alignment class
  const alignClass =
    current.position === "left"
      ? "left-4 right-auto"
      : current.position === "right"
      ? "right-4 left-auto"
      : "left-1/2 -translate-x-1/2";

  return (
    <>
      {/* Dark overlay */}
      <div
        className="fixed inset-0 z-40 bg-black/50"
        aria-hidden="true"
        onClick={complete}
      />

      {/* Tooltip card */}
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Builder tip ${step + 1} of ${STEPS.length}: ${current.title}`}
        className={`fixed bottom-24 z-50 w-80 bg-white rounded-xl shadow-2xl p-5 ${alignClass}`}
      >
        {/* Step indicator */}
        <div className="flex items-center justify-between mb-3">
          <div className="flex gap-1.5">
            {STEPS.map((_, i) => (
              <div
                key={i}
                className={`h-1.5 rounded-full transition-all ${
                  i === step ? "w-6 bg-blue-600" : "w-3 bg-gray-200"
                }`}
              />
            ))}
          </div>
          <button
            type="button"
            onClick={complete}
            aria-label="Skip tutorial"
            className="text-xs text-gray-400 hover:text-gray-600 transition-colors"
          >
            Skip
          </button>
        </div>

        {/* Content */}
        <h3 className="text-sm font-semibold text-gray-900 mb-1">{current.title}</h3>
        <p className="text-xs text-gray-600 leading-relaxed mb-4">{current.body}</p>

        {/* Actions */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-400">
            {step + 1} / {STEPS.length}
          </span>
          <button
            type="button"
            onClick={handleNext}
            className="text-sm px-4 py-1.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium"
          >
            {isLast ? "Got it!" : "Next"}
          </button>
        </div>
      </div>
    </>
  );
}
