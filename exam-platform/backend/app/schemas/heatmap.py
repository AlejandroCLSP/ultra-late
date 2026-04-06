"""
schemas/heatmap.py — Pydantic schemas for spec coverage heatmap API responses.

The heatmap represents spec point coverage across a 2D grid:
  - Rows  = top-level spec sections (e.g. "4 — Markets and Market Failure")
  - Cols  = sub-topics within each section (e.g. "4.1 Demand")
  - Cells = individual spec points with a coverage state

Cell states:
  "on_paper"     — covered by the current paper being built (dark green)
  "in_bank"      — in the question bank but not on the current paper (light green)
  "pre_reform"   — only pre-reform questions available (amber)
  "not_in_bank"  — no questions at all (red/grey)
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Cell state enum
# ---------------------------------------------------------------------------

class CellState(str, Enum):
    """Coverage state for a single spec point cell."""
    ON_PAPER = "on_paper"       # dark green  — on current paper
    IN_BANK = "in_bank"         # light green — in bank, not on paper
    PRE_REFORM = "pre_reform"   # amber       — only pre-reform questions
    NOT_IN_BANK = "not_in_bank" # red/grey    — no questions at all


# ---------------------------------------------------------------------------
# Individual cell
# ---------------------------------------------------------------------------

class HeatmapCell(BaseModel):
    """A single spec point cell in the heatmap grid."""
    spec_point_id: int = Field(description="SpecificationPoint.id")
    code: str = Field(description="Spec point code, e.g. '4.1.1'")
    description: str = Field(description="Full description of the spec point")
    state: CellState = Field(description="Coverage state of this cell")
    question_count: int = Field(
        default=0,
        ge=0,
        description="Number of questions in the bank covering this spec point",
    )
    on_paper_count: int = Field(
        default=0,
        ge=0,
        description="Number of questions on the current paper covering this spec point",
    )
    question_ids: list[int] = Field(
        default_factory=list,
        description="IDs of questions in the bank covering this spec point",
    )

    model_config = {"use_enum_values": True}


# ---------------------------------------------------------------------------
# Row (top-level section + its sub-points)
# ---------------------------------------------------------------------------

class HeatmapRow(BaseModel):
    """A top-level spec section row, containing all its spec point cells."""
    section_code: str = Field(
        description="Top-level section code, e.g. '4' or '3.1'",
    )
    section_title: str = Field(
        description="Human-readable section title",
    )
    cells: list[HeatmapCell] = Field(
        default_factory=list,
        description="Spec point cells within this section",
    )
    covered_count: int = Field(
        default=0,
        ge=0,
        description="Number of cells that are on_paper or in_bank",
    )
    total_count: int = Field(
        default=0,
        ge=0,
        description="Total number of spec points in this section",
    )


# ---------------------------------------------------------------------------
# Full heatmap response
# ---------------------------------------------------------------------------

class HeatmapResponse(BaseModel):
    """Full heatmap grid for a given board/subject/level combination."""
    board: str = Field(description="ExamBoard value, e.g. 'AQA'")
    subject: str = Field(description="Subject name, e.g. 'Economics'")
    level: str = Field(description="QualificationLevel value, e.g. 'A_Level'")
    paper_build_id: Optional[int] = Field(
        default=None,
        description="PaperBuild.id if this is paper-specific; None for bank-wide view",
    )
    rows: list[HeatmapRow] = Field(
        default_factory=list,
        description="Grid rows, one per top-level spec section",
    )
    total_spec_points: int = Field(
        default=0,
        ge=0,
        description="Total number of active spec points for this board/subject/level",
    )
    covered_on_paper: int = Field(
        default=0,
        ge=0,
        description="Spec points covered by the current paper",
    )
    covered_in_bank: int = Field(
        default=0,
        ge=0,
        description="Spec points in the bank (not on paper)",
    )
    pre_reform_only: int = Field(
        default=0,
        ge=0,
        description="Spec points with only pre-reform questions",
    )
    not_in_bank: int = Field(
        default=0,
        ge=0,
        description="Spec points with no questions",
    )


# ---------------------------------------------------------------------------
# Summary coverage stats (lightweight — used in compact heatmap panel)
# ---------------------------------------------------------------------------

class CoverageStats(BaseModel):
    """Lightweight coverage summary — used by compact heatmap in builder right panel."""
    paper_build_id: int = Field(description="PaperBuild.id")
    total_spec_points: int = Field(default=0, ge=0)
    covered_on_paper: int = Field(default=0, ge=0)
    covered_in_bank: int = Field(default=0, ge=0)
    not_in_bank: int = Field(default=0, ge=0)
    coverage_percentage: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Percentage of spec points on the current paper (0–100)",
    )
    uncovered_gap_count: int = Field(
        default=0,
        ge=0,
        description="Spec points with no questions in bank at all (gap count)",
    )
