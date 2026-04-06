/**
 * TieredMode.tsx — Tiered Paper mode UI for the paper builder right panel.
 *
 * When Tiered Mode is active:
 *   - A toggle activates/deactivates the mode
 *   - Each question on the canvas has a tier badge: Foundation | Shared | Higher
 *   - Colour-coded overlay on questions:
 *       Blue  (#3B82F6)  — Foundation only
 *       Grey  (#6B7280)  — Shared (appears in both)
 *       Orange (#F97316) — Higher only
 *   - Marks breakdown by tier shown in the panel
 *   - Export panel shows four-PDF output when tiered mode is active
 *
 * Architecture:
 *   - Reads tiered_mode and sections from builderStore
 *   - Tier assignments are managed locally (persisted via updateMetadata / PATCH)
 *   - The parent component (PaperSettings or BuilderLayout) decides whether to
 *     render TieredMode inline or in a dedicated panel section
 *
 * API:
 *   PATCH /api/builder/papers/{id}/questions/{qid}/tier
 *     Body: { tier_assignment: "Foundation" | "Higher" | "Shared" }
 */

import React, { useCallback, useMemo, useState } from 'react';
import { useBuilderStore } from '../../store/builderStore';
import type { PaperBuildResponse, PaperQuestionResponse, PaperSectionResponse } from '../../types/paper_build';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export type TierAssignment = 'Foundation' | 'Higher' | 'Shared';

export interface TierBreakdown {
  foundation: number;
  higher: number;
  shared: number;
  foundationTotal: number;  // marks: Foundation-only + Shared
  higherTotal: number;      // marks: Higher-only + Shared
}

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const TIER_OPTIONS: { value: TierAssignment; label: string }[] = [
  { value: 'Foundation', label: 'Foundation' },
  { value: 'Shared', label: 'Shared' },
  { value: 'Higher', label: 'Higher' },
];

export const TIER_COLORS: Record<TierAssignment, string> = {
  Foundation: '#3B82F6',  // Blue
  Shared: '#6B7280',      // Grey
  Higher: '#F97316',      // Orange
};

export const TIER_BG_COLORS: Record<TierAssignment, string> = {
  Foundation: '#EFF6FF',  // Blue-50
  Shared: '#F9FAFB',      // Gray-50
  Higher: '#FFF7ED',      // Orange-50
};

export const TIER_BORDER_COLORS: Record<TierAssignment, string> = {
  Foundation: '#BFDBFE',  // Blue-200
  Shared: '#E5E7EB',      // Gray-200
  Higher: '#FED7AA',      // Orange-200
};

// ---------------------------------------------------------------------------
// Helper: compute tier breakdown from sections
// ---------------------------------------------------------------------------

export function computeTierBreakdown(
  sections: PaperSectionResponse[],
  getQuestionMarks: (pq: PaperQuestionResponse) => number
): TierBreakdown {
  let foundation = 0;
  let higher = 0;
  let shared = 0;
  let foundationMarks = 0;
  let higherMarks = 0;
  let sharedMarks = 0;

  for (const section of sections) {
    for (const pq of section.questions) {
      const tier = (pq.tier_assignment ?? 'Shared') as TierAssignment;
      const marks = getQuestionMarks(pq);
      if (tier === 'Foundation') {
        foundation++;
        foundationMarks += marks;
      } else if (tier === 'Higher') {
        higher++;
        higherMarks += marks;
      } else {
        shared++;
        sharedMarks += marks;
      }
    }
  }

  return {
    foundation,
    higher,
    shared,
    foundationTotal: foundationMarks + sharedMarks,
    higherTotal: higherMarks + sharedMarks,
  };
}

// ---------------------------------------------------------------------------
// TierBadge — inline tier selector for a single question on the canvas
// ---------------------------------------------------------------------------

interface TierBadgeProps {
  /** Current tier assignment for this question */
  tier: TierAssignment;
  /** Called when the user selects a different tier */
  onChange: (tier: TierAssignment) => void;
  /** Whether interactions are disabled (e.g. while saving) */
  disabled?: boolean;
  /** For accessibility: describe which question this badge belongs to */
  questionLabel?: string;
}

