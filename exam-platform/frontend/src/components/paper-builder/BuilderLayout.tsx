/**
 * BuilderLayout.tsx — Three-panel layout for the paper builder.
 *
 * Layout:
 *   Left (320px)  : Question browser + filters
 *   Centre (flex) : Paper assembly canvas
 *   Right (320px) : Paper settings + marks summary + spec coverage
 *
 * Minimum viewport: 1200px. Each panel scrolls independently.
 * Panels are resizable via CSS flex; no JS resize library required.
 */

import React from "react";
import BuilderQuestionBrowser from "./BuilderQuestionBrowser";
import Canvas from "./Canvas";
import PaperSettings from "./PaperSettings";
import SpecCoverage from "./SpecCoverage";
import SmartSuggest from "./SmartSuggest";
import DraftManager from "./DraftManager";
import { useBuilderStore } from "../../store/builderStore";
import { DuplicateWarning as DuplicateWarningBanner } from "./DuplicateWarning";

const BuilderLayout: React.FC = () => {
  const duplicateWarning = useBuilderStore((s) => s.duplicateWarning);
  const dismissDuplicateWarning = useBuilderStore((s) => s.dismissDuplicateWarning);

  return (
    <div
      className="flex h-screen min-w-[1200px] overflow-hidden bg-gray-50"
      data-testid="builder-layout"
    >
      {/* Left panel — question browser */}
      <aside
        className="w-80 flex-shrink-0 flex flex-col border-r border-gray-200 bg-white overflow-hidden"
        data-testid="left-panel"
      >
        <div className="px-4 py-3 border-b border-gray-200 bg-gray-50">
          <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">
            Question Browser
          </h2>
        </div>
        <div className="flex-1 overflow-y-auto">
          <BuilderQuestionBrowser />
        </div>
      </aside>

      {/* Centre panel — paper canvas */}
      <main
        className="flex-1 overflow-y-auto"
        data-testid="centre-panel"
      >
        {/* Duplicate warning banner */}
        {duplicateWarning && duplicateWarning.is_duplicate && (
          <div className="sticky top-0 z-30">
            <DuplicateWarningBanner
              warning={duplicateWarning}
              onAddAnyway={dismissDuplicateWarning}
              onCancel={dismissDuplicateWarning}
            />
          </div>
        )}
        <Canvas />
      </main>

      {/* Right panel — settings + marks + spec coverage */}
      <aside
        className="w-80 flex-shrink-0 flex flex-col border-l border-gray-200 bg-white overflow-hidden"
        data-testid="right-panel"
      >
        {/* Draft manager (save / status indicator) */}
        <div className="px-4 py-3 border-b border-gray-200 bg-gray-50">
          <DraftManager />
        </div>

        {/* Scrollable settings content */}
        <div className="flex-1 overflow-y-auto divide-y divide-gray-100">
          {/* Paper settings */}
          <div className="p-4">
            <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">
              Paper Settings
            </h2>
            <PaperSettings />
          </div>

          {/* Smart suggest */}
          <div className="p-4">
            <SmartSuggest />
          </div>

          {/* Spec coverage */}
          <div className="p-4">
            <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide mb-3">
              Spec Coverage
            </h2>
            <SpecCoverage />
          </div>
        </div>
      </aside>
    </div>
  );
};

export default BuilderLayout;
