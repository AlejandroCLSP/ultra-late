/**
 * pages/ResourceDetailPage.tsx — Resource detail page.
 *
 * Shows full resource metadata and questions.
 * T086: Shows "Other copies" section when duplicate resources exist.
 */

import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { catalogueService } from "../services/catalogue";
import type { ResourceCopyItem } from "../services/catalogue";
import type { ResourceDetailResponse } from "../types/resource";
import { ResourceDetail } from "../components/catalogue/ResourceDetail";
import { LoadingSpinner } from "../components/shared/LoadingSpinner";

export function ResourceDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [resource, setResource] = useState<ResourceDetailResponse | null>(null);
  const [copies, setCopies] = useState<ResourceCopyItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setIsLoading(true);
    const numId = parseInt(id);
    Promise.all([
      catalogueService.getResource(numId),
      catalogueService.getCopies(numId).catch(() => [] as ResourceCopyItem[]),
    ])
      .then(([res, cps]) => {
        setResource(res);
        // Filter out the current resource from copies list
        setCopies(cps.filter((c) => c.id !== numId));
      })
      .catch(() => setError("Resource not found or unavailable."))
      .finally(() => setIsLoading(false));
  }, [id]);

  if (isLoading) {
    return (
      <div className="flex justify-center py-24">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (error || !resource) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-12 text-center">
        <p className="text-red-600 mb-4">{error ?? "Resource not found."}</p>
        <Link to="/catalogue" className="text-blue-600 hover:underline">
          Back to catalogue
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <nav className="mb-6 text-sm text-gray-500">
        <Link to="/catalogue" className="hover:text-blue-600">Catalogue</Link>
        {" / "}
        <span>{resource.title}</span>
      </nav>

      <ResourceDetail resource={resource} />

      {/* T086: Other copies section */}
      {copies.length > 0 && (
        <section className="mt-8 border-t border-gray-200 pt-6">
          <h3 className="text-base font-semibold text-gray-900 mb-3">
            Other copies ({copies.length})
          </h3>
          <p className="text-sm text-gray-500 mb-4">
            This document was found at multiple sources. All copies contain the same content.
          </p>
          <ul className="space-y-2">
            {copies.map((copy) => (
              <li key={copy.id}>
                <Link
                  to={`/catalogue/${copy.id}`}
                  className="flex items-center justify-between p-3 rounded-lg border border-gray-200 hover:border-blue-300 hover:bg-blue-50 transition-colors group"
                >
                  <div>
                    <span className="text-sm font-medium text-gray-800 group-hover:text-blue-700">
                      {copy.exam_board} — {copy.source_url ? new URL(copy.source_url).hostname : "Unknown source"}
                    </span>
                    {copy.session && (
                      <span className="ml-2 text-xs text-gray-400">{copy.session}</span>
                    )}
                  </div>
                  <svg className="w-4 h-4 text-gray-400 group-hover:text-blue-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                  </svg>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
