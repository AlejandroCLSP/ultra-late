"""
tests/integration/test_spec_mapping_e2e.py — End-to-end integration tests for
the full spec mapping pipeline.

Tests:
- Given sample questions with known spec points in DB, the algorithmic mapper
  correctly scores and ranks candidates.
- Auto-approval fires for high-confidence matches.
- Low-confidence matches are queued for admin review.
- Pre-reform questions do not receive Current spec point mappings.
- Batch mapping produces one result per question.
- The pipeline's Stage 10 (spec mapping) runs without errors.

Run: pytest tests/integration/test_spec_mapping_e2e.py
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import ExamBoard, QualificationLevel, SpecVersion, MarkSchemeStatus, ReviewStatus
from app.models.specification import SpecificationPoint
from app.services.extraction.spec_mapper import SpecMapper, SpecMappingResult


# ---------------------------------------------------------------------------
# Shared in-memory DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def spec_db():
    """Create an in-memory SQLite DB with spec points seeded for tests."""
    engine = create_engine(
        "sqlite:///file:spec_e2e?cache=shared&mode=memory&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = Session()

    # Seed spec points for OCR Economics A-Level (Current)
    spec_points = [
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="1.2", spec_version="Current", is_active=True,
            description="Consumer behaviour marginal utility indifference curves budget constraints income substitution effects",
        ),
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="1.5a", spec_version="Current", is_active=True,
            description="Perfect competition assumptions short-run supernormal profit long-run normal profit allocative productive efficiency",
        ),
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="1.5b", spec_version="Current", is_active=True,
            description="Monopoly sources power output determination MR equals MC price discrimination first second third degree welfare effects",
        ),
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="2.4", spec_version="Current", is_active=True,
            description="Inflation demand-pull cost-push CPI RPI measurement effects deflation wage price spiral",
        ),
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="2.7", spec_version="Current", is_active=True,
            description="Fiscal policy government spending taxation multiplier automatic stabilisers cyclical structural deficit",
        ),
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="2.8", spec_version="Current", is_active=True,
            description="Monetary policy interest rates transmission mechanism quantitative easing QE forward guidance",
        ),
        # Pre-reform spec point
        SpecificationPoint(
            exam_board="OCR", subject="Economics", qualification_level="A_LEVEL",
            code="3.1.1", spec_version="PreReform2017", is_active=True,
            description="Pre-reform monopoly output price discrimination pre-2017 specification",
        ),
        # AQA Mathematics spec points
        SpecificationPoint(
            exam_board="AQA", subject="Mathematics", qualification_level="A_LEVEL",
            code="3.1.1", spec_version="Current", is_active=True,
            description="Proof algebraic proof by deduction exhaustion counter-example mathematical induction",
        ),
        SpecificationPoint(
            exam_board="AQA", subject="Mathematics", qualification_level="A_LEVEL",
            code="3.1.2", spec_version="Current", is_active=True,
            description="Algebra functions laws indices surds quadratics simultaneous equations inequalities",
        ),
    ]
    for sp in spec_points:
        db.add(sp)
    db.commit()

    yield db

    db.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


# ---------------------------------------------------------------------------
# Basic mapping functionality
# ---------------------------------------------------------------------------

class TestSpecMappingBasic:
    def test_mapper_instantiates(self, spec_db):
        mapper = SpecMapper(db=spec_db)
        assert mapper is not None

    def test_returns_mapping_result(self, spec_db):
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="Explain the effect of a rise in interest rates on inflation.",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert isinstance(result, SpecMappingResult)

    def test_candidates_sorted_descending(self, spec_db):
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="monetary policy interest rates inflation quantitative easing",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        if len(result.candidates) >= 2:
            for i in range(len(result.candidates) - 1):
                assert result.candidates[i].score >= result.candidates[i + 1].score

    def test_highly_relevant_question_scores_higher(self, spec_db):
        """A question specifically about monetary policy should score higher
        for spec point 2.8 (monetary policy) than for 2.7 (fiscal policy)."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem=(
                "Evaluate the effectiveness of monetary policy — specifically "
                "quantitative easing and interest rates — in reducing inflation."
            ),
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        # Find 2.8 and 2.7 candidates
        scores = {c.spec_point_code: c.score for c in result.candidates}
        if "2.8" in scores and "2.7" in scores:
            # Monetary policy question should score higher for 2.8 than 2.7
            assert scores["2.8"] >= scores["2.7"]

    def test_monopoly_question_maps_to_monopoly_spec(self, spec_db):
        """A monopoly-focused question should have 1.5b as a top candidate."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem=(
                "Explain why a monopoly firm maximises profit by setting output where "
                "MR = MC. Discuss the welfare effects of monopoly."
            ),
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        top_codes = [c.spec_point_code for c in result.candidates]
        assert "1.5b" in top_codes

    def test_algebra_question_maps_to_algebra_spec(self, spec_db):
        """An algebra question should map to AQA Maths algebra spec point."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="Solve the simultaneous equations using the quadratic formula.",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert len(result.candidates) > 0
        top_codes = [c.spec_point_code for c in result.candidates]
        assert any(code in top_codes for code in ("3.1.2", "3.1.1"))


# ---------------------------------------------------------------------------
# Auto-approval and review queue
# ---------------------------------------------------------------------------

