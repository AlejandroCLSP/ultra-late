/**
 * WatermarkConfig.tsx — Watermark and header/footer branding configuration UI.
 *
 * Placed in the PaperSettings right panel under a "Watermark & Branding" section.
 *
 * Features:
 * - Watermark option dropdown:
 *     None, DRAFT, MOCK EXAM, NOT FOR DISTRIBUTION, CONFIDENTIAL,
 *     School Name (uses institution_name from cover page config), Custom text
 * - Custom text input (shown when "Custom" is selected)
 * - Live preview: shows how the watermark text will appear (diagonal, grey)
 * - Header branding:
 *     Toggle show header, institution name in header, alignment (left/right/centre)
 * - Footer branding:
 *     Toggle show footer, paper title in footer, page number, confidentiality note
 * - Draft/Final status quick toggle (mirrors PaperSettings status field)
 *
 * All changes persist immediately via updateMetadata.
 */

import React, { useEffect, useState } from "react";
import { useBuilderStore } from "../../store/builderStore";
import type { PaperBuildUpdate } from "../../types/paper_build";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export type WatermarkOptionKey =
  | "none"
  | "DRAFT"
  | "MOCK EXAM"
  | "NOT FOR DISTRIBUTION"
  | "CONFIDENTIAL"
  | "school_name"
  | "custom";

export interface WatermarkConfigData {
  option: WatermarkOptionKey;
  custom_text?: string;
}

export interface BrandingConfigData {
  header_show?: boolean;
  header_institution_name?: string;
  header_alignment?: "left" | "center" | "right";
  footer_show?: boolean;
  footer_paper_title?: string;
  footer_show_page_number?: boolean;
  footer_confidentiality_note?: string;
}

const WATERMARK_OPTIONS: { value: WatermarkOptionKey; label: string }[] = [
  { value: "none", label: "None" },
  { value: "DRAFT", label: "DRAFT" },
  { value: "MOCK EXAM", label: "MOCK EXAM" },
  { value: "NOT FOR DISTRIBUTION", label: "NOT FOR DISTRIBUTION" },
  { value: "CONFIDENTIAL", label: "CONFIDENTIAL" },
  { value: "school_name", label: "School Name" },
  { value: "custom", label: "Custom text..." },
];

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
// Watermark preview component
// ---------------------------------------------------------------------------

