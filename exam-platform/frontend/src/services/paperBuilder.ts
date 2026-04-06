/**
 * services/paperBuilder.ts — Paper builder API service.
 *
 * Typed wrappers around the FastAPI paper builder endpoints:
 *   POST   /api/builder/papers
 *   GET    /api/builder/papers
 *   GET    /api/builder/papers/{id}
 *   PUT    /api/builder/papers/{id}
 *   DELETE /api/builder/papers/{id}
 *   POST   /api/builder/papers/{id}/sections
 *   PUT    /api/builder/papers/{id}/sections/{sid}
 *   DELETE /api/builder/papers/{id}/sections/{sid}
 *   PUT    /api/builder/papers/{id}/sections/reorder
 *   POST   /api/builder/papers/{id}/sections/{sid}/questions
 *   DELETE /api/builder/papers/{id}/sections/{sid}/questions/{qid}
 *   PUT    /api/builder/papers/{id}/sections/{sid}/questions/reorder
 *   GET    /api/builder/papers/{id}/suggest
 *   POST   /api/builder/papers/{id}/check-duplicate
 */

import type {
  BatchDifferentRequest,
  BatchStatus,
  BatchVariantRequest,
  DuplicateWarning,
  PaperBuildCreate,
  PaperBuildList,
  PaperBuildResponse,
  PaperBuildUpdate,
  PaperQuestionAdd,
  PaperQuestionResponse,
  PaperSectionCreate,
  PaperSectionResponse,
  PaperSectionUpdate,
  PaperVersionListItem,
  PaperVersionResponse,
  QAReport,
  ReorderRequest,
  SmartSuggestResponse,
  VersionDiff,
} from "../types/paper_build";

// Re-use the base request helper from api.ts
const API_BASE = "/api/builder";

function getToken(): string | null {
  return localStorage.getItem("exam_platform_token");
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`HTTP ${response.status}: ${text}`);
  }
  if (response.status === 204) {
    return undefined as unknown as T;
  }
  return response.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Paper CRUD
// ---------------------------------------------------------------------------

