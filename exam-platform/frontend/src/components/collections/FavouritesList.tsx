/**
 * components/collections/FavouritesList.tsx — Favourites list component.
 */


import type { QuestionListItem } from "../../types/question";
import { QuestionCard } from "../question-browser/QuestionCard";

interface FavouritesListProps {
  questions: QuestionListItem[];
  onToggleFavourite: (id: number) => void;
}

export function FavouritesList({ questions, onToggleFavourite }: FavouritesListProps) {
  if (questions.length === 0) {
    return (
      <div className="text-center py-12 text-gray-500">
        <p>No favourite questions yet.</p>
        <p className="text-sm mt-1">Star questions in the browser to add them here.</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {questions.map((q) => (
        <QuestionCard
          key={q.id}
          question={{ ...q, is_favourite: true }}
          onToggleFavourite={onToggleFavourite}
        />
      ))}
    </div>
  );
}
