/**
 * services/heatmap.ts — API calls for spec coverage heatmap endpoints.
 */

import { api } from "./api";
import type { CoverageStats, HeatmapResponse } from "../types/heatmap";

/**
 * Fetch the spec coverage heatmap for a specific paper.
 */
export async function fetchPaperHeatmap(
  paperId: number,
  board: string,
  subject: string,
  level: string,
): Promise<HeatmapResponse> {
  const params = new URLSearchParams({ board, subject, level });
  return api.get<HeatmapResponse>(
    `/builder/papers/${paperId}/coverage-heatmap?${params.toString()}`,
  );
}

/**
 * Fetch lightweight coverage statistics for a specific paper (compact panel).
 */
export async function fetchCoverageStats(
  paperId: number,
  board: string,
  subject: string,
  level: string,
): Promise<CoverageStats> {
  const params = new URLSearchParams({ board, subject, level });
  return api.get<CoverageStats>(
    `/builder/papers/${paperId}/coverage-stats?${params.toString()}`,
  );
}

/**
 * Fetch the bank-wide heatmap (admin view).
 */
export async function fetchBankHeatmap(
  board: string,
  subject: string,
  level: string,
): Promise<HeatmapResponse> {
  const params = new URLSearchParams({ board, subject, level });
  return api.get<HeatmapResponse>(`/admin/coverage-heatmap?${params.toString()}`);
}
