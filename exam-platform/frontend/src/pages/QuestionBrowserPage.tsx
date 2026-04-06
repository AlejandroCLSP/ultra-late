/**
 * pages/QuestionBrowserPage.tsx — Question browsing and filtering page.
 *
 * Features:
 * - Filter chip bar with all filter chips
 * - Full-text search with debounce
 * - Question cards grid
 * - Pagination
 * - Favourite toggle
 */


import { useState, useEffect, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { questionsService } from "../services/questions";
import type { QuestionFilterParams, QuestionListItem } from "../types/question";
import { FilterChipBar } from "../components/question-browser/FilterChipBar";
import { QuestionSearchBar } from "../components/question-browser/SearchBar";
import { QuestionCard } from "../components/question-browser/QuestionCard";
import { Pagination } from "../components/shared/Pagination";
import { LoadingSpinner } from "../components/shared/LoadingSpinner";
import { EmptyState } from "../components/shared/EmptyState";
import { useAuthStore } from "../store/authStore";
import { UserRole } from "../types/enums";

const DEFAULT_PAGE_SIZE = 50;

export function QuestionBrowserPage() {
  const [searchParams] = useSearchParams();
  const { user } = useAuthStore();
  const isAdmin = user?.role === UserRole.ADMINISTRATOR;

  const [filters, setFilters] = useState<QuestionFilterParams>({
    page: 1,
    page_size: DEFAULT_PAGE_SIZE,
    board: searchParams.get("board") ?? undefined,
    subject: searchParams.get("subject") ?? undefined,
    year: searchParams.has("year") ? parseInt(searchParams.get("year")!) : undefined,
  });

  const [searchQuery, setSearchQuery] = useState(searchParams.get("q") ?? "");
  const [questions, setQuestions] = useState<QuestionListItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [totalCount, setTotalCount] = useState(0);

  const fetchQuestions = useCallback(async (f: QuestionFilterParams) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await questionsService.list(f);
      setQuestions(data);
      // Backend currently returns array; approximate total for pagination
      setTotalCount(data.length < (f.page_size ?? 50) ? ((f.page ?? 1) - 1) * (f.page_size ?? 50) + data.length : (f.page ?? 1) * (f.page_size ?? 50) + 1);
    } catch {
      setError("Failed to load questions. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const activeFilters = { ...filters };
    if (searchQuery) activeFilters.q = searchQuery;
    fetchQuestions(activeFilters);
  }, [filters, searchQuery, fetchQuestions]);

  const handleToggleFavourite = async (id: number) => {
    try {
      await questionsService.toggleFavouriteQuestion(id);
      setQuestions((prev) =>
        prev.map((q) =>
          q.id === id ? { ...q, is_favourite: !q.is_favourite } : q
        )
      );
    } catch {
      // Silently fail — user may not be logged in
    }
  };

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setFilters((f) => ({ ...f, page: 1 }));
  };

  return (
    <div className="flex flex-col min-h-screen bg-gray-50">
      {/* Filter chip bar */}
      <FilterChipBar filters={filters} onChange={setFilters} />

      {/* Search bar */}
      <div className="px-4 py-3 bg-white border-b border-gray-200">
        <QuestionSearchBar
          value={searchQuery}
          onChange={handleSearchChange}
          className="max-w-2xl"
        />
      </div>

      {/* Main content */}
      <main className="flex-1 p-4">
        {/* Results header */}
        <div className="flex items-center justify-between mb-4">
          <h1 className="text-lg font-semibold text-gray-900">
            {isLoading ? "Loading..." : `${questions.length} questions`}
          </h1>
        </div>

        {/* Error */}
        {error && (
          <div className="p-4 bg-red-50 border border-red-200 rounded text-red-700 mb-4">
            {error}
          </div>
        )}

        {/* Loading */}
        {isLoading && (
          <div className="flex justify-center py-12">
            <LoadingSpinner size="lg" />
          </div>
        )}

        {/* Question grid */}
        {!isLoading && (
          <>
            {questions.length === 0 ? (
              <EmptyState
                icon="document"
                title="No questions extracted"
                description="Questions are extracted from past papers during a crawl. Run a crawl first, then extracted questions will appear here for browsing and filtering."
                actionLabel={isAdmin ? "Run a Crawl" : undefined}
                actionHref={isAdmin ? "/admin" : undefined}
                secondaryText={!isAdmin ? "Contact your administrator to run a crawl." : undefined}
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
                {questions.map((question) => (
                  <QuestionCard
                    key={question.id}
                    question={question}
                    onToggleFavourite={handleToggleFavourite}
                  />
                ))}
              </div>
            )}

            <Pagination
              page={filters.page ?? 1}
              pageSize={filters.page_size ?? DEFAULT_PAGE_SIZE}
              total={totalCount}
              onPageChange={(page) => setFilters((f) => ({ ...f, page }))}
            />
          </>
        )}
      </main>
    </div>
  );
}
