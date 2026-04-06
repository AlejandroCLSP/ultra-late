/**
 * ExportPanel.tsx — Export panel for the paper builder.
 *
 * Provides a modal UI for selecting export formats and triggering generation.
 *
 * Supported formats:
 *   - Print-ready PDF (pdf_print): 300 DPI, for professional printing
 *   - Screen-optimised PDF (pdf_screen): 150 DPI, smaller file for email/sharing
 *   - Mark Scheme PDF (pdf_mark_scheme): Separate mark scheme document
 *   - Interleaved PDF (pdf_interleaved): Questions + mark scheme alternating
 *   - DOCX (docx): Word document via HTML-to-DOCX conversion
 *   - JSON Build File (json): Machine-readable paper structure
 *   - Large Print PDF (pdf_large_print): 18pt font, 1.5 line spacing, 2.5cm margins
 *   - Tiered Export ZIP (tiered): Foundation + Higher papers as ZIP (4 PDFs)
 *
 * On export success:
 *   - Shows download links for each generated file
 *   - "Download All (ZIP)" button packs all files
 *   - "Large Print Version" one-click button in accessibility section
 *
 * Architecture: calls POST /api/builder/papers/{id}/export
 * which generates files server-side and returns download URLs.
 *
 * Phase 11 additions:
 *   - Large Print PDF checkbox in formats list (pdf_large_print)
 *   - "Large Print Version" convenience button (one-click, pre-selects pdf_large_print)
 *   - Tiered export option (tiered format, shows when tiered_mode is active)
 */

import React, { useCallback, useState } from 'react';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface ExportFormat {
  id: string;
  label: string;
  description: string;
  icon: string;
  /** Whether this format is shown as an accessibility variant */
  accessibility?: boolean;
  /** Whether this format requires tiered_mode to be active */
  tieredOnly?: boolean;
}

const EXPORT_FORMATS: ExportFormat[] = [
  {
    id: 'pdf_print',
    label: 'Print-ready PDF',
    description: '300 DPI, suitable for professional printing. Includes bleed marks via CSS.',
    icon: 'P',
  },
  {
    id: 'pdf_screen',
    label: 'Screen-optimised PDF',
    description: 'Smaller file size (150 DPI). For sharing digitally or projecting.',
    icon: 'S',
  },
  {
    id: 'pdf_mark_scheme',
    label: 'Mark Scheme PDF',
    description: 'Separate mark scheme document. Includes extra working space and transitional page.',
    icon: 'M',
  },
  {
    id: 'pdf_interleaved',
    label: 'Interleaved PDF',
    description: 'Alternating question/mark scheme pages. Useful for self-marking and review.',
    icon: 'I',
  },
  {
    id: 'docx',
    label: 'DOCX (Word)',
    description: 'Microsoft Word format. Equations shown as [EQUATION: ...] — edit freely.',
    icon: 'W',
  },
  {
    id: 'json',
    label: 'JSON Build File',
    description: 'Machine-readable paper structure. Can be reimported to recreate the paper.',
    icon: '{}',
  },
];

/** Accessibility variant formats (shown in a separate section) */
const ACCESSIBILITY_FORMATS: ExportFormat[] = [
  {
    id: 'pdf_large_print',
    label: 'Large Print PDF',
    description: '18pt font, 1.5 line spacing, 2.5cm margins. For visual impairment accessibility.',
    icon: 'LP',
    accessibility: true,
  },
];

/** Tiered export format (shown only when tiered_mode is active) */
const TIERED_FORMAT: ExportFormat = {
  id: 'tiered',
  label: 'Tiered Export (ZIP)',
  description: 'Generates four PDFs: Foundation Paper, Foundation Mark Scheme, Higher Paper, Higher Mark Scheme — packed as a ZIP.',
  icon: 'T',
  tieredOnly: true,
};

interface ExportFileResult {
  format: string;
  filename: string;
  download_url: string;
  file_size_bytes?: number;
}

interface ExportResult {
  paper_id: number;
  export_id: number;
  files: ExportFileResult[];
  generated_at: string;
}

