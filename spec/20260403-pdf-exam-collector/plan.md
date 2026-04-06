# Implementation Plan: UK Exam Paper Collection and Exam Paper Builder Platform

**Feature Branch**: `feature/pdf-exam-collector`
**Spec Source**: `spec/20260403-pdf-exam-collector/spec.md`
**Plan Created**: 2026-04-03
**Last Updated**: 2026-04-03
**Status**: Ready for Review

---

## Table of Contents

1. [Plan Overview](#plan-overview)
2. [Technical Context](#technical-context)
3. [Architecture Decisions](#architecture-decisions)
4. [Project Structure](#project-structure)
5. [Data Layer Design](#data-layer-design)
6. [Phase 1 — Crawler + Ingestion Pipeline + Local Storage](#phase-1--crawler--ingestion-pipeline--local-storage)
7. [Phase 2 — Question Extraction](#phase-2--question-extraction)
8. [Phase 3 — Metadata Tagging](#phase-3--metadata-tagging)
9. [Phase 4 — Specification Mapping](#phase-4--specification-mapping)
10. [Phase 5 — Mark Scheme Pairing + Examiner Reports](#phase-5--mark-scheme-pairing--examiner-reports)
11. [Phase 6 — Question Browser + Search + Filtering](#phase-6--question-browser--search--filtering)
12. [Phase 7 — Paper Builder Core](#phase-7--paper-builder-core)
13. [Phase 8 — Preview + PDF Export Engine](#phase-8--preview--pdf-export-engine)
14. [Phase 9 — Cover Page, Watermarking, Branding](#phase-9--cover-page-watermarking-branding)
15. [Phase 10 — QA Mode, Version History, Batch Generation](#phase-10--qa-mode-version-history-batch-generation)
16. [Phase 11 — Differentiation, Large Print, Accessibility](#phase-11--differentiation-large-print-accessibility)
17. [Phase 12 — Collections, Favourites, Usage Tracking](#phase-12--collections-favourites-usage-tracking)
18. [Phase 13 — Spec Coverage Heatmap, Analytics](#phase-13--spec-coverage-heatmap-analytics)
19. [Phase 14 — Admin Interface](#phase-14--admin-interface)
20. [Testing Strategy](#testing-strategy)
21. [Risk Register and Mitigations](#risk-register-and-mitigations)
22. [Research Needs and Technical Unknowns](#research-needs-and-technical-unknowns)
23. [Complexity Tracking](#complexity-tracking)
24. [Areas Requiring Clarification](#areas-requiring-clarification)
25. [Definition of Done (Per Phase)](#definition-of-done-per-phase)
26. [Subsystem-to-Agent Design Decomposition](#subsystem-to-agent-design-decomposition)

---

## Plan Overview

This plan transforms the specification for a locally-hosted UK exam paper collection, question extraction, and custom exam paper builder platform into an actionable 14-phase implementation roadmap.

The system comprises seven primary subsystems:
1. **Crawler Subsystem** — Board-specific web crawlers that discover and download PDFs
2. **Local Disk Store** — Public and private segments with structured directory layout
3. **Question Extraction and Enrichment Pipeline** — PDF parsing, question boundary detection, equation/image extraction, mark scheme pairing, spec mapping, examiner insight extraction
4. **Question Database** — Structured per-question storage with rich metadata
5. **Catalogue and Search Interface** — Browse and filter the full paper collection
6. **Exam Paper Builder** — Three-panel UI for assembling custom papers from individual questions
7. **Admin Interface** — Crawl management, review queues, user management, storage monitoring

**Key Constraints**:
- Fully local: no cloud dependencies, no external API calls at runtime (NFR-007)
- 500 concurrent users at peak (NFR-003)
- Functionality over UI polish (NFR-008)
- WCAG 2.1 Level AA for platform UI (spec section: Accessibility)

---

## Technical Context

### Recommended Technology Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| **Backend Runtime** | Python 3.12+ | Rich PDF processing ecosystem (pdfplumber, PyMuPDF), mature web frameworks, strong AI/ML library support for spec mapping |
| **Web Framework** | FastAPI | Async-capable, high performance, OpenAPI docs auto-generated, well-suited to local deployment |
| **Database** | SQLite (initial) with migration path to PostgreSQL | Per spec assumption 7. SQLite handles the initial scale; SQLAlchemy ORM enables transparent migration |
| **Full-Text Search** | SQLite FTS5 (initial), Meilisearch or Typesense (if perf insufficient) | FTS5 is zero-dependency; upgrade path if sub-second search on 10M questions requires it |
| **Frontend Framework** | React 18 + TypeScript | Rich interactive UI required (drag-drop, live preview, three-panel layout); large component ecosystem |
| **State Management** | Zustand or Redux Toolkit | Paper builder requires complex client-side state (canvas, sections, version history) |
| **CSS / Design System** | Tailwind CSS + Headless UI | Rapid iteration, utility-first approach aligns with functionality-over-polish priority |
| **PDF Parsing** | pdfplumber + PyMuPDF (fitz) | pdfplumber for text with position data; PyMuPDF for image extraction, page rendering |
| **Equation Extraction** | LaTeX OCR (e.g., pix2tex / nougat) | Convert equation image regions to LaTeX; local-only model |
| **Equation Rendering** | KaTeX (client + server-side) | Per spec: preferred for synchronous rendering and PDF embedding |
| **PDF Generation** | Playwright (headless Chromium) | Render the same HTML/CSS used in preview to PDF; guarantees preview-export fidelity |
| **Image Classification** | Local CNN model (ResNet or EfficientNet fine-tuned) or rule-based heuristics | Classify image types (graph, diagram, map, etc.) without external API |
| **AI Spec Mapping** | Local embedding model (sentence-transformers) + semantic similarity | Match question text to SpecificationPoint descriptions; no external API calls |
| **Task Queue** | Celery + Redis (or RQ for simpler setup) | Async processing for crawl jobs, extraction pipeline, batch generation |
| **Crawler** | Scrapy or custom async (httpx + BeautifulSoup) | Pluggable board adapters, rate limiting, robots.txt support |
| **Authentication** | Session-based auth with bcrypt password hashing | Simple, local-only, no OAuth dependency |

### Runtime Requirements

- Python 3.12+
- Node.js 20 LTS (for frontend build and KaTeX server-side rendering)
- Redis (for task queue)
- Disk: minimum 2TB allocated for `/exam-platform-data/`
- RAM: minimum 16GB recommended (PDF processing + AI models in memory)
- OS: Linux or macOS server

### Deployment Target

Single local server within the institution's network. No containerisation required for initial release, but a Docker Compose setup should be provided for reproducible deployment.

---

## Architecture Decisions

### AD-1: Monorepo Structure
A single repository containing backend, frontend, crawler, and pipeline code. Simplifies local deployment and version management.

### AD-2: SQLite First, PostgreSQL Later
SQLite is sufficient for the projected initial scale (assumption 7). The ORM layer (SQLAlchemy) abstracts the database, making migration to PostgreSQL a configuration change when scale demands it.

### AD-3: Same HTML/CSS for Preview and PDF Export
The visual preview and the PDF export engine use the same rendering pipeline (HTML/CSS with KaTeX). This guarantees fidelity between preview and output (FR-106). Playwright renders the same markup to PDF.

### AD-4: Pluggable Board Adapters for Crawler
Each exam board has a unique website structure. The crawler uses an adapter pattern where each board has its own adapter class implementing a common interface. New boards are added by writing a new adapter.

### AD-5: AI Models Run Locally
Spec mapping (Phase 4) and equation extraction (Phase 2) use locally deployed models. No external API calls are made at runtime, per NFR-007.

### AD-6: Event-Driven Extraction Pipeline
When a PDF is stored, an event triggers the extraction pipeline via the task queue. Each pipeline stage is a separate task, allowing retry and monitoring of individual stages.

### AD-7: Role-Based Access Control from Day One
User roles (Student, Teacher, Elevated Teacher, Administrator) are implemented from the first phase that introduces the web interface (Phase 6) and enforced consistently through all subsequent phases.

---

## Project Structure

```
exam-platform/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI application entry point
│   │   ├── config.py                  # Configuration (paths, schedules, thresholds)
│   │   ├── database.py                # SQLAlchemy engine, session factory
│   │   ├── models/                    # SQLAlchemy ORM models
│   │   │   ├── resource.py            # Resource, ResourceGroup
│   │   │   ├── question.py            # Question, Equation, ImageAsset
│   │   │   ├── question_group.py      # QuestionGroup
│   │   │   ├── specification.py       # SpecificationPoint
│   │   │   ├── examiner_insight.py    # ExaminerInsight
│   │   │   ├── paper_build.py         # PaperBuild, PaperVersion, PaperSection, PaperQuestion
│   │   │   ├── collection.py          # Collection
│   │   │   ├── user.py                # User, UserPreference, StudentProfile
│   │   │   ├── crawl_log.py           # CrawlLog
│   │   │   ├── reference_document.py  # ReferenceDocument, FormulaLibraryEntry
│   │   │   └── __init__.py
│   │   ├── schemas/                   # Pydantic request/response schemas
│   │   ├── api/                       # FastAPI routers
│   │   │   ├── catalogue.py
│   │   │   ├── questions.py
│   │   │   ├── paper_builder.py
│   │   │   ├── export.py
│   │   │   ├── admin.py
│   │   │   ├── auth.py
│   │   │   ├── collections.py
│   │   │   └── downloads.py
│   │   ├── services/                  # Business logic
│   │   │   ├── crawler/
│   │   │   │   ├── base_adapter.py    # Abstract base class for board adapters
│   │   │   │   ├── aqa_adapter.py     # Phase 1 board
│   │   │   │   ├── ocr_adapter.py     # Phase 1 board
│   │   │   │   # edexcel_adapter.py, wjec_adapter.py, ccea_adapter.py, caie_adapter.py — deferred to later phases
│   │   │   │   ├── scheduler.py       # Crawl scheduling (full/incremental)
│   │   │   │   ├── deduplication.py   # SHA-256 dedup logic
│   │   │   │   ├── robots_handler.py  # robots.txt read/log/enforce
│   │   │   │   └── anomaly_detector.py
│   │   │   ├── extraction/
│   │   │   │   ├── text_extractor.py       # PDF text with position data
│   │   │   │   ├── structure_detector.py   # Question boundary detection
│   │   │   │   ├── group_detector.py       # Multi-part and shared-stimulus grouping
│   │   │   │   ├── image_extractor.py      # Image region extraction + classification
│   │   │   │   ├── equation_extractor.py   # Equation detection + LaTeX conversion
│   │   │   │   ├── table_extractor.py      # Table extraction
│   │   │   │   ├── mark_scheme_pairer.py   # Mark scheme content pairing
│   │   │   │   ├── examiner_processor.py   # Examiner report insight extraction
│   │   │   │   ├── reference_classifier.py # Reference supplement detection
│   │   │   │   ├── formula_extractor.py    # Formula library extraction from formula sheets
│   │   │   │   ├── spec_mapper.py          # AI-assisted specification mapping
│   │   │   │   ├── confidence_scorer.py    # Extraction confidence scoring
│   │   │   │   ├── metadata_tagger.py      # Per-question metadata assignment
│   │   │   │   └── pipeline.py             # Orchestrates the full pipeline
│   │   │   ├── paper_builder/
│   │   │   │   ├── builder_service.py      # Paper build CRUD, section management
│   │   │   │   ├── qa_checker.py           # QA review checks
│   │   │   │   ├── version_service.py      # Version history, diff, restore
│   │   │   │   ├── batch_generator.py      # Variant and different-paper batch gen
│   │   │   │   ├── smart_suggest.py        # Smart question suggestions
│   │   │   │   └── duplicate_detector.py   # Similar question detection
│   │   │   ├── export/
│   │   │   │   ├── pdf_renderer.py         # Playwright-based PDF generation
│   │   │   │   ├── preview_renderer.py     # HTML preview generation
│   │   │   │   ├── large_print.py          # Large print variant
│   │   │   │   ├── tiered_export.py        # Foundation/Higher split export
│   │   │   │   ├── watermark.py            # Watermark and branding injection
│   │   │   │   ├── cover_page.py           # Cover page generation
│   │   │   │   └── zip_packer.py           # Download pack ZIP generation
│   │   │   ├── search/
│   │   │   │   ├── full_text.py            # Full-text search service
│   │   │   │   └── catalogue_search.py     # Catalogue filter + search
│   │   │   └── auth/
│   │   │       ├── auth_service.py
│   │   │       └── rbac.py                 # Role-based access control
│   │   └── tasks/                          # Celery/RQ task definitions
│   │       ├── crawl_tasks.py
│   │       ├── extraction_tasks.py
│   │       ├── batch_tasks.py
│   │       └── pack_tasks.py
│   ├── alembic/                            # Database migrations
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── fixtures/
│   ├── seed_data/                          # SpecificationPoint seed data per board/subject
│   ├── extraction_rules/                   # Board-specific extraction rule configs (versioned)
│   ├── requirements.txt
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── catalogue/                  # Search, filter, resource cards
│   │   │   ├── question-browser/           # Question cards, filter chips, search
│   │   │   ├── paper-builder/              # Canvas, sections, marks counter
│   │   │   ├── preview/                    # A4 preview renderer
│   │   │   ├── cover-page/                 # Cover page builder form
│   │   │   ├── collections/                # Collections management
│   │   │   ├── admin/                      # Admin dashboard views
│   │   │   ├── heatmap/                    # Spec coverage heatmap
│   │   │   └── shared/                     # Buttons, modals, badges, drag handles
│   │   ├── hooks/                          # Custom React hooks
│   │   ├── store/                          # Zustand/Redux state management
│   │   ├── services/                       # API client functions
│   │   ├── pages/                          # Route-level page components
│   │   ├── styles/                         # Tailwind config, global styles
│   │   ├── utils/                          # Helpers, constants, keyboard shortcuts
│   │   └── types/                          # TypeScript type definitions
│   ├── public/
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── tailwind.config.ts
├── templates/
│   └── export/                             # HTML/CSS templates for preview + PDF export
│       ├── paper.html
│       ├── cover-page.html
│       ├── mark-scheme.html
│       ├── large-print.html
│       └── styles/
│           ├── print.css
│           └── screen.css
├── docker-compose.yml                      # Optional Docker deployment
├── Makefile                                # Common commands
└── README.md
```

---

## Data Layer Design

### Database Schema Implementation

The data model maps directly from the specification's entity definitions. Key implementation notes:

1. **ORM Models**: Every entity in the spec (Resource, ResourceGroup, SpecificationPoint, QuestionGroup, Question, ExaminerInsight, PaperBuild, PaperVersion, PaperSection, PaperQuestion, Collection, UserPreference, StudentProfile, CrawlLog, ReferenceDocument, FormulaLibraryEntry) becomes a SQLAlchemy model.

2. **Enum Types**: All enums (ExamBoard, QualificationLevel, DocumentType, QuestionType, Tier, Session, etc.) are implemented as Python Enums mapped to SQLite TEXT columns (for portability) with validation at the ORM layer.

3. **JSON Fields**: Fields specified as JSON (cover_page_config, snapshot, mcq_options, table_data, answer_space_override) are stored as TEXT with JSON serialisation/deserialisation handled by SQLAlchemy's JSON type adapter.

4. **Embedded Objects**: Equation and ImageAsset, specified as embedded objects within Question, are implemented as separate tables with foreign keys to the Question table (one-to-many). This enables efficient querying and indexing.

5. **Full-Text Search Index**: An FTS5 virtual table indexes question_stem, mcq option text, equation raw_extracted_text, image alt_text, and topic_tags. This powers the full-text question search (FR-048 through FR-050).

6. **Migrations**: Alembic manages schema migrations from day one, ensuring the SQLite-to-PostgreSQL migration path is clean.

### Storage Directory Setup

The `/exam-platform-data/` directory structure specified in the spec is created during application initialisation. Access controls are enforced at the application layer (the filesystem does not enforce multi-user access; the web server mediates all access).

---

## Phase 1 -- Crawler + Ingestion Pipeline + Local Storage

**Goal**: Establish the data foundation. Crawl exam board websites, download PDFs, extract metadata, store locally, and provide an admin crawl dashboard.

**Duration Estimate**: 4-6 weeks

**Requirements Addressed**: FR-001 through FR-015, NFR-004, NFR-007

### Deliverables

1. **Local Disk Store Initialisation**
   - Create the full directory structure under `/exam-platform-data/` per the spec
   - Database setup: SQLAlchemy models for Resource, ResourceGroup, CrawlLog
   - Alembic initial migration
   - Configuration file for paths, schedules, thresholds

2. **Crawler Framework**
   - Abstract `BaseBoardAdapter` class with interface methods: `discover_resources()`, `download_resource()`, `extract_metadata_from_filename()`, `extract_metadata_from_content()`
   - **Phase 1 scope**: Concrete adapters for the two Phase 1 boards only: **AQA** and **OCR**. All other boards (Edexcel, WJEC/Eduqas, CCEA, CAIE) are deferred. The adapter pattern is designed so each additional board is a self-contained configuration/adapter task requiring no changes to the core framework.
   - Per-board URL pattern configuration and regex patterns for filename parsing
   - robots.txt handler: read, log, enforce (with operator override configuration)
   - Rate limiter: default 1 req/s per domain, configurable per board
   - Exponential backoff on HTTP 429
   - User-Agent: `ExamPaperCollector/1.0`
   - Crawl resume from last checkpoint on failure (FR-011)

3. **Metadata Extraction**
   - Filename analysis with board-specific regex (examples in spec: AQA, OCR patterns)
   - Page content analysis: extract text from first two pages for supplementary metadata
   - URL path analysis for additional context
   - Confidence scoring (0.0-1.0); resources below 0.7 flagged for admin review
   - Pre-reform detection (year < 2017)
   - Reference supplement detection (formula sheets, data booklets classified as ReferenceSupplement)

4. **Deduplication**
   - SHA-256 hash on every downloaded PDF
   - Merge duplicate records, keep canonical entry, record alternate URLs
   - Detect renamed files (different filename, same hash)
   - Detect content changes at known URLs; archive old version as HashVersion, ingest new version
   - Periodic re-hash of stored files

5. **Structural Anomaly Detection**
   - Compare URL patterns and resource counts against previous crawl cycle
   - Alert on significant deviations
   - Flag affected resources

6. **Crawl Scheduling**
   - Weekly full crawl (configurable day/time per board)
   - Daily incremental during exam seasons (April-June, October-November)
   - Weekly incremental off-season
   - Manual trigger via admin API endpoint

7. **Crawl Health Dashboard (Admin Backend)**
   - API endpoints returning per-board crawl health: last crawl time, success rate, new resources, errors, anomaly status, robots.txt compliance
   - CrawlLog records persisted per crawl run

### Phase 1 Gate Criteria
- AQA and OCR board adapters can discover and download PDFs from their respective websites (other boards deferred)
- Downloaded PDFs are stored in the correct directory structure with metadata records in the database
- Deduplication correctly handles identical files from different URLs
- Crawl logs are recorded and queryable
- Metadata confidence scoring correctly flags low-confidence resources

---

## Phase 2 -- Question Extraction

**Goal**: Parse stored PDFs to extract individual questions with their text, images, equations, and tables. Group multi-part questions.

**Duration Estimate**: 6-8 weeks (highest technical complexity phase)

**Requirements Addressed**: FR-016 through FR-024g

### Deliverables

1. **Text Extraction**
   - Use pdfplumber for text extraction with position data (x, y coordinates, font size, font name)
   - Preserve layout: columns, indentation, line spacing
   - Handle multi-column layouts common in older papers

2. **Question Boundary Detection**
   - Heuristic-based detection using numbered question patterns (1., 2., (a), (b), Q1, Question 1)
   - Mark annotation detection ([2 marks], (3))
   - Section header identification
   - Page layout cues (blank answer lines, answer boxes)
   - Boundary confidence score per question

3. **QuestionGroup Detection**
   - Identify sub-questions (Q3a, Q3b, Q3c) and create MultiPart groups
   - Identify shared-stimulus questions and create SharedStimulus groups
   - Extract and store stimulus material (text + images) on the QuestionGroup record

4. **Image Extraction and Classification**
   - Use PyMuPDF to extract image regions with bounding box analysis
   - Extract as high-res PNG (target 300 DPI)
   - Create ImageAsset records with type classification (LineGraph, BarChart, BiologicalDiagram, etc.)
   - Extract captions where identifiable
   - Generate alt-text (rule-based initially; AI-generated as enhancement)
   - Store under `questions/images/[question_id]/`

5. **Equation Extraction**
   - Detect mathematical content regions using font analysis and spatial heuristics
   - Convert to LaTeX using a local model (pix2tex or nougat)
   - Fall back to high-res image crop when LaTeX conversion fails
   - Store as Equation embedded objects with format, content, display_type, position_index
   - Handle: inline equations, display equations, fractions, exponents, integrals, sigma notation, Greek letters, chemical formulae, statistical notation
   - Store fallback images under `questions/equations/[question_id]/`

6. **Table Extraction**
   - Detect table structures using pdfplumber's table detection
   - Store as JSON structures under `questions/tables/[question_id]/`

7. **Reference Supplement Detection**
   - Classify PDFs as ReferenceSupplement when they are formula sheets, data booklets, periodic tables, resource booklets, etc.
   - Create ReferenceDocument records
   - Skip question boundary detection for reference supplements
   - For formula sheets: run formula extraction to populate FormulaLibraryEntry records

8. **Extraction Rule Versioning**
   - Board-specific extraction rules stored as versioned config files
   - Pipeline re-runnable on already-processed PDFs without duplicating approved records
   - Each question record stores the extraction_rule_version used

9. **Pipeline Orchestration**
   - Celery tasks for each pipeline stage
   - Event-driven: PDF storage triggers extraction pipeline
   - Per-question confidence scoring (0.0-1.0)
   - Questions below 0.7 flagged for admin review, excluded from paper builder

### Phase 2 Gate Criteria
- Pipeline correctly extracts questions from sample papers for AQA and OCR (Phase 1 boards); architecture supports adding further boards without pipeline changes
- Multi-part questions are grouped correctly
- Equations are extracted to LaTeX with >70% success rate on maths papers
- Images are extracted and classified
- Extraction confidence scoring correctly identifies low-confidence results
- Pipeline is re-runnable without data loss

### Research Tasks (Phase 2)
- **R-001**: Evaluate pix2tex vs nougat vs Mathpix (local variant) for equation-to-LaTeX conversion accuracy on UK exam paper styles
- **R-002**: Benchmark question boundary detection accuracy across all six boards; tune heuristics per board
- **R-003**: Evaluate image classification approach: fine-tuned CNN vs rule-based heuristics vs CLIP-based zero-shot classification

---

## Phase 3 -- Metadata Tagging

**Goal**: Enrich each extracted question with structured metadata: board, subject, year, type, marks, topic tags, pre-reform flag.

**Duration Estimate**: 2-3 weeks

**Requirements Addressed**: FR-021, FR-022 (pipeline stages 6-7, 10)

### Deliverables

1. **Question Type Classification**
   - Rule-based classifier: MCQ (lettered options), Structured (sub-parts with marks), Extended Writing (large answer space), Diagram-Based, Calculation, Data Response
   - Classification stored on Question.question_type

2. **Metadata Assignment**
   - Link to source Resource record (board, subject, year, session, component)
   - Assign question_number from extraction
   - Assign marks from mark annotations
   - Assign topic_tags using seed taxonomy (spec provides Mathematics example)
   - Set is_pre_reform flag from parent Resource

3. **Confidence Scoring and Admin Flagging**
   - Questions below 0.7 extraction_confidence flagged as PendingReview
   - Admin review queue API endpoints (backend only; UI in Phase 14)

4. **Seed Topic Taxonomy**
   - Create initial topic tag taxonomies for core subjects (Mathematics, Sciences, English, etc.)
   - Admin-extensible via API

### Phase 3 Gate Criteria
- All extracted questions have complete metadata records
- Question type classification achieves >85% accuracy on sample papers
- Low-confidence questions are correctly flagged

---

## Phase 4 -- Specification Mapping

**Goal**: Map every extracted question to official curriculum specification points using AI-assisted tagging with admin review.

**Duration Estimate**: 4-5 weeks

**Requirements Addressed**: FR-025 through FR-028

### Deliverables

1. **SpecificationPoint Entity and Library**
   - SQLAlchemy model for SpecificationPoint
   - Hierarchical structure (parent_code for nesting)
   - Two version streams: PreReform2017 and PostReform2017/Current
   - **Phase 1 seed data scope**: Three subject/board combinations only:
     - Economics — OCR (GCSE + A-Level)
     - Computer Science — OCR (GCSE + A-Level)
     - Maths — AQA (GCSE + A-Level)
   - All other boards and subjects are deferred to later phases. The SpecificationPoint schema and loading mechanism must be designed so adding a new subject/board combination is a data/configuration task with no code changes required.

2. **AI-Assisted Mapping Pipeline**
   - Local sentence-transformer embedding model
   - Embed all SpecificationPoint descriptions into a vector store
   - For each question: embed question text, compute cosine similarity against spec points for the matching board/subject/level
   - Assign confidence scores per mapping
   - Auto-approve mappings above 0.85 threshold (configurable)
   - Queue low-confidence mappings for admin review

3. **Pre-Reform Handling**
   - Questions from pre-2017 papers mapped only to PreReform2017 spec points
   - Clear labelling in all downstream views

4. **Admin Spec Map Management (API)**
   - CRUD endpoints for SpecificationPoint records
   - Review queue endpoint: list questions with pending spec mappings
   - Approve/adjust/reject spec mapping per question

### Phase 4 Gate Criteria
- SpecificationPoint library seeded for priority subjects
- AI mapping achieves >70% auto-approval rate on sample papers
- Admin review queue correctly surfaces low-confidence mappings
- Pre-reform questions map only to legacy spec points

---

## Phase 5 -- Mark Scheme Pairing + Examiner Reports

**Goal**: Pair mark scheme content per question and extract examiner report insights.

**Duration Estimate**: 3-4 weeks

**Requirements Addressed**: FR-029 through FR-036, FR-024f, FR-024g

### Deliverables

1. **Mark Scheme Content Extraction**
   - Process mark scheme PDFs to extract per-question-number content
   - Match mark scheme content to questions based on question number and source paper
   - Store as mark_scheme_content (JSON) on the Question record
   - Store under `mark_schemes/extracted/[question_id]/`
   - Flag unmatched content for admin review
   - Set mark_scheme_status: Paired, NoPairFound, PairingFailed

2. **Examiner Report Processing**
   - Process examiner report PDFs
   - Identify per-question commentary sections
   - Extract and classify insights: CommonError, Misconception, ExaminerAdvice, HighPerformance, Other
   - Create ExaminerInsight records linked to Question records
   - Store under `examiner_insights/[question_id]/`
   - All insights enter admin review queue (PendingReview status)

3. **Reference Document and Formula Library**
   - ReferenceDocument CRUD
   - Formula Library: FormulaLibraryEntry records extracted from formula sheet PDFs
   - Admin verification workflow for formula entries

### Phase 5 Gate Criteria
- Mark scheme content is correctly paired for >80% of questions where a mark scheme PDF exists
- Examiner insights are extracted and linked to the correct questions
- Formula library is populated from at least one board's formula sheet
- All insights are in PendingReview status (not auto-displayed)

---

## Phase 6 -- Question Browser + Search + Filtering (Core UI)

**Goal**: Build the first user-facing web interface: catalogue browsing, question browsing with filters, and search.

**Duration Estimate**: 5-6 weeks

**Requirements Addressed**: FR-042 through FR-056, NFR-001, NFR-002

### Deliverables

1. **Authentication System**
   - User registration and login (session-based)
   - Role-based access control: Student, Teacher, Elevated Teacher, Administrator
   - Password hashing (bcrypt)
   - Session management

2. **Catalogue Search and Filtering UI**
   - Home page with search bar, quick filters for board and subject
   - Catalogue results page with sidebar filters: board, subject, qualification level, year, session, tier, component, document type
   - AND logic for combined filters
   - Result count display
   - ResourceGroup display: paper + mark scheme + examiner report grouped together
   - Availability badges (Available, Login Required, Unavailable)
   - Filter persistence and URL-encoded state
   - Pagination

3. **Resource Detail View**
   - Full metadata display
   - Download button (individual PDF)
   - Links to related resources (mark scheme, examiner report)
   - Question count with link to question browser pre-filtered
   - Pre-reform badge where applicable

4. **Question Browser**
   - Filter chip bar: Board, Subject, Qualification Level, Year, Topic/Spec Point, Marks, Question Type, Difficulty, Has Diagram, Has Equation, Has Mark Scheme, Not Used Recently
   - Active filters shown as dismissible chips with "Clear all"
   - Question cards: thumbnail preview, marks badge, type icon, year/board badge, spec point tags
   - Hover/expand: full rendered question with KaTeX equations, images, mark scheme toggle
   - Examiner insight indicator (teacher/admin only)
   - Star icon for favourites
   - Read-only mode for students (no paper builder access)

5. **Full-Text Question Search**
   - Search bar in question browser
   - Searches across: question_stem, mcq options, equation raw text, image alt-text, topic tags, spec point descriptions
   - Relevance-ranked results (FTS5 ranking)
   - Combined search + filter support

6. **Equation Rendering (KaTeX)**
   - Client-side KaTeX integration for rendering LaTeX equations in question cards and expanded views
   - Fallback image display for FallbackImage format equations

7. **Favourites**
   - Star individual questions (persisted in UserPreference)
   - Star individual source papers (persisted in UserPreference)
   - Favourites page with organise/remove/download options

8. **Collections**
   - Create named collections
   - Add questions to collections from browser
   - Collections page: list, rename, delete, share
   - Shared collections (read-only to recipients; copy to own)

### Phase 6 Gate Criteria
- Catalogue search returns results within 1 second
- All filter chips work correctly with AND logic
- Question cards render equations and images correctly
- Full-text search returns relevant results
- Role-based access correctly restricts features per role
- Favourites and collections persist across sessions

---

## Phase 7 -- Paper Builder Core

**Goal**: Implement the three-panel paper builder with drag-drop assembly, sections, marks counter, and draft saving.

**Duration Estimate**: 5-6 weeks

**Requirements Addressed**: FR-061 through FR-075, FR-076 through FR-079

### Deliverables

1. **Three-Panel Layout**
   - Left sidebar: question browser + filter chips (reuse from Phase 6)
   - Main canvas: paper assembly area
   - Right panel: paper settings + marks summary + spec coverage
   - Minimum 1200px viewport

2. **Question Browser Integration**
   - All filter chips from Phase 6 available within the builder
   - "Already on paper" indicator on question cards
   - Drag-to-canvas or "+" button to add to paper

3. **Canvas**
   - Ordered question list with drag handles for reordering
   - Auto-assigned question numbers (renumber on reorder/delete)
   - Marks indicator per question (right-aligned)
   - Delete button with confirmation for multi-part groups
   - Section dividers with labels and marks

4. **Marks Counter**
   - Prominent display at top of canvas: "Total: N marks | Est. N minutes"
   - Live update on add/remove

5. **Section Management**
   - "Add Section" button
   - Default names: "Section A", "Section B", etc. (editable)
   - Per-section: name, instructions, question type descriptor, marks (auto-calculated)
   - Section reordering via drag-and-drop
   - Question numbering: sequential across sections (with option to restart per section)

6. **QuestionGroup Integrity Enforcement**
   - Auto-add all parts when one part of a MultiPart group is added (with notification)
   - Warn on remove of any part (confirm removes all)
   - MultiPart group parts cannot be reordered relative to each other
   - SharedStimulus: stimulus renders before dependent questions; partial inclusion allowed with warning

7. **Answer Space Auto-Calibration**
   - Rules per question type (structured: 6 lines/mark, extended writing: proportional, MCQ: no lines, calculation: grid area, diagram: annotation space)
   - User override per question

8. **Smart Suggest**
   - "Suggest Questions" button analyses current spec coverage and marks
   - Returns complementary questions as suggestions
   - "Add All Suggested" action

9. **Duplicate Detection**
   - On add, check for similar questions already on paper (same stem, same source, similar question number from nearby year)
   - Warning banner with "Add anyway?" option

10. **Paper Settings (Right Panel)**
    - Title, subject, qualification level, date, session, duration (auto-estimated, overridable), board attribution, instructions
    - Tiered Paper mode toggle (UI only in Phase 7; full tiered export in Phase 11)

11. **Draft Save and Load**
    - Save in-progress paper as PaperBuild record
    - My Drafts page: list saved papers with status, version count, last modified
    - Load and continue editing

12. **Usage Tracking Recording**
    - On export, record QuestionUsageRecord for each question used

### Phase 7 Gate Criteria
- Drag-and-drop from browser to canvas works reliably
- Multi-part group integrity rules are enforced (auto-add, warn-on-remove)
- Marks counter updates live and accurately
- Section management (create, rename, reorder) works correctly
- Drafts save and reload without data loss
- Smart suggest returns relevant complementary questions

---

## Phase 8 -- Preview + PDF Export Engine

**Goal**: Render accurate A4 preview in the browser and generate PDF exports that match the preview exactly.

**Duration Estimate**: 4-5 weeks

**Requirements Addressed**: FR-101 through FR-112, NFR-006

### Deliverables

1. **HTML/CSS Print Layout Templates**
   - A4 page dimensions (210mm x 297mm), 2cm margins
   - Question type rendering templates (MCQ, Structured, Extended Writing, Diagram-Based, Calculation, Data Response)
   - Section headers with marks
   - Question numbering and mark annotations
   - Answer space rendering (ruled lines, working areas)
   - Page break logic

2. **Visual Preview System**
   - React component rendering the paper using the same HTML/CSS templates
   - Each page as a distinct div with visible page break separation
   - Cover page rendering (first page)
   - KaTeX equation rendering
   - Image rendering at stored resolution
   - Live update within 1 second of canvas changes
   - Paginated rendering for large papers (>20 questions)

3. **PDF Export Engine**
   - Playwright headless Chromium rendering the same HTML/CSS to PDF
   - KaTeX server-side rendering (equations as vector content, not rasterised)
   - Images embedded at full resolution
   - Fonts embedded
   - A4 portrait, 300 DPI for print-ready, 150 DPI for screen-optimised
   - Export within 10 seconds for up to 30 questions (NFR-006)

4. **Export Formats**
   - Print-ready PDF (with optional bleed/crop marks)
   - Screen-optimised PDF
   - Mark Scheme PDF (companion document matching paper structure)
   - Interleaved PDF (question page, mark scheme page, alternating — mark scheme as a full separate page after each question page, not simulating double-sided printing)
   - JSON Build File (structured export of PaperBuild record)

5. **Mark Scheme Layout at End of Paper**
   The mark scheme is always positioned at the end of the paper, never interleaved within question pages. The PDF export engine must reproduce this exact structure:
   - **Extra working space pages**: Blank ruled pages after the last question page. The number of pages is calculated dynamically: based on total question page count and marks per question — higher-mark questions receive proportionally more extra working space.
   - **Transitional page**: A single blank page with centred text reading "The next page contains the mark scheme" (or equivalent wording).
   - **Mark scheme pages**: Full structured mark scheme content for all questions, in question order.
   This layout is canonical and must be reproduced exactly in all export formats that include a mark scheme (Print PDF with mark scheme, Mark Scheme PDF companion, Interleaved PDF).

6. **Reference Supplement Appendix**
   - If a reference document is attached to the paper, render it as an appendix in the exported PDF

7. **Export Record**
   - Store export metadata: timestamp, generating user, formats generated, file paths
   - Files saved to `/exam-platform-data/exports/[user_id]/[paper_build_id]/`

### Phase 8 Gate Criteria
- Preview accurately represents the final PDF output
- Equations render correctly in both preview and PDF
- Images render at full resolution in PDF
- PDF export completes within 10 seconds for 30-question papers
- All defined export formats generate correctly

---

## Phase 9 -- Cover Page, Watermarking, Branding

**Goal**: Implement the cover page builder, watermarking system, and branding options.

**Duration Estimate**: 2-3 weeks

**Requirements Addressed**: FR-080 through FR-084, FR-091 through FR-093

### Deliverables

1. **Cover Page Builder UI**
   - Form fields: institution name, institution logo (upload), subject, paper number, exam board logo (optional upload), date, time allowed, total marks, instructions (editable with starter templates), candidate details box (toggleable fields: Name, Candidate Number, Centre Number), confidentiality marking
   - Starter templates: GCSE Standard, A-Level Standard, Multiple Choice, Custom
   - Cover page renders as first page in preview and PDF

2. **Logo Upload**
   - Image upload for institution logo and exam board logo (PNG/JPEG)
   - Stored locally; persisted across paper builds

3. **Watermarking**
   - Per-page watermark options: None, School name, DRAFT, MOCK EXAM, NOT FOR DISTRIBUTION, CONFIDENTIAL, Custom text
   - Light grey diagonal text watermark applied in PDF export
   - Cover page uses text block confidentiality marking instead of page watermark

4. **Draft/Final Status**
   - Draft status auto-applies DRAFT watermark (unless overridden)
   - "Mark as Final" action: removes DRAFT watermark, applies school branding watermark (or none)
   - Status change creates a new version snapshot

5. **Header/Footer Branding**
   - Configurable header: institution name/logo (left or right aligned)
   - Configurable footer: page number, paper title, confidentiality note

### Phase 9 Gate Criteria
- Cover page renders correctly with all configured fields
- Watermarks appear on exported PDFs (correct pages, correct text)
- Draft/Final status toggle works and changes watermark behaviour
- Logo uploads persist and display correctly

---

## Phase 10 -- QA Mode, Version History, Batch Generation

**Goal**: Implement the QA review gate, version history system, and batch paper generation.

**Duration Estimate**: 4-5 weeks

**Requirements Addressed**: FR-094 through FR-100, FR-113 through FR-118

### Deliverables

1. **Paper QA / Review Mode**
   - QA check engine running all defined checks:
     - Total marks correct (Critical)
     - Multi-part groups intact (Critical)
     - No duplicate questions (Critical)
     - Mark scheme availability (Warning; Critical if mark scheme export selected)
     - Images rendering (Critical)
     - Equations rendering (Warning for fallback images)
     - Time estimate reasonable (Warning if >20% deviation)
     - Spec coverage adequate (Warning if <50% of target spec points)
     - Sections have questions (Warning)
     - Cover page complete (Warning)
   - QA report overlay: summary, per-check pass/warn/fail indicators
   - Export blocked on critical failures; "Export Anyway" available for warning-only states

2. **Time Estimation**
   - Auto-estimate: total_marks * 1.0 minutes
   - Displayed in right panel (live) and QA report
   - Optionally on cover page
   - User override in paper settings
   - QA warning if override differs from estimate by >20%

3. **Version History**
   - Auto-save every 5 minutes of inactivity or every 10 changes
   - Explicit save creates named version (user provides label)
   - Export creates a version snapshot
   - "Mark as Final" creates a version snapshot
   - Version history panel: list all versions (auto and named), reverse chronological
   - Per version: number, label, timestamp, user, change summary (N added, N removed, M metadata changes)

4. **Diff View**
   - Compare two selected versions
   - Show: questions added (green), removed (red), reordered (from/to), metadata changes

5. **Restore**
   - Restore creates a snapshot of current state first, then applies restored version as current
   - Prevents accidental loss

6. **Batch Variant Generation**
   - Variant Mode: N variants of same paper, randomised question order within sections
   - Config: number of variants (1-20), randomise within sections or across paper, optional seed value
   - Each variant labelled (Variant A, B, etc.) on cover page
   - Mark schemes generated per variant matching variant order
   - Complete within 60 seconds for 5 variants (NFR-009)

7. **Different-Paper Batch Generation**
   - User specifies filter criteria, number of papers, marks per paper
   - Algorithm draws questions without repetition between variants
   - Warning if pool is insufficient
   - Each generated paper is a separate PaperBuild record

### Phase 10 Gate Criteria
- QA checks correctly identify all critical failures and warnings
- Export is blocked on critical failures
- Version history correctly captures all changes
- Diff view accurately shows differences between versions
- Restore preserves current state before applying
- 5 batch variants generated within 60 seconds

---

## Phase 11 -- Differentiation, Large Print, Accessibility

**Goal**: Implement tiered paper mode (Foundation/Higher) and large print export.

**Duration Estimate**: 3-4 weeks

**Requirements Addressed**: FR-085 through FR-090

### Deliverables

1. **Tiered Paper Mode**
   - Toggle in paper builder right panel
   - Per-question tier assignment control: Foundation Only / Shared / Higher Only (default: Shared)
   - Colour-coded overlay on canvas: blue (Foundation), orange (Higher), grey (Shared)
   - Marks summary breakdown by tier
   - Export produces four PDFs: Foundation Paper, Foundation Mark Scheme, Higher Paper, Higher Mark Scheme
   - Independent question numbering within each tier PDF
   - Tier clearly indicated on cover page

2. **Large Print PDF Export**
   - One-click "Large Print Version" in export panel
   - Font size: 18pt (from standard 11-12pt)
   - Line spacing: 1.5x
   - Margins: 2.5cm (from standard 2cm)
   - Images scaled proportionally
   - MCQ options enlarged
   - Answer lines increased in height
   - Compliant with JCQ access arrangement guidelines
   - Export within 15 seconds for 30 questions (NFR-010)

3. **Extensible Accessibility Architecture**
   - Large print pipeline designed as one variant in an extensible system
   - Additional variants (modified contrast, etc.) can be added as future extensions without refactoring

### Phase 11 Gate Criteria
- Tiered paper mode correctly produces Foundation and Higher PDFs with only the appropriate questions
- Question numbering is correct and independent within each tier
- Large print PDF meets the specified font size, spacing, and margin requirements
- Large print export completes within 15 seconds

---

## Phase 12 -- Collections, Favourites, Usage Tracking

**Goal**: Complete the collections system, per-student usage tracking, and remaining export format options.

**Duration Estimate**: 3-4 weeks

**Requirements Addressed**: FR-051 through FR-060, FR-111, FR-112

### Deliverables

1. **Collections (Full Feature)**
   - Create, name, describe collections
   - Add questions from browser or paper build
   - Share: mark as shared (all users or specific users)
   - Shared collections: read-only to recipients; copy to own editable version
   - Collections page with counts, last modified, share status

2. **Per-Student Usage Tracking**
   - StudentProfile management (CRUD) for tutor accounts
   - QuestionUsageRecord associated with StudentProfile
   - Active "Student context" dropdown in question browser
   - "Not used with [Student] in last N months" filter
   - Question cards show "Last used with [Student name]: [date]"
   - "Already seen by [name]" indicator

3. **Usage Display in Browser**
   - "Last used: N months ago" on question cards
   - "Used N times" count badge on hover
   - "Not Used in Last N Months" filter chip (3 months, 6 months, 1 year, 2 years)

4. **Complete Export Format Panel**
   - All format options in export panel: Print PDF, Screen PDF, Mark Scheme PDF, Interleaved PDF, Large Print PDF, Foundation PDF, Higher PDF, JSON Build File
   - All selected formats generated in single export operation
   - Available as individual downloads or ZIP

5. **Time Estimation Display**
   - Time estimate in right panel and on cover page
   - QA check for time estimate reasonableness

### Phase 12 Gate Criteria
- Collections CRUD and sharing works correctly
- Per-student usage tracking correctly filters questions per student
- All export formats generate correctly from a single export action
- Usage data persists across sessions

---

## Phase 13 -- Spec Coverage Heatmap, Analytics

**Goal**: Provide visual specification coverage analytics in the paper builder and as standalone reports.

**Duration Estimate**: 2-3 weeks

**Requirements Addressed**: Spec section "Specification Coverage Heatmap"

### Deliverables

1. **Heatmap Component**
   - Grid/table visualisation: rows = top-level spec topics, columns = sub-topics
   - Cell colours: dark green (on current paper), light green (in bank, not on paper), amber (pre-reform only), red/empty (not in bank)
   - Compact version in right panel (collapsed by default)
   - Full-page overlay version via "View Full Heatmap" button

2. **Live Spec Coverage in Builder**
   - Compact list of spec points covered by current paper
   - Count of uncovered spec points
   - Coverage percentage

3. **Standalone Admin Report**
   - Spec coverage across entire question bank (not tied to a specific paper)
   - Per subject/board/level coverage statistics

4. **Per-Paper Coverage Report Export**
   - Optional additional document: printed grid showing spec points covered by the paper

### Phase 13 Gate Criteria
- Heatmap correctly reflects current paper coverage vs bank availability
- Live coverage updates as questions are added/removed
- Standalone admin report shows accurate bank-wide coverage

---

## Phase 14 -- Admin Interface

**Goal**: Build the full admin dashboard with all review queues, management views, and user management.

**Duration Estimate**: 4-5 weeks

**Requirements Addressed**: FR-119 through FR-128, spec section "Admin Interface"

### Deliverables

1. **Crawl Health Dashboard UI**
   - Per-board panel: last crawl time, success rate, new resources, errors, anomaly status, robots.txt compliance
   - Manual trigger buttons (full/incremental, per board or all)

2. **Crawl Log Viewer**
   - Filterable list of crawl runs with expandable detail

3. **Resource Review Queue**
   - List resources flagged for low metadata confidence
   - Admin: approve, edit metadata, reject

4. **Question Review Queue**
   - Flagged questions with low extraction confidence
   - Admin: approve, edit boundaries, edit metadata, reject

5. **Spec Mapping Review Queue**
   - Questions with low-confidence spec mappings
   - Admin: approve, adjust, reject proposed mappings

6. **Examiner Insight Review Queue**
   - Extracted insights pending approval
   - Admin: confirm, edit, reject

7. **Specification Map Management**
   - Browse, search, add, edit, version SpecificationPoint records
   - View coverage statistics per spec point

8. **Private Corpus Upload**
   - Upload form with fields: board, subject, qualification level, year, session, component, document type
   - Triggers extraction pipeline on upload

9. **Storage Monitor**
   - Disk usage breakdown: public PDFs, private PDFs, question images, mark schemes, exports, database

10. **User Management**
    - Create, edit, disable user accounts
    - Assign roles
    - Manage student profiles (for tutor accounts)

11. **Keyboard Shortcuts**
    - Implement all paper builder shortcuts per spec
    - Help overlay accessible via `?`

12. **UI Polish and Responsive Refinement**
    - WCAG 2.1 AA compliance audit and fixes
    - Responsive refinement down to 768px for catalogue browsing
    - Loading states, error states, empty states

### Phase 14 Gate Criteria
- All admin dashboard views are functional and display correct data
- Review queues correctly surface flagged items and allow admin actions
- User management CRUD works with role enforcement
- Keyboard shortcuts function as specified
- WCAG 2.1 AA compliance verified

---

## Testing Strategy

### Unit Tests

- **Backend**: pytest for all service layer functions, extraction pipeline stages, business logic (QA checks, batch generation algorithms, dedup logic, spec mapping)
- **Frontend**: Vitest + React Testing Library for component rendering, state management, user interactions
- **Coverage Target**: 80% line coverage for backend services, 70% for frontend components

### Integration Tests

- **Crawler Integration**: Test each board adapter against saved HTML fixtures (not live websites) to verify discovery logic
- **Extraction Pipeline**: End-to-end tests using sample PDFs from each board; verify question extraction, grouping, metadata, and confidence scoring
- **API Integration**: Test all API endpoints with authentication and role enforcement
- **Export Pipeline**: Verify PDF generation matches preview rendering for a set of standardised test papers

### End-to-End Tests

- **Playwright E2E**: Full user journey tests covering:
  - Student: search, browse, favourite, download
  - Teacher: search, build paper, add questions, preview, export
  - Admin: view dashboard, approve flagged resources, upload private paper
- **Paper Builder E2E**: Drag-drop, section management, QA check, multi-format export

### Performance Tests

- **Search Performance**: Verify <1s response time for catalogue and question searches at projected scale (synthetic data: 200K resources, 10M questions)
- **Export Performance**: Verify <10s PDF generation for 30-question papers
- **Batch Generation**: Verify <60s for 5 variants
- **Concurrent Users**: Load test with 500 simulated concurrent users on catalogue and question browser

### PDF Fidelity Tests

- **Visual Regression**: Compare exported PDFs against baseline renders for a set of test papers covering all question types, equations, images, and layouts
- **Equation Rendering**: Verify KaTeX renders all test equations correctly in preview and PDF
- **Image Embedding**: Verify image resolution and positioning in exported PDFs

---

## Risk Register and Mitigations

| # | Risk | Impact | Probability | Mitigation |
|---|------|--------|-------------|------------|
| 1 | Question boundary detection accuracy is low for some boards or paper formats | Questions extracted incorrectly; admin review backlog grows | High | Invest heavily in Phase 2 heuristic tuning per board; accept that admin review queue is a production workflow, not a bug; prioritise most-used boards first |
| 2 | Equation-to-LaTeX conversion has poor accuracy on complex notation | Fallback images used frequently; equations not searchable as text | Medium | Use fallback image pipeline as first-class path (not just error handling); improve LaTeX extraction incrementally; prioritise pix2tex/nougat evaluation in R-001 |
| 3 | Exam board website structures change during development | Board adapters break; PDFs cannot be discovered | Medium | Design adapters to be independently updatable; structural anomaly detection alerts admin; adapter configs are external to code |
| 4 | AI spec mapping model does not achieve acceptable accuracy without external API | Low auto-approval rate; excessive admin review burden | Medium | Evaluate multiple local models; consider fine-tuning on manually mapped question-specpoint pairs; accept lower initial auto-approval and improve over time |
| 5 | SQLite performance degrades at projected scale (10M questions) | Search and filter operations exceed target latency | Low-Medium | Design for PostgreSQL migration from day one (SQLAlchemy ORM); monitor performance early with synthetic data loads; migrate to PostgreSQL before production scale |
| 6 | PDF rendering fidelity: preview and export diverge | Users see different output than what they preview | Medium | Use identical HTML/CSS for both paths (AD-3); automated visual regression tests catch divergence |
| 7 | Storage capacity exceeds initial estimates | Disk full; crawling stops | Low | Storage monitor in admin dashboard; configurable retention policies for exports (30-day purge); alerting at 80% capacity |
| 8 | robots.txt or legal challenges from exam boards | Crawling blocked or legally challenged | Low | Honest User-Agent; robots.txt compliance with logged overrides; operator-declared institutional compliance documented; takedown mechanism implemented |

---

## Research Needs and Technical Unknowns

| ID | Topic | Question | Phase | Priority |
|----|-------|----------|-------|----------|
| R-001 | Equation extraction | Which local model (pix2tex, nougat, or alternative) provides the best accuracy on UK exam paper equation styles? | Phase 2 | High |
| R-002 | Question boundary detection | What accuracy can be achieved with heuristic-based boundary detection across all six boards? Which boards require the most tuning? | Phase 2 | High |
| R-003 | Image classification | Fine-tuned CNN vs rule-based vs CLIP-based zero-shot: which approach provides sufficient accuracy for exam paper image types without external API? | Phase 2 | Medium |
| R-004 | AI spec mapping | Can a local sentence-transformer model achieve >70% auto-approval for spec mapping? What training data is needed? | Phase 4 | High |
| R-005 | PDF export fidelity | Can Playwright headless Chromium reliably produce print-ready PDFs with bleed/crop marks and embedded fonts? | Phase 8 | Medium |
| R-006 | FTS5 at scale | Does SQLite FTS5 maintain sub-second search performance at 10M question records? | Phase 6 | Medium |
| R-007 | Examiner report parsing | How structured are examiner reports across boards? Is per-question commentary reliably identifiable by automated parsing? | Phase 5 | Medium |

---

## Complexity Tracking

### Phase Complexity Ratings

| Phase | Complexity | Estimate | Key Challenge |
|-------|-----------|----------|---------------|
| Phase 1 | Medium-High | 4-6 weeks | Six different board adapters with unique URL structures |
| Phase 2 | Very High | 6-8 weeks | PDF parsing, question boundary detection, equation extraction |
| Phase 3 | Low-Medium | 2-3 weeks | Metadata assignment is largely automated from parent resource |
| Phase 4 | High | 4-5 weeks | AI model selection, embedding pipeline, spec data seeding |
| Phase 5 | Medium | 3-4 weeks | Mark scheme pairing across different document structures |
| Phase 6 | Medium-High | 5-6 weeks | First full frontend; search, filters, rendering pipeline |
| Phase 7 | High | 5-6 weeks | Complex drag-drop UI, group integrity rules, state management |
| Phase 8 | High | 4-5 weeks | Preview-PDF fidelity, equation rendering, page layout engine |
| Phase 9 | Low-Medium | 2-3 weeks | Templated cover page and watermark overlay |
| Phase 10 | Medium-High | 4-5 weeks | QA logic, version history with diff, batch generation algorithms |
| Phase 11 | Medium | 3-4 weeks | Tiered export splitting, large print layout modifications |
| Phase 12 | Medium | 3-4 weeks | Per-student tracking adds complexity to query layer |
| Phase 13 | Low-Medium | 2-3 weeks | Heatmap visualisation component |
| Phase 14 | Medium | 4-5 weeks | Many admin views but individually straightforward |

**Total Estimated Duration**: 52-72 weeks (12-17 months)

### Assumptions

1. **Solo developer**. All phases are sequential; no phase parallelisation is assumed. Duration estimates are sized for a single developer working at a considered, quality-first pace.
2. **Independent institution**. No enterprise infrastructure constraints. Docker Compose for local deployment is the target.
3. **AI model hosting**: TBD. Default assumption is CPU-compatible models (smaller open-source models or API-based where necessary), since GPU availability is unknown for a solo operator. GPU-dependent models (e.g., nougat) must have a CPU-compatible fallback path or be replaced with a lighter alternative. Revisit during R-001 (equation extraction) and R-004 (spec mapping).
4. The spec data seeding for SpecificationPoint records (Phase 4) requires manual effort; this is not a pure development task. Time for data entry should be budgeted separately.
5. Board website structures do not change drastically during the Phase 1 development window.
6. Sample PDFs from AQA and OCR are available for development and testing of Phase 1 and Phase 2.

---

## Clarification Log

All clarification questions have been answered. This section records the decisions for traceability.

### Q1: Specification Point Seed Data Scope — RESOLVED
**Decision**: Phase 1 seed data covers exactly three subject/board combinations: Economics (OCR), Computer Science (OCR), Maths (AQA) — each at both GCSE and A-Level. All other boards and subjects are deferred. The schema and loader must be designed so additional subjects require only data/configuration, not code changes.

### Q2: Interleaved PDF Page Layout — RESOLVED
**Decision**: The interleaved format places a full separate mark scheme page after each question page. Double-sided simulation is not required. Additionally, for all formats where the mark scheme appears at the end of the paper, the confirmed layout is: (1) extra working space pages (ruled, volume dynamically calculated from total pages and marks per question), (2) a transitional page with centred text "The next page contains the mark scheme", (3) mark scheme pages. See Phase 8, Deliverable 5.

### Q3: Team Size and Timeline — RESOLVED
**Decision**: Solo developer, independent institution. All phases are sequential. Timeline should be thorough and quality-first, not speed-optimised. No phase parallelisation assumed. Duration estimates in Complexity Tracking reflect this.

### Q4: AI Model Hosting — TBD
**Decision**: Defaulting to CPU-compatible models. GPU availability is unknown for a solo operator. All AI pipeline components must either use CPU-compatible models or have a CPU-compatible fallback path. GPU-dependent options may be evaluated during research tasks (R-001, R-004) but cannot be the only path.

### Q5: Initial Board Priority — RESOLVED
**Decision**: Phase 1 covers AQA and OCR only (the two boards required for the three in-scope subjects). All other boards are deferred. The pluggable adapter architecture (AD-4) ensures adding a new board is a configuration task.

### Q6: Existing Codebase — RESOLVED
**Decision**: Greenfield project. Zero existing codebase. Design from scratch.

---

## Definition of Done (Per Phase)

Each phase is considered complete when:

1. All deliverables listed for the phase are implemented
2. Unit tests pass with target coverage
3. Integration tests pass for the phase's functionality
4. The phase gate criteria are all satisfied
5. No critical bugs remain open
6. Code is reviewed and merged to the feature branch
7. Documentation is updated (API docs auto-generated; deployment notes updated if new services introduced)

---

## Subsystem-to-Agent Design Decomposition

This plan is the top-level roadmap. Each major subsystem requires its own detailed system design document. Those documents are scoped and assigned to a specific specialist buddy agent. The plan does not contain low-level system design decisions — those live in each subsystem's design document, produced by the assigned agent(s).

**CRITICAL DESIGN PRINCIPLE**: Each system design document must be authored with the assumption that adding a new exam board or a new subject is purely a configuration/adapter/data task — never a code change. This constraint must be called out explicitly in every subsystem design.

| Subsystem | Description | Assigned Buddy Agent(s) |
|-----------|-------------|------------------------|
| **Crawler Subsystem** | Board adapter pattern, URL discovery, scheduling, rate limiting, robots.txt, deduplication, anomaly detection | `buddy:persona-architect` + `buddy:persona-backend` |
| **Question Extraction Pipeline** | PDF parsing, question boundary detection, image/equation/table extraction, pipeline orchestration, rule versioning | `buddy:persona-architect` + `buddy:persona-backend` |
| **Question Database Schema** | Full SQLAlchemy ORM model design, FTS5 indexing strategy, enum definitions, JSON field handling, migration strategy | `buddy:persona-backend` |
| **Paper Builder UI** | Three-panel layout, drag-drop canvas, state management, section management, group integrity enforcement, smart suggest | `buddy:persona-frontend` + `buddy:persona-architect` |
| **PDF Export Engine** | HTML/CSS print templates, Playwright rendering pipeline, mark scheme layout (working space + transitional page + mark scheme), KaTeX embedding, large print variants, tiered export | `buddy:persona-backend` |
| **Admin Interface** | Crawl dashboard, review queues, spec map management, storage monitor, user management, private corpus upload | `buddy:persona-frontend` + `buddy:persona-backend` |
| **QA / Review Mode** | QA check engine, review mode UI, version history, diff view, restore workflow | `buddy:persona-qa` |
| **Security & Data Segmentation** | RBAC design, session management, public/private corpus access segmentation, data isolation between user roles | `buddy:persona-security` |
| **DevOps / Local Deployment** | Docker Compose setup, Makefile, Redis configuration, service startup order, local backup strategy, storage monitoring hooks | `buddy:persona-devops` |
| **Performance & Scalability** | SQLite-to-PostgreSQL migration path, FTS5 vs Meilisearch evaluation, search query optimisation, concurrent user load strategy, PDF export concurrency | `buddy:persona-performance` |

### How to Use This Decomposition

1. Start with the subsystem most critical to the current phase.
2. Open the assigned buddy agent persona.
3. Provide it with: this plan, the spec, and any phase-specific deliverables relevant to that subsystem.
4. The agent produces a standalone system design document for that subsystem.
5. That document feeds into task generation (`buddy:tasks`) and implementation (`buddy:implement`).

Each subsystem design document should be saved to: `spec/20260403-pdf-exam-collector/design/[subsystem-name].md`

---

*Plan generated from specification: `spec/20260403-pdf-exam-collector/spec.md`*
*Plan status: Draft -- awaiting clarification responses before marking Ready for Review*
