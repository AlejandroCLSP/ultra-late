/**
 * components/catalogue/ResourceCard.tsx — Resource card for catalogue listing.
 */


import { Link } from "react-router-dom";
import type { ResourceListItem } from "../../types/resource";
import { Badge } from "../shared/Badge";

interface ResourceCardProps {
  resource: ResourceListItem;
  duplicateCount?: number;
}

const docTypeColor = {
  PastPaper: "blue" as const,
  MarkScheme: "green" as const,
  ExaminerReport: "purple" as const,
  SpecimenPaper: "yellow" as const,
  GradeBoundaries: "gray" as const,
  ReferenceSupplement: "gray" as const,
};

export function ResourceCard({ resource, duplicateCount }: ResourceCardProps) {
  const color = docTypeColor[resource.document_type as keyof typeof docTypeColor] ?? "gray";
  const showBadge = duplicateCount !== undefined && duplicateCount > 1;

  return (
    <Link
      to={`/catalogue/${resource.id}`}
      className="relative block bg-white border border-gray-200 rounded-lg p-4 hover:border-blue-300 hover:shadow-sm transition-all duration-150"
    >
      {/* Duplicate count badge */}
      {showBadge && (
        <span className="absolute top-2 right-2 bg-gray-200 text-gray-600 text-xs px-2 py-0.5 rounded-full">
          {duplicateCount} copies
        </span>
      )}
      <div className="flex items-start justify-between gap-2 mb-2">
        <h3 className="text-sm font-medium text-gray-900 line-clamp-2">
          {resource.title ?? "Untitled"}
        </h3>
        <Badge color={color} className={`flex-shrink-0 ${showBadge ? "mr-16" : ""}`}>
          {resource.document_type ?? "Unknown"}
        </Badge>
      </div>

      <div className="flex flex-wrap gap-1.5 mt-2">
        {resource.exam_board && (
          <Badge color="indigo">{resource.exam_board}</Badge>
        )}
        {resource.qualification_level && (
          <Badge color="gray">{resource.qualification_level.replace("_", " ")}</Badge>
        )}
        {resource.subject && (
          <span className="text-xs text-gray-600">{resource.subject}</span>
        )}
        {resource.year && (
          <span className="text-xs text-gray-500">{resource.year}</span>
        )}
        {resource.tier && (
          <Badge color="yellow">{resource.tier}</Badge>
        )}
      </div>

      {resource.availability_status === "Available" ? (
        <div className="mt-2 text-xs text-green-600 flex items-center gap-1">
          <span className="w-1.5 h-1.5 bg-green-500 rounded-full inline-block" />
          Available
        </div>
      ) : resource.availability_status === "LoginRequired" ? (
        <div className="mt-2 text-xs text-yellow-600 flex items-center gap-1">
          <span className="w-1.5 h-1.5 bg-yellow-500 rounded-full inline-block" />
          Login required
        </div>
      ) : null}
    </Link>
  );
}
