"""
models/__init__.py — Domain enum definitions.

All enums used across the exam-platform data models are defined here so they
can be imported from a single location:

    from app.models import ExamBoard, QualificationLevel, DocumentType, ...

Adding a new enum:
  1. Define it here using Python's enum.Enum (or enum.StrEnum for string values).
  2. Add a corresponding unit test in tests/unit/test_enums.py.
"""

import enum


# ---------------------------------------------------------------------------
# Exam Board
# ---------------------------------------------------------------------------

class ExamBoard(str, enum.Enum):
    """UK and international exam boards supported by the crawler."""
    AQA = "AQA"
    OCR = "OCR"
    EDEXCEL = "EDEXCEL"
    WJEC = "WJEC"
    CCEA = "CCEA"
    CAIE = "CAIE"


# ---------------------------------------------------------------------------
# Qualification Level
# ---------------------------------------------------------------------------

class QualificationLevel(str, enum.Enum):
    """UK qualification levels."""
    GCSE = "GCSE"
    AS_LEVEL = "AS_LEVEL"
    A_LEVEL = "A_LEVEL"
    IGCSE = "IGCSE"


# ---------------------------------------------------------------------------
# Document Type
# ---------------------------------------------------------------------------

class DocumentType(str, enum.Enum):
    """Types of PDF documents collected by the crawler."""
    PAST_PAPER = "PastPaper"
    MARK_SCHEME = "MarkScheme"
    EXAMINER_REPORT = "ExaminerReport"
    SPECIMEN_PAPER = "SpecimenPaper"
    GRADE_BOUNDARIES = "GradeBoundaries"
    REFERENCE_SUPPLEMENT = "ReferenceSupplement"


# ---------------------------------------------------------------------------
# Question Type
# ---------------------------------------------------------------------------

class QuestionType(str, enum.Enum):
    """Classification of individual exam question types."""
    MCQ = "MCQ"
    STRUCTURED = "Structured"
    EXTENDED_WRITING = "ExtendedWriting"
    DIAGRAM_BASED = "DiagramBased"
    CALCULATION = "Calculation"
    DATA_RESPONSE = "DataResponse"


# ---------------------------------------------------------------------------
# Tier
# ---------------------------------------------------------------------------

class Tier(str, enum.Enum):
    """Tiering levels used in GCSE papers."""
    FOUNDATION = "Foundation"
    HIGHER = "Higher"
    CORE = "Core"          # Used by some vocational/applied qualifications
    EXTENDED = "Extended"  # Used by CAIE IGCSE


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

class Session(str, enum.Enum):
    """Examination session within a year."""
    JANUARY = "January"
    MAY_JUNE = "MayJune"
    OCTOBER_NOVEMBER = "OctoberNovember"
    SPECIMEN = "Specimen"


# ---------------------------------------------------------------------------
# Availability Status
# ---------------------------------------------------------------------------

class AvailabilityStatus(str, enum.Enum):
    """Availability of a resource at its source URL."""
    AVAILABLE = "Available"
    LOGIN_REQUIRED = "LoginRequired"
    UNAVAILABLE = "Unavailable"
    MOVED = "Moved"


# ---------------------------------------------------------------------------
# Extraction Status
# ---------------------------------------------------------------------------

class ExtractionStatus(str, enum.Enum):
    """Progress of the question extraction pipeline for a resource."""
    PENDING = "Pending"
    IN_PROGRESS = "InProgress"
    COMPLETED = "Completed"
    FAILED = "Failed"
    FLAGGED_FOR_REVIEW = "FlaggedForReview"


# ---------------------------------------------------------------------------
# Region
# ---------------------------------------------------------------------------

class Region(str, enum.Enum):
    """Geographic region associated with a qualification or resource."""
    ENGLAND = "England"
    WALES = "Wales"
    NORTHERN_IRELAND = "NorthernIreland"
    INTERNATIONAL = "International"


# ---------------------------------------------------------------------------
# Segment (public vs private storage)
# ---------------------------------------------------------------------------

