/**
 * A4Page.test.tsx — Unit tests for the A4Page component.
 */

import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { A4Page } from '../../components/preview/A4Page';

describe('A4Page', () => {

  it('renders without crashing', () => {
    render(<A4Page pageNumber={1} />);
  });

  it('shows page number', () => {
    render(<A4Page pageNumber={3} />);
    expect(screen.getByText(/Page 3/)).toBeInTheDocument();
  });

  it('shows "x of y" when totalPages provided', () => {
    render(<A4Page pageNumber={2} totalPages={10} />);
    expect(screen.getByText('Page 2 of 10')).toBeInTheDocument();
  });

  it('has correct data-page attribute', () => {
    render(<A4Page pageNumber={5} />);
    const el = document.querySelector('[data-page="5"]');
    expect(el).toBeInTheDocument();
  });

  it('renders children', () => {
    render(<A4Page pageNumber={1}><p data-testid="child">Content</p></A4Page>);
    expect(screen.getByTestId('child')).toBeInTheDocument();
  });

  it('applies A4 width style', () => {
    render(<A4Page pageNumber={1} />);
    const card = document.querySelector('[data-page="1"]') as HTMLElement;
    expect(card.style.width).toBe('794px');
  });

  it('applies custom className', () => {
    render(<A4Page pageNumber={1} className="my-class" />);
    const card = document.querySelector('[data-page="1"]');
    expect(card?.classList).toContain('my-class');
  });

  it('has aria-label', () => {
    render(<A4Page pageNumber={2} totalPages={5} />);
    const card = document.querySelector('[aria-label="Page 2 of 5"]');
    expect(card).toBeInTheDocument();
  });

});
