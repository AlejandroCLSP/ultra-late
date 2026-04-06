/**
 * hooks/useAutoSave.ts — Auto-save hook for the paper builder.
 *
 * Triggers a version snapshot automatically:
 *   1. After 5 minutes of inactivity (no canvas changes).
 *   2. After every 10 cumulative changes since the last auto-save.
 *
 * Returns:
 *   lastSaveTime   — Date of the last successful auto-save (null if never saved)
 *   isSaving       — true while the save request is in-flight
 *   changeCount    — number of changes since last auto-save
 *   recordChange   — call this from the canvas on every question add/remove/reorder
 *   forceSave      — imperatively trigger an auto-save now
 *
 * Usage:
 *   const { lastSaveTime, recordChange } = useAutoSave(paperId);
 *   // Call recordChange() on every canvas mutation.
 */

import { useState, useEffect, useRef, useCallback } from "react";
import { paperBuilderService } from "../services/paperBuilder";

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const IDLE_TIMEOUT_MS = 5 * 60 * 1000;   // 5 minutes
const CHANGE_THRESHOLD = 10;              // auto-save after every 10 changes

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export interface AutoSaveState {
  lastSaveTime: Date | null;
  isSaving: boolean;
  changeCount: number;
  recordChange: () => void;
  forceSave: () => Promise<void>;
}

export function useAutoSave(paperId: number | null): AutoSaveState {
  const [lastSaveTime, setLastSaveTime] = useState<Date | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [changeCount, setChangeCount] = useState(0);

  // Refs to avoid stale closures in timer callbacks
  const changeCountRef = useRef(0);
  const isSavingRef = useRef(false);
  const idleTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ---------------------------------------------------------------------------
  // Core save function
  // ---------------------------------------------------------------------------

  const doSave = useCallback(async () => {
    if (!paperId || isSavingRef.current) return;

    isSavingRef.current = true;
    setIsSaving(true);

    try {
      await paperBuilderService.saveVersion(paperId, "Auto-save");
      const now = new Date();
      setLastSaveTime(now);
      // Reset change counter
      changeCountRef.current = 0;
      setChangeCount(0);
    } catch (err) {
      console.warn("[useAutoSave] Auto-save failed:", err);
    } finally {
      isSavingRef.current = false;
      setIsSaving(false);
    }
  }, [paperId]);

  // ---------------------------------------------------------------------------
  // Reset idle timer
  // ---------------------------------------------------------------------------

  const resetIdleTimer = useCallback(() => {
    if (idleTimerRef.current) {
      clearTimeout(idleTimerRef.current);
    }
    idleTimerRef.current = setTimeout(() => {
      doSave();
    }, IDLE_TIMEOUT_MS);
  }, [doSave]);

  // ---------------------------------------------------------------------------
  // Record a change
  // ---------------------------------------------------------------------------

  const recordChange = useCallback(() => {
    if (!paperId) return;

    changeCountRef.current += 1;
    setChangeCount(changeCountRef.current);

    // Trigger save if threshold reached
    if (changeCountRef.current >= CHANGE_THRESHOLD) {
      doSave();
    }

    // Reset idle timer
    resetIdleTimer();
  }, [paperId, doSave, resetIdleTimer]);

  // ---------------------------------------------------------------------------
  // Cleanup
  // ---------------------------------------------------------------------------

  useEffect(() => {
    return () => {
      if (idleTimerRef.current) {
        clearTimeout(idleTimerRef.current);
      }
    };
  }, []);

  // ---------------------------------------------------------------------------
  // Force save (imperative)
  // ---------------------------------------------------------------------------

  const forceSave = useCallback(async () => {
    await doSave();
  }, [doSave]);

  return {
    lastSaveTime,
    isSaving,
    changeCount,
    recordChange,
    forceSave,
  };
}

export default useAutoSave;