const WatermarkPreview: React.FC<{ text: string | null }> = ({ text }) => {
  if (!text) {
    return (
      <div
        className="relative flex items-center justify-center h-16 border border-gray-100 rounded bg-gray-50"
        data-testid="watermark-preview-none"
      >
        <span className="text-xs text-gray-300 italic">No watermark</span>
      </div>
    );
  }

  return (
    <div
      className="relative overflow-hidden flex items-center justify-center h-16 border border-gray-200 rounded bg-white"
      data-testid="watermark-preview-active"
    >
      {/* Simulated diagonal watermark */}
      <span
        className="absolute text-gray-200 font-black text-lg uppercase tracking-widest select-none pointer-events-none"
        style={{ transform: "rotate(-30deg)", opacity: 0.5 }}
        aria-hidden="true"
      >
        {text}
      </span>
      <span className="relative text-xs text-gray-400 italic z-10">
        Preview
      </span>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function resolvePreviewText(
  option: WatermarkOptionKey,
  customText: string,
  institutionName: string,
): string | null {
  if (option === "none") return null;
  if (option === "school_name") return institutionName || "School Name";
  if (option === "custom") return customText || null;
  return option;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const WatermarkConfig: React.FC = () => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const updateMetadata = useBuilderStore((s) => s.updateMetadata);

  // Watermark state
  const [option, setOption] = useState<WatermarkOptionKey>("none");
  const [customText, setCustomText] = useState("");

  // Branding state
  const [headerShow, setHeaderShow] = useState(false);
  const [headerInstName, setHeaderInstName] = useState("");
  const [headerAlignment, setHeaderAlignment] = useState<"left" | "center" | "right">("left");
  const [footerShow, setFooterShow] = useState(false);
  const [footerPaperTitle, setFooterPaperTitle] = useState("");
  const [footerShowPageNum, setFooterShowPageNum] = useState(true);
  const [footerConfNote, setFooterConfNote] = useState("");

  // Sync from currentPaper
  useEffect(() => {
    if (!currentPaper) return;

    const cfg = (currentPaper.cover_page_config ?? {}) as Record<string, unknown>;
    const wm = cfg.watermark_config as Record<string, unknown> | undefined;
    const branding = cfg.branding_config as Record<string, unknown> | undefined;

    if (wm) {
      setOption((wm.option as WatermarkOptionKey) ?? "none");
      setCustomText((wm.custom_text as string) ?? "");
    } else if (currentPaper.watermark_text) {
      setOption("custom");
      setCustomText(currentPaper.watermark_text);
    } else if (currentPaper.status === "Draft") {
      setOption("DRAFT");
    } else {
      setOption("none");
    }

    if (branding) {
      setHeaderShow((branding.header_show as boolean) ?? false);
      setHeaderInstName((branding.header_institution_name as string) ?? "");
      setHeaderAlignment((branding.header_alignment as "left" | "center" | "right") ?? "left");
      setFooterShow((branding.footer_show as boolean) ?? false);
      setFooterPaperTitle((branding.footer_paper_title as string) ?? "");
      setFooterShowPageNum((branding.footer_show_page_number as boolean) ?? true);
      setFooterConfNote((branding.footer_confidentiality_note as string) ?? "");
    }
  }, [currentPaper]);

  const persist = (
    nextOption: WatermarkOptionKey,
    nextCustom: string,
    nextBranding: BrandingConfigData,
  ) => {
    if (!currentPaper) return;

    const watermarkConfig: WatermarkConfigData = {
      option: nextOption,
      ...(nextOption === "custom" ? { custom_text: nextCustom } : {}),
    };

    // Resolve watermark_text for legacy field compatibility
    let watermarkText: string | undefined;
    if (nextOption === "none") {
      watermarkText = undefined;
    } else if (nextOption === "custom") {
      watermarkText = nextCustom || undefined;
    } else if (nextOption === "school_name") {
      const instName =
        (currentPaper.cover_page_config as Record<string, unknown>)?.institution_name as string;
      watermarkText = instName || undefined;
    } else {
      watermarkText = nextOption;
    }

    const existingCfg = (currentPaper.cover_page_config ?? {}) as Record<string, unknown>;
    const payload: PaperBuildUpdate = {
      watermark_text: watermarkText,
      cover_page_config: {
        ...existingCfg,
        watermark_config: watermarkConfig as Record<string, unknown>,
        branding_config: nextBranding as Record<string, unknown>,
      },
    };
    updateMetadata(payload);
  };

  const currentBranding = (): BrandingConfigData => ({
    header_show: headerShow,
    header_institution_name: headerInstName,
    header_alignment: headerAlignment,
    footer_show: footerShow,
    footer_paper_title: footerPaperTitle,
    footer_show_page_number: footerShowPageNum,
    footer_confidentiality_note: footerConfNote,
  });

  const handleOptionChange = (newOption: WatermarkOptionKey) => {
    setOption(newOption);
    persist(newOption, customText, currentBranding());
  };

  const handleCustomTextBlur = () => {
    persist(option, customText, currentBranding());
  };

  const handleBrandingChange = <K extends keyof BrandingConfigData>(
    key: K,
    value: BrandingConfigData[K],
  ) => {
    const next = { ...currentBranding(), [key]: value };
    // Update local state
    if (key === "header_show") setHeaderShow(value as boolean);
    if (key === "header_institution_name") setHeaderInstName(value as string);
    if (key === "header_alignment") setHeaderAlignment(value as "left" | "center" | "right");
    if (key === "footer_show") setFooterShow(value as boolean);
    if (key === "footer_paper_title") setFooterPaperTitle(value as string);
    if (key === "footer_show_page_number") setFooterShowPageNum(value as boolean);
    if (key === "footer_confidentiality_note") setFooterConfNote(value as string);
    persist(option, customText, next);
  };

  const institutionName =
    ((currentPaper?.cover_page_config as Record<string, unknown>)?.institution_name as string) ?? "";

  const previewText = resolvePreviewText(option, customText, institutionName);

  if (!currentPaper) {
    return (
      <p className="text-sm text-gray-400 italic" data-testid="watermark-no-paper">
        No paper loaded.
      </p>
    );
  }

  return (
    <form
      className="space-y-3"
      onSubmit={(e) => e.preventDefault()}
      data-testid="watermark-config-form"
    >
      {/* ------------------------------------------------------------------ */}
      {/* Watermark option                                                    */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Watermark</p>

      <Field label="Watermark" testId="field-watermark-option">
        <select
          className={selectCls}
          value={option}
          onChange={(e) => handleOptionChange(e.target.value as WatermarkOptionKey)}
          data-testid="watermark-option-select"
        >
          {WATERMARK_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </Field>

      {option === "custom" && (
        <Field
          label="Custom watermark text"
          testId="field-custom-watermark-text"
        >
          <input
            type="text"
            className={inputCls}
            value={customText}
            onChange={(e) => setCustomText(e.target.value)}
            onBlur={handleCustomTextBlur}
            placeholder="e.g. PRACTICE ONLY"
            data-testid="custom-watermark-input"
          />
        </Field>
      )}

      {/* Live preview */}
      <WatermarkPreview text={previewText} />

      {/* ------------------------------------------------------------------ */}
      {/* Header branding                                                     */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Header Branding</p>

      <Toggle
        label="Show header on each page"
        checked={headerShow}
        onChange={(v) => handleBrandingChange("header_show", v)}
        testId="toggle-header-show"
      />

      {headerShow && (
        <div className="space-y-2 pl-3 border-l-2 border-gray-100">
          <Field label="Institution name in header" testId="field-header-inst-name">
            <input
              type="text"
              className={inputCls}
              value={headerInstName}
              onChange={(e) =>
                handleBrandingChange("header_institution_name", e.target.value)
              }
              placeholder="e.g. Springfield Grammar"
              data-testid="header-institution-name-input"
            />
          </Field>

          <Field label="Alignment" testId="field-header-alignment">
            <select
              className={selectCls}
              value={headerAlignment}
              onChange={(e) =>
                handleBrandingChange(
                  "header_alignment",
                  e.target.value as "left" | "center" | "right",
                )
              }
              data-testid="header-alignment-select"
            >
              <option value="left">Left</option>
              <option value="center">Centre</option>
              <option value="right">Right</option>
            </select>
          </Field>
        </div>
      )}

      {/* ------------------------------------------------------------------ */}
      {/* Footer branding                                                     */}
      {/* ------------------------------------------------------------------ */}
      <p className={sectionHeadCls}>Footer Branding</p>

      <Toggle
        label="Show footer on each page"
        checked={footerShow}
        onChange={(v) => handleBrandingChange("footer_show", v)}
        testId="toggle-footer-show"
      />

      {footerShow && (
        <div className="space-y-2 pl-3 border-l-2 border-gray-100">
          <Toggle
            label="Show page numbers"
            checked={footerShowPageNum}
            onChange={(v) => handleBrandingChange("footer_show_page_number", v)}
            testId="toggle-footer-page-num"
          />

          <Field label="Paper title in footer" testId="field-footer-title">
            <input
              type="text"
              className={inputCls}
              value={footerPaperTitle}
              onChange={(e) =>
                handleBrandingChange("footer_paper_title", e.target.value)
              }
              placeholder={currentPaper.title}
              data-testid="footer-paper-title-input"
            />
          </Field>

          <Field
            label="Confidentiality note"
            testId="field-footer-conf-note"
          >
            <input
              type="text"
              className={inputCls}
              value={footerConfNote}
              onChange={(e) =>
                handleBrandingChange("footer_confidentiality_note", e.target.value)
              }
              placeholder="e.g. For examination purposes only"
              data-testid="footer-conf-note-input"
            />
          </Field>
        </div>
      )}
    </form>
  );
};

export default WatermarkConfig;
