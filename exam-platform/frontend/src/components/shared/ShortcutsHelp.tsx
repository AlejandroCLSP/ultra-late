/**
 * ShortcutsHelp.tsx — Modal overlay showing all keyboard shortcuts.
 *
 * Triggered by pressing "?" key (via useKeyboardShortcuts hook).
 * Groups shortcuts by context: global, builder, browser, admin.
 */

import { useEffect } from "react";
import {
  ALL_CONTEXTS,
  KEYBOARD_SHORTCUTS,
  formatShortcutKey,
  type ShortcutDef,
} from "../../utils/keyboardShortcuts";

interface ShortcutsHelpProps {
  isOpen: boolean;
  onClose: () => void;
}

const CONTEXT_LABELS: Record<ShortcutDef["context"], string> = {
  global: "Global",
  builder: "Paper Builder",
  browser: "Question Browser",
  admin: "Admin Panel",
};

const CONTEXT_ICONS: Record<ShortcutDef["context"], string> = {
  global: "?",
  builder: "B",
  browser: "Q",
  admin: "A",
};

export function ShortcutsHelp({ isOpen, onClose }: ShortcutsHelpProps) {
  // Close on Escape
  useEffect(() => {
    if (!isOpen) return;
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [isOpen, onClose]);

  // Trap focus and prevent body scroll
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = "hidden";
    }
    return () => { document.body.style.overflow = ""; };
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      role="dialog"
      aria-modal="true"
      aria-label="Keyboard shortcuts reference"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl max-h-[80vh] overflow-y-auto mx-4">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 sticky top-0 bg-white z-10">
          <div>
            <h2 className="text-lg font-bold text-gray-900">Keyboard shortcuts</h2>
            <p className="text-xs text-gray-500 mt-0.5">Press ? to toggle this panel</p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-700 text-xl leading-none px-2 py-1 rounded hover:bg-gray-100"
            aria-label="Close shortcuts panel"
          >
            ×
          </button>
        </div>

        {/* Content — one section per context */}
        <div className="px-6 py-4 space-y-6">
          {ALL_CONTEXTS.map((ctx) => {
            const shortcuts = KEYBOARD_SHORTCUTS.filter((s) => s.context === ctx);
            if (shortcuts.length === 0) return null;

            return (
              <div key={ctx}>
                <div className="flex items-center gap-2 mb-3">
                  <span className="w-6 h-6 rounded bg-gray-800 text-white text-xs flex items-center justify-center font-mono font-bold">
                    {CONTEXT_ICONS[ctx]}
                  </span>
                  <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">
                    {CONTEXT_LABELS[ctx]}
                  </h3>
                </div>
                <div className="space-y-1">
                  {shortcuts.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between py-1.5 px-2 rounded hover:bg-gray-50"
                    >
                      <span className="text-sm text-gray-700">{s.description}</span>
                      <kbd className="text-xs font-mono bg-gray-100 text-gray-800 border border-gray-300 rounded px-2 py-0.5 ml-4 whitespace-nowrap">
                        {formatShortcutKey(s)}
                      </kbd>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-gray-100 bg-gray-50 text-xs text-gray-400 text-center rounded-b-xl">
          Shortcuts are disabled while typing in input fields
        </div>
      </div>
    </div>
  );
}
