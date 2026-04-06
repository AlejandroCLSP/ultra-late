/**
 * DraftManager.tsx — Draft save/load controls in the right panel header.
 *
 * Shows:
 * - Auto-save indicator (isDirty / isSaving state)
 * - "Save" button to trigger explicit save
 * - "My Drafts" link
 * - Last modified timestamp
 */

import React, { useState } from "react";
import { useBuilderStore } from "../../store/builderStore";

const DraftManager: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const isDirty = useBuilderStore((s) => s.isDirty);
  const isSaving = useBuilderStore((s) => s.isSaving);
  const save = useBuilderStore((s) => s.save);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const handleSave = async () => {
    await save();
    setSaveSuccess(true);
    setTimeout(() => setSaveSuccess(false), 2000);
  };

  if (!currentPaper) return null;

  return (
    <div className="flex items-center justify-between gap-2" data-testid="draft-manager">
      {/* Status indicator */}
      <div className="flex items-center gap-1.5 text-xs min-w-0">
        {isSaving && (
          <span className="text-gray-400" data-testid="saving-indicator">
            Saving...
          </span>
        )}
        {saveSuccess && !isSaving && (
          <span className="text-green-600 font-medium" data-testid="saved-indicator">
            Saved
          </span>
        )}
        {isDirty && !isSaving && !saveSuccess && (
          <span className="text-amber-600" data-testid="unsaved-indicator">
            Unsaved changes
          </span>
        )}
        {!isDirty && !isSaving && !saveSuccess && (
          <span className="text-gray-400" data-testid="up-to-date-indicator">
            Up to date
          </span>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center gap-2 flex-shrink-0">
        {/* My Drafts link */}
        <a
          href="/builder/drafts"
          className="text-xs text-indigo-600 hover:text-indigo-800 transition-colors"
          data-testid="my-drafts-link"
        >
          My Drafts
        </a>

        {/* Save button */}
        <button
          type="button"
          onClick={handleSave}
          disabled={isSaving}
          className="text-xs font-medium px-3 py-1.5 rounded-md bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          data-testid="save-draft-btn"
        >
          {isSaving ? "Saving..." : "Save"}
        </button>
      </div>
    </div>
  );
};

export default DraftManager;
