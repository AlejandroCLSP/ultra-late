/**
 * types/question.ts — TypeScript interfaces for Question data.
 *
 * Matches app/schemas/question.py Pydantic schemas.
 */

import type {
  ExamBoard,
  MarkSchemeStatus,
  QualificationLevel,
  QuestionType,
  ReviewStatus,
  Session,
  Tier,
} from "./enums";

export interface MCQOption {
  label: string;
  text: string;
}

export interface QuestionListItem {
  id: number;
  question_number: string | null;
  question_type: QuestionType | null;
  marks: number | null;
  exam_board: ExamBoard | null;
  subject: string | null;
  year: number | null;
  session: Session | null;
  tier: Tier | null;
  component: string | null;
  qualification_level: QualificationLevel | null;
  is_pre_reform: boolean;
  topic_tags: string[];
  spec_point_ids: number[];
  extraction_confidence: number | null;
  review_status: ReviewStatus;
  is_flagged_for_review: boolean;
  mark_scheme_status: MarkSchemeStatus;
  has_diagram: boolean;
  has_equation: boolean;
  has_mark_scheme: boolean;
  thumbnail_url: string | null;
  question_stem: string | null;
  is_favourite: boolean;
  /** Phase 12 — usage tracking */
  usage_count: number;
  last_used_at: string | null;
}

export interface QuestionDetail extends QuestionListItem {
  question_stem: string | null;
  mcq_options: MCQOption[];
  tables: Record<string, unknown>[];
  mark_scheme_content: Record<string, unknown> | null;
  extraction_rule_version: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface QuestionFilterParams {
  board?: string;
  subject?: string;
  qualification_level?: string;
  year?: number;
  session?: string;
  tier?: string;
  topic?: string;
  spec_point_id?: number;
  question_type?: string;
  marks_min?: number;
  marks_max?: number;
  has_diagram?: boolean;
  has_equation?: boolean;
  has_mark_scheme?: boolean;
  q?: string;
  page?: number;
  page_size?: number;
  /** Phase 12 — exclude questions used by current user in last N months */
  not_used_months?: number;
  /** Phase 12 — student context filter */
  student_id?: number;
  not_used_with_student_months?: number;
}

export interface FavouriteToggleResponse {
  is_favourite: boolean;
  favourite_question_ids: number[];
  favourite_resource_ids: number[];
}