export const TierBadge: React.FC<TierBadgeProps> = ({
  tier,
  onChange,
  disabled = false,
  questionLabel,
}) => {
  return (
    <div
      className="tier-badge"
      data-testid="tier-badge"
      data-tier={tier}
      style={{
        display: 'inline-flex',
        borderRadius: '6px',
        overflow: 'hidden',
        border: `1px solid ${TIER_BORDER_COLORS[tier]}`,
        userSelect: 'none',
      }}
      role="group"
      aria-label={`Tier assignment${questionLabel ? ` for ${questionLabel}` : ''}`}
    >
      {TIER_OPTIONS.map((opt) => {
        const isActive = opt.value === tier;
        return (
          <button
            key={opt.value}
            type="button"
            data-testid={`tier-option-${opt.value.toLowerCase()}`}
            onClick={() => !disabled && onChange(opt.value)}
            disabled={disabled}
            style={{
              padding: '2px 8px',
              fontSize: '10px',
              fontWeight: isActive ? 700 : 400,
              lineHeight: '16px',
              cursor: disabled ? 'not-allowed' : 'pointer',
              border: 'none',
              background: isActive ? TIER_COLORS[opt.value] : '#fff',
              color: isActive ? '#fff' : '#6B7280',
              transition: 'background 0.15s, color 0.15s',
            }}
            aria-pressed={isActive}
            aria-label={opt.label}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
};

// ---------------------------------------------------------------------------
// TieredModePanel — the main panel section shown in the right panel
// ---------------------------------------------------------------------------

interface TieredModePanelProps {
  /** Current paper (from builder store) */
  paper: PaperBuildResponse;
  /** Callback to toggle tiered_mode on/off */
  onToggle: (enabled: boolean) => void;
  /** Callback to update tier_assignment for a specific question */
  onTierChange: (
    sectionId: number,
    paperQuestionId: number,
    tier: TierAssignment
  ) => void;
  /** Per-question marks lookup (question_id -> marks) */
  questionMarks?: Record<number, number>;
  /** Whether the panel is in a saving/loading state */
  isSaving?: boolean;
  /** Base API URL */
  apiBaseUrl?: string;
}

export const TieredModePanel: React.FC<TieredModePanelProps> = ({
  paper,
  onToggle,
  onTierChange,
  questionMarks = {},
  isSaving = false,
  apiBaseUrl = '',
}) => {
  const tieredMode = paper.tiered_mode;

  // Compute marks breakdown using custom_marks or fallback to questionMarks
  const breakdown = useMemo(() => {
    function getMarks(pq: PaperQuestionResponse): number {
      return pq.custom_marks ?? questionMarks[pq.question_id] ?? 0;
    }
    return computeTierBreakdown(paper.sections, getMarks);
  }, [paper.sections, questionMarks]);

  const totalQuestions = paper.sections.reduce(
    (sum, s) => sum + s.questions.length,
    0
  );

  return (
    <div
      className="tiered-mode-panel"
      data-testid="tiered-mode-panel"
    >
      {/* ------------------------------------------------------------------ */}
      {/* Toggle row                                                           */}
      {/* ------------------------------------------------------------------ */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '12px',
        }}
      >
        <div>
          <div
            style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}
          >
            Tiered Paper Mode
          </div>
          <div style={{ fontSize: '11px', color: '#6B7280', marginTop: '2px' }}>
            Foundation and Higher variants from one build
          </div>
        </div>
        <button
          type="button"
          data-testid="tiered-mode-toggle"
          onClick={() => onToggle(!tieredMode)}
          disabled={isSaving}
          aria-pressed={tieredMode}
          aria-label="Toggle tiered paper mode"
          style={{
            width: '40px',
            height: '22px',
            borderRadius: '11px',
            border: 'none',
            cursor: isSaving ? 'not-allowed' : 'pointer',
            background: tieredMode ? '#4F46E5' : '#D1D5DB',
            position: 'relative',
            transition: 'background 0.2s',
            flexShrink: 0,
          }}
        >
          <span
            style={{
              display: 'block',
              width: '18px',
              height: '18px',
              borderRadius: '50%',
              background: '#fff',
              position: 'absolute',
              top: '2px',
              left: tieredMode ? '20px' : '2px',
              transition: 'left 0.2s',
            }}
          />
        </button>
      </div>

      {tieredMode && (
        <>
          {/* -------------------------------------------------------------- */}
          {/* Colour key                                                       */}
          {/* -------------------------------------------------------------- */}
          <div
            data-testid="tier-colour-key"
            style={{
              display: 'flex',
              gap: '8px',
              marginBottom: '12px',
              flexWrap: 'wrap',
            }}
          >
            {TIER_OPTIONS.map((opt) => (
              <div
                key={opt.value}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  fontSize: '11px',
                  color: '#374151',
                }}
              >
                <span
                  style={{
                    display: 'inline-block',
                    width: '10px',
                    height: '10px',
                    borderRadius: '2px',
                    background: TIER_COLORS[opt.value],
                  }}
                />
                {opt.label}
              </div>
            ))}
          </div>

          {/* -------------------------------------------------------------- */}
          {/* Marks breakdown                                                  */}
          {/* -------------------------------------------------------------- */}
          <div
            data-testid="tier-marks-breakdown"
            style={{
              background: '#F9FAFB',
              borderRadius: '8px',
              padding: '10px 12px',
              marginBottom: '12px',
            }}
          >
            <div
              style={{
                fontSize: '11px',
                fontWeight: 600,
                color: '#6B7280',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                marginBottom: '8px',
              }}
            >
              Marks Breakdown
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
              {/* Foundation total */}
              <div
                data-testid="foundation-marks"
                style={{
                  background: TIER_BG_COLORS.Foundation,
                  borderRadius: '6px',
                  padding: '8px',
                  border: `1px solid ${TIER_BORDER_COLORS.Foundation}`,
                }}
              >
                <div
                  style={{
                    fontSize: '10px',
                    fontWeight: 600,
                    color: TIER_COLORS.Foundation,
                    marginBottom: '2px',
                  }}
                >
                  Foundation Tier
                </div>
                <div style={{ fontSize: '18px', fontWeight: 700, color: '#1E3A5F' }}>
                  {breakdown.foundationTotal}
                </div>
                <div style={{ fontSize: '10px', color: '#6B7280' }}>
                  marks ({breakdown.foundation} own + {breakdown.shared} shared)
                </div>
              </div>

              {/* Higher total */}
              <div
                data-testid="higher-marks"
                style={{
                  background: TIER_BG_COLORS.Higher,
                  borderRadius: '6px',
                  padding: '8px',
                  border: `1px solid ${TIER_BORDER_COLORS.Higher}`,
                }}
              >
                <div
                  style={{
                    fontSize: '10px',
                    fontWeight: 600,
                    color: TIER_COLORS.Higher,
                    marginBottom: '2px',
                  }}
                >
                  Higher Tier
                </div>
                <div style={{ fontSize: '18px', fontWeight: 700, color: '#7C2D12' }}>
                  {breakdown.higherTotal}
                </div>
                <div style={{ fontSize: '10px', color: '#6B7280' }}>
                  marks ({breakdown.higher} own + {breakdown.shared} shared)
                </div>
              </div>
            </div>

            {/* Question count summary */}
            <div
              style={{
                marginTop: '8px',
                fontSize: '11px',
                color: '#9CA3AF',
                textAlign: 'center',
              }}
            >
              {totalQuestions} questions total · {breakdown.shared} shared ·{' '}
              {breakdown.foundation} Foundation-only · {breakdown.higher} Higher-only
            </div>
          </div>

          {/* -------------------------------------------------------------- */}
          {/* Per-question tier selectors (shown per section)                 */}
          {/* -------------------------------------------------------------- */}
          <div
            data-testid="tier-question-list"
            style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}
          >
            {paper.sections.map((section) => (
              <div key={section.id}>
                <div
                  style={{
                    fontSize: '10px',
                    fontWeight: 700,
                    color: '#374151',
                    textTransform: 'uppercase',
                    letterSpacing: '0.05em',
                    marginBottom: '4px',
                    marginTop: '4px',
                  }}
                >
                  {section.title}
                </div>
                {section.questions.map((pq, idx) => {
                  const tier = (pq.tier_assignment ?? 'Shared') as TierAssignment;
                  return (
                    <div
                      key={pq.id}
                      data-testid={`tier-row-${pq.id}`}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '4px 6px',
                        borderRadius: '5px',
                        background: TIER_BG_COLORS[tier],
                        border: `1px solid ${TIER_BORDER_COLORS[tier]}`,
                        marginBottom: '3px',
                      }}
                    >
                      <span
                        style={{ fontSize: '11px', color: '#374151', fontWeight: 500 }}
                      >
                        Q{idx + 1}
                      </span>
                      <TierBadge
                        tier={tier}
                        onChange={(newTier) =>
                          onTierChange(section.id, pq.id, newTier)
                        }
                        disabled={isSaving}
                        questionLabel={`Q${idx + 1}`}
                      />
                    </div>
                  );
                })}
              </div>
            ))}
          </div>

          {/* -------------------------------------------------------------- */}
          {/* Export note                                                      */}
          {/* -------------------------------------------------------------- */}
          <div
            data-testid="tiered-export-note"
            style={{
              marginTop: '12px',
              padding: '8px 10px',
              background: '#EEF2FF',
              borderRadius: '6px',
              border: '1px solid #C7D2FE',
              fontSize: '11px',
              color: '#4338CA',
            }}
          >
            Export will generate <strong>four PDFs</strong>: Foundation Paper,
            Foundation Mark Scheme, Higher Paper, Higher Mark Scheme — packed as
            a ZIP.
          </div>
        </>
      )}
    </div>
  );
};

