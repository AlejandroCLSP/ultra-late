/**
 * GroupIntegrityHandler.tsx — Multi-part question group integrity enforcement UI.
 *
 * - Shows a toast notification when all parts of a multi-part group are auto-added
 * - Shows a confirmation modal before removing any part of a multi-part group
 * - Displays a visual lock icon for questions within a group (no intra-group reorder)
 * - SharedStimulus: stimulus block always renders before dependent questions
 */

import React from "react";

// ---------------------------------------------------------------------------
// Group integrity notification toast
// ---------------------------------------------------------------------------

interface GroupAddedToastProps {
  groupSize: number;
  onDismiss: () => void;
}

export const GroupAddedToast: React.FC<GroupAddedToastProps> = ({
  groupSize,
  onDismiss,
}) => (
  <div
    className="fixed bottom-4 right-4 z-50 max-w-sm rounded-lg bg-blue-600 text-white px-4 py-3 shadow-lg flex items-start gap-3"
    role="status"
    data-testid="group-added-toast"
  >
    <div className="flex-shrink-0 mt-0.5">
      <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
        <path
          fillRule="evenodd"
          d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.857-9.809a.75.75 0 00-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 10-1.06 1.061l2.5 2.5a.75.75 0 001.137-.089l4-5.5z"
          clipRule="evenodd"
        />
      </svg>
    </div>
    <div className="flex-1">
      <p className="text-sm font-medium">Multi-part question added</p>
      <p className="text-xs mt-0.5 opacity-90">
        All {groupSize} parts were added automatically to keep the group intact.
      </p>
    </div>
    <button
      type="button"
      onClick={onDismiss}
      className="flex-shrink-0 hover:opacity-75"
      aria-label="Dismiss"
    >
      <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor">
        <path d="M3.72 3.72a.75.75 0 011.06 0L8 6.94l3.22-3.22a.75.75 0 111.06 1.06L9.06 8l3.22 3.22a.75.75 0 11-1.06 1.06L8 9.06l-3.22 3.22a.75.75 0 01-1.06-1.06L6.94 8 3.72 4.78a.75.75 0 010-1.06z" />
      </svg>
    </button>
  </div>
);

// ---------------------------------------------------------------------------
// Remove group confirmation modal
// ---------------------------------------------------------------------------

interface RemoveGroupModalProps {
  groupSize: number;
  onConfirm: () => void;
  onCancel: () => void;
}

export const RemoveGroupModal: React.FC<RemoveGroupModalProps> = ({
  groupSize,
  onConfirm,
  onCancel,
}) => (
  <div
    className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
    data-testid="remove-group-modal"
  >
    <div className="bg-white rounded-xl shadow-2xl max-w-md w-full mx-4 p-6">
      <h2 className="text-lg font-semibold text-gray-900">
        Remove multi-part question?
      </h2>
      <p className="mt-2 text-sm text-gray-600">
        This question is part of a group of {groupSize} related parts. Removing
        one part removes all parts from the paper.
      </p>
      <p className="mt-1 text-sm text-gray-500">
        This is required to maintain question integrity — the parts are
        designed to be answered together.
      </p>
      <div className="mt-5 flex justify-end gap-3">
        <button
          type="button"
          onClick={onCancel}
          className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
        >
          Keep all parts
        </button>
        <button
          type="button"
          onClick={onConfirm}
          className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-lg hover:bg-red-700 transition-colors"
          data-testid="confirm-remove-group-btn"
        >
          Remove all {groupSize} parts
        </button>
      </div>
    </div>
  </div>
);

// ---------------------------------------------------------------------------
// Group lock indicator (no intra-group reorder)
// ---------------------------------------------------------------------------

export const GroupLockIcon: React.FC = () => (
  <span
    className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-gray-200 text-gray-500"
    title="Part of a multi-part group — cannot reorder within group"
    data-testid="group-lock-icon"
  >
    <svg className="h-3 w-3" viewBox="0 0 16 16" fill="currentColor">
      <path
        fillRule="evenodd"
        d="M8 1a3.5 3.5 0 00-3.5 3.5V7A1.5 1.5 0 003 8.5v5A1.5 1.5 0 004.5 15h7a1.5 1.5 0 001.5-1.5v-5A1.5 1.5 0 0011.5 7V4.5A3.5 3.5 0 008 1zm2 6V4.5a2 2 0 10-4 0V7h4z"
        clipRule="evenodd"
      />
    </svg>
  </span>
);
