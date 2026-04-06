/**
 * ErrorState.tsx — Consistent error display with retry capability.
 *
 * Variants:
 *   - page: full-page error (e.g. API completely unavailable)
 *   - section: section-level error within a page
 *   - inline: small inline error text
 */

interface ErrorStateProps {
  variant?: "page" | "section" | "inline";
  title?: string;
  message?: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}

export function ErrorState({
  variant = "section",
  title,
  message,
  onRetry,
  retryLabel = "Try again",
  className = "",
}: ErrorStateProps) {
  if (variant === "inline") {
    return (
      <span role="alert" className={`text-sm text-red-600 ${className}`}>
        {message ?? "Something went wrong."}
        {onRetry && (
          <button
            onClick={onRetry}
            className="ml-2 underline hover:no-underline"
            aria-label={retryLabel}
          >
            {retryLabel}
          </button>
        )}
      </span>
    );
  }

  const isPage = variant === "page";

  return (
    <div
      role="alert"
      className={`
        flex flex-col items-center justify-center text-center
        ${isPage ? "min-h-screen" : "py-12"}
        px-4 ${className}
      `}
    >
      {/* Error icon */}
      <div className="w-16 h-16 rounded-full bg-red-100 flex items-center justify-center mb-4" aria-hidden="true">
        <svg className="w-8 h-8 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 9v2m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"
          />
        </svg>
      </div>

      <h2 className={`font-semibold text-gray-900 mb-2 ${isPage ? "text-2xl" : "text-lg"}`}>
        {title ?? "Something went wrong"}
      </h2>

      {message && (
        <p className="text-sm text-gray-500 max-w-md mb-4">{message}</p>
      )}

      {onRetry && (
        <button
          onClick={onRetry}
          className="bg-blue-600 text-white px-6 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
        >
          {retryLabel}
        </button>
      )}
    </div>
  );
}
