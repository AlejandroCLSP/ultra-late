/**
 * BuilderPage.tsx — Paper builder page.
 *
 * Wraps the three-panel BuilderLayout. Loads the paper on mount
 * if a paper ID is provided via URL (simple route: /builder/:id).
 *
 * For Phase 7 this is rendered at /builder/:id.
 * Full router integration with React Router is wired in Phase 8.
 */

import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import BuilderLayout from "../components/paper-builder/BuilderLayout";
import { useBuilderStore } from "../store/builderStore";
import { BuilderOnboarding } from "../components/paper-builder/BuilderOnboarding";

interface BuilderPageProps {
  paperId?: number;
}

const BuilderPage: React.FC<BuilderPageProps> = ({ paperId }) => {
  const { paperId: paperIdParam } = useParams<{ paperId: string }>();
  const resolvedPaperId = paperIdParam ? Number(paperIdParam) : paperId;

  const loadPaper = useBuilderStore((s) => s.loadPaper);
  const isLoading = useBuilderStore((s) => s.isLoading);
  const error = useBuilderStore((s) => s.error);

  // Tooltip onboarding state
  const [showOnboarding, setShowOnboarding] = useState(
    !localStorage.getItem("builder_onboarding_complete")
  );

  useEffect(() => {
    if (resolvedPaperId) {
      loadPaper(resolvedPaperId);
    }
  }, [resolvedPaperId, loadPaper]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-gray-50" data-testid="builder-loading">
        <div className="text-gray-400 text-sm">Loading paper...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-screen bg-gray-50" data-testid="builder-error">
        <div className="text-center">
          <p className="text-red-600 font-medium">Failed to load paper</p>
          <p className="text-sm text-gray-500 mt-1">{error}</p>
          <a
            href="/builder/drafts"
            className="mt-3 inline-block text-sm text-indigo-600 hover:text-indigo-800"
          >
            Back to My Drafts
          </a>
        </div>
      </div>
    );
  }

  return (
    <>
      {showOnboarding && (
        <BuilderOnboarding onComplete={() => setShowOnboarding(false)} />
      )}
      {/* Reset Tutorial button in a fixed corner */}
      {!showOnboarding && (
        <button
          type="button"
          className="fixed bottom-4 left-4 text-xs text-gray-400 hover:text-gray-600 z-40"
          onClick={() => {
            localStorage.removeItem("builder_onboarding_complete");
            setShowOnboarding(true);
          }}
        >
          Reset Tutorial
        </button>
      )}
      <BuilderLayout />
    </>
  );
};

export { BuilderPage };
export default BuilderPage;