class Segment(str, enum.Enum):
    """Whether a resource is publicly available or requires login."""
    PUBLIC = "Public"
    PRIVATE = "Private"


# ---------------------------------------------------------------------------
# Question Group Type
# ---------------------------------------------------------------------------

class GroupType(str, enum.Enum):
    """How questions within a group relate to each other."""
    MULTI_PART = "MultiPart"          # Numbered sub-parts: (a), (b), (c)
    SHARED_STIMULUS = "SharedStimulus"  # Multiple questions sharing one stimulus


# ---------------------------------------------------------------------------
# Examiner Insight Type
# ---------------------------------------------------------------------------

class InsightType(str, enum.Enum):
    """Category of insight extracted from an examiner report."""
    COMMON_ERROR = "CommonError"
    MISCONCEPTION = "Misconception"
    EXAMINER_ADVICE = "ExaminerAdvice"
    HIGH_PERFORMANCE = "HighPerformance"
    OTHER = "Other"


# ---------------------------------------------------------------------------
# Admin Review Status
# ---------------------------------------------------------------------------

class ReviewStatus(str, enum.Enum):
    """Manual review status for questions or metadata flagged for attention."""
    PENDING_REVIEW = "PendingReview"
    ADMIN_APPROVED = "AdminApproved"
    ADMIN_REJECTED = "AdminRejected"


# ---------------------------------------------------------------------------
# Paper Status
# ---------------------------------------------------------------------------

class PaperStatus(str, enum.Enum):
    """Lifecycle status of a custom exam paper build."""
    DRAFT = "Draft"
    FINAL = "Final"
    ARCHIVED = "Archived"


# ---------------------------------------------------------------------------
# Specification Version
# ---------------------------------------------------------------------------

class SpecVersion(str, enum.Enum):
    """Which version of the curriculum specification a resource belongs to."""
    PRE_REFORM_2017 = "PreReform2017"
    POST_REFORM_2017 = "PostReform2017"
    CURRENT = "Current"


# ---------------------------------------------------------------------------
# Mark Scheme Pairing Status
# ---------------------------------------------------------------------------

class MarkSchemeStatus(str, enum.Enum):
    """Status of pairing a question paper with its mark scheme."""
    PAIRED = "Paired"
    NO_PAIR_FOUND = "NoPairFound"
    PAIRING_FAILED = "PairingFailed"


# ---------------------------------------------------------------------------
# Image Type
# ---------------------------------------------------------------------------

class ImageType(str, enum.Enum):
    """Classification of images embedded within exam questions."""
    LINE_GRAPH = "LineGraph"
    BAR_CHART = "BarChart"
    PIE_CHART = "PieChart"
    SCATTER_PLOT = "ScatterPlot"
    GEOGRAPHIC_MAP = "GeographicMap"
    BIOLOGICAL_DIAGRAM = "BiologicalDiagram"
    CIRCUIT_DIAGRAM = "CircuitDiagram"
    GEOMETRIC_FIGURE = "GeometricFigure"
    DATA_TABLE_IMAGE = "DataTableImage"
    SOURCE_DOCUMENT = "SourceDocument"
    PHOTOGRAPH = "Photograph"
    OTHER = "Other"


# ---------------------------------------------------------------------------
# Equation Format
# ---------------------------------------------------------------------------

class EquationFormat(str, enum.Enum):
    """How a mathematical equation is stored after extraction."""
    LATEX = "LaTeX"
    MATH_ML = "MathML"
    FALLBACK_IMAGE = "FallbackImage"  # LaTeX extraction failed; raw image stored


# ---------------------------------------------------------------------------
# Equation Display Type
# ---------------------------------------------------------------------------

class EquationDisplayType(str, enum.Enum):
    """Whether an equation appears inline with text or as a display block."""
    INLINE = "Inline"
    DISPLAY = "Display"


# ---------------------------------------------------------------------------
# User Role
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    """Platform user roles with escalating permission levels."""
    STUDENT = "Student"
    TEACHER = "Teacher"
    ELEVATED_TEACHER = "ElevatedTeacher"  # Can access private/login-gated materials
    ADMINISTRATOR = "Administrator"
