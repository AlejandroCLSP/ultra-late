/**
 * CoverPageBuilder.tsx — Cover page configuration form for the paper builder.
 *
 * Placed in the right panel (PaperSettings area) under a "Cover Page" tab.
 *
 * Features:
 * - Institution name and logo upload
 * - Exam board logo upload
 * - Paper number / component reference fields
 * - Candidate details box toggles (Name, Candidate Number, Centre Number,
 *   Teacher Name, Group/Set — each independently toggleable)
 * - Instructions textarea with starter template selector
 * - Confidentiality label (custom text)
 * - Template variant selector: GCSE Standard, A Level Standard, Multiple Choice, Custom
 * - Live preview thumbnail (iframe or server-rendered HTML preview)
 *
 * All changes are debounced and synced to the backend via updateMetadata.
 */

import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { useBuilderStore } from "../../store/builderStore";
import type { PaperBuildUpdate } from "../../types/paper_build";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface CoverPageConfig {
  // Institution
  institution_name?: string;
  institution_logo_b64?: string;
  institution_logo_mime?: string;
  institution_logo_url?: string;

  // Exam board logo
  board_logo_b64?: string;
  board_logo_mime?: string;
  board_logo_url?: string;

  // Paper reference
  paper_number?: string;
  component?: string;

  // Candidate detail toggles (all true by default)
  show_candidate_box?: boolean;
  show_name?: boolean;
  show_candidate_number?: boolean;
  show_centre_number?: boolean;
  show_teacher_name?: boolean;
  show_group?: boolean;

  // Instructions text
  instructions?: string;

  // Confidentiality label (overrides auto Draft/Final label)
  confidentiality_label?: string;

  // Template variant
  variant?: TemplateVariant;
}

export type TemplateVariant =
  | "gcse_standard"
  | "a_level_standard"
  | "multiple_choice"
  | "custom";

const TEMPLATE_VARIANTS: { key: TemplateVariant; label: string }[] = [
  { key: "gcse_standard", label: "GCSE Standard" },
  { key: "a_level_standard", label: "A Level / AS Level" },
  { key: "multiple_choice", label: "Multiple Choice" },
  { key: "custom", label: "Custom" },
];

// Starter instruction templates keyed by variant
const STARTER_INSTRUCTIONS: Record<TemplateVariant, string> = {
  gcse_standard:
    "Answer ALL questions.\nWrite your answers in the spaces provided.\n" +
    "Write in black ink. Pencil may only be used for diagrams.\n" +
    "Do not use correction fluid.\n" +
    "At the end of the examination, hand in this question paper.\n" +
    "The marks for each question are shown in brackets.",
  a_level_standard:
    "Answer ALL questions in Section A and the required questions in Section B.\n" +
    "Write your answers in the spaces provided.\n" +
    "Write in black ink.\n" +
    "Show all working where required. Marks may be awarded for method.\n" +
    "The marks for each question are shown in brackets.",
  multiple_choice:
    "Answer ALL questions.\n" +
    "For each question choose the answer you think is best and mark your choice clearly.\n" +
    "Use a pencil for the multiple choice answer sheet.\n" +
    "If you change your mind, erase your first answer completely.\n" +
    "Each correct answer scores 1 mark. No marks are deducted for incorrect answers.",
  custom:
    "Answer all questions in the spaces provided.\nWrite in black ink.\n" +
    "The marks for each question are shown in brackets.",
};

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

interface FieldProps {
  label: string;
  children: React.ReactNode;
  testId?: string;
  hint?: string;
}

const Field: React.FC<FieldProps> = ({ label, children, testId, hint }) => (
  <div className="space-y-1" data-testid={testId}>
    <label className="block text-xs font-medium text-gray-600">{label}</label>
    {children}
    {hint && <p className="text-xs text-gray-400">{hint}</p>}
  </div>
);

const Toggle: React.FC<{
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  testId?: string;
}> = ({ label, checked, onChange, testId }) => (
  <div className="flex items-center justify-between" data-testid={testId}>
    <span className="text-xs text-gray-600">{label}</span>
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors focus:outline-none ${
        checked ? "bg-indigo-500" : "bg-gray-200"
      }`}
    >
      <span
        className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
          checked ? "translate-x-5" : "translate-x-0.5"
        }`}
      />
    </button>
  </div>
);

const inputCls =
  "w-full text-sm px-2.5 py-1.5 border border-gray-200 rounded-md focus:outline-none " +
  "focus:ring-1 focus:ring-indigo-400 bg-white";
const selectCls =
  "w-full text-sm px-2.5 py-1.5 border border-gray-200 rounded-md focus:outline-none " +
  "focus:ring-1 focus:ring-indigo-400 bg-white";
const sectionHeadCls =
  "text-xs font-semibold uppercase tracking-wide text-gray-500 mt-4 mb-2";

// ---------------------------------------------------------------------------
// Logo upload helper
// ---------------------------------------------------------------------------

