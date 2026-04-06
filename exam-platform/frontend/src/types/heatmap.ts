/**
 * types/heatmap.ts — TypeScript types for the Spec Coverage Heatmap feature.
 *
 * Mirrors the Pydantic schemas in backend/app/schemas/heatmap.py.
 */

export type CellState = "on_paper" | "in_bank" | "pre_reform" | "not_in_bank";

export interface HeatmapCell {
  spec_point_id: number;
  code: string;
  description: string;
  state: CellState;
  question_count: number;
  on_paper_count: number;
  question_ids: number[];
}

export interface HeatmapRow {
  section_code: string;
  section_title: string;
  cells: HeatmapCell[];
  covered_count: number;
  total_count: number;
}

export interface HeatmapResponse {
  board: string;
  subject: string;
  level: string;
  paper_build_id: number | null;
  rows: HeatmapRow[];
  total_spec_points: number;
  covered_on_paper: number;
  covered_in_bank: number;
  pre_reform_only: number;
  not_in_bank: number;
}

export interface CoverageStats {
  paper_build_id: number;
  total_spec_points: number;
  covered_on_paper: number;
  covered_in_bank: number;
  not_in_bank: number;
  coverage_percentage: number;
  uncovered_gap_count: number;
}