// ---------------------------------------------------------------------------
// TieredMode — connected component (reads from builderStore)
// ---------------------------------------------------------------------------

interface TieredModeProps {
  /** Base API URL (defaults to '') */
  apiBaseUrl?: string;
}

export const TieredMode: React.FC<TieredModeProps> = ({
  apiBaseUrl = '',
}) => {
  const currentPaper = useBuilderStore((s) => s.currentPaper);
  const updateMetadata = useBuilderStore((s) => s.updateMetadata);
  const isSaving = useBuilderStore((s) => s.isSaving);

  // Local state for tier assignments (pending sync to backend)
  // question_id -> tier_assignment
  const [pendingTiers, setPendingTiers] = useState<Record<number, TierAssignment>>({});

  const handleToggle = useCallback(
    async (enabled: boolean) => {
      await updateMetadata({ tiered_mode: enabled });
    },
    [updateMetadata]
  );

  const handleTierChange = useCallback(
    async (sectionId: number, paperQuestionId: number, tier: TierAssignment) => {
      // Optimistic update
      setPendingTiers((prev) => ({ ...prev, [paperQuestionId]: tier }));

      try {
        const resp = await fetch(
          `${apiBaseUrl}/api/builder/papers/${currentPaper?.id}/questions/${paperQuestionId}/tier`,
          {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({ tier_assignment: tier }),
          }
        );
        if (!resp.ok) {
          // Revert on failure
          setPendingTiers((prev) => {
            const next = { ...prev };
            delete next[paperQuestionId];
            return next;
          });
        }
      } catch {
        // Revert on network error
        setPendingTiers((prev) => {
          const next = { ...prev };
          delete next[paperQuestionId];
          return next;
        });
      }
    },
    [currentPaper?.id, apiBaseUrl]
  );

  if (!currentPaper) {
    return null;
  }

  // Merge pending tier assignments into paper sections for display
  const paperWithPending: PaperBuildResponse = {
    ...currentPaper,
    sections: currentPaper.sections.map((section) => ({
      ...section,
      questions: section.questions.map((pq) => ({
        ...pq,
        tier_assignment: pendingTiers[pq.id] ?? pq.tier_assignment ?? 'Shared',
      })),
    })),
  };

  return (
    <TieredModePanel
      paper={paperWithPending}
      onToggle={handleToggle}
      onTierChange={handleTierChange}
      isSaving={isSaving}
      apiBaseUrl={apiBaseUrl}
    />
  );
};

export default TieredMode;