function readFileAsBase64(
  file: File,
): Promise<{ b64: string; mime: string; ext: string }> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      const dataUrl = e.target?.result as string;
      const [header, b64] = dataUrl.split(",");
      const mime = header.replace("data:", "").replace(";base64", "");
      const ext = mime.split("/")[1] ?? "png";
      resolve({ b64, mime, ext });
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const CoverPageBuilder: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const updateMetadata = useBuilderStore((s) => s.updateMetadata);

  const [cfg, setCfg] = useState<CoverPageConfig>({});
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Sync cfg from currentPaper.cover_page_config
  useEffect(() => {
    if (!currentPaper) return;
    const raw = currentPaper.cover_page_config as CoverPageConfig | null;
    setCfg(raw ?? {});
  }, [currentPaper]);

  // Debounced persist to backend
  const persist = useCallback(
    (nextCfg: CoverPageConfig) => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => {
        const payload: PaperBuildUpdate = {
          cover_page_config: nextCfg as Record<string, unknown>,
        };
        updateMetadata(payload);
      }, 400);
    },
    [updateMetadata],
  );

  const update = useCallback(
    (patch: Partial<CoverPageConfig>) => {
      setCfg((prev) => {
        const next = { ...prev, ...patch };
        persist(next);
        return next;
      });
    },
    [persist],
  );

  // Logo upload handler
  const handleLogoUpload = async (
    field: "institution" | "board",
    file: File,
  ) => {
    try {
      const { b64, mime, ext } = await readFileAsBase64(file);
      if (field === "institution") {
        update({
          institution_logo_b64: b64,
          institution_logo_mime: ext,
          institution_logo_url: undefined,
        });
      } else {
        update({
          board_logo_b64: b64,
          board_logo_mime: ext,
          board_logo_url: undefined,
        });
      }
    } catch {
      // Silently ignore read errors in UI
    }
  };

  // Apply starter template
  const applyTemplate = (variant: TemplateVariant) => {
    update({
      variant,
      instructions: STARTER_INSTRUCTIONS[variant],
    });
  };

  if (!currentPaper) {
    return (
      <p className="text-sm text-gray-400 italic" data-testid="cover-no-paper">
        No paper loaded.
      </p>
    );
  }

  const showCandidateBox = cfg.show_candidate_box !== false;

  return (
    <form
      className="space-y-3"
      onSubmit={(e) => e.preventDefault()}
      data-testid="cover-page-builder-form"
    >
      {/* ------------------------------------------------------------------ */}
      {/* Template variant selector                                           */}
      {/* ------------------------------------------------------------------ */}
      <Field label="Template" testId="field-template-variant">
        <select
          className={selectCls}
          value={cfg.variant ?? "gcse_standard"}
          onChange={(e) => applyTemplate(e.target.value as TemplateVariant)}
          data-testid="cover-template-select"
        >
          {TEMPLATE_VARIANTS.map((v) => (
            <option key={v.key} value={v.key}>
              {v.label}
            </option>
          ))}
        </select>
      </Field>

      {/* ------------------------------------------------------------------ */}
      {/* Institution                                                         */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Institution</p>

      <Field label="Institution Name" testId="field-institution-name">
        <input
          type="text"
          className={inputCls}
          value={cfg.institution_name ?? ""}
          onChange={(e) => update({ institution_name: e.target.value })}
          placeholder="e.g. Springfield Grammar School"
          data-testid="cover-institution-name"
        />
      </Field>

      <Field
        label="Institution Logo"
        testId="field-institution-logo"
        hint="PNG or JPEG, max 2 MB"
      >
        {cfg.institution_logo_b64 ? (
          <div className="flex items-center gap-2">
            <img
              src={`data:image/${cfg.institution_logo_mime ?? "png"};base64,${cfg.institution_logo_b64}`}
              alt="Institution logo preview"
              className="h-10 w-auto border border-gray-200 rounded"
              data-testid="cover-institution-logo-preview"
            />
            <button
              type="button"
              className="text-xs text-red-400 hover:text-red-600"
              onClick={() =>
                update({
                  institution_logo_b64: undefined,
                  institution_logo_mime: undefined,
                })
              }
              data-testid="cover-institution-logo-remove"
            >
              Remove
            </button>
          </div>
        ) : (
          <input
            type="file"
            accept="image/png,image/jpeg,image/svg+xml"
            className="text-sm text-gray-500 file:mr-2 file:py-1 file:px-2 file:rounded file:border-0 file:text-xs file:bg-indigo-50 file:text-indigo-600 hover:file:bg-indigo-100"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleLogoUpload("institution", file);
            }}
            data-testid="cover-institution-logo-upload"
          />
        )}
      </Field>

      {/* ------------------------------------------------------------------ */}
      {/* Exam board logo                                                     */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Exam Board</p>

      <Field
        label="Exam Board Logo"
        testId="field-board-logo"
        hint="PNG or JPEG, max 2 MB"
      >
        {cfg.board_logo_b64 ? (
          <div className="flex items-center gap-2">
            <img
              src={`data:image/${cfg.board_logo_mime ?? "png"};base64,${cfg.board_logo_b64}`}
              alt="Board logo preview"
              className="h-10 w-auto border border-gray-200 rounded"
              data-testid="cover-board-logo-preview"
            />
            <button
              type="button"
              className="text-xs text-red-400 hover:text-red-600"
              onClick={() =>
                update({
                  board_logo_b64: undefined,
                  board_logo_mime: undefined,
                })
              }
              data-testid="cover-board-logo-remove"
            >
              Remove
            </button>
          </div>
        ) : (
          <input
            type="file"
            accept="image/png,image/jpeg,image/svg+xml"
            className="text-sm text-gray-500 file:mr-2 file:py-1 file:px-2 file:rounded file:border-0 file:text-xs file:bg-indigo-50 file:text-indigo-600 hover:file:bg-indigo-100"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleLogoUpload("board", file);
            }}
            data-testid="cover-board-logo-upload"
          />
        )}
      </Field>

      {/* ------------------------------------------------------------------ */}
      {/* Paper reference                                                     */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Paper Reference</p>

      <div className="grid grid-cols-2 gap-2">
        <Field label="Paper Number" testId="field-paper-number">
          <input
            type="text"
            className={inputCls}
            value={cfg.paper_number ?? ""}
            onChange={(e) => update({ paper_number: e.target.value })}
            placeholder="e.g. 1"
            data-testid="cover-paper-number"
          />
        </Field>
        <Field label="Component" testId="field-component">
          <input
            type="text"
            className={inputCls}
            value={cfg.component ?? ""}
            onChange={(e) => update({ component: e.target.value })}
            placeholder="e.g. Living World"
            data-testid="cover-component"
          />
        </Field>
      </div>

      {/* ------------------------------------------------------------------ */}
      {/* Candidate details box                                               */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Candidate Details Box</p>

      <Toggle
        label="Show candidate details box"
        checked={showCandidateBox}
        onChange={(v) => update({ show_candidate_box: v })}
        testId="toggle-candidate-box"
      />

      {showCandidateBox && (
        <div className="space-y-2 pl-3 border-l-2 border-gray-100">
          <Toggle
            label="Name field"
            checked={cfg.show_name !== false}
            onChange={(v) => update({ show_name: v })}
            testId="toggle-show-name"
          />
          <Toggle
            label="Candidate Number field"
            checked={cfg.show_candidate_number !== false}
            onChange={(v) => update({ show_candidate_number: v })}
            testId="toggle-show-candidate-number"
          />
          <Toggle
            label="Centre Number field"
            checked={cfg.show_centre_number !== false}
            onChange={(v) => update({ show_centre_number: v })}
            testId="toggle-show-centre-number"
          />
          <Toggle
            label="Teacher / Tutor field"
            checked={cfg.show_teacher_name === true}
            onChange={(v) => update({ show_teacher_name: v })}
            testId="toggle-show-teacher-name"
          />
          <Toggle
            label="Group / Set field"
            checked={cfg.show_group === true}
            onChange={(v) => update({ show_group: v })}
            testId="toggle-show-group"
          />
        </div>
      )}

      {/* ------------------------------------------------------------------ */}
      {/* Instructions                                                        */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Instructions to Candidates</p>

      <Field label="Instructions" testId="field-instructions">
        <textarea
          rows={6}
          className={`${inputCls} resize-y font-mono`}
          value={cfg.instructions ?? ""}
          onChange={(e) => update({ instructions: e.target.value })}
          placeholder="Enter instructions to candidates..."
          data-testid="cover-instructions-textarea"
        />
      </Field>

      <div className="flex items-center gap-1 flex-wrap">
        <span className="text-xs text-gray-400">Load starter:</span>
        {TEMPLATE_VARIANTS.map((v) => (
          <button
            key={v.key}
            type="button"
            className="text-xs px-2 py-0.5 rounded bg-gray-100 hover:bg-gray-200 text-gray-600"
            onClick={() => applyTemplate(v.key)}
            data-testid={`starter-template-${v.key}`}
          >
            {v.label}
          </button>
        ))}
      </div>

      {/* ------------------------------------------------------------------ */}
      {/* Confidentiality label                                               */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Confidentiality</p>

      <Field
        label="Confidentiality Label"
        testId="field-confidentiality-label"
        hint='Leave blank to use automatic (DRAFT for draft papers, none for final).'
      >
        <input
          type="text"
          className={inputCls}
          value={cfg.confidentiality_label ?? ""}
          onChange={(e) =>
            update({ confidentiality_label: e.target.value || undefined })
          }
          placeholder="e.g. STRICTLY CONFIDENTIAL"
          data-testid="cover-confidentiality-label"
        />
      </Field>
    </form>
  );
};

export default CoverPageBuilder;
