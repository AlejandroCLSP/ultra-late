/**
 * pages/FavouritesPage.tsx — Starred/favourite questions and resources page.
 */


import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { questionsService } from "../services/questions";
import type { QuestionListItem } from "../types/question";
import { FavouritesList } from "../components/collections/FavouritesList";
import { LoadingSpinner } from "../components/shared/LoadingSpinner";
import { EmptyState } from "../components/shared/EmptyState";

export function FavouritesPage() {
  const [questions, setQuestions] = useState<QuestionListItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    questionsService
      .getFavouriteQuestions()
      .then((data) => setQuestions(data as QuestionListItem[]))
      .catch(() => setError("Failed to load favourites."))
      .finally(() => setIsLoading(false));
  }, []);

  const handleToggle = async (id: number) => {
    try {
      await questionsService.toggleFavouriteQuestion(id);
      setQuestions((prev) => prev.filter((q) => q.id !== id));
    } catch {
      setError("Failed to update favourites.");
    }
  };

  if (isLoading) {
    return <div className="flex justify-center py-24"><LoadingSpinner size="lg" /></div>;
  }

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Favourite Questions</h1>

      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-red-700 text-sm">
          {error}
        </div>
      )}

      {questions.length === 0 && !error ? (
        <EmptyState
          icon="collection"
          title="No favourites yet"
          description="Browse questions or papers and click the star icon to save them here for quick access."
          actionLabel="Browse Questions"
          actionHref="/questions"
        />
      ) : (
        <FavouritesList questions={questions} onToggleFavourite={handleToggle} />
      )}
    </div>
  );
}
