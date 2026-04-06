/**
 * types/resource.ts — TypeScript interfaces for Resource and ResourceGroup.
 *
 * Matches app/schemas/resource.py Pydantic schemas.
 */

import type {
  AvailabilityStatus,
  DocumentType,
  ExamBoard,
  ExtractionStatus,
  QualificationLevel,
  Session,
  Tier,
} from "./enums";

export interface Resource {
  id: number;
  title: string | null;
  original_filename: string | null;
  exam_board: ExamBoard | null;
  subject: string | null;
  subject_code: string | null;
  qualification_level: QualificationLevel | null;
  year: number | null;
  session: Session | null;
  tier: Tier | null;
  component: string | null;
  document_type: DocumentType | null;
  source_url: string | null;
  alternate_urls: string[];
  local_path: string | null;
  segment: string | null;
  file_hash: string | null;
  file_size_bytes: number | null;
  availability_status: AvailabilityStatus | null;
  metadata_confidence: number | null;
  extraction_status: ExtractionStatus | null;
  is_pre_reform: boolean;
  first_discovered: string | null;
  last_verified: string | null;
  resource_group_id: number | null;
}

export interface ResourceListItem {
  id: number;
  title: string | null;
  exam_board: ExamBoard | null;
  subject: string | null;
  subject_code: string | null;
  qualification_level: QualificationLevel | null;
  year: number | null;
  session: Session | null;
  tier: Tier | null;
  document_type: DocumentType | null;
  availability_status: AvailabilityStatus | null;
  metadata_confidence: number | null;
  extraction_status: ExtractionStatus | null;
  local_path: string | null;
  resource_group_id: number | null;
}

export interface ResourceDetailResponse extends Resource {
  related_resources: ResourceListItem[];
  download_url: string | null;
}

export interface ResourceGroup {
  id: number;
  board: string;
  subject: string;
  year: number;
  component: string | null;
  resources: ResourceListItem[];
}

export interface CatalogueSearchResponse {
  results: ResourceListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface CatalogueFilterParams {
  board?: string;
  subject?: string;
  qualification_level?: string;
  year?: number;
  session?: string;
  tier?: string;
  component?: string;
  document_type?: string;
  q?: string;
  page?: number;
  page_size?: number;
}
