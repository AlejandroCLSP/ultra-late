"""
app/services/export/coverage_report.py — Spec coverage report export.

Generates an HTML report (optionally printable to PDF by the browser) showing
the spec coverage grid for a given paper build.

The report can be included as a supplementary page alongside the main paper
PDF, or exported independently.

Public API:
  export_coverage_report(paper_build_id, db, board, subject, level)
      -> str  (HTML string)

  export_coverage_report_pdf(paper_build_id, db, board, subject, level)
      -> bytes  (PDF bytes via weasyprint/pdfkit, or None if unavailable)

The HTML report includes:
  - Paper title, board, subject, level
  - Summary statistics (covered / total / gaps)
  - Section-by-section coverage table with cell state colouring
  - Gap list (spec points with no questions)
  - Timestamp
"""

from __future__ import annotations

import html
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.schemas.heatmap import CellState, HeatmapCell, HeatmapResponse, HeatmapRow
from app.services.heatmap_service import get_paper_coverage_heatmap

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CSS for the HTML report
# ---------------------------------------------------------------------------

_REPORT_CSS = """
<style>
  body { font-family: Arial, sans-serif; font-size: 11px; color: #222; margin: 24px; }
  h1 { font-size: 16px; margin-bottom: 4px; }
  .meta { color: #666; font-size: 10px; margin-bottom: 16px; }
  .stats { display: flex; gap: 16px; margin-bottom: 20px; }
  .stat-card { border: 1px solid #ddd; border-radius: 6px; padding: 8px 12px; min-width: 80px; }
  .stat-value { font-size: 18px; font-weight: bold; }
  .stat-label { font-size: 9px; color: #666; margin-top: 2px; }
  .stat-green { color: #16a34a; }
  .stat-red { color: #dc2626; }
  .stat-amber { color: #d97706; }
  .stat-indigo { color: #4f46e5; }
  .section-table { width: 100%; border-collapse: collapse; margin-bottom: 24px; }
  .section-table th { background: #f3f4f6; padding: 6px 8px; text-align: left; font-size: 10px; font-weight: 600; border-bottom: 2px solid #e5e7eb; }
  .section-table td { padding: 4px 8px; border-bottom: 1px solid #f3f4f6; font-size: 10px; vertical-align: top; }
  .cell-grid { display: flex; flex-wrap: wrap; gap: 2px; }
  .cell { width: 14px; height: 14px; border-radius: 2px; display: inline-block; }
  .cell-on-paper { background: #16a34a; }
  .cell-in-bank { background: #bbf7d0; border: 1px solid #86efac; }
  .cell-pre-reform { background: #fcd34d; border: 1px solid #fbbf24; }
  .cell-not-in-bank { background: #f3f4f6; border: 1px solid #e5e7eb; }
  .progress-bar-outer { width: 120px; height: 8px; background: #f3f4f6; border-radius: 4px; overflow: hidden; display: inline-block; vertical-align: middle; }
  .progress-bar-inner { height: 100%; background: #16a34a; border-radius: 4px; }
  .gap-table { width: 100%; border-collapse: collapse; }
  .gap-table th { background: #fff1f2; padding: 5px 8px; text-align: left; font-size: 10px; font-weight: 600; }
  .gap-table td { padding: 3px 8px; border-bottom: 1px solid #fff1f2; font-size: 10px; }
  .badge-red { background: #fee2e2; color: #dc2626; padding: 1px 6px; border-radius: 10px; font-size: 9px; }
  .badge-amber { background: #fef3c7; color: #d97706; padding: 1px 6px; border-radius: 10px; font-size: 9px; }
  .legend { display: flex; gap: 12px; margin-bottom: 12px; }
  .legend-item { display: flex; align-items: center; gap: 4px; font-size: 9px; }
  .legend-swatch { width: 12px; height: 12px; border-radius: 2px; }
  @media print { body { margin: 10mm; } }
</style>
"""

# ---------------------------------------------------------------------------
# HTML generation helpers
# ---------------------------------------------------------------------------

def _cell_class(state: str) -> str:
    mapping = {
        CellState.ON_PAPER: "cell-on-paper",
        CellState.IN_BANK: "cell-in-bank",
        CellState.PRE_REFORM: "cell-pre-reform",
        CellState.NOT_IN_BANK: "cell-not-in-bank",
    }
    return mapping.get(state, "cell-not-in-bank")  # type: ignore[arg-type]


def _section_html(row: HeatmapRow) -> str:
    total = row.total_count
    covered = row.covered_count
    pct = int((covered / total * 100)) if total > 0 else 0

    cells_html = "".join(
        f'<span class="cell {_cell_class(cell.state)}" title="{html.escape(cell.code)}: {html.escape(cell.description)}"></span>'
        for cell in row.cells
    )

    return f"""
    <tr>
      <td style="width:100px;white-space:nowrap">
        <strong class="font-mono">{html.escape(row.section_code)}</strong><br>
        <span style="color:#555">{html.escape(row.section_title)}</span>
      </td>
      <td>
        <div class="cell-grid">{cells_html}</div>
      </td>
      <td style="white-space:nowrap;text-align:right">
        <div class="progress-bar-outer">
          <div class="progress-bar-inner" style="width:{pct}%"></div>
        </div>
        <span style="margin-left:4px">{covered}/{total} ({pct}%)</span>
      </td>
    </tr>
    """


