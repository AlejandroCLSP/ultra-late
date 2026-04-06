/**
 * useKeyboardShortcuts.ts — Custom hook for registering keyboard shortcuts.
 *
 * Usage:
 *   const { register, unregister, isHelpOpen, closeHelp } = useKeyboardShortcuts({
 *     context: "builder",
 *     onAction: (action) => { ... },
 *   });
 *
 * The global "?" shortcut to open the help overlay is always registered
 * regardless of context.
 *
 * Conflict prevention: shortcuts are registered globally on the window.
 * Input elements (input, textarea, select, [contenteditable]) are excluded
 * unless the shortcut is specifically designed for inputs.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { KEYBOARD_SHORTCUTS, matchesShortcut, type ShortcutDef } from "../utils/keyboardShortcuts";

type ShortcutContext = ShortcutDef["context"];

interface UseKeyboardShortcutsOptions {
  /** Which context's shortcuts to activate (plus "global" always). */
  context: ShortcutContext;
  /**
   * Callback invoked when a shortcut fires.
   * Receives the action string from the shortcut definition.
   */
  onAction: (action: string, shortcut: ShortcutDef) => void;
  /** Whether to disable all shortcuts (e.g. while a modal is open). */
  disabled?: boolean;
}

interface UseKeyboardShortcutsResult {
  /** Whether the help overlay is open. */
  isHelpOpen: boolean;
  /** Close the help overlay. */
  closeHelp: () => void;
  /** Manually open the help overlay. */
  openHelp: () => void;
}

/** Elements where typing is expected — shortcuts should not fire here. */
const INPUT_TAGS = new Set(["INPUT", "TEXTAREA", "SELECT"]);

function isTypingTarget(el: Element | null): boolean {
  if (!el) return false;
  if (INPUT_TAGS.has(el.tagName)) return true;
  if ((el as HTMLElement).isContentEditable) return true;
  return false;
}

export function useKeyboardShortcuts({
  context,
  onAction,
  disabled = false,
}: UseKeyboardShortcutsOptions): UseKeyboardShortcutsResult {
  const [isHelpOpen, setIsHelpOpen] = useState(false);
  const onActionRef = useRef(onAction);
  onActionRef.current = onAction;

  const closeHelp = useCallback(() => setIsHelpOpen(false), []);
  const openHelp = useCallback(() => setIsHelpOpen(true), []);

  useEffect(() => {
    if (disabled) return;

    // Active shortcuts: global + current context
    const activeShortcuts = KEYBOARD_SHORTCUTS.filter(
      (s) => s.context === "global" || s.context === context
    );

    const handleKeyDown = (event: KeyboardEvent) => {
      // Don't fire while typing in inputs (except explicit non-modifier shortcuts)
      if (isTypingTarget(document.activeElement)) return;

      for (const shortcut of activeShortcuts) {
        if (matchesShortcut(event, shortcut)) {
          if (shortcut.action === "SHOW_HELP") {
            event.preventDefault();
            setIsHelpOpen((v) => !v);
            return;
          }

          // Don't intercept browser shortcuts (Ctrl+C/V/X/A)
          const reservedKeys = new Set(["c", "v", "x", "a"]);
          if (event.ctrlKey && !event.shiftKey && !event.altKey && reservedKeys.has(event.key.toLowerCase())) {
            continue;
          }

          event.preventDefault();
          onActionRef.current(shortcut.action, shortcut);
          return;
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [context, disabled]);

  return { isHelpOpen, closeHelp, openHelp };
}
