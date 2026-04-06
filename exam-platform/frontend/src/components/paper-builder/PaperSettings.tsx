/**
 * PaperSettings.tsx — Paper metadata settings form in the right panel.
 *
 * Fields:
 * - Title (required)
 * - Subject
 * - Qualification level
 * - Board attribution
 * - Tier
 * - Date
 * - Session
 * - Duration (auto-estimated from marks, overridable)
 * - Instructions
 * - Tiered mode toggle
 * - Watermark text
 *
 * Changes are applied on blur/submit and synced to the backend.
 */

import React, { useEffect, useState } from "react";
import { useBuilderStore } from "../../store/builderStore";
import type { PaperBuildUpdate } from "../../types/paper_build";

// ---------------------------------------------------------------------------
// Form field helpers
// ---------------------------------------------------------------------------

interface FieldProps {
  label: string;
  children: React.ReactNode;
  testId?: string;
}

const Field: React.FC<FieldProps> = ({ label, children, testId }) => (
  <div className="space-y-1" data-testid={testId}>
    <label className="block text-xs font-medium text-gray-600">{label}</label>
    {children}
  </div>
);

const inputCls =
  "w-full text-sm px-2.5 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white";
const selectCls =
  "w-full text-sm px-2.5 py-1.5 border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-400 bg-white";

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const PaperSettings: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const updateMetadata = useBuilderStore((s) => s.updateMetadata);
  const estimatedDurationMinutes = useBuilderStore((s) => s.estimatedDurationMinutes);

  const [form, setForm] = useState<PaperBuildUpdate>({});
  const [isDurationOverridden, setIsDurationOverridden] = useState(false);

  // Sync form state when currentPaper changes
  useEffect(() => {
    if (!currentPaper) {
      setForm({});
      return;
    }
    setForm({
      title: currentPaper.title,
      subject: currentPaper.subject ?? "",
      board_attribution: currentPaper.board_attribution ?? "",
      qualification_level: currentPaper.qualification_level ?? "",
      tier: currentPaper.tier ?? "",
      date: currentPaper.date ?? "",
      duration_minutes: currentPaper.duration_minutes ?? undefined,
      instructions: currentPaper.instructions ?? "",
      tiered_mode: currentPaper.tiered_mode,
      watermark_text: currentPaper.watermark_text ?? "",
      status: currentPaper.status,
    });
    setIsDurationOverridden(currentPaper.duration_minutes !== null && currentPaper.duration_minutes !== undefined);
  }, [currentPaper]);

  if (!currentPaper) {
    return (
      <p className="text-sm text-gray-400 italic" data-testid="settings-no-paper">
        No paper loaded.
      </p>
    );
  }

  const handleChange = (key: keyof PaperBuildUpdate, value: string | number | boolean | undefined) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const buildPayload = (overrides: Partial<PaperBuildUpdate> = {}): PaperBuildUpdate => ({
    title: overrides.title ?? form.title ?? currentPaper.title,
    subject: overrides.subject !== undefined ? (overrides.subject || undefined) : (form.subject || undefined),
    board_attribution: overrides.board_attribution !== undefined ? (overrides.board_attribution || undefined) : (form.board_attribution || undefined),
    qualification_level: overrides.qualification_level !== undefined ? (overrides.qualification_level || undefined) : (form.qualification_level || undefined),
    tier: overrides.tier !== undefined ? (overrides.tier || undefined) : (form.tier || undefined),
    date: overrides.date !== undefined ? (overrides.date || undefined) : (form.date || undefined),
    duration_minutes: isDurationOverridden ? (form.duration_minutes ?? undefined) : undefined,
    instructions: overrides.instructions !== undefined ? (overrides.instructions || undefined) : (form.instructions || undefined),
    tiered_mode: overrides.tiered_mode !== undefined ? overrides.tiered_mode : form.tiered_mode,
    watermark_text: overrides.watermark_text !== undefined ? (overrides.watermark_text || undefined) : (form.watermark_text || undefined),
    status: overrides.status ?? form.status,
  });

  const handleBlur = () => {
    updateMetadata(buildPayload());
  };

  const handleImmediateUpdate = (key: keyof PaperBuildUpdate, value: string | number | boolean | undefined) => {
    // For toggles and selects: update local state AND immediately persist with the new value
    setForm((prev) => ({ ...prev, [key]: value }));
    updateMetadata(buildPayload({ [key]: value }));
  };

  const effectiveDuration = isDurationOverridden
    ? (form.duration_minutes ?? estimatedDurationMinutes)
    : estimatedDurationMinutes;

  return (
    <form
      className="space-y-3"
      onSubmit={(e) => e.preventDefault()}
      data-testid="paper-settings-form"
    >
      {/* Title */}
      <Field label="Title" testId="field-title">
        <input
          type="text"
          className={inputCls}
          value={form.title ?? ""}
          onChange={(e) => handleChange("title", e.target.value)}
          onBlur={handleBlur}
          data-testid="settings-title"
          required
        />
      </Field>

      {/* Subject */}
      <Field label="Subject" testId="field-subject">
        <input
          type="text"
          className={inputCls}
          value={form.subject ?? ""}
          onChange={(e) => handleChange("subject", e.target.value)}
          onBlur={handleBlur}
          data-testid="settings-subject"
          placeholder="e.g. Biology"
        />
      </Field>

      {/* Board */}
      <Field label="Board" testId="field-board">
        <select
          className={selectCls}
          value={form.board_attribution ?? ""}
          onChange={(e) => handleImmediateUpdate("board_attribution", e.target.value)}
          data-testid="settings-board"
        >
          <option value="">Select board</option>
          <option value="AQA">AQA</option>
          <option value="OCR">OCR</option>
          <option value="Edexcel">Edexcel</option>
          <option value="WJEC">WJEC</option>
          <option value="CCEA">CCEA</option>
        </select>
      </Field>

      {/* Qualification level */}
      <Field label="Qualification Level" testId="field-level">
        <select
          className={selectCls}
          value={form.qualification_level ?? ""}
          onChange={(e) => handleImmediateUpdate("qualification_level", e.target.value)}
          data-testid="settings-level"
        >
          <option value="">Select level</option>
          <option value="GCSE">GCSE</option>
          <option value="A_Level">A Level</option>
          <option value="AS_Level">AS Level</option>
        </select>
      </Field>

      {/* Tier */}
      <Field label="Tier" testId="field-tier">
        <select
          className={selectCls}
          value={form.tier ?? ""}
          onChange={(e) => handleImmediateUpdate("tier", e.target.value)}
          data-testid="settings-tier"
        >
          <option value="">All tiers</option>
          <option value="Foundation">Foundation</option>
          <option value="Higher">Higher</option>
        </select>
      </Field>

      {/* Date */}
      <Field label="Exam Date" testId="field-date">
        <input
          type="date"
          className={inputCls}
          value={form.date ?? ""}
          onChange={(e) => handleChange("date", e.target.value)}
          onBlur={handleBlur}
          data-testid="settings-date"
        />
      </Field>

      {/* Duration */}
      <Field label="Duration (minutes)" testId="field-duration">
        <div className="flex items-center gap-2">
          <input
            type="number"
            min={1}
            className={`${inputCls} flex-1`}
            value={effectiveDuration}
            onChange={(e) => {
              setIsDurationOverridden(true);
              handleChange("duration_minutes", Number(e.target.value));
            }}
            onBlur={handleBlur}
            data-testid="settings-duration"
          />
          {isDurationOverridden && (
            <button
              type="button"
              className="text-xs text-gray-400 hover:text-gray-600"
              onClick={() => {
                setIsDurationOverridden(false);
                handleChange("duration_minutes", undefined);
                handleBlur();
              }}
              title="Reset to auto (1 mark/minute)"
              data-testid="reset-duration-btn"
            >
              Auto
            </button>
          )}
        </div>
        {!isDurationOverridden && (
          <p className="text-xs text-gray-400 mt-0.5">Auto: {estimatedDurationMinutes} min (1 mark/min)</p>
        )}
      </Field>

      {/* Instructions */}
      <Field label="General Instructions" testId="field-instructions">
        <textarea
          rows={3}
          className={`${inputCls} resize-none`}
          value={form.instructions ?? ""}
          onChange={(e) => handleChange("instructions", e.target.value)}
          onBlur={handleBlur}
          data-testid="settings-instructions"
          placeholder="e.g. Answer all questions in Section A..."
        />
      </Field>

      {/* Watermark text */}
      <Field label="Watermark Text" testId="field-watermark">
        <input
          type="text"
          className={inputCls}
          value={form.watermark_text ?? ""}
          onChange={(e) => handleChange("watermark_text", e.target.value)}
          onBlur={handleBlur}
          data-testid="settings-watermark"
          placeholder="e.g. DRAFT — NOT FOR DISTRIBUTION"
        />
      </Field>

      {/* Tiered mode toggle */}
      <div className="flex items-center justify-between py-1" data-testid="field-tiered-mode">
        <div>
          <p className="text-xs font-medium text-gray-600">Tiered Paper Mode</p>
          <p className="text-xs text-gray-400">Mark questions Foundation/Higher/Shared</p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={form.tiered_mode ?? false}
          onClick={() => {
            handleImmediateUpdate("tiered_mode", !form.tiered_mode);
          }}
          className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none ${
            form.tiered_mode ? "bg-indigo-600" : "bg-gray-200"
          }`}
          data-testid="settings-tiered-mode-toggle"
        >
          <span
            className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
              form.tiered_mode ? "translate-x-6" : "translate-x-1"
            }`}
          />
        </button>
      </div>

      {/* Status */}
      <Field label="Status" testId="field-status">
        <select
          className={selectCls}
          value={form.status ?? "Draft"}
          onChange={(e) => handleImmediateUpdate("status", e.target.value)}
          data-testid="settings-status"
        >
          <option value="Draft">Draft</option>
          <option value="Final">Final</option>
          <option value="Archived">Archived</option>
        </select>
      </Field>
    </form>
  );
};

export default PaperSettings;