def _gaps_html(heatmap: HeatmapResponse) -> str:
    gaps = [
        cell
        for row in heatmap.rows
        for cell in row.cells
        if cell.state in (CellState.NOT_IN_BANK, CellState.PRE_REFORM)
    ]

    if not gaps:
        return '<p style="color:#16a34a">No gaps — all spec points have questions in the bank.</p>'

    rows_html = "".join(
        f"""<tr>
          <td class="font-mono">{html.escape(cell.code)}</td>
          <td>{html.escape(cell.description)}</td>
          <td>
            {"<span class='badge-amber'>Pre-reform only</span>" if cell.state == CellState.PRE_REFORM
             else "<span class='badge-red'>No questions</span>"}
          </td>
        </tr>"""
        for cell in gaps
    )

    return f"""
    <p style="color:#dc2626;margin-bottom:6px"><strong>{len(gaps)}</strong> spec point(s) with no current questions in the bank:</p>
    <table class="gap-table">
      <thead><tr><th>Code</th><th>Description</th><th>Status</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    """


def _build_html_report(
    heatmap: HeatmapResponse,
    paper_title: str,
    generated_at: datetime,
) -> str:
    """Generate the full HTML coverage report string."""
    total = heatmap.total_spec_points
    in_bank = heatmap.covered_in_bank + heatmap.covered_on_paper
    gaps = heatmap.not_in_bank
    pct = int((in_bank / total * 100)) if total > 0 else 0
    paper_label = (
        f"Paper #{heatmap.paper_build_id}: {html.escape(paper_title)}"
        if heatmap.paper_build_id
        else "Bank-wide"
    )

    sections_html = "".join(_section_html(row) for row in heatmap.rows)
    gaps_section = _gaps_html(heatmap)
    ts = generated_at.strftime("%d %B %Y %H:%M UTC")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Coverage Report — {html.escape(heatmap.subject)} {html.escape(heatmap.board)}</title>
  {_REPORT_CSS}
</head>
<body>
  <h1>Spec Coverage Report</h1>
  <div class="meta">
    {paper_label} &mdash; {html.escape(heatmap.board)} {html.escape(heatmap.subject)} {html.escape(heatmap.level.replace("_", "-"))}
    &nbsp;&bull;&nbsp; Generated: {ts}
  </div>

  <!-- Summary stats -->
  <div class="stats">
    <div class="stat-card">
      <div class="stat-value">{total}</div>
      <div class="stat-label">Total spec points</div>
    </div>
    <div class="stat-card">
      <div class="stat-value stat-green">{in_bank}</div>
      <div class="stat-label">Have questions</div>
    </div>
    <div class="stat-card">
      <div class="stat-value stat-indigo">{pct}%</div>
      <div class="stat-label">Coverage</div>
    </div>
    <div class="stat-card">
      <div class="stat-value stat-red">{gaps}</div>
      <div class="stat-label">Gaps</div>
    </div>
    {f'<div class="stat-card"><div class="stat-value stat-green">{heatmap.covered_on_paper}</div><div class="stat-label">On this paper</div></div>' if heatmap.paper_build_id else ""}
  </div>

  <!-- Legend -->
  <div class="legend">
    <div class="legend-item"><div class="legend-swatch cell-on-paper"></div><span>On paper</span></div>
    <div class="legend-item"><div class="legend-swatch cell-in-bank"></div><span>In bank</span></div>
    <div class="legend-item"><div class="legend-swatch cell-pre-reform"></div><span>Pre-reform only</span></div>
    <div class="legend-item"><div class="legend-swatch cell-not-in-bank"></div><span>Not in bank</span></div>
  </div>

  <!-- Section coverage table -->
  <h2 style="font-size:13px;margin-bottom:8px">Coverage by section</h2>
  <table class="section-table">
    <thead>
      <tr>
        <th>Section</th>
        <th>Spec points</th>
        <th style="text-align:right">Coverage</th>
      </tr>
    </thead>
    <tbody>{sections_html}</tbody>
  </table>

  <!-- Gaps -->
  <h2 style="font-size:13px;margin-bottom:8px">Gaps (no questions in bank)</h2>
  {gaps_section}

</body>
</html>"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def export_coverage_report(
    paper_build_id: int,
    db: Session,
    board: str,
    subject: str,
    level: str,
    paper_title: str = "",
) -> str:
    """Generate an HTML coverage report for the given paper.

    Args:
        paper_build_id: PaperBuild.id.
        db: Database session.
        board: ExamBoard string, e.g. "AQA".
        subject: Subject name, e.g. "Economics".
        level: QualificationLevel string, e.g. "A_Level".
        paper_title: Optional paper title for display in the report.

    Returns:
        HTML string containing the full coverage report.
    """
    heatmap = get_paper_coverage_heatmap(
        db=db,
        paper_build_id=paper_build_id,
        board=board,
        subject=subject,
        level=level,
    )
    now = datetime.now(timezone.utc)
    report_html = _build_html_report(heatmap, paper_title=paper_title, generated_at=now)

    logger.info(
        "Generated coverage report: paper_id=%d board=%s subject=%s level=%s "
        "total=%d gaps=%d",
        paper_build_id, board, subject, level,
        heatmap.total_spec_points, heatmap.not_in_bank,
    )
    return report_html


def export_bank_coverage_report(
    db: Session,
    board: str,
    subject: str,
    level: str,
) -> str:
    """Generate a bank-wide HTML coverage report (no paper context).

    Args:
        db: Database session.
        board: ExamBoard string.
        subject: Subject name.
        level: QualificationLevel string.

    Returns:
        HTML string containing the full bank-wide coverage report.
    """
    from app.services.heatmap_service import get_bank_coverage_heatmap
    heatmap = get_bank_coverage_heatmap(db=db, board=board, subject=subject, level=level)
    now = datetime.now(timezone.utc)
    return _build_html_report(heatmap, paper_title="Bank-wide", generated_at=now)
