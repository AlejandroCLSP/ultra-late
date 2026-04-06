/**
 * A4Page.tsx — A single A4 page card in the exam paper preview.
 *
 * Wraps a section of the paper HTML in an A4-sized container with the
 * correct aspect ratio and page number indicator. Used by PreviewPanel
 * to show the paper page-by-page in the browser.
 *
 * The preview IS the HTML — this component renders the HTML directly
 * from the backend preview API, ensuring WYSIWYG between browser
 * and Playwright PDF export.
 */

import React from 'react';

interface A4PageProps {
  /** 1-indexed page number */
  pageNumber: number;
  /** Total number of pages (for "x of y" display) */
  totalPages?: number;
  /** HTML content to render inside this page */
  children?: React.ReactNode;
  /** Additional CSS class names */
  className?: string;
}

/**
 * A4Page renders a single A4-sized page card with a page number indicator.
 *
 * The component applies the screen.css dimensions (794px × 1123px at 96 DPI)
 * but does not itself apply the screen CSS — the parent PreviewPanel iframe
 * handles loading both print.css and screen.css from the backend HTML.
 */
export const A4Page: React.FC<A4PageProps> = ({
  pageNumber,
  totalPages,
  children,
  className = '',
}) => {
  const pageLabel = totalPages
    ? `Page ${pageNumber} of ${totalPages}`
    : `Page ${pageNumber}`;

  return (
    <div
      className={`a4-page-card ${className}`}
      data-page={pageNumber}
      style={{
        // A4 at 96 DPI: 210mm = 793.7px ≈ 794px, 297mm = 1122.5px ≈ 1123px
        width: 794,
        minHeight: 1123,
        backgroundColor: '#fff',
        boxShadow: '0 2px 12px rgba(0,0,0,0.18), 0 1px 4px rgba(0,0,0,0.12)',
        padding: '75px 76px 95px',
        position: 'relative',
        flexShrink: 0,
      }}
      aria-label={pageLabel}
    >
      {children}
      <span
        className="page-number-indicator"
        style={{
          display: 'block',
          position: 'absolute',
          bottom: 28,
          left: '50%',
          transform: 'translateX(-50%)',
          fontSize: '9pt',
          color: '#888',
          fontFamily: '"Helvetica Neue", Arial, sans-serif',
          whiteSpace: 'nowrap',
        }}
        aria-hidden="true"
      >
        {pageLabel}
      </span>
    </div>
  );
};

export default A4Page;