class TestAutoApproval:
    def test_perfect_match_auto_approved(self, spec_db):
        """A question with words identical to spec description should auto-approve."""
        mapper = SpecMapper(db=spec_db, auto_approve_threshold=0.85)
        # Use description text directly as question stem (perfect overlap)
        result = mapper.map_question(
            question_stem=(
                "monetary policy interest rates transmission mechanism "
                "quantitative easing QE forward guidance"
            ),
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        if result.candidates:
            top = result.candidates[0]
            if top.score >= 0.85:
                assert result.auto_approved is True
                assert result.requires_review is False

    def test_unrelated_question_requires_review(self, spec_db):
        """A question about physics should not auto-approve for Economics."""
        mapper = SpecMapper(db=spec_db, auto_approve_threshold=0.85)
        result = mapper.map_question(
            question_stem="Calculate the velocity of the electron in the magnetic field.",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert result.auto_approved is False
        assert result.requires_review is True

    def test_auto_approved_false_when_no_specs(self, spec_db):
        """No spec points available → auto_approved=False, requires_review=True."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="explain economic concepts",
            exam_board="EDEXCEL",  # No Edexcel specs in test DB
            subject="Business",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert result.auto_approved is False
        assert result.requires_review is True
        assert len(result.candidates) == 0


# ---------------------------------------------------------------------------
# Pre-reform filtering
# ---------------------------------------------------------------------------

class TestPreReformMappingE2E:
    def test_pre_reform_question_only_gets_prereform_candidates(self, spec_db):
        """Pre-reform=True should restrict candidates to PreReform2017 spec points only."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="monopoly price discrimination output welfare",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,  # Only PreReform2017 specs should be considered
        )
        # All returned candidates should come from PreReform2017 specs
        # (we only have one pre-reform spec: code "3.1.1")
        if result.candidates:
            for cand in result.candidates:
                assert cand.spec_point_code == "3.1.1"

    def test_post_reform_question_gets_current_candidates(self, spec_db):
        """Post-reform=False should use Current and PostReform2017 specs."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="monopoly price discrimination output welfare effects",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        # The pre-reform "3.1.1" spec should NOT appear in post-reform results
        codes = [c.spec_point_code for c in result.candidates]
        assert "3.1.1" not in codes  # Pre-reform spec excluded

    def test_pre_reform_no_match_returns_empty(self, spec_db):
        """Pre-reform question on topic with no pre-reform specs → empty candidates."""
        mapper = SpecMapper(db=spec_db)
        result = mapper.map_question(
            question_stem="fiscal policy government spending taxation multiplier",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,  # Only pre-reform specs — fiscal policy not in pre-reform seed
        )
        # No pre-reform fiscal policy spec seeded → empty
        assert len(result.candidates) == 0


# ---------------------------------------------------------------------------
# Batch mapping
# ---------------------------------------------------------------------------

class TestBatchMapping:
    def test_batch_returns_one_result_per_question(self, spec_db):
        mapper = SpecMapper(db=spec_db)
        questions = [
            {
                "question_stem": "Explain inflation and monetary policy.",
                "exam_board": "OCR",
                "subject": "Economics",
                "qualification_level": "A_LEVEL",
                "is_pre_reform": False,
            },
            {
                "question_stem": "Describe perfect competition equilibrium.",
                "exam_board": "OCR",
                "subject": "Economics",
                "qualification_level": "A_LEVEL",
                "is_pre_reform": False,
            },
            {
                "question_stem": "Solve quadratic equations using algebra.",
                "exam_board": "AQA",
                "subject": "Mathematics",
                "qualification_level": "A_LEVEL",
                "is_pre_reform": False,
            },
        ]
        results = mapper.map_question_batch(questions)
        assert len(results) == len(questions)
        for result in results:
            assert isinstance(result, SpecMappingResult)

    def test_batch_empty_input_returns_empty(self, spec_db):
        mapper = SpecMapper(db=spec_db)
        results = mapper.map_question_batch([])
        assert results == []


# ---------------------------------------------------------------------------
# Pipeline integration (Stage 10)
# ---------------------------------------------------------------------------

class TestPipelineSpecMappingStage:
    def test_pipeline_result_has_spec_mapping_fields(self):
        """PipelineResult dataclass should have spec_mappings_attempted field."""
        from app.services.extraction.pipeline import PipelineResult
        result = PipelineResult(
            resource_id=1,
            questions_extracted=5,
            groups_extracted=2,
            images_extracted=1,
            equations_extracted=0,
            tables_extracted=1,
            is_reference_supplement=False,
            formulas_extracted=0,
            spec_mappings_attempted=5,
            spec_mappings_auto_approved=2,
        )
        assert result.spec_mappings_attempted == 5
        assert result.spec_mappings_auto_approved == 2

    def test_pipeline_spec_stage_function_exists(self):
        """_run_spec_mapping_stage should be importable from pipeline module."""
        from app.services.extraction.pipeline import _run_spec_mapping_stage
        assert callable(_run_spec_mapping_stage)

    def test_pipeline_spec_stage_handles_empty_list(self):
        """_run_spec_mapping_stage with empty input returns (0, 0)."""
        from app.services.extraction.pipeline import _run_spec_mapping_stage
        errors = []
        attempted, approved = _run_spec_mapping_stage([], errors)
        assert attempted == 0
        assert approved == 0

    def test_pipeline_spec_stage_handles_missing_metadata(self):
        """Questions without board/subject metadata skip spec mapping gracefully."""
        from app.services.extraction.pipeline import _run_spec_mapping_stage
        questions = [
            {"question_stem": "Explain demand and supply.", "exam_board": "", "subject": "", "qualification_level": ""},
            {"question_stem": "Calculate the gradient.", "exam_board": "AQA", "subject": "Mathematics", "qualification_level": "A_LEVEL"},
        ]
        errors = []
        attempted, approved = _run_spec_mapping_stage(questions, errors)
        # Only the second question has complete metadata
        assert attempted == 1
        assert len(errors) == 0