export const paperBuilderService = {
  async createPaper(data: PaperBuildCreate): Promise<PaperBuildResponse> {
    return request<PaperBuildResponse>("POST", "/papers", data);
  },

  async listPapers(): Promise<PaperBuildList[]> {
    return request<PaperBuildList[]>("GET", "/papers");
  },

  async getPaper(paperId: number): Promise<PaperBuildResponse> {
    return request<PaperBuildResponse>("GET", `/papers/${paperId}`);
  },

  async updatePaper(
    paperId: number,
    data: PaperBuildUpdate
  ): Promise<PaperBuildResponse> {
    return request<PaperBuildResponse>("PUT", `/papers/${paperId}`, data);
  },

  async deletePaper(paperId: number): Promise<void> {
    return request<void>("DELETE", `/papers/${paperId}`);
  },

  // ---------------------------------------------------------------------------
  // Section management
  // ---------------------------------------------------------------------------

  async addSection(
    paperId: number,
    data: PaperSectionCreate
  ): Promise<PaperSectionResponse> {
    return request<PaperSectionResponse>(
      "POST",
      `/papers/${paperId}/sections`,
      data
    );
  },

  async updateSection(
    paperId: number,
    sectionId: number,
    data: PaperSectionUpdate
  ): Promise<PaperSectionResponse> {
    return request<PaperSectionResponse>(
      "PUT",
      `/papers/${paperId}/sections/${sectionId}`,
      data
    );
  },

  async removeSection(paperId: number, sectionId: number): Promise<void> {
    return request<void>(
      "DELETE",
      `/papers/${paperId}/sections/${sectionId}`
    );
  },

  async reorderSections(
    paperId: number,
    orderedIds: number[]
  ): Promise<void> {
    const payload: ReorderRequest = { ordered_ids: orderedIds };
    return request<void>(
      "PUT",
      `/papers/${paperId}/sections/reorder`,
      payload
    );
  },

  // ---------------------------------------------------------------------------
  // Question management
  // ---------------------------------------------------------------------------

  async addQuestion(
    paperId: number,
    sectionId: number,
    data: PaperQuestionAdd
  ): Promise<PaperQuestionResponse> {
    return request<PaperQuestionResponse>(
      "POST",
      `/papers/${paperId}/sections/${sectionId}/questions`,
      data
    );
  },

  async removeQuestion(
    paperId: number,
    sectionId: number,
    paperQuestionId: number
  ): Promise<void> {
    return request<void>(
      "DELETE",
      `/papers/${paperId}/sections/${sectionId}/questions/${paperQuestionId}`
    );
  },

  async reorderQuestions(
    paperId: number,
    sectionId: number,
    orderedIds: number[]
  ): Promise<void> {
    const payload: ReorderRequest = { ordered_ids: orderedIds };
    return request<void>(
      "PUT",
      `/papers/${paperId}/sections/${sectionId}/questions/reorder`,
      payload
    );
  },

  // ---------------------------------------------------------------------------
  // Smart suggest
  // ---------------------------------------------------------------------------

  async getSmartSuggestions(paperId: number): Promise<SmartSuggestResponse> {
    return request<SmartSuggestResponse>("GET", `/papers/${paperId}/suggest`);
  },

  // ---------------------------------------------------------------------------
  // Duplicate check
  // ---------------------------------------------------------------------------

  async checkDuplicate(
    paperId: number,
    questionId: number
  ): Promise<DuplicateWarning> {
    return request<DuplicateWarning>(
      "POST",
      `/papers/${paperId}/check-duplicate`,
      { question_id: questionId }
    );
  },

  // ---------------------------------------------------------------------------
  // Phase 10: QA Report
  // ---------------------------------------------------------------------------

  async getQAReport(paperId: number): Promise<QAReport> {
    return request<QAReport>("GET", `/papers/${paperId}/qa-report`);
  },

  // ---------------------------------------------------------------------------
  // Phase 10: Version History
  // ---------------------------------------------------------------------------

  async listVersions(paperId: number): Promise<PaperVersionListItem[]> {
    return request<PaperVersionListItem[]>("GET", `/papers/${paperId}/versions`);
  },

  async getVersion(paperId: number, versionId: number): Promise<PaperVersionResponse> {
    return request<PaperVersionResponse>("GET", `/papers/${paperId}/versions/${versionId}`);
  },

  async saveVersion(paperId: number, label: string): Promise<PaperVersionResponse> {
    return request<PaperVersionResponse>("POST", `/papers/${paperId}/versions`, { label });
  },

  async restoreVersion(paperId: number, versionId: number): Promise<PaperVersionResponse> {
    return request<PaperVersionResponse>(
      "POST",
      `/papers/${paperId}/versions/${versionId}/restore`
    );
  },

  async diffVersions(
    paperId: number,
    versionIdA: number,
    versionIdB: number
  ): Promise<VersionDiff> {
    return request<VersionDiff>(
      "GET",
      `/papers/${paperId}/versions/${versionIdA}/diff/${versionIdB}`
    );
  },

  // ---------------------------------------------------------------------------
  // Phase 10: Batch Generation
  // ---------------------------------------------------------------------------

  async createBatchVariants(
    paperId: number,
    params: BatchVariantRequest
  ): Promise<BatchStatus> {
    return request<BatchStatus>("POST", `/papers/${paperId}/batch-variants`, params);
  },

  async createBatchDifferentPapers(params: BatchDifferentRequest): Promise<BatchStatus> {
    return request<BatchStatus>("POST", `/batch-generate`, params);
  },

  async getBatchStatus(taskId: string): Promise<BatchStatus> {
    return request<BatchStatus>("GET", `/batch/${taskId}/status`);
  },
};
