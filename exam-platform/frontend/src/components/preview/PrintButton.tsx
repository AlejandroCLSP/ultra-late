/**
 * PrintButton.tsx — Print button for the preview panel.
 *
 * Triggers window.print() within the preview iframe, using the correct
 * print styles applied via print.css. The screen.css media print rules
 * suppress screen-only chrome (background, shadows, page gaps) during printing.
 *
 * This provides "direct print from preview" — what you see in the preview
 * is exactly what is printed (WYSIWYG).
 */

import React, { useCallback } from 'react';

interface PrintButtonProps {
  /** Ref to the preview iframe element */
  iframeRef: React.RefObject<HTMLIFrameElement>;
  /** Additional CSS class names */
  className?: string;
  /** Button label (default: "Print") */
  label?: string;
  /** Whether the button is disabled */
  disabled?: boolean;
}

export const PrintButton: React.FC<PrintButtonProps> = ({
  iframeRef,
  className = '',
  label = 'Print',
  disabled = false,
}) => {
  const handlePrint = useCallback(() => {
    const iframe = iframeRef.current;
    if (!iframe) {
      // Fallback: print the current window if no iframe found
      window.print();
      return;
    }
    // Delegate print to the iframe window so that only the paper content
    // is printed (not the surrounding app chrome)
    if (iframe.contentWindow) {
      iframe.contentWindow.print();
    }
  }, [iframeRef]);

  return (
    <button
      onClick={handlePrint}
      disabled={disabled}
      className={`print-button ${className}`}
      data-testid="print-button"
      aria-label="Print exam paper"
      type="button"
      style={{
        background: disabled ? '#9ca3af' : '#2563eb',
        border: 'none',
        color: '#fff',
        padding: '6px 16px',
        borderRadius: 4,
        cursor: disabled ? 'not-allowed' : 'pointer',
        fontWeight: 600,
        fontSize: 14,
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      }}
    >
      {label}
    </button>
  );
};

export default PrintButton;
