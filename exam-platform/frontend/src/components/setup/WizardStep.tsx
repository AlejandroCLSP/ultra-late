/**
 * components/setup/WizardStep.tsx — Generic wizard step wrapper.
 *
 * Renders step progress indicator, heading, subheading, content slot,
 * and navigation buttons.
 */

import React, { useEffect, useRef } from "react";

interface WizardStepProps {
  heading: string;
  subheading: string;
  children: React.ReactNode;
  stepNumber: number;
  totalSteps: number;
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: string;
  nextDisabled?: boolean;
  isLoading?: boolean;
}

export function WizardStep({
  heading,
  subheading,
  children,
  stepNumber,
  totalSteps,
  onBack,
  onNext,
  nextLabel = "Next",
  nextDisabled = false,
  isLoading = false,
}: WizardStepProps) {
  const headingRef = useRef<HTMLHeadingElement>(null);

  // Move focus to heading on step mount for accessibility
  useEffect(() => {
    headingRef.current?.focus();
  }, [stepNumber]);

  return (
    <div className="flex flex-col min-h-screen bg-white">
      {/* Skip nav */}
      <a href="#wizard-content" className="sr-only focus:not-sr-only focus:absolute focus:p-2 focus:bg-blue-600 focus:text-white focus:z-50">
        Skip to content
      </a>

      {/* Step progress */}
      <div className="bg-blue-50 border-b border-blue-100 px-6 py-3">
        <div
          className="text-sm text-blue-700 font-medium"
          aria-live="polite"
        >
          <span aria-current="step">Step {stepNumber} of {totalSteps}</span>
        </div>
        {/* Progress bar */}
        <div className="mt-2 w-full bg-blue-100 rounded-full h-1.5">
          <div
            className="bg-blue-600 h-1.5 rounded-full transition-all duration-300"
            style={{ width: `${(stepNumber / totalSteps) * 100}%` }}
            role="progressbar"
            aria-valuenow={stepNumber}
            aria-valuemin={1}
            aria-valuemax={totalSteps}
            aria-label={`Step ${stepNumber} of ${totalSteps}`}
          />
        </div>
      </div>

      {/* Content */}
      <div id="wizard-content" className="flex-1 flex flex-col items-center justify-start pt-12 px-6 pb-6 max-w-2xl mx-auto w-full">
        <h1
          ref={headingRef}
          tabIndex={-1}
          className="text-3xl font-bold text-gray-900 mb-3 text-center outline-none"
        >
          {heading}
        </h1>
        <p className="text-gray-500 text-center mb-8 max-w-md">{subheading}</p>

        <div className="w-full">
          {children}
        </div>
      </div>

      {/* Navigation */}
      <div className="border-t border-gray-200 px-6 py-4 flex justify-between items-center max-w-2xl mx-auto w-full">
        {onBack ? (
          <button
            type="button"
            onClick={onBack}
            className="px-5 py-2 text-sm text-gray-600 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
          >
            Back
          </button>
        ) : (
          <div />
        )}

        {onNext && (
          <button
            type="button"
            onClick={onNext}
            disabled={nextDisabled || isLoading}
            className="px-6 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center gap-2"
          >
            {isLoading && (
              <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
            )}
            {nextLabel}
          </button>
        )}
      </div>
    </div>
  );
}
