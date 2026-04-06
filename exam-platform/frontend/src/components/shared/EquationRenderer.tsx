/**
 * components/shared/EquationRenderer.tsx — KaTeX equation rendering component.
 *
 * Renders LaTeX equations using KaTeX. Supports:
 * - Inline mode: e.g. "The formula \(E = mc^2\) describes..."
 * - Display mode: standalone equation block
 * - Fallback: if KaTeX fails to parse, shows formatted error with raw LaTeX
 * - FallbackImage format: renders <img> for equations stored as images
 */


import { useRef, useEffect } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";

interface EquationRendererProps {
  /** LaTeX source string (without delimiters, e.g. "E = mc^2") */
  latex: string;
  /** Display mode renders as block; inline renders within text */
  displayMode?: boolean;
  /** If true, shows the raw LaTeX as preformatted text on render error */
  showRawOnError?: boolean;
  className?: string;
}

export function EquationRenderer({
  latex,
  displayMode = false,
  showRawOnError = true,
  className = "",
}: EquationRendererProps) {
  const containerRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    try {
      katex.render(latex, containerRef.current, {
        displayMode,
        throwOnError: false,
        errorColor: "#cc0000",
      });
    } catch (err) {
      if (containerRef.current) {
        containerRef.current.innerHTML = showRawOnError
          ? `<code class="text-red-600 text-xs">${escapeHtml(latex)}</code>`
          : "";
      }
    }
  }, [latex, displayMode, showRawOnError]);

  return (
    <span
      ref={containerRef}
      className={[
        displayMode ? "block my-2 text-center" : "inline",
        className,
      ].join(" ")}
      aria-label={`Mathematical equation: ${latex}`}
    />
  );
}

/** Fallback for FallbackImage format equations (stored as PNG/SVG) */
interface EquationImageProps {
  src: string;
  alt?: string;
  className?: string;
}

export function EquationImage({ src, alt = "Mathematical equation", className = "" }: EquationImageProps) {
  return (
    <img
      src={src}
      alt={alt}
      className={`inline-block max-h-8 ${className}`}
      style={{ verticalAlign: "middle" }}
    />
  );
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
