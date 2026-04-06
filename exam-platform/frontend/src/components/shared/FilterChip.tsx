/**
 * components/shared/FilterChip.tsx — Dismissible filter chip component.
 */



interface FilterChipProps {
  label: string;
  value: string;
  onRemove: () => void;
  className?: string;
}

export function FilterChip({ label, value, onRemove, className = "" }: FilterChipProps) {
  return (
    <span
      className={[
        "inline-flex items-center gap-1 px-2 py-1 rounded-full text-sm font-medium",
        "bg-blue-100 text-blue-800 border border-blue-200",
        className,
      ].join(" ")}
    >
      <span className="text-blue-600 font-semibold text-xs uppercase tracking-wide mr-0.5">
        {label}:
      </span>
      {value}
      <button
        onClick={onRemove}
        className="ml-1 flex-shrink-0 text-blue-600 hover:text-blue-900 focus:outline-none"
        aria-label={`Remove ${label} filter`}
      >
        <svg className="h-3.5 w-3.5" fill="currentColor" viewBox="0 0 20 20">
          <path
            fillRule="evenodd"
            d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
            clipRule="evenodd"
          />
        </svg>
      </button>
    </span>
  );
}
