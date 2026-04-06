/**
 * types/paper_build.ts — TypeScript interfaces for the paper builder.
 *
 * Mirrors the Pydantic schemas in backend/app/schemas/paper_build.py.
 */

// ---------------------------------------------------------------------------
// Section types
// ---------------------------------------------------------------------------

export interface PaperQuestionResponse {
  id: number;
  paper_section_id: number;
  question_id: number;
  order_index: number;
  answer_space_override?: Record<string, unknown> | null;
  tier_assignment?: string | null;
  custom_marks?: number | null;
  // Enriched fields from Question table
  question_text?: string | null;
  question_type?: string | null;
  marks?: number | null;
  exam_board?: string | null;
  subject?: string | null;
}

export interface PaperSectionResponse {
  id: number;
  paper_build_id: number;
  title: string;
  instructions?: string | null;
  question_type_descriptor?: string | null;
  order_index: number;
  marks: number;
  questions: PaperQuestionResponse[];
}

// ---------------------------------------------------------------------------
// Paper types
// ---------------------------------------------------------------------------

export interface PaperBuildResponse {
  id: number;
  title: string;
  subject?: string | null;
  board_attribution?: string | null;
  qualification_level?: string | null;
  tier?: string | null;
  tiered_mode: boolean;
  date?: string | null;
  duration_minutes?: number | null;
  instructions?: string | null;
  total_marks: number;
  status: string;
  watermark_text?: string | null;
  cover_page_config?: Record<string, unknown> | null;
  reference_supplement_id?: number | null;
  created_by?: number | null;
  current_version_id?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
  sections: PaperSectionResponse[];
}

export interface PaperBuildList {
  id: number;
  title: string;
  subject?: string | null;
  board_attribution?: string | null;
  qualification_level?: string | null;
  total_marks: number;
  status: string;
  created_by?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
}

// ---------------------------------------------------------------------------
// Request types
// ---------------------------------------------------------------------------

export interface PaperBuildCreate {
  title: string;
  subject?: string;
  board_attribution?: string;
  qualification_level?: string;
  tier?: string;
  tiered_mode?: boolean;
  date?: string;
  duration_minutes?: number;
  instructions?: string;
  watermark_text?: string;
  cover_page_config?: Record<string, unknown>;
  reference_supplement_id?: number;
}

export interface PaperBuildUpdate {
  title?: string;
  subject?: string;
  board_attribution?: string;
  qualification_level?: string;
  tier?: string;
  tiered_mode?: boolean;
  date?: string;
  duration_minutes?: number;
  instructions?: string;
  watermark_text?: string;
  cover_page_config?: Record<string, unknown>;
  status?: string;
}

export interface PaperSectionCreate {
  title?: string;
  instructions?: string;
  question_type_descriptor?: string;
  order_index?: number;
}

export interface PaperSectionUpdate {
  title?: string;
  instructions?: string;
  question_type_descriptor?: string;
  order_index?: number;
}

export interface PaperQuestionAdd {
  question_id: number;
  order_index?: number;
  answer_space_override?: Record<string, unknown>;
  tier_assignment?: string;
  custom_marks?: number;
}

export interface ReorderRequest {
  ordered_ids: number[];
}

// ---------------------------------------------------------------------------
// Smart Suggest types
// ---------------------------------------------------------------------------

export interface SmartSuggestItem {
  question_id: number;
  reason: string;
  spec_point_code?: string | null;
  marks?: number | null;
  question_type?: string | null;
}

export interface SmartSuggestResponse {
  suggestions: SmartSuggestItem[];
  total_suggestions: number;
}

// ---------------------------------------------------------------------------
// Duplicate warning types
// ---------------------------------------------------------------------------

export interface DuplicateWarning {
  is_duplicate: boolean;
  similarity_score: number;
  duplicate_type: string;
  existing_question_id?: number | null;
  message: string;
}

// ---------------------------------------------------------------------------
// Version types
// ---------------------------------------------------------------------------

export interface PaperVersionResponse {
  id: number;
  paper_build_id: number;
  version_number: number;
  version_label?: string | null;
  created_by?: number | null;
  created_at?: string | null;
  snapshot?: unknown | null;
}

// ---------------------------------------------------------------------------
// Answer space types (mirrors constants/answer_space.py)
// ---------------------------------------------------------------------------

export type AnswerSpaceType =
  | 'ruled_lines'
  | 'boxed_grid'
  | 'half_page'
  | 'full_page'
  | 'none';

export interface AnswerSpaceConfig {
  type: AnswerSpaceType;
  lines?: number;
}

// ---------------------------------------------------------------------------
// QA Report types (Phase 10)
// ---------------------------------------------------------------------------

export type QACheckStatus = 'pass' | 'warn' | 'fail';
export type QACheckSeverity = 'blocking' | 'warning';

export interface QACheckResult {
  name: string;
  status: QACheckStatus;
  severity: QACheckSeverity;
  message: string;
}

export interface QAReport {
  paper_id: number;
  export_blocked: boolean;
  has_warnings: boolean;
  pass_count: number;
  warn_count: number;
  fail_count: number;
  checks: QACheckResult[];
}

// ---------------------------------------------------------------------------
// Version History types (Phase 10)
// ---------------------------------------------------------------------------

export interface PaperVersionListItem {
  id: number;
  paper_build_id: number;
  version_number: number;
  version_label?: string | null;
  trigger?: string | null;   // "auto" | "manual" | "export" | "final" | "restore_checkpoint"
  question_count?: number | null;
  total_marks?: number | null;
  created_by?: number | null;
  created_at?: string | null;
}

export interface VersionDiffItem {
  question_id: number;
  change_type: 'added' | 'removed' | 'reordered';
  from_position?: number | null;
  to_position?: number | null;
}

export interface VersionDiff {
  version_a_id: number;
  version_b_id: number;
  added: VersionDiffItem[];
  removed: VersionDiffItem[];
  reordered: VersionDiffItem[];
  metadata_changes: Record<string, { from: unknown; to: unknown }>;
}

// ---------------------------------------------------------------------------
// Batch Generation types (Phase 10)
// ---------------------------------------------------------------------------

export interface BatchVariantRequest {
  num_variants: number;         // 1–10
  randomise_scope?: string;     // "within_sections" | "across_paper"
  seed?: number | null;
}

export interface BatchDifferentRequest {
  num_papers: number;           // 1–5
  marks_per_paper: number;
  board?: string | null;
  subject?: string | null;
  topic?: string | null;
  qualification_level?: string | null;
}

export interface BatchStatus {
  task_id: string;
  status: 'pending' | 'running' | 'complete' | 'failed';
  progress: number;             // 0–100
  papers_generated: number;
  total_requested: number;
  paper_ids: number[];
  error?: string | null;
}
