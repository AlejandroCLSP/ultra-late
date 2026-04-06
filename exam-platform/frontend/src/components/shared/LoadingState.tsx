/**
 * LoadingState.tsx — Consistent loading indicators and skeleton screens.
 *
 * Variants:
 *   - spinner: animated spinner with optional message
 *   - skeleton: content placeholder cards
 *   - inline: small inline spinner for buttons
 */

interface LoadingStateProps {
  variant?: "spinner" | "skeleton" | "inline";
  message?: string;
  /** Number of skeleton rows/cards to show */
  count?: number;
  className?: string;
}

function Spinner({ size = "md" }: { size?: "sm" | "md" | "lg" }) {
  const sizes = { sm: "w-4 h-4", md: "w-8 h-8", lg: "w-12 h-12" };
  return (
    <svg
      className={`animate-spin text-blue-600 ${sizes[size]}`}
      xmlns="http://www.w3.org/2000/svg"
      fill="none"
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path
        className="opacity-75"
        fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
      />
    </svg>
  );
}

function SkeletonCard() {
  return (
    <div className="border border-gray-200 rounded-lg p-4 bg-white animate-pulse">
      <div className="h-4 bg-gray-200 rounded w-3/4 mb-3" />
      <div className="h-3 bg-gray-100 rounded w-1/2 mb-2" />
      <div className="h-3 bg-gray-100 rounded w-2/3" />
    </div>
  );
}

function SkeletonRow() {
  return (
    <div className="flex items-center gap-4 py-3 border-b border-gray-100 animate-pulse">
      <div className="h-4 bg-gray-200 rounded w-1/4" />
      <div className="h-4 bg-gray-100 rounded w-1/3" />
      <div className="h-4 bg-gray-100 rounded w-1/6 ml-auto" />
    </div>
  );
}

export function LoadingState({
  variant = "spinner",
  message,
  count = 3,
  className = "",
}: LoadingStateProps) {
  if (variant === "inline") {
    return <Spinner size="sm" />;
  }

  if (variant === "skeleton") {
    return (
      <div className={className} role="status" aria-busy="true" aria-label={message ?? "Loading"}>
        {Array.from({ length: count }).map((_, i) => (
          <SkeletonRow key={i} />
        ))}
        <span className="sr-only">{message ?? "Loading content..."}</span>
      </div>
    );
  }

  // Default: spinner
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label={message ?? "Loading"}
      className={`flex flex-col items-center justify-center py-12 gap-3 ${className}`}
    >
      <Spinner size="md" />
      {message && <p className="text-sm text-gray-500">{message}</p>}
      <span className="sr-only">{message ?? "Loading..."}</span>
    </div>
  );
}

/**
 * LoadingCards — grid of skeleton cards for catalogue views.
 */
export function LoadingCards({ count = 6 }: { count?: number }) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading content"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
    >
      {Array.from({ length: count }).map((_, i) => (
        <SkeletonCard key={i} />
      ))}
      <span className="sr-only">Loading cards...</span>
    </div>
  );
}
