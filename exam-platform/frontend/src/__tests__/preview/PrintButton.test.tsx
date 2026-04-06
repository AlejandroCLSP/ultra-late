/**
 * PrintButton.test.tsx — Unit tests for the PrintButton component.
 */

import React, { createRef } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { PrintButton } from '../../components/preview/PrintButton';

describe('PrintButton', () => {

  it('renders without crashing', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} />);
    expect(screen.getByTestId('print-button')).toBeInTheDocument();
  });

  it('shows default label "Print"', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} />);
    expect(screen.getByTestId('print-button')).toHaveTextContent('Print');
  });

  it('shows custom label', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} label="Print Paper" />);
    expect(screen.getByTestId('print-button')).toHaveTextContent('Print Paper');
  });

  it('calls iframe contentWindow.print() on click', () => {
    const ref = createRef<HTMLIFrameElement>();
    // Create a fake iframe element with a mock print function
    const mockPrint = vi.fn();
    // Use Object.defineProperty to set contentWindow
    Object.defineProperty(ref, 'current', {
      value: { contentWindow: { print: mockPrint } },
      writable: true,
    });

    render(<PrintButton iframeRef={ref} />);
    fireEvent.click(screen.getByTestId('print-button'));
    expect(mockPrint).toHaveBeenCalledTimes(1);
  });

  it('falls back to window.print() when no iframe ref', () => {
    const ref = createRef<HTMLIFrameElement>(); // ref.current = null
    const mockPrint = vi.fn();
    const originalPrint = window.print;
    window.print = mockPrint;

    render(<PrintButton iframeRef={ref} />);
    fireEvent.click(screen.getByTestId('print-button'));

    expect(mockPrint).toHaveBeenCalledTimes(1);
    window.print = originalPrint;
  });

  it('is disabled when disabled prop is true', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} disabled={true} />);
    expect(screen.getByTestId('print-button')).toBeDisabled();
  });

  it('applies custom className', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} className="my-print-btn" />);
    expect(screen.getByTestId('print-button')).toHaveClass('my-print-btn');
  });

  it('has aria-label', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} />);
    expect(screen.getByTestId('print-button')).toHaveAttribute('aria-label');
  });

  it('has type="button"', () => {
    const ref = createRef<HTMLIFrameElement>();
    render(<PrintButton iframeRef={ref} />);
    expect(screen.getByTestId('print-button')).toHaveAttribute('type', 'button');
  });

});
