/**
 * services/questions.ts — Question browser API service.
 */

import { api } from "./api";
import type { FavouriteToggleResponse, QuestionDetail, QuestionFilterParams, QuestionListItem } from "../types/question";

function buildQueryString(params: Record<string, unknown>): string {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
    }
  }
  return parts.length > 0 ? `?${parts.join("&")}` : "";
}

export const questionsService = {
  list: (params: QuestionFilterParams = {}): Promise<QuestionListItem[]> => {
    const qs = buildQueryString(params as Record<string, unknown>);
    return api.get<QuestionListItem[]>(`/questions${qs}`);
  },

  get: (id: number): Promise<QuestionDetail> =>
    api.get<QuestionDetail>(`/questions/${id}`),

  toggleFavouriteQuestion: (id: number): Promise<FavouriteToggleResponse> =>
    api.post<FavouriteToggleResponse>(`/favourites/questions/${id}`),

  toggleFavouriteResource: (id: number): Promise<FavouriteToggleResponse> =>
    api.post<FavouriteToggleResponse>(`/favourites/resources/${id}`),

  getFavouriteQuestions: (): Promise<QuestionListItem[]> =>
    api.get<QuestionListItem[]>("/favourites/questions"),

  getFavouriteResources: (): Promise<QuestionListItem[]> =>
    api.get<QuestionListItem[]>("/favourites/resources"),
};
