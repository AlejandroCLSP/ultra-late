/**
 * components/shared/Badge.tsx — Status and label badge component.
 */

type BadgeColor = "blue" | "green" | "yellow" | "red" | "gray" | "purple" | "indigo";

interface BadgeProps {
  color?: BadgeColor;
  children: React.ReactNode;
  className?: string;
}

const colorClasses: Record<BadgeColor, string> = {
  blue: "bg-blue-100 text-blue-800",
  green: "bg-green-100 text-green-800",
  yellow: "bg-yellow-100 text-yellow-800",
  red: "bg-red-100 text-red-800",
  gray: "bg-gray-100 text-gray-700",
  purple: "bg-purple-100 text-purple-800",
  indigo: "bg-indigo-100 text-indigo-800",
};

export function Badge({ color = "gray", children, className = "" }: BadgeProps) {
  return (
    <span
      className={[
        "inline-flex items-center px-2 py-0.5 rounded text-xs font-medium",
        colorClasses[color],
        className,
      ].join(" ")}
    >
      {children}
    </span>
  );
}
