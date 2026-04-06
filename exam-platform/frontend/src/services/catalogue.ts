/**
 * services/catalogue.ts — Catalogue search and resource detail API service.
 */

import { api } from "./api";
import type {
  CatalogueFilterParams,
  CatalogueSearchResponse,
  ResourceDetailResponse,
} from "../types/resource";

function buildQueryString(params: Record<string, unknown>): string {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
    }
  }
  return parts.length > 0 ? `?${parts.join("&")}` : "";
}

export interface ResourceCopyItem {
  id: number;
  title: string;
  exam_board: string;
  subject: string;
  year: number | null;
  session: string | null;
  document_type: string;
  source_url: string;
}

export const catalogueService = {
  search: (params: CatalogueFilterParams = {}): Promise<CatalogueSearchResponse> => {
    const qs = buildQueryString(params as Record<string, unknown>);
    return api.get<CatalogueSearchResponse>(`/catalogue/search${qs}`);
  },

  getResource: (id: number): Promise<ResourceDetailResponse> =>
    api.get<ResourceDetailResponse>(`/catalogue/${id}`),

  getCopies: (id: number): Promise<ResourceCopyItem[]> =>
    api.get<ResourceCopyItem[]>(`/catalogue/${id}/copies`),
};
