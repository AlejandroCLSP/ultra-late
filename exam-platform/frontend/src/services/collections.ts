/**
 * services/collections.ts — Collections API service.
 *
 * Single-user collections: create, list, update, delete, add/remove questions.
 *
 * // TODO (deferred): sharing — no sharing API calls in this version.
 */

import { api } from "./api";

export interface CollectionListItem {
  id: number;
  name: string;
  description: string | null;
  question_count: number;
  updated_at: string;
}

export interface CollectionDetail extends CollectionListItem {
  question_ids: number[];
}

export interface CreateCollectionRequest {
  name: string;
  description?: string;
}

export interface UpdateCollectionRequest {
  name?: string;
  description?: string;
}

export interface AddQuestionsRequest {
  question_ids: number[];
}

export const collectionsService = {
  list: (): Promise<CollectionListItem[]> =>
    api.get<CollectionListItem[]>("/collections"),

  get: (id: number): Promise<CollectionDetail> =>
    api.get<CollectionDetail>(`/collections/${id}`),

  create: (body: CreateCollectionRequest): Promise<CollectionDetail> =>
    api.post<CollectionDetail>("/collections", body),

  update: (id: number, body: UpdateCollectionRequest): Promise<CollectionDetail> =>
    api.put<CollectionDetail>(`/collections/${id}`, body),

  delete: (id: number): Promise<void> =>
    api.delete<void>(`/collections/${id}`),

  addQuestions: (id: number, questionIds: number[]): Promise<CollectionDetail> =>
    api.post<CollectionDetail>(`/collections/${id}/questions`, {
      question_ids: questionIds,
    }),

  removeQuestion: (collectionId: number, questionId: number): Promise<CollectionDetail> =>
    api.delete<CollectionDetail>(
      `/collections/${collectionId}/questions/${questionId}`
    ),
};

// Student profile types and service
export interface StudentProfile {
  id: number;
  user_id: number;
  student_name: string;
  created_at: string;
}

export const studentsService = {
  list: (): Promise<StudentProfile[]> =>
    api.get<StudentProfile[]>("/students"),

  create: (student_name: string): Promise<StudentProfile> =>
    api.post<StudentProfile>("/students", { student_name }),

  update: (id: number, student_name: string): Promise<StudentProfile> =>
    api.put<StudentProfile>(`/students/${id}`, { student_name }),

  delete: (id: number): Promise<void> =>
    api.delete<void>(`/students/${id}`),
};
