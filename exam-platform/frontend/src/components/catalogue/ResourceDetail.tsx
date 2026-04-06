/**
 * components/catalogue/ResourceDetail.tsx — Full resource detail view.
 */


import { Link } from "react-router-dom";
import type { ResourceDetailResponse } from "../../types/resource";
import { Badge } from "../shared/Badge";
import { Button } from "../shared/Button";

interface ResourceDetailProps {
  resource: ResourceDetailResponse;
}

export function ResourceDetail({ resource }: ResourceDetailProps) {
  const handleDownload = () => {
    if (resource.download_url) {
      window.location.href = resource.download_url;
    }
  };

  return (
    <article className="bg-white rounded-lg border border-gray-200 p-6">
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            {resource.exam_board && <Badge color="indigo">{resource.exam_board}</Badge>}
            {resource.qualification_level && (
              <Badge color="gray">{resource.qualification_level.replace("_", " ")}</Badge>
            )}
            {resource.document_type && <Badge color="blue">{resource.document_type}</Badge>}
            {resource.is_pre_reform && <Badge color="yellow">Pre-Reform</Badge>}
          </div>
          <h1 className="text-2xl font-bold text-gray-900">{resource.title}</h1>
        </div>
        {resource.download_url && (
          <Button onClick={handleDownload} variant="primary">
            Download PDF
          </Button>
        )}
      </div>

      {/* Metadata grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mb-6 text-sm">
        {resource.subject && (
          <div>
            <dt className="text-gray-500 font-medium">Subject</dt>
            <dd className="text-gray-900">{resource.subject}</dd>
          </div>
        )}
        {resource.year && (
          <div>
            <dt className="text-gray-500 font-medium">Year</dt>
            <dd className="text-gray-900">{resource.year}</dd>
          </div>
        )}
        {resource.session && (
          <div>
            <dt className="text-gray-500 font-medium">Session</dt>
            <dd className="text-gray-900">{resource.session}</dd>
          </div>
        )}
        {resource.tier && (
          <div>
            <dt className="text-gray-500 font-medium">Tier</dt>
            <dd className="text-gray-900">{resource.tier}</dd>
          </div>
        )}
        {resource.component && (
          <div>
            <dt className="text-gray-500 font-medium">Component</dt>
            <dd className="text-gray-900">{resource.component}</dd>
          </div>
        )}
        {resource.subject_code && (
          <div>
            <dt className="text-gray-500 font-medium">Subject Code</dt>
            <dd className="text-gray-900 font-mono">{resource.subject_code}</dd>
          </div>
        )}
        {resource.availability_status && (
          <div>
            <dt className="text-gray-500 font-medium">Availability</dt>
            <dd className="text-gray-900">{resource.availability_status}</dd>
          </div>
        )}
      </div>

      {/* Related resources */}
      {resource.related_resources.length > 0 && (
        <div className="mt-6">
          <h2 className="text-sm font-semibold text-gray-700 mb-3">Related Documents</h2>
          <div className="flex flex-wrap gap-2">
            {resource.related_resources.map((r) => (
              <Link
                key={r.id}
                to={`/catalogue/${r.id}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gray-50 border border-gray-200 rounded-md text-sm text-gray-700 hover:bg-gray-100"
              >
                {r.document_type ?? "Document"}
                {r.year && <span className="text-gray-400">{r.year}</span>}
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* Browse questions link */}
      <div className="mt-6 pt-4 border-t border-gray-100">
        <Link
          to={`/questions?board=${resource.exam_board ?? ""}&subject=${resource.subject ?? ""}&year=${resource.year ?? ""}`}
          className="text-sm text-blue-600 hover:underline"
        >
          Browse questions from this paper
        </Link>
      </div>
    </article>
  );
}