interface ExportPanelProps {
  /** ID of the PaperBuild to export */
  paperId: number;
  /** Whether the panel is currently open */
  isOpen: boolean;
  /** Callback to close the panel */
  onClose: () => void;
  /** Base URL for the backend API */
  apiBaseUrl?: string;
  /** Whether tiered paper mode is active (shows tiered export option) */
  tieredMode?: boolean;
  /** Phase 12: optional student context for usage tracking */
  studentProfileId?: number | null;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatBytes(bytes?: number): string {
  if (!bytes) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export const ExportPanel: React.FC<ExportPanelProps> = ({
  paperId,
  isOpen,
  onClose,
  apiBaseUrl = '',
  tieredMode = false,
  studentProfileId = null,
}) => {
  const [selectedFormats, setSelectedFormats] = useState<Set<string>>(
    new Set(['pdf_print', 'pdf_mark_scheme'])
  );
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<ExportResult | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const toggleFormat = useCallback((formatId: string) => {
    setSelectedFormats((prev) => {
      const next = new Set(prev);
      if (next.has(formatId)) {
        next.delete(formatId);
      } else {
        next.add(formatId);
      }
      return next;
    });
  }, []);

  const selectAll = useCallback(() => {
    const all = new Set([
      ...EXPORT_FORMATS.map((f) => f.id),
      ...ACCESSIBILITY_FORMATS.map((f) => f.id),
      ...(tieredMode ? [TIERED_FORMAT.id] : []),
    ]);
    setSelectedFormats(all);
  }, [tieredMode]);

  /**
   * One-click "Large Print Version" — pre-selects only pdf_large_print
   * and immediately triggers export.
   */
  const handleLargePrintQuickExport = useCallback(async () => {
    setSelectedFormats(new Set(['pdf_large_print']));
    setGenerating(true);
    setExportError(null);
    setResult(null);

    try {
      const response = await fetch(
        `${apiBaseUrl}/api/builder/papers/${paperId}/export`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: JSON.stringify({ formats: ['pdf_large_print'] }),
        }
      );

      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || `Export failed (HTTP ${response.status})`);
      }

      const data: ExportResult = await response.json();
      setResult(data);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Large print export failed.');
    } finally {
      setGenerating(false);
    }
  }, [paperId, apiBaseUrl]);

  const selectNone = useCallback(() => {
    setSelectedFormats(new Set());
  }, []);

  const handleExport = useCallback(async () => {
    if (selectedFormats.size === 0) {
      setExportError('Please select at least one export format.');
      return;
    }
    setGenerating(true);
    setExportError(null);
    setResult(null);

    try {
      const response = await fetch(
        `${apiBaseUrl}/api/builder/papers/${paperId}/export`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: JSON.stringify({
            formats: Array.from(selectedFormats),
            ...(studentProfileId ? { student_profile_id: studentProfileId } : {}),
          }),
        }
      );

      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || `Export failed (HTTP ${response.status})`);
      }

      const data: ExportResult = await response.json();
      setResult(data);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Export failed. Please try again.');
    } finally {
      setGenerating(false);
    }
  }, [paperId, selectedFormats, apiBaseUrl]);

  const handleReset = useCallback(() => {
    setResult(null);
    setExportError(null);
  }, []);

  if (!isOpen) return null;

  return (
    <div
      className="export-panel-overlay"
      data-testid="export-panel-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="export-panel-title"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1000,
        background: 'rgba(0,0,0,0.5)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="export-panel-modal"
        data-testid="export-panel"
        style={{
          background: '#fff',
          borderRadius: 8,
          padding: 28,
          width: 520,
          maxHeight: '90vh',
          overflowY: 'auto',
          boxShadow: '0 8px 32px rgba(0,0,0,0.24)',
          fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', marginBottom: 20 }}>
          <h2
            id="export-panel-title"
            style={{ margin: 0, fontSize: 18, fontWeight: 700, flex: 1 }}
          >
            Export Paper
          </h2>
          <button
            onClick={onClose}
            aria-label="Close export panel"
            data-testid="close-export-panel"
            style={{
              background: 'none',
              border: 'none',
              fontSize: 20,
              cursor: 'pointer',
              color: '#555',
              lineHeight: 1,
            }}
          >
            ×
          </button>
        </div>

        {/* Format selection */}
        {!result && (
          <>
            <div style={{ marginBottom: 12 }}>
              <div
                style={{
                  display: 'flex',
                  gap: 8,
                  marginBottom: 12,
                  fontSize: 13,
                  color: '#2563eb',
                }}
              >
                <button
                  onClick={selectAll}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit', textDecoration: 'underline', padding: 0 }}
                  data-testid="select-all-formats"
                >
                  Select all
                </button>
                <span style={{ color: '#ccc' }}>|</span>
                <button
                  onClick={selectNone}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit', textDecoration: 'underline', padding: 0 }}
                  data-testid="select-no-formats"
                >
                  Select none
                </button>
              </div>

              {/* Standard export formats */}
              {EXPORT_FORMATS.map((fmt) => (
                <label
                  key={fmt.id}
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 10,
                    padding: '10px 12px',
                    marginBottom: 8,
                    borderRadius: 6,
                    border: `1.5px solid ${selectedFormats.has(fmt.id) ? '#2563eb' : '#e5e7eb'}`,
                    background: selectedFormats.has(fmt.id) ? '#eff6ff' : '#fafafa',
                    cursor: 'pointer',
                  }}
                  data-testid={`format-label-${fmt.id}`}
                >
                  <input
                    type="checkbox"
                    checked={selectedFormats.has(fmt.id)}
                    onChange={() => toggleFormat(fmt.id)}
                    data-testid={`format-checkbox-${fmt.id}`}
                    style={{ marginTop: 2, flexShrink: 0 }}
                    aria-label={fmt.label}
                  />
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>
                      <span
                        aria-hidden="true"
                        style={{
                          marginRight: 6,
                          display: 'inline-block',
                          minWidth: '1.4em',
                          textAlign: 'center',
                          fontSize: 11,
                          fontWeight: 700,
                          background: '#e5e7eb',
                          borderRadius: 3,
                          padding: '1px 4px',
                        }}
                      >
                        {fmt.icon}
                      </span>
                      {fmt.label}
                    </div>
                    <div style={{ fontSize: 12, color: '#6b7280', marginTop: 2 }}>
                      {fmt.description}
                    </div>
                  </div>
                </label>
              ))}

              {/* Accessibility section */}
              <div
                style={{
                  fontSize: 11,
                  fontWeight: 700,
                  color: '#6b7280',
                  textTransform: 'uppercase',
                  letterSpacing: '0.06em',
                  margin: '12px 0 6px',
                }}
              >
                Accessibility Variants
              </div>

              {/* Large Print Version — one-click convenience button */}
              <div
                data-testid="large-print-section"
                style={{
                  padding: '10px 12px',
                  marginBottom: 8,
                  borderRadius: 6,
                  border: `1.5px solid ${selectedFormats.has('pdf_large_print') ? '#7c3aed' : '#e5e7eb'}`,
                  background: selectedFormats.has('pdf_large_print') ? '#f5f3ff' : '#fafafa',
                }}
              >
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 10,
                    cursor: 'pointer',
                  }}
                  data-testid="format-label-pdf_large_print"
                >
                  <input
                    type="checkbox"
                    checked={selectedFormats.has('pdf_large_print')}
                    onChange={() => toggleFormat('pdf_large_print')}
                    data-testid="format-checkbox-pdf_large_print"
                    style={{ marginTop: 2, flexShrink: 0 }}
                    aria-label="Large Print PDF"
                  />
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>
                      <span
                        aria-hidden="true"
                        style={{
                          marginRight: 6,
                          display: 'inline-block',
                          fontSize: 11,
                          fontWeight: 700,
                          background: '#ede9fe',
                          color: '#7c3aed',
                          borderRadius: 3,
                          padding: '1px 4px',
                        }}
                      >
                        LP
                      </span>
                      Large Print PDF
                    </div>
                    <div style={{ fontSize: 12, color: '#6b7280', marginTop: 2 }}>
                      18pt font, 1.5 line spacing, 2.5cm margins. UK accessibility standard.
                    </div>
                  </div>
                </label>

                {/* One-click "Large Print Version" convenience button */}
                <button
                  type="button"
                  data-testid="large-print-quick-export"
                  onClick={handleLargePrintQuickExport}
                  disabled={generating}
                  style={{
                    marginTop: 8,
                    width: '100%',
                    padding: '7px 0',
                    borderRadius: 5,
                    border: '1.5px solid #7c3aed',
                    background: '#7c3aed',
                    color: '#fff',
                    cursor: generating ? 'not-allowed' : 'pointer',
                    fontSize: 13,
                    fontWeight: 600,
                  }}
                >
                  {generating ? 'Generating…' : 'Large Print Version (one-click)'}
                </button>
              </div>

              {/* Tiered export — only shown when tiered_mode is active */}
              {tieredMode && (
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 10,
                    padding: '10px 12px',
                    marginBottom: 8,
                    borderRadius: 6,
                    border: `1.5px solid ${selectedFormats.has('tiered') ? '#d97706' : '#e5e7eb'}`,
                    background: selectedFormats.has('tiered') ? '#fffbeb' : '#fafafa',
                    cursor: 'pointer',
                  }}
                  data-testid="format-label-tiered"
                >
                  <input
                    type="checkbox"
                    checked={selectedFormats.has('tiered')}
                    onChange={() => toggleFormat('tiered')}
                    data-testid="format-checkbox-tiered"
                    style={{ marginTop: 2, flexShrink: 0 }}
                    aria-label="Tiered Export (ZIP)"
                  />
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>
                      <span
                        aria-hidden="true"
                        style={{
                          marginRight: 6,
                          display: 'inline-block',
                          fontSize: 11,
                          fontWeight: 700,
                          background: '#fef3c7',
                          color: '#d97706',
                          borderRadius: 3,
                          padding: '1px 4px',
                        }}
                      >
                        T
                      </span>
                      Tiered Export (ZIP)
                    </div>
                    <div style={{ fontSize: 12, color: '#6b7280', marginTop: 2 }}>
                      {TIERED_FORMAT.description}
                    </div>
                  </div>
                </label>
              )}
            </div>

            {exportError && (
              <div
                role="alert"
                style={{
                  color: '#b91c1c',
                  background: '#fee2e2',
                  padding: '10px 14px',
                  borderRadius: 6,
                  marginBottom: 12,
                  fontSize: 13,
                }}
              >
                {exportError}
              </div>
            )}

            <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
              <button
                onClick={onClose}
                style={{
                  padding: '8px 18px',
                  borderRadius: 5,
                  border: '1px solid #d1d5db',
                  background: '#fff',
                  cursor: 'pointer',
                  fontSize: 14,
                }}
                data-testid="cancel-export"
              >
                Cancel
              </button>
              <button
                onClick={handleExport}
                disabled={generating || selectedFormats.size === 0}
                style={{
                  padding: '8px 18px',
                  borderRadius: 5,
                  border: 'none',
                  background: generating || selectedFormats.size === 0 ? '#9ca3af' : '#2563eb',
                  color: '#fff',
                  cursor: generating || selectedFormats.size === 0 ? 'not-allowed' : 'pointer',
                  fontSize: 14,
                  fontWeight: 600,
                  minWidth: 120,
                }}
                data-testid="trigger-export"
                aria-busy={generating}
                aria-label={generating ? 'Generating exports…' : 'Export'}
              >
                {generating ? (
                  <span aria-live="polite">Generating…</span>
                ) : (
                  `Export (${selectedFormats.size})`
                )}
              </button>
            </div>
          </>
        )}

        {/* Export results */}
        {result && (
          <div data-testid="export-results">
            <div
              style={{
                color: '#059669',
                fontWeight: 600,
                marginBottom: 16,
                fontSize: 15,
              }}
            >
              Export complete — {result.files.length} file{result.files.length !== 1 ? 's' : ''} generated
            </div>

            <div style={{ marginBottom: 16 }}>
              {result.files.map((file) => (
                <div
                  key={file.format}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 10,
                    padding: '8px 0',
                    borderBottom: '1px solid #f3f4f6',
                  }}
                >
                  <div style={{ flex: 1, fontSize: 13 }}>
                    <div style={{ fontWeight: 500 }}>{file.filename}</div>
                    {file.file_size_bytes && (
                      <div style={{ color: '#6b7280', fontSize: 11 }}>
                        {formatBytes(file.file_size_bytes)}
                      </div>
                    )}
                  </div>
                  <a
                    href={file.download_url}
                    download={file.filename}
                    data-testid={`download-link-${file.format}`}
                    style={{
                      padding: '4px 12px',
                      background: '#2563eb',
                      color: '#fff',
                      borderRadius: 4,
                      textDecoration: 'none',
                      fontSize: 12,
                      fontWeight: 600,
                    }}
                  >
                    Download
                  </a>
                </div>
              ))}
            </div>

            {result.files.length > 1 && (
              <a
                href={`/api/exports/${encodeURIComponent(String(paperId))}/${result.paper_id}/${result.export_id}/zip`}
                data-testid="download-all-zip"
                style={{
                  display: 'block',
                  textAlign: 'center',
                  padding: '8px 16px',
                  background: '#1e3a5f',
                  color: '#fff',
                  borderRadius: 5,
                  textDecoration: 'none',
                  fontSize: 14,
                  fontWeight: 600,
                  marginBottom: 14,
                }}
              >
                Download All (ZIP)
              </a>
            )}

            <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
              <button
                onClick={handleReset}
                style={{
                  padding: '6px 14px',
                  borderRadius: 4,
                  border: '1px solid #d1d5db',
                  background: '#fff',
                  cursor: 'pointer',
                  fontSize: 13,
                }}
                data-testid="export-again"
              >
                Export Again
              </button>
              <button
                onClick={onClose}
                style={{
                  padding: '6px 14px',
                  borderRadius: 4,
                  border: 'none',
                  background: '#2563eb',
                  color: '#fff',
                  cursor: 'pointer',
                  fontSize: 13,
                  fontWeight: 600,
                }}
                data-testid="close-export-done"
              >
                Done
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default ExportPanel;
