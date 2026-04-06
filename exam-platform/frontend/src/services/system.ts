/**
 * services/system.ts — System status API service.
 *
 * Used for first-run detection, onboarding checklist, and platform stats.
 */

import { api } from "./api";

export interface ActiveCrawlInfo {
  crawl_id: number;
  board: string;
  status: string;
}

export interface SystemStatusResponse {
  is_first_run: boolean;
  has_admin_user: boolean;
  has_real_resources: boolean;
  total_users: number;
  total_resources: number;
  fixture_resource_count: number;
  real_resource_count: number;
  total_questions: number;
  reviewed_question_count: number;
  paper_count: number;
  distinct_subjects: number;
  active_crawl: ActiveCrawlInfo | null;
}

export async function getSystemStatus(): Promise<SystemStatusResponse> {
  return api.get<SystemStatusResponse>("/system/status");
}

export async function getSystemConfig(): Promise<Record<string, string>> {
  return api.get<Record<string, string>>("/admin/system-config");
}

export async function updateSystemConfig(
  updates: Record<string, string>
): Promise<Record<string, string>> {
  return api.put<Record<string, string>>("/admin/system-config", updates);
}
