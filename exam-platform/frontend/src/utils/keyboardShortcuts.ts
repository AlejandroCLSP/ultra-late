/**
 * keyboardShortcuts.ts — Keyboard shortcut definitions and registry.
 *
 * All shortcuts for the exam platform grouped by context:
 *   global, builder, browser, admin.
 *
 * Each shortcut:
 *   - id: unique identifier
 *   - key: key string (e.g. "s", "k")
 *   - ctrlKey, shiftKey, altKey, metaKey: modifier flags
 *   - description: human-readable description
 *   - context: which part of the app this applies to
 *   - action: string identifier used by consumers to dispatch the action
 */

export interface ShortcutDef {
  id: string;
  key: string;
  ctrlKey?: boolean;
  shiftKey?: boolean;
  altKey?: boolean;
  metaKey?: boolean;
  description: string;
  context: "global" | "builder" | "browser" | "admin";
  action: string;
}

export const KEYBOARD_SHORTCUTS: ShortcutDef[] = [
  // ─── Global ───────────────────────────────────────────────────────────────
  {
    id: "help",
    key: "?",
    description: "Show keyboard shortcuts",
    context: "global",
    action: "SHOW_HELP",
  },

  // ─── Builder ──────────────────────────────────────────────────────────────
  {
    id: "save",
    key: "s",
    ctrlKey: true,
    description: "Save draft",
    context: "builder",
    action: "SAVE_DRAFT",
  },
  {
    id: "undo",
    key: "z",
    ctrlKey: true,
    description: "Undo last action",
    context: "builder",
    action: "UNDO",
  },
  {
    id: "redo",
    key: "z",
    ctrlKey: true,
    shiftKey: true,
    description: "Redo last undone action",
    context: "builder",
    action: "REDO",
  },
  {
    id: "preview",
    key: "p",
    ctrlKey: true,
    description: "Toggle preview mode",
    context: "builder",
    action: "TOGGLE_PREVIEW",
  },
  {
    id: "export",
    key: "e",
    ctrlKey: true,
    description: "Export paper (PDF)",
    context: "builder",
    action: "EXPORT_PDF",
  },
  {
    id: "add-section",
    key: "s",
    ctrlKey: true,
    shiftKey: true,
    description: "Add new section",
    context: "builder",
    action: "ADD_SECTION",
  },
  {
    id: "search-focus",
    key: "k",
    ctrlKey: true,
    description: "Focus question search",
    context: "builder",
    action: "FOCUS_SEARCH",
  },
  {
    id: "qa-check",
    key: "q",
    ctrlKey: true,
    description: "Open QA check panel",
    context: "builder",
    action: "OPEN_QA",
  },
  {
    id: "add-question",
    key: "a",
    ctrlKey: true,
    shiftKey: true,
    description: "Add selected question to paper",
    context: "builder",
    action: "ADD_QUESTION",
  },
  {
    id: "delete-question",
    key: "Delete",
    description: "Delete selected question from paper",
    context: "builder",
    action: "DELETE_QUESTION",
  },
  {
    id: "move-up",
    key: "ArrowUp",
    altKey: true,
    description: "Move selected question up",
    context: "builder",
    action: "MOVE_UP",
  },
  {
    id: "move-down",
    key: "ArrowDown",
    altKey: true,
    description: "Move selected question down",
    context: "builder",
    action: "MOVE_DOWN",
  },

  // ─── Browser ──────────────────────────────────────────────────────────────
  {
    id: "browser-search",
    key: "/",
    description: "Focus search input",
    context: "browser",
    action: "FOCUS_SEARCH",
  },
  {
    id: "browser-next",
    key: "ArrowDown",
    description: "Select next question",
    context: "browser",
    action: "SELECT_NEXT",
  },
  {
    id: "browser-prev",
    key: "ArrowUp",
    description: "Select previous question",
    context: "browser",
    action: "SELECT_PREV",
  },
  {
    id: "browser-favourite",
    key: "f",
    description: "Toggle favourite on selected question",
    context: "browser",
    action: "TOGGLE_FAVOURITE",
  },

  // ─── Admin ────────────────────────────────────────────────────────────────
  {
    id: "admin-approve",
    key: "Enter",
    ctrlKey: true,
    description: "Approve selected review item",
    context: "admin",
    action: "APPROVE_ITEM",
  },
  {
    id: "admin-reject",
    key: "Backspace",
    ctrlKey: true,
    description: "Reject selected review item",
    context: "admin",
    action: "REJECT_ITEM",
  },
  {
    id: "admin-next",
    key: "ArrowDown",
    description: "Select next review item",
    context: "admin",
    action: "NEXT_ITEM",
  },
  {
    id: "admin-prev",
    key: "ArrowUp",
    description: "Select previous review item",
    context: "admin",
    action: "PREV_ITEM",
  },
];

/**
 * Returns the human-readable key combination string for a shortcut.
 * e.g. "Ctrl+S", "Ctrl+Shift+Z", "?"
 */
export function formatShortcutKey(shortcut: ShortcutDef): string {
  const parts: string[] = [];
  // macOS uses Cmd instead of Ctrl
  const isMac = typeof navigator !== "undefined" && /Mac/i.test(navigator.platform);
  if (shortcut.ctrlKey) parts.push(isMac ? "⌘" : "Ctrl");
  if (shortcut.altKey) parts.push(isMac ? "⌥" : "Alt");
  if (shortcut.shiftKey) parts.push("Shift");
  if (shortcut.metaKey) parts.push(isMac ? "⌘" : "Meta");

  const key = shortcut.key === " " ? "Space" : shortcut.key;
  parts.push(key.length === 1 ? key.toUpperCase() : key);

  return parts.join("+");
}

/**
 * Check whether a keyboard event matches a shortcut definition.
 */
export function matchesShortcut(event: KeyboardEvent, shortcut: ShortcutDef): boolean {
  // Normalise Ctrl to also match Cmd on macOS
  const ctrlOrMeta = event.ctrlKey || event.metaKey;

  if (shortcut.ctrlKey && !ctrlOrMeta) return false;
  if (!shortcut.ctrlKey && ctrlOrMeta) return false;
  if ((shortcut.shiftKey ?? false) !== event.shiftKey) return false;
  if ((shortcut.altKey ?? false) !== event.altKey) return false;

  return event.key === shortcut.key;
}

/**
 * Look up shortcuts by context.
 */
export function getShortcutsByContext(context: ShortcutDef["context"]): ShortcutDef[] {
  return KEYBOARD_SHORTCUTS.filter((s) => s.context === context);
}

export const ALL_CONTEXTS = ["global", "builder", "browser", "admin"] as const;
