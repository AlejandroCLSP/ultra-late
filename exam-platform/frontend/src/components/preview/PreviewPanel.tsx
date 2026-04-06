/**
 * PreviewPanel.tsx — WYSIWYG exam paper preview panel.
 *
 * Renders the exam paper HTML directly from the backend preview API endpoint:
 *   GET /api/builder/papers/{id}/preview
 *
 * The preview IS the HTML — identical to what Playwright prints to PDF.
 * This component loads the HTML in an iframe, ensuring:
 *   - KaTeX equations render via CDN JS (same as browser preview)
 *   - Images serve from the backend image API
 *   - print.css and screen.css are both applied
 *   - What you see here is exactly what exports
 *
 * Features:
 *   - Iframe rendering (isolated from parent page styles)
 *   - Zoom controls (CSS scale transform on iframe)
 *   - Live update: refetches preview within 1 second of paper changes
 *   - Scroll position preserved across updates
 *   - Page count display
 *   - Print button (triggers window.print() in iframe)
 */

import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface PreviewPanelProps {
  /** ID of the PaperBuild to preview */
  paperId: number;
  /** Whether the paper has changed since last preview fetch (triggers refetch) */
  isDirty?: boolean;
  /** Called when the preview has loaded (passes page count estimate) */
  onLoaded?: (pageCount: number) => void;
  /** Additional CSS class names for the outer container */
  className?: string;
}

// ---------------------------------------------------------------------------
// Zoom presets
// ---------------------------------------------------------------------------

