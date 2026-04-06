/**
 * pages/CataloguePage.tsx — Catalogue search and browse page.
 */


import { useState, useEffect, useCallback } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import { catalogueService } from "../services/catalogue";
import type { CatalogueFilterParams, CatalogueSearchResponse } from "../types/resource";
import { SearchBar } from "../components/catalogue/SearchBar";
import { FilterSidebar } from "../components/catalogue/FilterSidebar";
import { ResourceCard } from "../components/catalogue/ResourceCard";
import { Pagination } from "../components/shared/Pagination";
import { LoadingSpinner } from "../components/shared/LoadingSpinner";
import { EmptyState } from "../components/shared/EmptyState";
import { useAuthStore } from "../store/authStore";
import { UserRole } from "../types/enums";

const DEFAULT_PAGE_SIZE = 50;

function paramsFromSearchParams(sp: URLSearchParams): CatalogueFilterParams {
  return {
    board: sp.get("board") ?? undefined,
    subject: sp.get("subject") ?? undefined,
    qualification_level: sp.get("qualification_level") ?? undefined,
    year: sp.has("year") ? parseInt(sp.get("year")!) : undefined,
    session: sp.get("session") ?? undefined,
    tier: sp.get("tier") ?? undefined,
    document_type: sp.get("document_type") ?? undefined,
    q: sp.get("q") ?? undefined,
    page: sp.has("page") ? parseInt(sp.get("page")!) : 1,
    page_size: DEFAULT_PAGE_SIZE,
  };
}

function toSearchParams(filters: CatalogueFilterParams): URLSearchParams {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== "" && value !== null) {
      sp.set(key, String(value));
    }
  }
  return sp;
}

export function CataloguePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filters, setFilters] = useState<CatalogueFilterParams>(() =>
    paramsFromSearchParams(searchParams)
  );
  const [result, setResult] = useState<CatalogueSearchResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState(filters.q ?? "");
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const isAdmin = user?.role === UserRole.ADMINISTRATOR;

  const fetchResults = useCallback(async (f: CatalogueFilterParams) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await catalogueService.search(f);
      setResult(data);
    } catch (err) {
      setError("Failed to load results. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchResults(filters);
    setSearchParams(toSearchParams(filters));
  }, [filters, fetchResults]);

  const handleSearch = () => {
    setFilters((f) => ({ ...f, q: searchInput || undefined, page: 1 }));
  };

  const handleFilterChange = (newFilters: CatalogueFilterParams) => {
    setFilters(newFilters);
  };

  const handlePageChange = (page: number) => {
    setFilters((f) => ({ ...f, page }));
  };

  return (
    <div className="flex min-h-screen bg-gray-50">
      {/* Sidebar */}
      <FilterSidebar
        filters={filters}
        onChange={handleFilterChange}
        resultCount={result?.total ?? 0}
      />

      {/* Main */}
      <main className="flex-1 p-6">
        {/* Search bar */}
        <div className="flex gap-3 mb-6">
          <SearchBar
            value={searchInput}
            onChange={setSearchInput}
            className="flex-1"
          />
          <button
            onClick={handleSearch}
            className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm font-medium hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            Search
          </button>
        </div>

        {/* Results header */}
        <div className="flex items-center justify-between mb-4">
          <h1 className="text-xl font-semibold text-gray-900">
            {result ? `${result.total} resources found` : "Searching..."}
          </h1>
        </div>

        {/* Error state */}
        {error && (
          <div className="p-4 bg-red-50 border border-red-200 rounded text-red-700 mb-4">
            {error}
          </div>
        )}

        {/* Loading state */}
        {isLoading && (
          <div className="flex justify-center py-12">
            <LoadingSpinner size="lg" />
          </div>
        )}

        {/* Results grid */}
        {!isLoading && result && (
          <>
            {result.results.length === 0 ? (
              <EmptyState
                icon="search"
                title="No exam papers yet"
                description="Run a crawl to fetch real past papers from exam boards. Papers will appear here once the crawl completes."
                actionLabel={isAdmin ? "Go to Admin Panel" : undefined}
                actionHref={isAdmin ? "/admin" : undefined}
                secondaryText={!isAdmin ? "Contact your administrator to run a crawl and populate the platform." : undefined}
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
                {result.results.map((resource) => (
                  <ResourceCard
                    key={resource.id}
                    resource={resource}
                    duplicateCount={(resource as any).duplicate_count}
                  />
                ))}
              </div>
            )}

            <Pagination
              page={result.page}
              pageSize={result.page_size}
              total={result.total}
              onPageChange={handlePageChange}
            />
          </>
        )}
      </main>
    </div>
  );
}