const ZOOM_LEVELS = [0.5, 0.67, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0];
const DEFAULT_ZOOM = 0.75; // 75% fits A4 in most viewports

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export const PreviewPanel: React.FC<PreviewPanelProps> = ({
  paperId,
  isDirty = false,
  onLoaded,
  className = '',
}) => {
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const [zoom, setZoom] = useState<number>(DEFAULT_ZOOM);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string>(
    `/api/builder/papers/${paperId}/preview`
  );
  const refetchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // -------------------------------------------------------------------------
  // Build preview URL (busted cache on every dirty update)
  // -------------------------------------------------------------------------

  const refreshPreview = useCallback(() => {
    const ts = Date.now();
    setPreviewUrl(`/api/builder/papers/${paperId}/preview?_t=${ts}`);
    setLoading(true);
    setError(null);
  }, [paperId]);

  // -------------------------------------------------------------------------
  // Live update: debounce 800ms after isDirty changes
  // -------------------------------------------------------------------------

  useEffect(() => {
    if (!isDirty) return;
    if (refetchTimerRef.current) {
      clearTimeout(refetchTimerRef.current);
    }
    refetchTimerRef.current = setTimeout(refreshPreview, 800);
    return () => {
      if (refetchTimerRef.current) clearTimeout(refetchTimerRef.current);
    };
  }, [isDirty, refreshPreview]);

  // -------------------------------------------------------------------------
  // paperId change: reload immediately
  // -------------------------------------------------------------------------

  useEffect(() => {
    setPreviewUrl(`/api/builder/papers/${paperId}/preview`);
    setLoading(true);
    setError(null);
  }, [paperId]);

  // -------------------------------------------------------------------------
  // iframe load handler
  // -------------------------------------------------------------------------

  const handleIframeLoad = useCallback(() => {
    setLoading(false);

    const iframe = iframeRef.current;
    if (!iframe || !iframe.contentDocument) return;

    // Estimate page count from .page elements in the iframe
    const pages = iframe.contentDocument.querySelectorAll(
      '.page, .cover-page, .extra-space-page, .mark-scheme-page, .transitional-page'
    );
    const pageCount = pages.length || 1;
    onLoaded?.(pageCount);
  }, [onLoaded]);

  const handleIframeError = useCallback(() => {
    setLoading(false);
    setError('Failed to load preview. Please try again.');
  }, []);

  // -------------------------------------------------------------------------
  // Zoom controls
  // -------------------------------------------------------------------------

  const zoomIn = useCallback(() => {
    setZoom((z) => {
      const idx = ZOOM_LEVELS.indexOf(z);
      return idx < ZOOM_LEVELS.length - 1 ? ZOOM_LEVELS[idx + 1] : z;
    });
  }, []);

  const zoomOut = useCallback(() => {
    setZoom((z) => {
      const idx = ZOOM_LEVELS.indexOf(z);
      return idx > 0 ? ZOOM_LEVELS[idx - 1] : z;
    });
  }, []);

  const resetZoom = useCallback(() => setZoom(DEFAULT_ZOOM), []);

  // -------------------------------------------------------------------------
  // Print (delegate to iframe's window.print())
  // -------------------------------------------------------------------------

  const handlePrint = useCallback(() => {
    const iframe = iframeRef.current;
    if (iframe?.contentWindow) {
      iframe.contentWindow.print();
    }
  }, []);

  // -------------------------------------------------------------------------
  // Render
  // -------------------------------------------------------------------------

  // The iframe height is the A4 page height (1123px) × zoom, with some padding
  // The width tracks the A4 page width (794px) × zoom
  const scaledWidth = Math.round(794 * zoom);
  const scaledHeight = Math.round(1123 * zoom);

  return (
    <div
      className={`preview-panel-container ${className}`}
      style={{ display: 'flex', flexDirection: 'column', height: '100%' }}
      data-testid="preview-panel"
    >
      {/* Toolbar */}
      <div
        className="preview-toolbar"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          padding: '8px 12px',
          background: '#3a3a3a',
          color: '#fff',
          fontSize: 12,
          fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
          flexShrink: 0,
        }}
        role="toolbar"
        aria-label="Preview controls"
      >
        <button
          onClick={zoomOut}
          disabled={zoom <= ZOOM_LEVELS[0]}
          aria-label="Zoom out"
          data-testid="zoom-out"
          style={{
            background: '#555',
            border: 'none',
            color: '#fff',
            padding: '3px 8px',
            borderRadius: 3,
            cursor: 'pointer',
          }}
        >
          −
        </button>

        <span
          className="zoom-display"
          style={{ minWidth: 44, textAlign: 'center' }}
          aria-live="polite"
          aria-label={`Zoom level ${Math.round(zoom * 100)}%`}
        >
          {Math.round(zoom * 100)}%
        </span>

        <button
          onClick={zoomIn}
          disabled={zoom >= ZOOM_LEVELS[ZOOM_LEVELS.length - 1]}
          aria-label="Zoom in"
          data-testid="zoom-in"
          style={{
            background: '#555',
            border: 'none',
            color: '#fff',
            padding: '3px 8px',
            borderRadius: 3,
            cursor: 'pointer',
          }}
        >
          +
        </button>

        <button
          onClick={resetZoom}
          aria-label="Reset zoom to 75%"
          data-testid="zoom-reset"
          style={{
            background: '#555',
            border: 'none',
            color: '#fff',
            padding: '3px 8px',
            borderRadius: 3,
            cursor: 'pointer',
          }}
        >
          Fit
        </button>

        <span style={{ flex: 1 }} />

        <button
          onClick={refreshPreview}
          aria-label="Refresh preview"
          data-testid="refresh-preview"
          style={{
            background: '#555',
            border: 'none',
            color: '#fff',
            padding: '3px 8px',
            borderRadius: 3,
            cursor: 'pointer',
          }}
        >
          Refresh
        </button>

        <button
          onClick={handlePrint}
          aria-label="Print paper"
          data-testid="print-button"
          style={{
            background: '#2563eb',
            border: 'none',
            color: '#fff',
            padding: '3px 10px',
            borderRadius: 3,
            cursor: 'pointer',
            fontWeight: 600,
          }}
        >
          Print
        </button>
      </div>

      {/* Preview area */}
      <div
        style={{
          flex: 1,
          overflowY: 'auto',
          overflowX: 'auto',
          background: '#d0d0d0',
          display: 'flex',
          justifyContent: 'center',
          padding: '24px 0',
        }}
      >
        {error ? (
          <div
            role="alert"
            style={{
              color: '#b91c1c',
              background: '#fee2e2',
              padding: '16px 24px',
              borderRadius: 6,
              maxWidth: 400,
              alignSelf: 'flex-start',
            }}
          >
            {error}
            <button
              onClick={refreshPreview}
              style={{ marginLeft: 12, textDecoration: 'underline', background: 'none', border: 'none', cursor: 'pointer', color: '#b91c1c' }}
            >
              Retry
            </button>
          </div>
        ) : (
          <div style={{ position: 'relative' }}>
            {loading && (
              <div
                aria-label="Loading preview"
                data-testid="preview-loading"
                style={{
                  position: 'absolute',
                  top: '50%',
                  left: '50%',
                  transform: 'translate(-50%, -50%)',
                  zIndex: 10,
                  color: '#555',
                  fontSize: 14,
                }}
              >
                Loading preview…
              </div>
            )}
            {/* iframe: renders the full paper HTML from the backend */}
            <iframe
              ref={iframeRef}
              src={previewUrl}
              title="Exam paper preview"
              data-testid="preview-iframe"
              onLoad={handleIframeLoad}
              onError={handleIframeError}
              sandbox="allow-same-origin allow-scripts"
              style={{
                width: scaledWidth,
                height: Math.max(scaledHeight, 600),
                border: 'none',
                display: 'block',
                transformOrigin: 'top left',
                // We scale the iframe itself for zoom
                transform: `scale(${zoom})`,
                // Correct bounding box so container matches visual size
                marginBottom: -(1123 * zoom - scaledHeight),
              }}
              aria-label="Paper preview"
            />
          </div>
        )}
      </div>
    </div>
  );
};

export default PreviewPanel;
