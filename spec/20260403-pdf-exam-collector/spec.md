# UK Exam Paper Collection and Exam Paper Builder Platform

**Feature Branch**: `feature/pdf-exam-collector`
**Created**: 2026-04-03
**Last Updated**: 2026-04-03 (Addendum 2: user personas, spec mapping, mark scheme pairing, examiner reports, question integrity, paper builder UX, section management, cover page builder, differentiation tools, accessibility variants, watermarking, batch generation, version history, export formats, time estimation, QA mode, full-text search, favourites & collections, usage tracking, spec heatmap, keyboard shortcuts, crawler edge cases, extended data model, revised 14-phase priority order)
**Status**: Ready for Review
**Input**: User description: "Build a web-based PDF collection and sorting tool focused on UK exam papers. The tool crawls exam board websites (AQA, OCR, Edexcel, WJEC, CCEA, Cambridge International, etc.), collects all PDFs (past papers, mark schemes, examiner reports, specimen papers), and allows users to sort/filter by subject, year, tier, component, paper type. Users include students, teachers, and tutors. Must handle pagination, login-gated content awareness, deduplication, metadata extraction from filenames and page content, offline download packs, and a preference/favourites system. Edge cases include broken links, renamed files, format changes across years, regional variants, accessibility requirements, and rate limiting."

**Operator Context**: This system is deployed by an institutional examination centre with full legal access to UK examination board materials. The operator has declared compliance with all relevant regulatory board terms of service and holds institutional permissions granting autonomous access to publicly accessible examination resources. This declaration is recorded here as operator-asserted; the development team should document this clearly and implement accordingly.

---

## Table of Contents

1. [Overview](#overview)
2. [System Architecture Summary](#system-architecture-summary)
3. [User Personas and Journeys](#user-personas-and-journeys)
4. [User Scenarios and Testing](#user-scenarios-and-testing)
5. [Requirements](#requirements)
6. [Data Model](#data-model)
7. [Local Disk Storage Architecture](#local-disk-storage-architecture)
8. [Crawler Specification](#crawler-specification)
9. [Question Extraction Pipeline](#question-extraction-pipeline)
10. [Curriculum / Specification Mapping](#curriculum--specification-mapping)
11. [Mark Scheme Pairing](#mark-scheme-pairing)
12. [Examiner Report Insights](#examiner-report-insights)
13. [Question Context Integrity Rules](#question-context-integrity-rules)
14. [Question Database Schema](#question-database-schema)
15. [Exam Paper Builder — Full UX Specification](#exam-paper-builder--full-ux-specification)
16. [Section Management](#section-management)
17. [Cover Page Builder](#cover-page-builder)
18. [Differentiation Tools](#differentiation-tools)
19. [Large Print and Accessibility Variants](#large-print-and-accessibility-variants)
20. [Watermarking and Branding](#watermarking-and-branding)
21. [Batch Paper Generation](#batch-paper-generation)
22. [Version History](#version-history)
23. [Export Formats](#export-formats)
24. [Time Estimation](#time-estimation)
25. [Paper QA / Review Mode](#paper-qa--review-mode)
26. [Question Search](#question-search)
27. [Favourites and Collections](#favourites-and-collections)
28. [Usage Tracking](#usage-tracking)
29. [Specification Coverage Heatmap](#specification-coverage-heatmap)
30. [Keyboard Shortcuts](#keyboard-shortcuts)
31. [Visual Preview System](#visual-preview-system)
32. [PDF Export Engine](#pdf-export-engine)
33. [Maths Equations and Formulas](#maths-equations-and-formulas)
34. [Images Within Questions](#images-within-questions)
35. [Reference and Supplementary Documents](#reference-and-supplementary-documents)
36. [Admin Interface](#admin-interface)
37. [User Interface Requirements](#user-interface-requirements)
38. [Download Requirements](#download-requirements)
39. [Edge Cases and Error Handling](#edge-cases-and-error-handling)
40. [Security and Compliance](#security-and-compliance)
41. [Performance and Scale](#performance-and-scale)
42. [Development Priority Order](#development-priority-order)
43. [Assumptions Made](#assumptions-made)
44. [Clarifications Received](#clarifications-received)
45. [Review and Acceptance Checklist](#review-and-acceptance-checklist)

> **Addendum 2026-04-03 (initial)**: Sections 6 (Data Model), 9 (Question Extraction Pipeline), 14 (Question Database Schema), 31 (Visual Preview System), 32 (PDF Export Engine), and the original Development Priority Order updated to incorporate requirements for maths equation extraction and rendering, embedded image handling, and reference/supplementary document support (including formula sheets). New sections added: Maths Equations and Formulas, Images Within Questions, Reference and Supplementary Documents.

> **Addendum 2026-04-03 (major expansion)**: Full user persona journeys added. New major feature sections added covering: Curriculum/Specification Mapping, Mark Scheme Pairing, Examiner Report Insights, Question Context Integrity Rules, Paper Builder Full UX, Section Management, Cover Page Builder, Differentiation Tools, Large Print/Accessibility Variants, Watermarking and Branding, Batch Paper Generation, Version History, Export Formats, Time Estimation, Paper QA/Review Mode, Question Search, Favourites and Collections, Usage Tracking, Specification Coverage Heatmap, Keyboard Shortcuts. Data model extended with SpecificationPoint, QuestionGroup, PaperBuild, PaperVersion, Collection, ExaminerInsight entities and numerous new Question fields. Crawler edge cases expanded. Development Priority Order restructured into 14 phases.

---

## Overview

### Purpose

This platform serves as a centralised, locally-hosted system for an institutional examination centre to:

1. Autonomously collect and index UK examination board PDFs (past papers, mark schemes, examiner reports, specimen papers).
2. Extract individual questions from those PDFs into a structured question database, paired with their mark scheme content.
3. Map every extracted question to its official curriculum specification point.
4. Enable operators and authorised users to build custom examination papers by selecting and assembling questions from the database.
5. Generate formatted, print-ready PDF output with high formatting fidelity across diverse question types.
6. Provide a catalogued search interface for browsing the full collection of source papers.
7. Equip teachers with curriculum coverage analytics and QA tools so every paper built is pedagogically sound.

### Problem Statement

UK exam papers are scattered across multiple exam board websites, each with different navigation structures and URL patterns. Beyond simple collection, the critical need is to disaggregate these papers into their constituent questions so that custom examination papers can be assembled from a database of individual questions — enabling the institution to create tailored mock papers, revision packs, and custom assessments without manual cutting, copying, or reformatting. Layered on top of that is the need to map those questions to curriculum specification points, pair them with mark scheme content, surface examiner report insights, and produce publication-quality output with proper QA safeguards.

### Scope Boundaries

**In scope:**
- Automated crawling of publicly accessible exam board resources
- PDF ingestion, metadata extraction, and local storage
- Question-level parsing, structured storage, and curriculum mapping
- Mark scheme content pairing per question
- Examiner report insight extraction and tagging
- Custom exam paper assembly UI with full UX detail
- Cover page builder, watermarking, branding
- Differentiation tools (Foundation/Higher tiered papers)
- Large print and accessibility variants
- Batch paper generation and version history
- Visual preview before export
- Multiple export formats (print PDF, screen PDF, mark scheme PDF, large print PDF, JSON)
- Paper QA review mode
- Full-text question search
- Favourites, collections, and usage tracking
- Specification coverage heatmap
- Admin interface for the private corpus
- Standard paper browsing and download

**Out of scope (initial release):**
- Cloud storage or any remote dependency
- Email notifications or async delivery queues
- Mobile native applications
- Accessibility features beyond the platform UI itself and the large print export variant
- Non-PDF format conversion (non-PDF resources are linked in their original format)
- Real-time collaborative paper building (multi-user simultaneous editing of the same draft)

### Target Exam Boards

| Board | Region | Key Qualifications |
|-------|--------|--------------------|
| AQA | England | GCSE, A-Level, AS-Level |
| OCR | England | GCSE, A-Level, AS-Level, Cambridge Nationals |
| Edexcel (Pearson) | England | GCSE, A-Level, AS-Level, IGCSE, BTEC |
| WJEC / Eduqas | Wales / England | GCSE, A-Level, AS-Level |
| CCEA | Northern Ireland | GCSE, A-Level, AS-Level |
| Cambridge International (CAIE) | International | IGCSE, AS-Level, A-Level |

---

## System Architecture Summary

The system is a locally-hosted web application with no cloud dependency. All data lives on local disk. The architecture comprises seven primary subsystems:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              LOCAL DISK STORE                                │
│  ┌──────────────────────────┐  ┌────────────────────────────────────────────┐│
│  │     PUBLIC SEGMENT       │  │              PRIVATE SEGMENT               ││
│  │  (scraped public exam    │  │  (institutional, restricted papers not     ││
│  │   board PDFs)            │  │   publicly available)                      ││
│  └──────────────────────────┘  └────────────────────────────────────────────┘│
└────────────────────────────────────┬─────────────────────────────────────────┘
                                     │
        ┌────────────────────────────┼───────────────────────┐
        │                            │                       │
┌───────▼───────┐          ┌─────────▼──────────┐  ┌────────▼─────────────┐
│   CRAWLER     │          │  QUESTION           │  │  CATALOGUE           │
│   SUBSYSTEM   │          │  EXTRACTION &       │  │  & SEARCH            │
│               │          │  ENRICHMENT         │  │  INTERFACE           │
│ Scheduled +   │          │  PIPELINE           │  │                      │
│ incremental   │          │                     │  │ Filter/browse        │
│ per board     │          │ PDF → Questions     │  │ source papers        │
└───────────────┘          │ + mark schemes      │  └──────────────────────┘
                           │ + spec mapping      │
                           │ + examiner insights │
                           └─────────┬───────────┘
                                     │
                            ┌────────▼────────┐
                            │  QUESTION DB    │
                            │  (structured    │
                            │   per-question  │
                            │   storage with  │
                            │   spec mapping, │
                            │   mark schemes, │
                            │   usage data)   │
                            └────────┬────────┘
                                     │
                            ┌────────▼────────┐
                            │  EXAM PAPER     │
                            │  BUILDER        │
                            │                 │
                            │ Search → Filter │
                            │ → Canvas → QA  │
                            │ → Export       │
                            └─────────────────┘
```

---

## User Personas and Journeys

### Persona 1: Student (Self-Study / Revision)

**Profile**: A-Level or GCSE student, working independently outside school. May be preparing for upcoming exams, revising weak topics, or practising under timed conditions.

**Goals**:
- Find past papers for their specific subjects and exam board quickly
- Know what topics they are weak on and target those
- Download papers for offline use (library, commute, no wifi)
- Access mark schemes alongside question papers to self-mark
- Track which papers they have already worked through

**Full Journey**:

1. Student arrives at the platform and sees the catalogue home page. They set subject and board preferences in their profile (e.g., AQA, A-Level Biology) — these pre-filter results on every subsequent visit.

2. Student searches "AQA A-Level Biology 2023" — results group all components (Papers 1, 2, 3), each with availability badges showing whether the mark scheme and examiner report are also available. The student can see at a glance which sets are complete.

3. Student clicks on a past paper resource group. The resource detail view shows the paper, its paired mark scheme, and the examiner report, all available for download as individual files or as a single ZIP pack labelled "Complete Set."

4. Student marks the paper as a favourite and tags it with a note (e.g., "Attempt 1 — struggled with genetics"). Favourites are persisted in their profile.

5. Student returns after sitting the paper and finds the mark scheme in the same resource group. Because mark schemes are displayed alongside questions in the resource detail view, there is no hunting across different pages.

6. For revision targeting, the student uses the question browser (read-only for students, no builder access): they filter by Subject=Biology, Spec Point=4.3.2 Cell Division, and browse all available questions on that topic, seeing the question text, any diagrams, and the number of marks. This helps them see how a topic has been examined across multiple years and papers.

7. For offline revision, the student creates a download pack scoped to "AQA A-Level Biology, 2018–2023, all paper types" — a ZIP is generated with a clean folder hierarchy and a manifest.

**Key UX Requirements for Students**:
- Mark schemes must be discoverable immediately from the paper's resource group — never buried
- The question browser (filtered view) must be available in a read-only mode without builder access
- Download packs must work offline (no streaming dependency)
- Favourite and "already accessed" states must persist across sessions

---

### Persona 2: Classroom Teacher

**Profile**: Secondary school teacher responsible for delivering GCSE or A-Level content. Builds custom assessments, sets homework papers, creates mock exams, and needs to track spec coverage across everything they set.

**Goals**:
- Build targeted assessments on specific topics or spec points
- Produce print-ready papers with separate mark schemes for easy marking
- Generate mock exams at the right difficulty and length
- Produce differentiated papers (Foundation and Higher) from one build session
- Know which specification points have and have not been covered in the papers they've set

**Full Journey**:

1. Teacher opens the Paper Builder. They create a new paper titled "Year 11 Autumn Mock — Higher." They set subject = Mathematics, level = GCSE Higher, and duration = 90 minutes.

2. In the left question browser, the teacher uses filter chips to narrow: Board=AQA, Subject=Maths, Level=GCSE, Tier=Higher, Spec Points=Algebra. The question list populates with relevant cards. Each card shows a thumbnail preview, marks badge, year/board badge, spec point tag, and a subtle "already used" indicator if the question has appeared in a previously built paper.

3. The teacher hovers over a question card to see a full expanded preview including any equations (rendered via KaTeX), embedded diagrams, and a toggle to view the mark scheme content for that question.

4. The teacher drags questions from the browser onto the canvas. The marks counter at the top of the canvas updates live. The right panel shows a paper summary: total marks, estimated duration (calculated at 1 mark/minute), spec points covered so far, and spec points not yet covered.

5. As the teacher adds questions, the Specification Coverage panel on the right updates in real time — showing a compact list of spec codes covered and flagging any important topics (based on the selected subject) that have no questions yet.

6. The teacher activates "Tiered Paper" mode and marks some questions as Higher-only, some as Foundation-only, and leaves the rest as shared. The system will produce two separate output PDFs from this single build session.

7. The teacher adds a Section A (multiple choice) and Section B (structured questions), assigning questions to the appropriate sections. Marks per section are auto-calculated and shown in the section header.

8. The teacher uses the Cover Page Builder to configure the paper: school name, subject, paper number, date, duration, total marks, and candidate detail boxes (Name / Candidate Number / Centre Number). The school logo is uploaded.

9. Before export, the teacher triggers QA Review. The system runs checks: all multi-part questions intact, no duplicate questions, all questions have mark schemes, all images rendering, time estimate reasonable (87 minutes for 87-mark paper — within range). QA report shows all green.

10. The teacher exports: Paper PDF (print-ready), Mark Scheme PDF (separate document), and optionally an Interleaved version (question then answer on alternating pages). For the tiered paper, four PDFs are generated: Foundation Paper, Foundation Mark Scheme, Higher Paper, Higher Mark Scheme.

11. The teacher saves the paper as "Version 1 — First Draft" and later returns, makes edits, and saves "Version 2 — After HoD Review."

**Key UX Requirements for Teachers**:
- Spec coverage must be visible and updating during the build, not just at the end
- Mark scheme PDF generation is a first-class export, not an afterthought
- Tiered (Foundation/Higher) paper mode must be a single build session, not two separate builds
- QA review must block export on critical failures (broken images, missing mark schemes)
- Version history with named snapshots

---

### Persona 3: Private Tutor

**Profile**: Works with individual students one-to-one. Needs to target specific weak areas per student. Builds focused mini-tests (5–15 questions) rather than full mock papers. Needs to track which questions have already been used with which student to avoid repetition.

**Goals**:
- Find questions on a precise topic or spec point for one student's weak area
- Build short, targeted mini-tests quickly
- Track what questions have been used with each student
- Keep a personal library of favourite questions, organised by topic
- Reuse question banks across multiple students without accidental repetition

**Full Journey**:

1. Tutor opens the Paper Builder and creates a new paper titled "Jamie — Differentiation Mini-Test." They set subject=Maths, level=A-Level, and target marks=20.

2. In the question browser, the tutor filters by Spec Point=Calculus>Differentiation and adds a secondary filter "Not used with Jamie in last 12 months." This surfaces only questions that are fresh for this student. (Usage tracking is per-user and per-student if the tutor maintains separate student profiles.)

3. The tutor browses question cards, starring individual questions they want to keep for future use ("add to favourites"). They create a Collection named "Differentiation — A-Level" and add the starred questions to it.

4. The tutor builds a 5-question, 20-mark paper. No sections needed; the paper is simple. They configure a minimal cover page with just the student's name and the date.

5. The tutor exports a compact PDF: no candidate detail boxes, no watermark, no school logo. Just the questions and a separate mark scheme.

6. After the session, the usage tracking records that those 5 questions were used with "Jamie" on this date. Next time the tutor filters for Jamie, those questions appear greyed in the browser (or are filtered out if the "not used recently" filter is active).

7. Over time, the tutor's Collections page shows all their saved question sets, labelled and organised. They can share a collection with a colleague (if multi-user sharing is enabled).

**Key UX Requirements for Tutors**:
- Per-student usage tracking so the tutor can avoid question fatigue
- Named Collections for organising reusable question banks by topic or student
- Lightweight export mode (minimal cover page, no institutional branding required)
- "Not used in last N months" filter is a first-class search option

---

### Persona 4: Exam Centre Administrator

**Profile**: Manages the formal examination process at an approved exam centre. Responsible for producing official-looking mock examination papers for internal use, managing printing logistics, and ensuring papers are properly formatted with candidate details, cover pages, watermarks, and batch variants.

**Goals**:
- Produce batch paper variants (e.g., 5 randomised versions of the same paper for anti-cheating)
- Ensure all papers have proper cover pages, candidate detail boxes, watermarks, and confidentiality markings
- Manage print output: crop marks, high-resolution, print-ready
- Control access: papers marked DRAFT until finalised, then marked FINAL
- Maintain a record of all papers produced, with version history and audit trail

**Full Journey**:

1. Administrator logs in with Administrator role, giving access to the full admin interface plus all paper builder features including private corpus questions.

2. Administrator opens the Paper Builder and builds a full-length mock paper. They use the QA review before any export to confirm everything is correct.

3. Administrator opens the Cover Page Builder: adds the institution's name and logo, sets the paper as "Mock Examination — Not for Distribution," adds the candidate detail box (Name / Candidate Number / Centre Number / Date of Birth), and sets the confidentiality marking to "CONFIDENTIAL — MOCK EXAM."

4. Administrator activates Watermarking: "DRAFT" watermark appears on all pages while the paper is in Draft status. Once finalised and approved, the watermark switches to the school name only.

5. Administrator uses Batch Paper Generation to produce 5 variants of the same paper with randomised question order (for different rows in the exam hall). Each variant PDF is labelled "Variant A," "Variant B," etc. on the cover page.

6. Administrator exports all variants with print-ready settings: high resolution, bleed/crop marks enabled, fonts embedded. Each variant is saved to the exports directory.

7. Administrator reviews the paper's version history and the QA report for the final version before sending to print.

8. All paper builds are logged with timestamps, the generating user, and the export record, forming an audit trail.

**Key UX Requirements for Exam Centre Administrators**:
- Watermarking with Draft/Final state control
- Batch generation (N variants from one paper) is a single-click operation
- Print-ready PDF export with bleed/crop marks
- Full audit trail: version history, who built it, when it was exported
- Candidate detail box is configurable on the cover page

---

## User Scenarios and Testing

### Primary User Stories

**US-001**: As a student, I want to search for past papers by subject, exam board, and year so that I can practise for my upcoming exams.

**US-002**: As a teacher, I want to filter the question database by exam board, subject, topic, question type, spec point, and marks so that I can assemble a targeted custom mock paper.

**US-003**: As a teacher, I want to drag and reorder selected questions before generating a PDF so that the paper has a logical structure.

**US-004**: As a teacher, I want to preview the assembled paper before exporting it so that I can verify formatting and layout.

**US-005**: As a teacher, I want to export a custom paper as a print-ready PDF so that I can reproduce it for a class.

**US-006**: As a tutor, I want to save favourite questions into named collections and download individual PDFs so that I can prepare offline revision materials.

**US-007**: As an administrator, I want to monitor the crawl status and review flagged resources so that the catalogue stays accurate and complete.

**US-008**: As an administrator, I want to upload private papers through the admin interface so that restricted institutional materials are available in the paper builder alongside public resources.

**US-009**: As any user, I want the system to automatically collect and organise new papers as they are published so that the catalogue stays current.

**US-010**: As a teacher, I want to configure section structure, total marks, and paper metadata before export so that the generated paper looks like an official examination paper.

**US-011**: As a teacher, I want to see which specification points are covered by the paper I am building, and which are missing, so that I can ensure adequate curriculum coverage.

**US-012**: As a teacher, I want to export a separate mark scheme PDF alongside the question paper so that I can mark student responses easily.

**US-013**: As a tutor, I want to see which questions I have already used with a specific student so that I can avoid giving them the same questions twice.

**US-014**: As a teacher, I want to build a Foundation and Higher version of the same mock paper simultaneously, sharing some questions and differentiating others, without duplicating my effort.

**US-015**: As an exam centre administrator, I want to generate multiple variants of the same paper with randomised question order so that students sitting side-by-side cannot easily copy answers.

**US-016**: As a teacher, I want a QA review of my paper before export so that I can catch errors (missing mark schemes, broken images, duplicate questions) before the paper goes to students.

**US-017**: As a teacher, I want to save named versions of a paper (e.g., "Version 1 — Draft," "Version 2 — After Review") and restore previous versions if needed.

**US-018**: As an examiner, I want to see what insights the examiner report recorded for a question so that I can build papers that test the areas students historically find difficult.

**US-019**: As a student, I want to search for questions by keyword (e.g., "photosynthesis") so that I can find practice questions on a topic quickly.

**US-020**: As an administrator, I want a batch generation job that produces N entirely different papers from the same filter criteria so that different classes receive different papers.

### Acceptance Scenarios

1. **Given** a user searches for "AQA GCSE Maths 2023", **When** results are displayed, **Then** all matching papers, mark schemes, and examiner reports for AQA GCSE Mathematics 2023 appear, grouped by component and paper number, sourced from local disk.

2. **Given** a teacher opens the paper builder and filters by Board=AQA, Subject=Mathematics, Topic=Algebra, Type=Structured, **When** they submit the filter, **Then** all questions matching those criteria appear with their mark allocation, spec point tag, and a thumbnail preview.

3. **Given** a teacher has selected 10 questions and reordered them, **When** they click "Preview", **Then** a real-time rendered preview accurately reflects the final print layout including question numbering, mark annotations, spacing, any embedded diagrams, and rendered equations.

4. **Given** a teacher clicks "Export PDF", **When** the PDF is generated, **Then** it is saved to the local disk and offered for download, formatted to match standard examination paper conventions with the configured cover page, duration, and section structure.

5. **Given** the crawler encounters a PDF that has already been catalogued (matching SHA-256 hash), **When** deduplication runs, **Then** only one canonical entry exists in the catalogue with both source URLs recorded.

6. **Given** a paper URL returns a 404 error during a crawl, **When** the crawler processes it, **Then** the paper is flagged "Unavailable" and retained with its last-known-good URL.

7. **Given** a user applies multiple filters (board + subject + year + tier), **When** results are returned, **Then** only papers matching all applied filters are shown, with a total result count.

8. **Given** an administrator uploads a private paper via the admin interface, **When** the upload completes, **Then** the paper is stored in the private segment, triggers question extraction, and becomes available in the paper builder restricted to authorised users.

9. **Given** a question contains an embedded diagram, **When** it is selected in the paper builder and previewed, **Then** the diagram renders correctly in the preview and in the exported PDF.

10. **Given** the crawler runs a full crawl on a Sunday night, **When** it completes, **Then** a crawl log records all new resources discovered, resources updated, and errors encountered, accessible via the admin dashboard.

11. **Given** a teacher adds a multi-part question (Q3a, Q3b, Q3c) to a paper, **When** they add Q3a, **Then** the system automatically adds Q3b and Q3c as a group, and warns if the user attempts to remove only one part.

12. **Given** a teacher triggers QA Review, **When** the QA report runs, **Then** it checks for: incomplete multi-part questions, duplicate questions, missing mark schemes, unrendered images, unreasonable time estimates, and insufficient spec coverage, producing a pass/fail report with blocking failures highlighted.

13. **Given** a tutor filters questions with "Not used with this student in the last 6 months", **When** results display, **Then** previously used questions appear greyed with "Last used [date]" and do not appear in the default result list unless the filter is cleared.

14. **Given** a teacher activates Tiered Paper mode and marks questions as Foundation-only, Higher-only, or Shared, **When** they export, **Then** the system produces two separate PDFs: one containing Foundation-only and Shared questions, one containing Higher-only and Shared questions.

15. **Given** an administrator uses Batch Generation to produce 5 variants, **When** the batch completes, **Then** 5 PDFs are saved, each with a unique variant label on the cover page and a randomised question order within sections.

### Edge Cases

- **Broken links**: Crawler encounters 404, 403, 500, or timeout on a previously valid URL.
- **Renamed files**: A PDF filename changes between crawl cycles but the content is identical.
- **Format changes**: Exam boards restructure their websites, changing URL patterns or page layouts — admin is alerted rather than silent failure occurring.
- **Regional variants**: Same subject has different papers for England, Wales, Northern Ireland.
- **Rate limiting**: Exam board servers throttle or block requests from automated crawlers.
- **Partial PDFs**: Corrupted or incomplete downloads.
- **Non-PDF resources**: Some boards host papers in Word or HTML format.
- **Historical format variation**: Older papers use different naming conventions or qualification structures.
- **Complex question layouts**: Questions with multi-part sub-questions, tables, diagrams, or formula sets spanning multiple pages.
- **Ambiguous question boundaries**: PDF parsing cannot determine with certainty where one question ends and another begins.
- **Low-confidence metadata**: Extracted metadata falls below the confidence threshold and requires admin review.
- **robots.txt changes**: A board updates their robots.txt to disallow the crawler path — system reads, logs the change, and pauses crawling that domain pending operator decision.
- **Board website redesign**: URL structure changes between crawl cycles — system logs structural anomalies and alerts the admin dashboard rather than silently failing.
- **PDF version correction**: A board republishes a corrected version of a paper at the same URL — checksum detects the change, old version is archived, new version ingested.
- **Pre-reform questions**: Questions from papers pre-dating the 2017 curriculum reform are tagged accordingly and spec-mapped only to legacy specification points, not current spec points.

---

## Requirements

### Functional Requirements

#### Crawler System

- **FR-001**: System MUST crawl all six target exam board websites to discover PDF resources from publicly accessible pages only, with no credential passing.
- **FR-002**: System MUST identify and collect: past papers, mark schemes, examiner reports, specimen papers, and grade boundary documents.
- **FR-003**: System MUST handle paginated content on exam board websites, following all pagination links to discover the complete resource set.
- **FR-004**: System MUST detect login-gated content, recording resource metadata and the URL where it is accessible, and flag it as "Login Required" without attempting to bypass authentication.
- **FR-005**: System MUST extract metadata from PDF filenames using board-specific regex patterns.
- **FR-006**: System MUST extract supplementary metadata from PDF page content (header text, copyright notices, subject titles) when filename parsing yields incomplete results.
- **FR-007**: System MUST perform deduplication using SHA-256 hash comparison.
- **FR-008**: System MUST implement polite crawling: read and log robots.txt, use the honest User-Agent string `ExamPaperCollector/1.0`, apply configurable per-domain request delays (default: 1 request/second), and implement exponential backoff on HTTP 429 responses. Where robots.txt disallows a path, the system logs this and requires explicit operator override (documented in the crawl config) before proceeding.
- **FR-009**: System MUST support a weekly full crawl schedule plus a daily incremental crawl during defined exam seasons (April-June, October-November). Crawl schedules are configurable per board, reflecting that different boards release resources at different times post-exam season.
- **FR-010**: System MUST maintain a crawl log recording successes, failures, new discoveries, and changes per crawl cycle, accessible via the admin dashboard.
- **FR-011**: System MUST support crawl resume from last successful checkpoint on failure.
- **FR-012**: System MUST store all collected PDFs to the local public segment of the disk store.
- **FR-013**: System MUST track PDF version history: if a PDF at a known URL changes (detected by SHA-256 change), the previous version is archived and a new version record is created.
- **FR-014**: System MUST display a Crawl Health Dashboard per board: last crawl time, success rate, new resources found, errors encountered.
- **FR-015**: System MUST alert the admin dashboard when a board's URL structure appears to have changed (structural anomaly detection) rather than silently failing.

#### Question Extraction Pipeline

- **FR-016**: System MUST process each ingested PDF through a question extraction pipeline after storage.
- **FR-017**: The extraction pipeline MUST parse PDFs to identify individual questions and their boundaries.
- **FR-018**: Each extracted question MUST be stored with a full metadata record (see Question Database Schema).
- **FR-019**: The pipeline MUST handle multi-part questions by storing the parent question and sub-questions as a linked QuestionGroup — sub-questions MUST never be stored or served as independent orphan records.
- **FR-020**: The pipeline MUST extract and store embedded images, diagrams, and tables as part of the question record.
- **FR-021**: The pipeline MUST assign a question type classification: Multiple Choice (MCQ), Structured, Extended Writing, Diagram-Based, Calculation, or Data Response.
- **FR-022**: Questions with an extraction confidence score below 0.7 MUST be flagged for admin review and MUST NOT be included in the paper builder until reviewed.
- **FR-023**: The pipeline MUST be re-runnable on already-processed PDFs to incorporate extraction rule improvements without losing existing reviewed records.
- **FR-024a**: The extraction pipeline MUST detect and extract mathematical equations and formulas within question boundaries, storing them in structured format (LaTeX preferred; MathML acceptable as alternative).
- **FR-024b**: Equation extraction MUST handle: inline equations, display/block equations, fractions, exponents, integrals, sigma notation, Greek letters, chemical formulae, and statistical notation.
- **FR-024c**: Where an equation cannot be parsed into structured format, the pipeline MUST fall back to storing a high-resolution image crop of that equation region, flagged as `equation_fallback_image`.
- **FR-024d**: The extraction pipeline MUST detect image regions within question boundaries and extract them as high-resolution crops linked to their parent question record.
- **FR-024e**: The pipeline MUST classify each detected image by inferred type: LineGraph, BarChart, PieChart, ScatterPlot, GeographicMap, BiologicalDiagram, CircuitDiagram, GeometricFigure, DataTableImage, SourceDocument, Photograph, Other.
- **FR-024f**: The pipeline MUST detect and classify companion reference documents (formula sheets, data booklets, resource booklets, reading passages) as `document_type: ReferenceSupplement` rather than processing them as question-bearing papers.
- **FR-024g**: Formula sheet PDFs classified as `ReferenceSupplement` MUST be further processed to extract individual formulas into the Formula Library, tagged by subject, topic, and exam board.

#### Specification Mapping

- **FR-025**: Every extracted question MUST be mapped to one or more official specification points from the SpecificationPoint entity for its board, subject, and qualification level.
- **FR-026**: Specification mapping MUST be performed as an AI-assisted tagging step followed by admin review for low-confidence mappings.
- **FR-027**: Questions from papers predating the 2017 curriculum reform MUST be tagged as pre-reform and mapped only to legacy specification points.
- **FR-028**: The system MUST maintain a versioned SpecificationPoint library per board/subject/level (pre-2017 and post-2017 reform versions as a minimum).

#### Mark Scheme Pairing

- **FR-029**: Every question record MUST be linked to its paired mark scheme content (extracted text and/or structured content from the corresponding mark scheme PDF).
- **FR-030**: The extraction pipeline MUST attempt to pair mark scheme content automatically based on question number and source paper matching.
- **FR-031**: The paper builder MUST allow export of a separate Mark Scheme PDF companion document.
- **FR-032**: The paper builder MUST support an interleaved export mode: question page followed by mark scheme page, alternating.

#### Examiner Report Insights

- **FR-033**: Examiner report PDFs MUST be processed to extract key insights per question: common errors, misconceptions, and examiner commentary.
- **FR-034**: Extracted insights MUST be stored as ExaminerInsight records linked to their associated Question record.
- **FR-035**: Examiner insights MUST be surfaced in the admin/teacher question view as optional expandable hints.
- **FR-036**: Examiner insights MUST NOT appear on student-facing paper output or the student question browser.

#### Question Context Integrity

- **FR-037**: Multi-part questions (Q3a, Q3b, Q3c) MUST always be stored as a QuestionGroup and MUST never be split across different papers.
- **FR-038**: When a user adds one part of a multi-part question to a paper, the system MUST automatically add all remaining parts.
- **FR-039**: Context-dependent questions that share stimulus material MUST be stored as a QuestionGroup with the stimulus material attached.
- **FR-040**: Stimulus material MUST always render before its dependent questions in preview and export.
- **FR-041**: The user MUST be warned before removing any part of a multi-part QuestionGroup from a paper.

#### Catalogue Search and Filtering

- **FR-042**: System MUST allow users to filter source papers by: exam board, subject, qualification level, year, session, tier, component, and document type.
- **FR-043**: System MUST support combining multiple filters simultaneously with AND logic.
- **FR-044**: System MUST display total count of matching resources when filters are applied.
- **FR-045**: System MUST provide free-text search across resource titles and metadata.
- **FR-046**: System MUST group related resources (paper + mark scheme + examiner report) in the results view.
- **FR-047**: System MUST display availability status badges (Available, Login Required, Unavailable) on each resource.

#### Full-Text Question Search

- **FR-048**: System MUST provide full-text search across all question content, including extracted text, equation textual representation, and image alt-text/captions.
- **FR-049**: Search results MUST be ranked by relevance.
- **FR-050**: Search MUST support keyword queries (e.g., "photosynthesis", "integration by parts", "supply and demand").

#### Favourites and Collections

- **FR-051**: System MUST allow users to star individual questions as favourites.
- **FR-052**: System MUST allow users to create named Collections of questions (e.g., "Year 11 Mock Bank", "Hard Genetics Questions").
- **FR-053**: System MUST allow adding questions to Collections from the question browser or from a paper build.
- **FR-054**: Collections MUST be shareable between users if multi-user sharing is enabled by the administrator.
- **FR-055**: System MUST allow users to mark individual source papers as favourites (existing behaviour retained).
- **FR-056**: System MUST persist all favourites and collections across sessions.

#### Usage Tracking

- **FR-057**: System MUST record every question's usage in paper builds: last used date, times used count, and which papers it was used in.
- **FR-058**: Question browser MUST display "Last used" date and "Times used" count per question for the current user.
- **FR-059**: Question browser filter MUST include "Not used in last N months" as a selectable filter option.
- **FR-060**: For private tutors managing multiple students, usage tracking MUST be associable with a named student profile so that per-student usage history is maintained.

#### Exam Paper Builder

- **FR-061**: The paper builder layout MUST comprise: left sidebar (question browser + filter chips), main canvas (paper assembly), right panel (paper settings + marks summary + spec coverage).
- **FR-062**: Filter chips in the question browser MUST include: Board, Subject, Qualification Level, Year, Topic/Spec Point, Marks, Question Type, Difficulty, Has Diagram, Has Equation, Has Mark Scheme, Not Used Recently.
- **FR-063**: Question cards in the browser MUST show: tiny rendered preview thumbnail, marks badge, type icon, year/board badge, spec point tag, and an "already used" indicator if the question is already on the current paper.
- **FR-064**: Hovering or clicking a question card MUST expand to show the full rendered question including equations, images, and a mark scheme toggle.
- **FR-065**: Users MUST be able to drag question cards from the browser to the canvas to add them.
- **FR-066**: The canvas MUST show questions in order with: auto-assigned question number, marks, drag handle, delete button, section label indicator.
- **FR-067**: A marks counter MUST be prominently displayed at the top of the canvas, updating live as questions are added or removed.
- **FR-068**: "Smart Suggest" mode: based on topics and marks already on the paper, the system MUST suggest complementary questions to balance spec coverage and marks, displayable on demand.
- **FR-069**: Duplicate/similar detection: when a question is added that is very similar to an existing one on the paper, the system MUST display a warning.
- **FR-070**: Question numbering MUST auto-renumber all questions when questions are reordered or deleted.
- **FR-071**: Answer space calibration: the system MUST auto-size answer lines/boxes based on marks and question type. Users MUST be able to override answer space per question.
- **FR-072**: System MUST allow users to configure paper-level metadata: paper title, exam board attribution, subject, date, duration, and instructions.
- **FR-073**: System MUST allow saving an in-progress paper assembly as a draft with version history.
- **FR-074**: System MUST allow loading and editing a previously saved draft.
- **FR-075**: System MUST respect private/public segmentation: private corpus questions are only accessible to authorised users.

#### Section Management

- **FR-076**: Papers MUST support division into named sections (Section A, Section B, etc.).
- **FR-077**: Each section MUST have: name (editable), instructions (editable), marks allocation (auto-calculated from contained questions), and question type descriptor (e.g., "Multiple Choice").
- **FR-078**: Sections MUST be reorderable via drag-and-drop.
- **FR-079**: Marks per section MUST be auto-calculated and displayed in the section header on the canvas and in the preview.

#### Cover Page Builder

- **FR-080**: The paper builder MUST include a Cover Page Builder that auto-generates a cover page for the exported paper.
- **FR-081**: The cover page MUST include configurable fields: subject name, paper number/component, exam board logo (optional upload), date, time allowed, total marks, and general instructions to candidates (editable from a template).
- **FR-082**: The cover page MUST include an optional candidate details box with fields: Name, Candidate Number, Centre Number. Each field is toggleable.
- **FR-083**: School/centre name and logo MUST be uploadable and displayed on the cover page.
- **FR-084**: The cover page MUST support custom instructions or notices (e.g., "Calculator not permitted," "Answer all questions in Section A").

#### Differentiation Tools

- **FR-085**: The paper builder MUST support a "Tiered Paper" mode for simultaneous Foundation and Higher paper builds.
- **FR-086**: In Tiered Paper mode, each question on the canvas MUST be individually markable as: Foundation-only, Higher-only, or Shared.
- **FR-087**: Exporting in Tiered Paper mode MUST produce two separate output PDFs: one containing Foundation-only and Shared questions, one containing Higher-only and Shared questions.
- **FR-088**: Both tier PDFs MUST have consistent section structure and question numbering within their respective tier output.

#### Large Print and Accessibility Variants

- **FR-089**: The paper builder MUST offer a "Large Print Version" one-click export that regenerates the paper with increased font size, increased line spacing, and modified layout for SEN/accessibility needs.
- **FR-090**: The large print variant MUST comply with UK examination accessibility modification guidelines.

#### Watermarking and Branding

- **FR-091**: Users MUST be able to add a school/centre name as a watermark or header/footer on every page of the exported paper.
- **FR-092**: Confidentiality marking options MUST include: "DRAFT", "NOT FOR DISTRIBUTION", "MOCK EXAM", "CONFIDENTIAL", and a custom text option.
- **FR-093**: Papers MUST have a Draft/Final status. In Draft status, a "DRAFT" watermark is applied by default. In Final status, the watermark reverts to the school branding watermark (or none, if not configured).

#### Batch Paper Generation

- **FR-094**: The paper builder MUST support generating N variants of a paper from the same question pool with randomised question order within sections (for anti-cheating in class settings).
- **FR-095**: Each variant MUST be labelled with its variant identifier (Variant A, Variant B, etc.) on the cover page.
- **FR-096**: The paper builder MUST support generating N entirely different papers from the same topic/spec point filter criteria, drawing from the question bank without repetition between variants.

#### Version History

- **FR-097**: Every paper build MUST be saved with version history. Each save creates a new version snapshot.
- **FR-098**: Users MUST be able to name versions (e.g., "Version 1 — First Draft", "Version 2 — After Review").
- **FR-099**: A diff view MUST show what changed between two selected versions (questions added/removed, order changes, metadata changes).
- **FR-100**: Users MUST be able to restore a previous version of a paper.

#### Visual Preview System

- **FR-101**: System MUST provide a real-time visual preview of the assembled paper that accurately represents the final print layout.
- **FR-102**: The preview MUST render all question types correctly.
- **FR-103**: The preview MUST display correct question numbering, section headings, mark allocations, and paper-level header/footer.
- **FR-104**: The preview MUST update live as questions are added, removed, or reordered.
- **FR-105**: The preview MUST accurately represent page breaks and multi-page layout.

#### PDF Export Engine

- **FR-106**: System MUST generate a formatted PDF from the assembled paper that matches the preview exactly.
- **FR-107**: The exported PDF MUST support high formatting diversity across all question types.
- **FR-108**: The exported PDF MUST include a formatted cover page per the Cover Page Builder configuration.
- **FR-109**: The exported PDF MUST be saved to the local disk and made available for download.
- **FR-110**: System MUST support direct print from the preview without requiring intermediate PDF download.

#### Export Formats

- **FR-111**: Export MUST support: Print-ready PDF (high resolution, with optional bleed/crop marks); Screen-optimised PDF (smaller file size, no bleed); Mark Scheme PDF (separate document); Interleaved PDF (question page, mark scheme page, alternating); Large Print PDF; Structured JSON export of the paper build.
- **FR-112**: All export formats MUST be available from the paper builder export panel as individually selectable options.

#### Time Estimation

- **FR-113**: Based on total marks, the system MUST auto-estimate recommended exam duration using the UK standard of approximately 1 mark per minute for GCSE and A-Level.
- **FR-114**: The time estimate MUST be displayed in the paper summary panel and optionally displayed on the cover page.

#### Paper QA / Review Mode

- **FR-115**: Before export, users MUST be able to run a QA check that verifies: total marks correct; all multi-part questions intact; no duplicate questions; all questions have paired mark schemes; all images rendering correctly; all equations rendering correctly; time estimate is reasonable; spec coverage is adequate.
- **FR-116**: The QA report MUST display pass/fail indicators per check.
- **FR-117**: Export MUST be blocked on critical failures (e.g., broken image reference, incomplete multi-part group, missing mark scheme where mark scheme export is requested).
- **FR-118**: Non-critical warnings (e.g., low spec coverage) MUST be shown but MUST NOT block export.

#### Admin Interface

- **FR-119**: System MUST provide an admin dashboard displaying crawl status, schedule, and recent crawl logs.
- **FR-120**: The admin interface MUST allow administrators to trigger manual crawl runs.
- **FR-121**: The admin interface MUST allow administrators to review and approve flagged resources.
- **FR-122**: The admin interface MUST allow administrators to upload papers directly to the private corpus segment.
- **FR-123**: The admin interface MUST allow administrators to manually edit metadata for any catalogued resource.
- **FR-124**: The admin interface MUST allow administrators to manually correct or annotate extracted questions.
- **FR-125**: The admin interface MUST display storage usage for both public and private segments.
- **FR-126**: Access to the admin interface MUST be restricted to administrator accounts.
- **FR-127**: The admin interface MUST include a Specification Map management view: add, edit, and version SpecificationPoint records; review AI-tagged spec mappings.
- **FR-128**: The admin interface MUST include an ExaminerInsight review queue: review, edit, and approve extracted examiner report insights before they are displayed to teachers.

#### Download

- **FR-129**: System MUST allow users to download individual source PDFs from the local store.
- **FR-130**: System MUST allow users to create and download packs as ZIP files of multiple source PDFs, defined by filter scope.
- **FR-131**: Download packs MUST use a clear folder hierarchy: `[Board]/[Subject]/[Year]/[Component]-[Type].pdf`.
- **FR-132**: Download packs MUST include a `manifest.txt` listing all contents with metadata.

### Non-Functional Requirements

- **NFR-001**: The web interface MUST load within 3 seconds on the local network.
- **NFR-002**: Search and filter results MUST return within 1 second.
- **NFR-003**: The system MUST support at least 500 concurrent users.
- **NFR-004**: The crawler MUST NOT exceed 1 request per second per domain by default; this value is configurable per board.
- **NFR-005**: The system MUST be available 99.5% of the time during UK school term dates.
- **NFR-006**: The PDF export engine MUST generate a complete custom paper within 10 seconds for papers up to 30 questions.
- **NFR-007**: The system MUST operate entirely from local disk with no external API or cloud dependencies at runtime.
- **NFR-008**: Functionality is the explicit development priority. UI polish and visual design are secondary to data pipeline completeness and paper-building logic correctness.
- **NFR-009**: Batch paper generation of 5 variants MUST complete within 60 seconds.
- **NFR-010**: The large print PDF export MUST complete within 15 seconds for papers up to 30 questions.

---

## Data Model

### Core Entities

#### Resource (Source Paper)

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| title | String | Normalised display title |
| original_filename | String | Original filename from source |
| exam_board | Enum | AQA, OCR, Edexcel, WJEC, CCEA, CAIE |
| subject | String | Normalised subject name |
| subject_code | String | Board-specific subject code |
| qualification_level | Enum | GCSE, AS-Level, A-Level, IGCSE |
| year | Integer | Examination year |
| session | Enum | January, May/June, October/November, Specimen |
| tier | Enum | Foundation, Higher, Core, Extended, null |
| component | String | Paper/component identifier |
| document_type | Enum | PastPaper, MarkScheme, ExaminerReport, SpecimenPaper, GradeBoundaries, ReferenceSupplement |
| source_url | String | Original URL where the PDF was found |
| alternate_urls | List\<String\> | All additional source URLs (mirrors, renames) |
| local_path | String | Path on local disk |
| segment | Enum | Public, Private |
| file_hash | String | SHA-256 hash of the PDF content |
| file_hash_history | List\<HashVersion\> | Previous hashes if the file content changed at the same URL |
| file_size_bytes | Long | Size of the PDF file in bytes |
| availability_status | Enum | Available, LoginRequired, Unavailable, Moved |
| last_verified | DateTime | When the URL was last verified |
| first_discovered | DateTime | When the crawler first found this resource |
| metadata_confidence | Float | Confidence score 0.0-1.0 for extracted metadata |
| extraction_status | Enum | Pending, InProgress, Completed, Failed, FlaggedForReview |
| region | Enum | England, Wales, NorthernIreland, International |
| is_pre_reform | Boolean | True if this paper predates the 2017 curriculum reform |

#### ResourceGroup

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| resources | List\<Resource\> | Grouped related resources |
| board | Enum | Exam board |
| subject | String | Subject |
| year | Integer | Year |
| component | String | Component identifier |

#### SpecificationPoint

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| exam_board | Enum | AQA, OCR, Edexcel, WJEC, CCEA, CAIE |
| subject | String | Normalised subject name |
| qualification_level | Enum | GCSE, AS-Level, A-Level, IGCSE |
| code | String | Official specification point code (e.g., "4.3.2") |
| description | String | Human-readable description of the specification point |
| spec_version | Enum | PreReform2017, PostReform2017, Current |
| parent_code | String | Parent specification point code (for hierarchical structure); null for top-level |
| is_active | Boolean | Whether this spec point is on the current live specification |
| created_at | DateTime | When this record was created |
| updated_at | DateTime | Last modified timestamp |

#### QuestionGroup

Groups multi-part questions and questions sharing a stimulus. Ensures integrity: all members must stay together.

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| group_type | Enum | MultiPart, SharedStimulus |
| stimulus_text | Text | Shared stimulus text (passage, data set, scenario); null if no shared stimulus |
| stimulus_images | List\<ImageAsset\> | Images forming part of the shared stimulus |
| question_ids | List\<UUID\> | Ordered list of Question IDs in this group |
| source_resource_id | UUID | Source paper this group came from |
| created_at | DateTime | When this record was created |

#### ExaminerInsight

Key insights extracted from examiner reports, linked to individual questions.

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| question_id | UUID | Reference to the associated Question record |
| source_resource_id | UUID | Reference to the ExaminerReport Resource |
| insight_text | Text | Extracted insight (e.g., "Most candidates failed to distinguish between X and Y") |
| insight_type | Enum | CommonError, Misconception, ExaminerAdvice, HighPerformance, Other |
| review_status | Enum | PendingReview, AdminApproved, AdminRejected |
| created_at | DateTime | When this record was created |

#### PaperBuild

Replaces and extends the former CustomPaperDraft entity with richer build metadata.

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| title | String | Custom paper title |
| subject | String | Subject |
| board_attribution | String | Exam board attribution text |
| qualification_level | Enum | GCSE, AS-Level, A-Level, IGCSE |
| tier | Enum | Foundation, Higher, Mixed, null |
| tiered_mode | Boolean | Whether Foundation/Higher tiered paper mode is active |
| date | String | Paper date string |
| duration_minutes | Integer | Examination duration in minutes (may be auto-estimated) |
| instructions | String | Paper instructions text |
| sections | List\<PaperSection\> | Ordered list of sections |
| total_marks | Integer | Computed sum of all question marks |
| status | Enum | Draft, Final, Archived |
| watermark_text | String | Watermark/confidentiality marking text; null if none |
| cover_page_config | JSON | Cover page builder configuration |
| reference_supplement_id | UUID | Attached ReferenceDocument; null if none |
| created_by | UUID | User who created this paper build |
| current_version_id | UUID | Reference to the current PaperVersion |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last modified timestamp |

#### PaperVersion

A snapshot of a PaperBuild at a specific point in time, supporting version history.

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| paper_build_id | UUID | Reference to parent PaperBuild |
| version_number | Integer | Sequential version number |
| version_label | String | Human-assigned label (e.g., "Version 2 — After Review") |
| snapshot | JSON | Full serialised state of the PaperBuild at this version |
| created_by | UUID | User who saved this version |
| created_at | DateTime | When this version was saved |

#### PaperSection

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| paper_build_id | UUID | Parent PaperBuild reference |
| title | String | Section title (e.g., "Section A") |
| instructions | String | Section-level instructions |
| question_type_descriptor | String | Descriptor for this section (e.g., "Multiple Choice") |
| order_index | Integer | Position within the paper |
| questions | List\<PaperQuestion\> | Ordered questions in this section |
| marks_total | Integer | Auto-calculated sum of marks in this section |

#### PaperQuestion

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| section_id | UUID | Parent section reference |
| question_id | UUID | Reference to Question record |
| question_group_id | UUID | Reference to QuestionGroup if part of a group; null otherwise |
| order_index | Integer | Position within the section |
| display_number | String | Rendered question number (e.g., "3", "3a") |
| tier_assignment | Enum | FoundationOnly, HigherOnly, Shared, null (when tiered_mode inactive) |
| answer_space_override | JSON | User-specified override for answer space; null if using auto-calibration |

#### Collection

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| name | String | Collection name (e.g., "Year 11 Mock Bank") |
| description | String | Optional description |
| created_by | UUID | Owning user |
| question_ids | List\<UUID\> | Question IDs in this collection |
| is_shared | Boolean | Whether this collection is visible to other users |
| shared_with | List\<UUID\> | Specific user IDs this collection is shared with; empty = all users if is_shared |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last modified timestamp |

#### UserPreference

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| user_id | UUID | Reference to user account |
| preferred_boards | List\<Enum\> | Preferred exam boards |
| preferred_subjects | List\<String\> | Preferred subjects |
| preferred_level | Enum | Preferred qualification level |
| favourited_resources | List\<UUID\> | Resource IDs marked as favourite |
| favourited_questions | List\<UUID\> | Question IDs starred as favourites |
| student_profiles | List\<StudentProfile\> | Named student profiles for per-student usage tracking (tutor use) |

#### StudentProfile (embedded in UserPreference)

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| name | String | Student name or label |
| notes | String | Optional notes |
| question_usage | List\<QuestionUsageRecord\> | Usage history for this student |

#### CrawlLog

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| crawl_type | Enum | Full, Incremental |
| board | Enum | Exam board crawled |
| started_at | DateTime | Crawl start time |
| completed_at | DateTime | Crawl completion time |
| status | Enum | Success, PartialFailure, Failed |
| resources_discovered | Integer | Count of new resources found |
| resources_updated | Integer | Count of resources with changed metadata or content |
| resources_unavailable | Integer | Count of resources no longer accessible |
| structural_anomaly_detected | Boolean | True if URL structure changes were detected |
| errors | List\<String\> | Error messages encountered |

#### ReferenceDocument

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| parent_resource_id | UUID | Reference to the Resource this document accompanies; null if standalone |
| title | String | Display title |
| exam_board | Enum | AQA, OCR, Edexcel, WJEC, CCEA, CAIE |
| subject | String | Normalised subject name |
| qualification_level | Enum | GCSE, AS-Level, A-Level, IGCSE |
| year | Integer | Year this edition was issued |
| reference_type | Enum | FormulaSheet, DataBooklet, PeriodicTable, ResourceBooklet, ReadingPassage, CaseStudyMaterial, Other |
| local_path | String | Path to the stored PDF on local disk |
| segment | Enum | Public, Private |
| extraction_status | Enum | Pending, FormulaExtracted, NotExtractable, FlaggedForReview |
| created_at | DateTime | When this record was created |

#### FormulaLibraryEntry

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| source_document_id | UUID | Reference to the ReferenceDocument from which this formula was extracted |
| exam_board | Enum | AQA, OCR, Edexcel, WJEC, CCEA, CAIE |
| subject | String | Normalised subject name |
| topic_tags | List\<String\> | Topic labels (e.g., "Calculus > Integration", "Mechanics > Kinematics") |
| formula_latex | String | LaTeX representation of the formula |
| formula_mathml | String | MathML representation (optional; generated from LaTeX) |
| formula_fallback_image_path | String | High-res image crop fallback if structured extraction fails |
| description | String | Human-readable label (e.g., "Quadratic Formula") |
| verified | Boolean | Whether an admin has confirmed correctness |
| created_at | DateTime | When this record was created |

---

## Local Disk Storage Architecture

All data is stored on the local disk of the host machine. There is no cloud storage dependency.

### Directory Structure

```
/exam-platform-data/
├── public/
│   ├── pdfs/
│   │   └── [board]/[subject_code]/[year]/[filename].pdf
│   └── thumbnails/
│       └── [resource_id]/page-1.png
├── private/
│   ├── pdfs/
│   │   └── [board]/[subject_code]/[year]/[filename].pdf
│   └── thumbnails/
│       └── [resource_id]/page-1.png
├── questions/
│   ├── images/
│   │   └── [question_id]/[image_id].png
│   ├── equations/
│   │   └── [question_id]/[equation_id]-fallback.png
│   └── tables/
│       └── [question_id]/[table_id].json
├── mark_schemes/
│   └── extracted/
│       └── [question_id]/mark_scheme_content.json
├── examiner_insights/
│   └── [question_id]/[insight_id].json
├── reference_docs/
│   └── [board]/[subject_code]/[reference_doc_id].pdf
├── formula_library/
│   └── fallback_images/
│       └── [formula_entry_id].png
├── exports/
│   └── [user_id]/[paper_build_id]/
│       ├── [paper_title_YYYYMMDD]_paper.pdf
│       ├── [paper_title_YYYYMMDD]_markscheme.pdf
│       ├── [paper_title_YYYYMMDD]_interleaved.pdf
│       ├── [paper_title_YYYYMMDD]_largeprint.pdf
│       ├── [paper_title_YYYYMMDD]_foundation.pdf
│       ├── [paper_title_YYYYMMDD]_higher.pdf
│       └── [paper_title_YYYYMMDD]_build.json
└── db/
    └── exam_platform.db  (SQLite or embedded DB file)
```

### Segment Access Controls

| Segment | Who Can Access |
|---------|---------------|
| Public PDFs | All authenticated users + anonymous users for catalogue browsing |
| Private PDFs | Administrator and elevated roles only |
| Questions (public source) | All authenticated users in paper builder |
| Questions (private source) | Administrator and elevated roles only |
| Mark scheme content | Teacher, Elevated Teacher, Administrator (not Student in raw form) |
| Examiner insights | Teacher, Elevated Teacher, Administrator only |
| Exports | Generating user + administrators |

### Storage Capacity Planning

| Item | Estimate |
|------|----------|
| Source PDFs (public) | 500GB - 2TB (50,000-200,000 PDFs, avg 500KB-5MB each) |
| Private corpus PDFs | Institution-dependent; plan for 50GB initial |
| Question images | ~1-5MB per question image; scale with corpus size |
| Mark scheme content | ~200KB per question; estimated 400GB at full scale |
| Examiner insight content | < 1GB at full scale |
| Exported papers | Negligible; purge exports older than 30 days |
| Database | < 20GB for structured metadata at full scale |

---

## Crawler Specification

### Per-Board Crawl Strategy

Each exam board has a unique website structure requiring a tailored crawl adapter. The crawler MUST use a pluggable adapter pattern.

| Board | Known URL Patterns | Notes |
|-------|-------------------|-------|
| AQA | `aqa.org.uk/subjects/*/assessment-resources` | Paginated resource pages; some login-gated |
| OCR | `ocr.org.uk/qualifications/past-papers/` | Organised by qualification, then subject |
| Edexcel | `qualifications.pearson.com/en/support/support-topics/exams/past-papers.html` | Multi-level navigation |
| WJEC | `wjec.co.uk/qualifications/past-papers/` | Separate Eduqas section for England |
| CCEA | `ccea.org.uk/key-stage-4/past-papers-mark-schemes` | Divided by key stage |
| CAIE | `cambridgeinternational.org/support-and-training-for-schools/support-for-teachers/past-papers/` | Some login-required recent papers |

### Crawl Schedule

| Crawl Type | Schedule | Scope | Notes |
|------------|----------|-------|-------|
| Full crawl | Weekly (e.g., Sunday night) | All boards, all pages, verify all existing records | Configurable per board |
| Incremental crawl | Daily during exam season (April-June, October-November) | New resources and changed pages only | Peak release periods |
| Incremental crawl | Weekly off-season | New resources and changed pages only | Off-peak maintenance |

Per-board schedules are configurable. For example, AQA and Edexcel typically release large batches of past papers in late August/September following summer results — the crawl schedule should weight heavily toward daily crawls during this window. CAIE releases at different times from UK boards. These release windows are documented in the crawl adapter configuration for each board.

### Crawl Health Dashboard

The admin interface provides a per-board crawl health dashboard displaying:

- Last crawl time and status
- Success rate (successful resource fetches / total attempts, rolling 30-day)
- Number of new resources discovered in the last crawl
- Number of errors and their types
- Structural anomaly alert: yes/no (with description if yes)
- robots.txt status: compliant / operator-override active

### Metadata Extraction Pipeline (Per PDF)

1. **Filename Analysis**: Parse using board-specific regex patterns.
   - AQA example: `AQA-83001H-QP-JUN23.PDF` → Board=AQA, Code=8300, Paper=1, Tier=Higher, Type=QuestionPaper, Session=June 2023.
   - OCR example: `J560-01-question-paper-june-2022.pdf` → Code=J560, Component=01, Type=QuestionPaper, Session=June 2022.

2. **Page Content Analysis**: If filename parsing yields incomplete metadata, extract text from the first two pages to identify board watermarks, subject titles, year, and component information.

3. **URL Path Analysis**: Use URL directory structure and the linking page context to supplement metadata.

4. **Confidence Scoring**: Assign a metadata confidence score 0.0-1.0. Resources below 0.7 are flagged for admin review.

5. **Pre-reform Detection**: If the paper year predates 2017, set `is_pre_reform = true` on the Resource record.

### Crawl Identity and Ethics

- **User-Agent**: `ExamPaperCollector/1.0` — honest identification appropriate for an institutional operator.
- **robots.txt**: Read and logged on all target domains. Disallowed paths are respected by default. Operator override requires explicit configuration entry with a documented justification.
- **Rate limiting**: Default 1 request/second per domain, configurable per board adapter.
- **Backoff**: Exponential backoff on HTTP 429 responses.
- **No credential passing**: The crawler accesses only publicly reachable URLs.
- **Legal basis**: Operator-declared institutional compliance with UK examination regulatory board terms.

### Deduplication Strategy

1. Compute SHA-256 hash of every downloaded PDF.
2. If hash matches an existing record: merge records, keep canonical entry, add new URL as alternate source.
3. Log renamed files (different filename, same hash) and mirrored resources (different URL, same hash).
4. If a PDF at a known URL has a new hash (content changed): archive the old version as a `HashVersion` record and ingest the new version as the canonical content. Trigger re-extraction on the updated PDF.
5. Periodically re-hash stored files to detect content changes at existing URLs.

### Structural Anomaly Detection

If a board's crawl adapter encounters significantly different URL patterns, page structure, or resource counts compared to the previous crawl cycle, it MUST:
1. Record the anomaly in the CrawlLog with details
2. Surface an alert in the Crawl Health Dashboard
3. Continue crawling what it can reach, but flag any resources that cannot be reached as potentially affected by the structure change
4. NOT silently treat new URLs as valid replacements for known resources without admin review

---

## Question Extraction Pipeline

### Purpose

After a PDF is stored, it enters the question extraction pipeline. This pipeline parses the PDF, identifies individual questions, extracts all content (text, images, tables, diagrams), classifies each question, pairs it with mark scheme content, and stores structured records in the question database.

### Pipeline Stages

```
PDF Stored
    │
    ▼
1. TEXT EXTRACTION
   Extract full text with position data (PDFMiner / pdfplumber or equivalent).
   Preserve layout: columns, indentation, line spacing.
    │
    ▼
2. STRUCTURE DETECTION
   Identify question boundaries using heuristics:
   - Numbered question patterns (1., 2., (a), (b), Q1, Question 1)
   - Mark annotations ([2 marks], (3))
   - Section headers
   - Page layout cues (blank answer lines, answer boxes)
   Assign boundary confidence score per question.
    │
    ▼
3. QUESTION GROUP DETECTION
   Identify multi-part questions and shared-stimulus groups:
   - Sub-questions (Q3a, Q3b, Q3c) are grouped under a QuestionGroup record
   - Questions sharing a stimulus (passage, data set, graph) are grouped
     with the stimulus attached to the QuestionGroup
   - Stimulus material is extracted and stored (text + images)
    │
    ▼
4. CONTENT EXTRACTION
   Per identified question (or QuestionGroup):
   - Extract question stem text
   - Extract sub-questions and link to parent QuestionGroup
   - Extract embedded images and diagrams (store as high-res PNG, classify by type)
   - Extract tables (store as JSON)
   - Extract MCQ option lists
   - Extract mark allocation
   - Detect and extract mathematical equations/formulas:
     * Parse into LaTeX (preferred) or MathML
     * Fall back to high-res image crop if parsing fails (flagged as equation_fallback_image)
     * Record display type (inline vs. block), position index, and raw extracted text
   - Detect and classify image regions: graphs, diagrams, maps, tables-as-images, source docs
    │
    ▼
4a. REFERENCE SUPPLEMENT DETECTION
   If the PDF is classified as a reference/supplementary document (formula sheet,
   data booklet, resource booklet, periodic table, reading passage, case study):
   - Assign document_type: ReferenceSupplement
   - Create a ReferenceDocument record linked to the parent Resource
   - Do NOT run question boundary detection on reference supplements
   - If reference_type is FormulaSheet: run formula extraction to populate Formula Library
    │
    ▼
5. MARK SCHEME PAIRING
   If a corresponding MarkScheme Resource exists for the same board/subject/year/component:
   - Match mark scheme content to question numbers
   - Extract mark scheme text per question number
   - Store as mark_scheme_content on the Question record
   - Flag unmatched mark scheme content for admin review
    │
    ▼
6. CLASSIFICATION
   Classify question type:
   - Multiple Choice (MCQ): presence of lettered/numbered options
   - Structured: numbered sub-parts with specific mark allocations
   - Extended Writing: large blank answer space, open instruction
   - Diagram-Based: requires drawing, labelling, or interpreting a diagram
   - Calculation: mathematical/scientific working space indicated
   - Data Response: structured data set provided, questions derived from it
    │
    ▼
7. METADATA TAGGING
   - Link to source Resource record
   - Assign exam board, subject, year, paper, component, question number
   - Assign topic tags (best-effort from question text; flagged for review if low confidence)
   - Assign mark allocation
   - Set is_pre_reform flag based on parent Resource
    │
    ▼
8. SPECIFICATION MAPPING (AI-ASSISTED)
   - AI model attempts to map question to SpecificationPoint codes
   - Confidence score assigned per mapping
   - High-confidence mappings are auto-applied
   - Low-confidence mappings are queued for admin review
   - Pre-reform questions map only to legacy SpecificationPoint records
    │
    ▼
9. EXAMINER REPORT PROCESSING (if ExaminerReport resource available)
   - Extract text from the corresponding ExaminerReport Resource
   - Identify per-question commentary sections
   - Extract key insights: common errors, misconceptions, examiner advice
   - Store as ExaminerInsight records linked to their Question
   - Queue all ExaminerInsights for admin review before displaying to teachers
    │
    ▼
10. CONFIDENCE SCORING
    Score each extracted question 0.0-1.0.
    Below 0.7: flagged for admin review, excluded from paper builder until approved.
    │
    ▼
11. STORAGE
    Write structured Question record to database.
    Write associated images/tables to disk under questions/ directory.
    Write mark scheme content under mark_schemes/extracted/
    Write examiner insights under examiner_insights/
    │
    ▼
12. ADMIN REVIEW (for flagged questions)
    Admin confirms, corrects, or rejects via admin interface.
    Approved questions become available in paper builder.
```

### Extraction Rules Management

- Board-specific extraction rules (regex patterns, layout heuristics) are stored as configurable rule sets.
- Rules are versioned so pipeline re-runs can be tracked against rule version.
- Pipeline MUST be re-runnable on any PDF without duplicating already-approved question records.

---

## Curriculum / Specification Mapping

### Purpose

Every question in the database is mapped to one or more official specification points from its exam board's published specification. This enables teachers to see exactly which curriculum areas are covered by any given question, build papers that achieve balanced spec coverage, and identify gaps.

### Specification Point Library

The system maintains a `SpecificationPoint` library per board, subject, and qualification level. Each record represents one official specification point (e.g., AQA A-Level Biology 4.3.2 — Cell Division).

**Structure**: Specification points follow the official hierarchical numbering used by each board (e.g., AQA: 4.3.2; OCR: 6.1.2(a); Edexcel: Topic 5 / 5.6). The SpecificationPoint entity stores the code, description, parent code (for hierarchy), and spec version.

**Versions**: Two version streams are maintained as a minimum:
- `PreReform2017`: The specifications in place before the 2017 curriculum reform (legacy; used to map older questions accurately)
- `PostReform2017` / `Current`: The reformed specifications

Questions from pre-2017 papers are mapped to PreReform2017 spec points only and are clearly labelled in the question browser.

### Mapping Process

1. **AI-assisted tagging**: When a question is extracted, an AI model analyses the question text, topic tags, and source paper context to propose one or more SpecificationPoint codes.
2. **Confidence scoring**: Each proposed mapping is assigned a confidence score.
3. **Auto-approval**: Mappings above a configurable threshold (default 0.85) are auto-applied.
4. **Admin review queue**: Mappings below the threshold are queued for admin review, where the admin confirms, adjusts, or rejects the proposed mapping.
5. **Manual mapping**: Admins can manually search the SpecificationPoint library and assign codes to any question.

### Spec Map Management (Admin Interface)

The admin interface includes a Specification Map management view:
- Browse and search all SpecificationPoint records by board/subject/level
- Add new spec points (e.g., when a board updates its specification)
- Mark spec points as inactive (when a topic is removed from a specification)
- Review the AI-tagging queue: for each queued question, see the proposed spec point mappings with confidence scores, and approve or correct

### In the Paper Builder

The right-hand panel of the paper builder includes a live **Specification Coverage Summary**:
- A compact list of spec point codes covered by questions currently on the canvas
- A list of spec point codes for the selected subject that are not yet covered
- Coverage percentage (total spec points covered / total spec points in selected subject)

The full **Specification Coverage Heatmap** (see dedicated section below) is accessible via a panel expand or a separate view.

---

## Mark Scheme Pairing

### Purpose

Every question in the database must have its paired mark scheme content available alongside it. This enables teachers to view mark scheme answers during paper building, and to export a companion mark scheme document.

### Extraction

When the extraction pipeline processes a question paper PDF, it simultaneously processes the corresponding mark scheme PDF (if available in the collection) and pairs content per question number.

- Mark scheme content per question is extracted as structured text (or image fallback if formatting is complex).
- The extracted content is stored as `mark_scheme_content` on the Question record.
- Where a mark scheme PDF cannot be found, `mark_scheme_content` is null and the question is flagged "No Mark Scheme Paired."

### In the Paper Builder

- Teachers can toggle a mark scheme preview on any question card in the question browser.
- The paper summary panel shows how many questions on the current paper have paired mark schemes vs. how many do not.

### Mark Scheme Export Options

When exporting, the teacher selects from:
- **No mark scheme**: question paper only
- **Separate mark scheme PDF**: a companion document generated alongside the question paper, matching its structure
- **Interleaved PDF**: a single document alternating question pages and mark scheme pages — useful for self-marking or teacher review

The mark scheme PDF uses the same cover page builder configuration as the question paper, with the title modified to include "Mark Scheme" (e.g., "Year 11 Autumn Mock — Mark Scheme").

---

## Examiner Report Insights

### Purpose

Examiner reports contain invaluable pedagogical information: what students commonly got wrong, what the examiners were looking for, and what distinguished high-scoring responses. This information is extracted, linked to individual questions, and surfaced to teachers to inform paper selection and classroom discussion.

### Extraction

Examiner report PDFs are processed separately from question papers. The extraction pipeline:
1. Identifies the question number structure in the examiner report
2. Extracts commentary blocks associated with each question
3. Classifies each block: CommonError, Misconception, ExaminerAdvice, HighPerformance, Other
4. Stores each block as an `ExaminerInsight` record linked to the corresponding Question

All ExaminerInsight records enter an admin review queue before being displayed to teachers. Admin confirms, edits, or rejects each insight.

### Display Rules

- ExaminerInsights are shown in the teacher/admin question view as expandable hint panels on each question card
- The panel is labelled "Examiner Insight" and displays the insight text and type
- ExaminerInsights are NEVER shown on student-facing interfaces (student question browser, paper output, or exported PDFs)
- In the paper builder question browser, each question card that has paired ExaminerInsights shows a small indicator icon; expanding the card reveals the insights

---

## Question Context Integrity Rules

### Multi-Part Questions

Multi-part questions (e.g., Q3a, Q3b, Q3c) are stored as a `QuestionGroup` with `group_type: MultiPart`. The following rules apply at all times:

1. **Never split**: No paper build may contain only some parts of a multi-part QuestionGroup. Either all parts are included, or none.
2. **Auto-add**: When a user adds any one part of a QuestionGroup to a paper, the system automatically adds all remaining parts in order. A notification informs the user: "Added Q3 (a-c) as a group."
3. **Warn on remove**: If a user attempts to delete one part from a paper, the system warns: "This question is part of a multi-part group (Q3a–Q3c). Removing it will remove all parts. Proceed?" Confirmation is required.
4. **Ordering**: All parts of a QuestionGroup appear consecutively on the canvas. They cannot be reordered relative to each other (though the group as a whole can be moved).

### Shared-Stimulus Questions

Questions that reference shared stimulus material (a graph, a passage, a data set) are stored as a `QuestionGroup` with `group_type: SharedStimulus`. The stimulus material is stored on the QuestionGroup record.

1. **Stimulus first**: When a SharedStimulus group is added to a paper, the stimulus renders before its dependent questions in preview and export.
2. **Group integrity**: All questions in a SharedStimulus group that share the same stimulus must appear together in the paper.
3. **Partial inclusion**: For SharedStimulus groups, partial inclusion is permitted (unlike MultiPart groups) — the teacher can choose to include only some of the stimulus-dependent questions. When doing so, the stimulus material is still rendered. The system warns: "This question references shared stimulus material. The stimulus will be included even if not all dependent questions are selected."

### Answer Space Calibration

The system auto-calculates answer space as follows:
- Structured questions: 6 ruled lines per mark (configurable default)
- Extended Writing: proportional to marks, based on estimated words-per-mark ratio
- MCQ: no answer lines (just the option box)
- Calculation: square-ruled working area, proportional to marks
- Diagram-Based: annotation space below diagram, proportional to marks

Teachers can override the auto-calculated answer space per question in the paper builder.

---

## Question Database Schema

### Question

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| source_resource_id | UUID | Reference to parent Resource (source PDF) |
| question_group_id | UUID | Reference to QuestionGroup if part of a group; null if standalone |
| exam_board | Enum | AQA, OCR, Edexcel, WJEC, CCEA, CAIE |
| subject | String | Normalised subject name |
| subject_code | String | Board-specific subject code |
| qualification_level | Enum | GCSE, AS-Level, A-Level, IGCSE |
| year | Integer | Examination year |
| session | Enum | January, May/June, October/November, Specimen |
| tier | Enum | Foundation, Higher, Core, Extended, null |
| component | String | Paper/component identifier |
| question_number | String | Original question number string (e.g., "3", "3a", "Q4(ii)") |
| parent_question_id | UUID | null for top-level; reference to parent for sub-questions |
| question_type | Enum | MCQ, Structured, ExtendedWriting, DiagramBased, Calculation, DataResponse |
| question_stem | Text | Full text of the question |
| mcq_options | JSON | Array of option objects [{label, text}] for MCQ; null otherwise |
| marks | Integer | Mark allocation for this question |
| topic_tags | List\<String\> | Topic labels (e.g., "Algebra", "Photosynthesis") |
| spec_points | List\<UUID\> | References to SpecificationPoint records this question maps to |
| spec_mapping_confidence | Float | Confidence score for the spec point mapping (0.0-1.0) |
| spec_mapping_status | Enum | AutoMapped, PendingReview, AdminApproved, AdminRejected |
| is_pre_reform | Boolean | True if this question is from a pre-2017 reform paper |
| has_diagram | Boolean | Whether the question includes a diagram or image |
| has_table | Boolean | Whether the question includes a table |
| has_equation | Boolean | Whether the question includes a mathematical equation |
| image_paths | List\<String\> | Local disk paths to extracted question images |
| images | List\<ImageAsset\> | Structured image asset references |
| table_data | List\<JSON\> | Extracted table structures |
| equations | List\<Equation\> | Structured equation objects |
| formula_dependencies | List\<UUID\> | References to Formula Library entries used in this question |
| mark_scheme_content | JSON | Extracted mark scheme content (text, point-by-point structure, or null) |
| mark_scheme_status | Enum | Paired, NoPairFound, PairingFailed |
| examiner_insights | List\<UUID\> | References to ExaminerInsight records for this question |
| difficulty_indicator | Enum | Easy, Medium, Hard, null (admin-assigned or AI-estimated) |
| answer_space_lines | Integer | Number of ruled answer lines (for print layout) |
| answer_space_cm | Float | Height of answer space in cm (for extended writing) |
| usage_count | Integer | Total number of times this question has been used in paper builds |
| last_used_at | DateTime | When this question was last included in an exported paper |
| segment | Enum | Public, Private |
| extraction_confidence | Float | Confidence score 0.0-1.0 |
| extraction_status | Enum | AutoApproved, PendingReview, AdminApproved, AdminRejected |
| extraction_rule_version | String | Version of extraction rules used |
| created_at | DateTime | When this record was created |
| updated_at | DateTime | When this record was last modified |

#### Equation (embedded object within Question)

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier within the question |
| format | Enum | LaTeX, MathML, FallbackImage |
| content | Text | LaTeX string, MathML string, or null (if fallback) |
| image_path | String | Local path to high-res image crop (populated when format=FallbackImage) |
| display_type | Enum | Inline, Block |
| position_index | Integer | Ordinal position within the question stem |
| raw_extracted_text | String | Raw OCR/text extraction for debugging and re-processing |

#### ImageAsset (embedded object within Question)

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Unique identifier |
| local_path | String | Path on local disk under questions/images/ |
| image_type | Enum | LineGraph, BarChart, PieChart, ScatterPlot, GeographicMap, BiologicalDiagram, CircuitDiagram, GeometricFigure, DataTableImage, SourceDocument, Photograph, Other |
| width_px | Integer | Image width in pixels |
| height_px | Integer | Image height in pixels |
| caption | String | Extracted caption text if present; null otherwise |
| alt_text | String | Auto-generated or admin-provided alt text for accessibility and full-text search indexing |
| position_index | Integer | Ordinal position within the question |

### QuestionUsageRecord (embedded in StudentProfile or global usage)

| Field | Type | Description |
|-------|------|-------------|
| question_id | UUID | Reference to the Question |
| paper_build_id | UUID | The paper build in which it was used |
| used_at | DateTime | When the paper was exported |
| student_profile_id | UUID | If associated with a specific student; null for general tracking |

### Topic Tag Taxonomy

Topic tags are board-agnostic normalised labels. A seed taxonomy is defined per subject at project start. The admin interface allows adding new tags. Example for Mathematics:

```
Number > Fractions
Number > Percentages
Algebra > Linear Equations
Algebra > Quadratics
Geometry > Circle Theorems
Geometry > Trigonometry
Statistics > Probability
Statistics > Data Representation
Calculus > Differentiation
Calculus > Integration
```

---

## Exam Paper Builder — Full UX Specification

### Layout

The paper builder is a three-panel layout on a minimum 1200px wide viewport:

```
┌─────────────────────┬──────────────────────────┬───────────────────────┐
│   LEFT SIDEBAR      │      MAIN CANVAS          │    RIGHT PANEL        │
│                     │                           │                       │
│  Question Browser   │  Paper Assembly           │  Paper Settings       │
│  + Filter Chips     │                           │  + Marks Summary      │
│                     │  [Cover Page indicator]   │  + Spec Coverage      │
│  [Filter chip bar]  │                           │  + Time Estimate      │
│                     │  Section A ──────────── ○ │  + QA Status          │
│  [Question cards]   │   Q1. [stem...]    [3]    │                       │
│  [scrollable list]  │   Q2. [stem...]    [5]    │  [Export Panel]       │
│                     │                           │                       │
│                     │  Section B ──────────── ○ │                       │
│                     │   Q3. [stem...]    [8]    │                       │
│                     │                           │                       │
└─────────────────────┴──────────────────────────┴───────────────────────┘
```

### Left Sidebar — Question Browser

**Filter Chips** (displayed as a horizontal scrollable chip bar above the question list):
- Board (multi-select)
- Subject (search-select)
- Qualification Level (select)
- Year (range slider)
- Topic / Spec Point (hierarchical multi-select)
- Marks (range: 1–25)
- Question Type (multi-select)
- Difficulty (multi-select: Easy, Medium, Hard)
- Has Diagram (toggle)
- Has Equation (toggle)
- Has Mark Scheme (toggle)
- Not Used in Last N Months (select: 3 months, 6 months, 1 year, 2 years)

Active filters are shown as dismissible chips. A "Clear all" control removes all filters.

**Question Cards** in the browser show:
- Tiny rendered preview thumbnail (the question text, equations, and images rendered at small scale)
- Marks badge (coloured by mark count range)
- Question type icon
- Year and board badge
- Spec point tag(s) (first one shown; "+N more" for additional)
- "Already on paper" indicator: a subtle overlay or greying if the question is already on the current canvas
- Star icon for adding to favourites
- Hover/click to expand: full rendered question with equations (KaTeX), images, and a mark scheme toggle to see the paired mark scheme content
- Examiner insight indicator icon (if insights are available; teacher/admin only)

**Drag to add**: Questions can be dragged from the browser to the canvas to add them. Alternatively, a click on the "+" button on the card adds the question to the bottom of the current section.

### Main Canvas — Paper Assembly

The canvas shows the paper in its assembled order, divided by sections.

Each question on the canvas shows:
- Drag handle (left edge)
- Auto-assigned question number (bold)
- First line of question stem (truncated if long)
- Marks indicator (right-aligned)
- Section label indicator
- Delete button (with confirmation if part of a multi-part group)

**Marks Counter**: Displayed prominently at the top of the canvas (e.g., "Total: 87 marks | Est. 87 minutes"). Updates live as questions are added or removed.

**Section separators**: Each section is shown as a labelled divider (e.g., "Section A — Multiple Choice — 30 marks") with an options button to edit the section name, instructions, and question type descriptor.

**Smart Suggest**: A "Suggest Questions" button appears in the canvas when fewer than the target marks are on the paper. Clicking it analyses the current spec points and marks distribution and suggests a set of complementary questions from the browser. Suggestions appear as a temporary overlay in the browser with a "Add All Suggested" option.

**Duplicate Detection**: When a question is added, the system checks for highly similar questions already on the paper (same stem, same source, or identical question number from a nearby year). If a similarity is detected above a configurable threshold, a warning banner appears: "This question is very similar to Q4 already on the paper. Add anyway?"

### Right Panel — Settings and Summary

The right panel contains:

**Paper Settings** (collapsible):
- Paper title
- Subject and qualification level
- Date and session
- Duration (auto-estimated, overridable)
- Board attribution text
- General instructions (editable text area with template)
- Tiered Paper mode toggle

**Marks Summary** (always visible):
- Total marks on paper
- Marks by section (auto-calculated)
- Estimated duration (based on marks total)
- Mark scheme availability: N questions have paired mark schemes / N do not

**Specification Coverage** (collapsible, expandable to full heatmap view):
- Compact list of spec points covered by the current paper
- Count of spec points in the subject not yet covered
- Coverage percentage
- "View Full Heatmap" button opens the Specification Coverage Heatmap in an overlay

**Export Panel** (always visible):
- Export format checkboxes: Print PDF, Screen PDF, Mark Scheme PDF, Interleaved PDF, Large Print PDF, JSON Build File
- Watermark / confidentiality marking selector
- "Run QA Check" button
- "Export" button (disabled if QA check has blocking failures)

---

## Section Management

### Behaviour

Papers are divided into named sections. Each section acts as a container for an ordered set of questions. Sections are managed from the canvas.

**Creating sections**: A "Add Section" button at the bottom of the canvas creates a new section below the current last section. Sections are named "Section A," "Section B," etc. by default, but names are fully editable.

**Section properties** (editable via the section header options button):
- Name (e.g., "Section A", "Part 1 — Compulsory Questions")
- Per-section instructions (e.g., "Answer ALL questions in this section")
- Question type descriptor (informational label, e.g., "Multiple Choice", "Extended Writing")
- Marks allocation: auto-calculated from contained questions; displayed in the section header

**Reordering sections**: Sections can be dragged to reorder. When a section is reordered, all its contained questions move with it, and question numbering auto-renumbers across all sections.

**Question numbering across sections**: By default, questions are numbered sequentially across all sections (Q1, Q2, Q3...). An option is available to restart numbering at 1 within each section (where the section name provides context).

---

## Cover Page Builder

### Purpose

The Cover Page Builder generates a professional exam cover page as the first page of any exported paper. It is accessed from the Right Panel of the paper builder.

### Cover Page Fields

| Field | Control | Notes |
|-------|---------|-------|
| Institution name | Text input | Centre name; appears at top of cover page |
| Institution logo | Image upload | PNG or JPEG; displayed alongside institution name |
| Subject name | Pre-filled from paper settings; editable | |
| Paper number / component | Text input | e.g., "Paper 1", "Component 2" |
| Exam board logo | Optional image upload | Upload board logo if desired; not required |
| Date | Pre-filled from paper settings; editable | |
| Time allowed | Auto-filled from duration; overridable | Shown as "Time allowed: 1 hour 30 minutes" |
| Total marks | Auto-calculated; display-only in cover builder | |
| Instructions to candidates | Multi-line editable text; starts from configurable template | Default template: standard UK exam instructions |
| Candidate details box | Toggle on/off | Fields: Name / Candidate Number / Centre Number (each individually toggleable) |
| Confidentiality marking | Dropdown: None, DRAFT, MOCK EXAM, NOT FOR DISTRIBUTION, CONFIDENTIAL, Custom | Appears as a text block on cover page |

### Templates

The instructions field offers selectable starter templates:
- **GCSE Standard**: "Answer all questions. Write your answers in the spaces provided. All working must be shown..."
- **A-Level Standard**: "Answer all questions unless otherwise instructed..."
- **Multiple Choice**: "Circle the letter of the best answer for each question..."
- **Custom**: Blank template

---

## Differentiation Tools

### Tiered Paper Mode

Activated via a toggle in the paper builder right panel ("Tiered Paper Mode — Foundation / Higher"). When active:

- A tier assignment control appears on each question card on the canvas: "Foundation Only | Shared | Higher Only" (default: Shared)
- The canvas shows a colour-coded overlay per question: blue = Foundation Only, orange = Higher Only, grey = Shared
- The marks summary shows total marks broken down by tier: "Foundation total: 60 marks | Higher total: 75 marks"
- Questions designated Foundation Only are excluded from the Higher PDF and vice versa

### Export in Tiered Mode

When the teacher exports in Tiered Paper mode:
- Four PDFs are generated in one operation:
  1. Foundation Question Paper (Foundation Only + Shared questions)
  2. Foundation Mark Scheme
  3. Higher Question Paper (Higher Only + Shared questions)
  4. Higher Mark Scheme
- Each PDF has its tier clearly indicated on the cover page ("Foundation Tier" or "Higher Tier")
- Question numbering is independent within each tier PDF (Shared questions are renumbered to be consecutive within each tier output)

---

## Large Print and Accessibility Variants

### Large Print Export

Activated via the export panel ("Large Print Version" checkbox). When selected, the export engine generates an additional PDF with:

- Font size increased to 18pt for question stems (from the standard 11-12pt)
- Line spacing increased to 1.5x
- Margins increased to provide more white space
- Images scaled proportionally; no image content is lost
- MCQ option boxes enlarged
- Answer lines increased in height proportionally
- Page count may increase significantly vs the standard version; this is expected and acceptable

### Compliance

The large print variant is designed to comply with UK Joint Council for Qualifications (JCQ) access arrangement guidelines for large print modified papers.

### Future Scope Note

Further accessibility variants (e.g., modified colour contrast, audio transcript generation) are out of scope for the initial build but the large print pipeline should be architected to make additional variants feasible as extensions.

---

## Watermarking and Branding

### Watermark Options

Watermarks are applied per-page across all pages of the exported PDF (excluding the cover page, where the confidentiality marking appears as a text block rather than a page watermark).

| Option | Description |
|--------|-------------|
| None | No watermark |
| School name | School/centre name in light grey diagonal text |
| DRAFT | Standard draft marking; auto-applied when paper is in Draft status |
| MOCK EXAM | Mock exam marking |
| NOT FOR DISTRIBUTION | Distribution restriction marking |
| CONFIDENTIAL | Confidentiality marking |
| Custom text | User-specified text |

### Draft vs Final Status

Papers have a `status` field: Draft or Final.

- **Draft**: "DRAFT" watermark is auto-applied to all exports unless the user explicitly selects a different watermark. This ensures draft papers circulated for review are clearly identified.
- **Final**: The DRAFT watermark is removed. The school name watermark (if configured) is applied, or no watermark if none is configured.
- Status is changed via a "Mark as Final" action in the paper builder. This creates a new version snapshot automatically.

### Header / Footer Branding

In addition to watermarks, a persistent header or footer can be added to every page:
- Header: Institution name and/or logo (left or right aligned)
- Footer: Page number, paper title, confidentiality note

---

## Batch Paper Generation

### Variant Mode (Anti-Cheating)

Generates N variants of the same paper with randomised question order. Intended for classroom examinations where adjacent students should have different paper orderings.

**Behaviour**:
- The question pool is the same across all variants
- Question order is randomised within each section (section order is preserved)
- Each variant is labelled (Variant A, Variant B, etc.) on the cover page
- All variants have the same total marks (question selection is identical; only order changes)
- Mark schemes are generated per variant matching the variant's order

**Configuration**:
- Number of variants: 1–20
- Randomise within sections only (default) vs. randomise across the entire paper
- Seed value option: for reproducible randomisation (useful for re-generating the same set of variants)

### Different-Paper Mode

Generates N entirely different papers from the same filter criteria, drawing from the question bank without repetition between variants.

**Behaviour**:
- User specifies: filter criteria (board, subject, level, topic, marks target), number of papers, and marks per paper
- System algorithmically draws questions from the matching pool to fill each paper's marks target without reusing questions across variants
- If the question pool is insufficient to generate all N non-repeating papers, the system warns and generates as many as possible
- Each generated paper is a standalone PaperBuild record (separate from the original, if any)

---

## Version History

### Saving Versions

Every time a user explicitly saves their work (or exports), a `PaperVersion` snapshot is created. Auto-save (every 5 minutes of inactivity or every 10 changes) creates an unnamed version labelled "Auto-save [timestamp]."

Users can create a named version at any time via a "Save Named Version" action: they provide a label (e.g., "Version 2 — After HoD Review"). Named versions are listed prominently in the version history panel.

### Version History Panel

Accessible from the paper builder via a "Version History" button:
- Lists all versions (auto-saves and named saves) in reverse chronological order
- Each entry shows: version number, label, timestamp, creating user, and a brief change summary (N questions added, N removed, M metadata changes)
- Actions per version: Preview, Restore, Compare with current

### Diff View

Selecting two versions and clicking "Compare" shows a diff view:
- Questions added (highlighted green)
- Questions removed (highlighted red)
- Questions reordered (shown with from/to position)
- Metadata changes (title, duration, section names)

### Restore

Restoring a previous version creates a new version snapshot of the current state first (preserving the current state), then applies the restored version as the new current state. This prevents accidental loss of work.

---

## Export Formats

| Format | Description | Use Case |
|--------|-------------|----------|
| Print-ready PDF | High resolution (300 DPI), A4 portrait, optional bleed/crop marks, all fonts embedded | Physical printing |
| Screen-optimised PDF | Lower resolution (150 DPI), no bleed, smaller file size | Digital distribution |
| Mark Scheme PDF | Companion document matching paper structure; mark scheme content per question | Teacher marking |
| Interleaved PDF | Question page followed by mark scheme page, alternating | Self-marking, teacher review copy |
| Large Print PDF | Increased font size and line spacing; compliant with JCQ guidance | SEN/accessibility |
| Foundation PDF | Foundation Tier questions only (when tiered mode active) | Differentiated assessment |
| Higher PDF | Higher Tier questions only (when tiered mode active) | Differentiated assessment |
| JSON Build File | Structured JSON export of the PaperBuild record including all question IDs, metadata, section structure, and version label | Interoperability, archiving, backup |

All formats are generated by the same export engine pipeline. The teacher selects desired formats before exporting; all selected formats are generated in a single export operation and made available as a ZIP download or individually.

---

## Time Estimation

### Calculation

UK examinations follow an approximate convention of 1 mark per minute for GCSE and A-Level papers. The system uses this to auto-estimate recommended exam duration:

```
estimated_duration_minutes = total_marks * 1.0
```

This estimate is displayed:
- In the right panel of the paper builder (live, updating as marks change)
- In the QA report
- Optionally on the cover page ("Time allowed: [N] minutes" pre-filled from this estimate)

### Override

Teachers can override the auto-estimated duration in the paper settings. The override value is used for the cover page but the auto-estimate is still shown in the QA report for reference.

### QA Warning

If the manually set duration differs from the auto-estimate by more than 20%, the QA report flags this as a non-blocking warning: "Configured duration (60 minutes) differs significantly from the mark-based estimate (87 minutes). Please verify."

---

## Paper QA / Review Mode

### Purpose

Before a paper is exported, the QA review mode provides a systematic check across all key quality criteria. It is the last gate before export.

### QA Checks

| Check | Type | Failure Condition | Action |
|-------|------|-------------------|--------|
| Total marks correct | Critical | Total marks on canvas do not match the expected total (if set) | Block export |
| Multi-part groups intact | Critical | Any multi-part QuestionGroup is partially represented (some but not all parts on paper) | Block export |
| No duplicate questions | Critical | Same question appears more than once on the paper | Block export |
| Mark scheme availability | Warning | Any question does not have a paired mark scheme (only critical if mark scheme export is selected) | Block export if mark scheme export requested; warn otherwise |
| Images rendering | Critical | Any ImageAsset reference points to a file that does not exist on disk | Block export |
| Equations rendering | Warning | Any equation is a FallbackImage rather than structured LaTeX/MathML | Warn |
| Time estimate reasonable | Warning | Configured duration differs from mark-based estimate by > 20% | Warn |
| Spec coverage adequate | Warning | Spec coverage below a configurable threshold (default: < 50% of target subject spec points) | Warn |
| Sections have questions | Warning | Any section has zero questions | Warn |
| Cover page complete | Warning | Required cover page fields are empty | Warn |

### QA Report Display

The QA report displays as an overlay panel with:
- Summary: "X checks passed, Y warnings, Z failures"
- Per-check rows with pass (green tick), warning (amber triangle), or failure (red cross) indicators
- Failure descriptions with specific details (e.g., "Q3b is missing from the paper — Q3a and Q3c are present but Q3b is not")
- "Export Anyway" option available for warning-only states; disabled when any critical failure is present

---

## Question Search

### Full-Text Search

The question browser includes a search bar that performs full-text search across:
- Question stem text
- MCQ option text
- Equation raw extracted text (the textual form of the LaTeX, e.g., "frac{-b pm sqrt{b^2 - 4ac}}{2a}" is searchable)
- Image alt-text and captions (making diagram-heavy questions findable by keyword)
- Topic tags
- Spec point descriptions

### Search Ranking

Search results are ranked by relevance using standard full-text search ranking (TF-IDF or equivalent). Exact matches in the question stem rank above matches in tags or alt-text.

### Combined Search and Filter

Search and filter chips work together: the search query is applied within the active filter set. For example, a teacher can filter by Board=AQA, Subject=Biology, then search "mitosis" to find only AQA Biology questions mentioning mitosis.

---

## Favourites and Collections

### Starred Questions

Any user can star an individual question from the question browser. Starred questions are persisted in the user's profile under `favourited_questions`.

### Collections

Collections are named sets of questions, created and managed by users:
- **Create**: "New Collection" button in the question browser or on the Collections page
- **Add to collection**: From any question card (hover → "Add to Collection" → select or create collection)
- **Browse**: Collections page lists all the user's collections with question counts and last-modified date
- **Rename / Delete**: Collections can be renamed or deleted from the Collections page
- **Share**: If the administrator has enabled multi-user sharing, a collection can be marked as shared (visible to all users) or shared with specific named users. Shared collections are read-only to recipients; they can copy a shared collection to make their own editable version.

### Examples of Collections

- "Year 11 Autumn Mock Bank" — a set of vetted questions for mock exam season
- "Hard Genetics Questions" — high-difficulty questions on a topic
- "Calculus — Integration (A-Level)" — spec-specific question bank
- "Jamie — Weak Areas" — questions targeted at a specific student

---

## Usage Tracking

### What Is Tracked

For every exported paper build, the system records per-question usage:

| Tracked Item | Description |
|--------------|-------------|
| `usage_count` | Total times this question has been included in an exported paper |
| `last_used_at` | Timestamp of the most recent export that included this question |
| Usage records | Full list of paper builds this question has appeared in, with dates |

### Display in Question Browser

Each question card in the question browser optionally displays:
- "Last used: 3 months ago" (relative date)
- "Used N times" (count badge; shown on hover)

### Filter: Not Used Recently

The "Not Used in Last N Months" filter chip surfaces only questions whose `last_used_at` is null (never used) or older than the specified period. Options: 3 months, 6 months, 1 year, 2 years.

### Per-Student Tracking (Tutor Mode)

When a tutor has created a StudentProfile, usage records can be associated with that profile. In the question browser, the tutor can set an active "Student context" from a dropdown. When active:
- The "Not used recently" filter applies to that student's usage history (not the global count)
- Question cards show "Last used with [Student name]: [date]" instead of the global usage data
- Questions used recently with that student are marked with a distinct "Already seen by [name]" indicator

---

## Specification Coverage Heatmap

### Purpose

The Specification Coverage Heatmap provides a visual overview of curriculum coverage — showing which spec points are covered by questions on the current paper, which are in the question bank but not on this paper, and which have no questions in the database at all.

### Display

The heatmap is displayed as a grid (or table) with rows representing top-level specification topics and columns representing sub-topics. Each cell represents one SpecificationPoint.

**Cell colours**:
- **Dark green**: Covered in current paper (questions on the canvas)
- **Light green**: In question bank but not on current paper (questions available but not selected)
- **Amber**: In question bank — pre-reform questions only (not on current curriculum spec)
- **Red / Empty**: Not in question bank (no questions available for this spec point)

### Access

- A compact version is shown in the right panel of the paper builder (collapsed by default; "View Heatmap" expands it)
- A full-page version is accessible from the paper builder via a dedicated button, opening in an overlay
- A standalone Specification Coverage report is accessible from the admin interface, showing coverage across the entire question bank (not tied to a specific paper build)

### Per-Paper Coverage Report

When exporting, the teacher can optionally include a Specification Coverage Report as an additional document: a printed grid showing which spec points the paper covers, for their own records.

---

## Keyboard Shortcuts

### Paper Builder Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl/Cmd + S` | Save current draft (creates named version if paper has unsaved changes) |
| `Ctrl/Cmd + Z` | Undo last change |
| `Ctrl/Cmd + Shift + Z` | Redo |
| `Ctrl/Cmd + F` | Focus question browser search bar |
| `Ctrl/Cmd + P` | Open preview |
| `Ctrl/Cmd + E` | Open export panel |
| `Ctrl/Cmd + Q` | Run QA check |
| `↑` / `↓` | Move selected question up/down in the canvas |
| `Delete` / `Backspace` | Remove selected question from canvas (with confirmation if multi-part) |
| `Space` | Expand/collapse selected question card (full preview) |
| `M` | Toggle mark scheme preview on selected question card |
| `Ctrl/Cmd + 1..9` | Quick-filter question browser by question type (1=MCQ, 2=Structured, etc.) |
| `Escape` | Close overlay panels (preview, heatmap, QA report) |
| `Ctrl/Cmd + Shift + S` | Save as named version (prompts for version label) |

Keyboard shortcuts are documented in a help overlay accessible via `?` or the "Keyboard Shortcuts" link in the paper builder header.

---

## Visual Preview System

### Requirements

The visual preview renders the assembled paper in the browser at an accurate representation of the final print output (A4, portrait).

### Rendering Approach

- Render using a CSS print layout (A4 page dimensions, accurate margins, print-safe fonts).
- Each page renders as a distinct div with visible page break separation.
- Question content is rendered from the stored question record: text, images, tables, answer space.
- Section headers, question numbers, and mark annotations are injected by the preview renderer according to paper configuration.
- The cover page (title, subject, date, duration, total marks, instructions, candidate details box) renders as the first page.

### Question Type Rendering in Preview

| Question Type | Preview Rendering |
|---------------|------------------|
| MCQ | Question stem + lettered option list with bubble/box |
| Structured | Question stem + sub-questions with ruled answer lines per mark |
| Extended Writing | Question stem + blank lined answer space (height proportional to marks) |
| Diagram-Based | Question stem + rendered diagram image + answer annotation space |
| Calculation | Question stem + working space (plain or graph ruled) |
| Data Response | Stimulus/data set at section or question level + questions below |

### Equation and Image Rendering in Preview

- Mathematical equations stored in LaTeX or MathML are rendered using **KaTeX** (preferred for performance) or MathJax as fallback. Equations MUST NOT be displayed as static images where a structured format is available.
- Fallback image equations are displayed as the stored high-res PNG crop, centred inline or block as appropriate.
- Question images (diagrams, graphs, maps, etc.) are rendered at their stored resolution, centred, with caption text beneath if present.
- In the question browsing/selection panel of the paper builder, equations and images MUST be rendered correctly so users can assess questions before adding them to the paper.
- Mark scheme content, when toggled in the browser, is rendered with the same typesetting pipeline.

### Live Update

- Preview re-renders within 1 second of any change in the builder workspace.
- For large papers (>20 questions), preview renders paginated (current page visible) rather than full-document for performance.

---

## PDF Export Engine

### Requirements

The export engine generates formatted PDFs from the assembled paper that precisely match the visual preview.

### Implementation Approach

- Use a headless browser render path (e.g., Puppeteer / Playwright) or a server-side PDF generation library (e.g., WeasyPrint, ReportLab) to convert the preview layout to PDF.
- The render pipeline uses the same CSS/HTML as the preview to guarantee fidelity.
- Mathematical equations are rendered via KaTeX (or MathJax) server-side before PDF generation; the rendered maths is embedded as vector/typeset content, not as rasterised images, where supported by the render path.
- Fallback equation images and question images are embedded at full resolution.
- Fonts are embedded in the PDF.
- If an attached reference supplement (formula sheet, data booklet) is selected for the paper, it is appended as a separate section or appendix in the exported PDF, rendered with full mathematical typesetting fidelity.

### Paper Structure in PDF

```
Cover Page
  - Institution/Board header + logo
  - Paper title
  - Subject, level, tier
  - Date and session
  - Duration (from paper settings or auto-estimate)
  - Total marks
  - General instructions
  - Candidate details box (if configured)
  - Confidentiality marking (if configured)

Section A: [Title] — [N marks]
  - Section instructions
  Question 1. [stem]
    [MCQ options / answer lines / diagram / working space]      [marks]
  Question 2. [stem]
    ...

Section B: [Title] — [N marks]
  ...

[Appendix: Reference Supplement (if attached)]

[Final page: End of paper / any additional instructions]
```

### Formatting Standards

- Page size: A4 portrait.
- Margins: 2cm all sides (increased to 2.5cm for large print variant).
- Question number font: bold, consistent with board convention.
- Mark allocation: right-aligned, bracketed, e.g., `[3]`.
- Answer lines: standard ruled lines, proportional to mark allocation (default: 6 lines per mark for short answers, configurable).
- Extended writing pages: printed with horizontal rules.
- Diagrams: centred with appropriate white space.
- MCQ options: consistent vertical spacing, box or bubble per option.
- Print-ready variant: 300 DPI, bleed/crop marks optional, all fonts embedded.
- Screen-optimised variant: 150 DPI, no bleed.

### Output

- Saved to `/exam-platform-data/exports/[user_id]/[paper_build_id]/` per the directory structure above.
- Made available for download via the UI as individual files or as a ZIP of all generated formats.
- Export record stored in database with timestamp and generating user (forming audit trail).

---

## Maths Equations and Formulas

### Extraction Requirements

The question extraction pipeline must identify and extract all mathematical content from question PDFs. Equations appear in many forms in exam papers: inline within prose, as displayed block equations, and embedded within diagrams or tables.

**Formats to handle:**
- Inline equations within question stems (e.g., `Solve 3x + 2 = 11`)
- Display/block equations on their own line with visual separation
- Fractions and multi-level expressions
- Exponents and subscripts
- Integral and summation (sigma) notation
- Greek letters (α, β, θ, λ, μ, σ, etc.)
- Chemical formulae for science papers (e.g., H₂O, CO₂, Na₂SO₄)
- Statistical notation (e.g., x̄, σ², P(A|B), Σ)

**Storage format:**
- Primary: LaTeX string (e.g., `\frac{-b \pm \sqrt{b^2 - 4ac}}{2a}`)
- Alternative: MathML (where LaTeX is not derivable)
- Fallback: High-resolution PNG crop of the equation region, stored under `questions/equations/[question_id]/`, flagged as `format: FallbackImage`

### Rendering Requirements

- Equations with structured format (LaTeX / MathML) MUST be rendered using **KaTeX** (preferred) or **MathJax** — never as static images where structured content is available.
- KaTeX is preferred because it renders synchronously and without JavaScript runtime dependencies in the exported PDF.
- Fallback image equations are displayed as the stored high-res crop at the correct position in the question.
- Rendering applies consistently in: question browsing panel, paper builder workspace, visual preview, and exported PDF.

### Formula Sheet Builder

The Formula Sheet Builder is a feature within the paper builder that lets users construct a bespoke formula sheet from the Formula Library.

**Workflow:**
1. User opens "Formula Sheet Builder" panel in the paper builder.
2. User selects subject and qualification level to filter the Formula Library.
3. Formula Library displays all available formulas organised by topic, rendered using KaTeX/MathJax.
4. User selects individual formulas to include.
5. User may organise selected formulas into named groups/sections.
6. The formula sheet is attached to the paper as an appendix and rendered in preview and PDF export with full typesetting.

**Formula Library population:**
- Formulas are extracted from `ReferenceSupplement` PDFs classified as `FormulaSheet` during the extraction pipeline.
- Admin can manually add, edit, or verify individual `FormulaLibraryEntry` records.
- Each entry is tagged by exam board, subject, and topic for filtered browsing.

---

## Images Within Questions

### Types of Embedded Images

| Category | Examples |
|----------|---------|
| Statistical charts | Line graphs, bar charts, pie charts, scatter plots, histograms |
| Geographic content | Maps (physical, political, OS-style), cross-sections, climate charts |
| Scientific diagrams | Biological diagrams (cells, organs), circuit diagrams, chemical structure diagrams |
| Mathematical figures | Geometric figures, coordinate graphs, number lines, Venn diagrams |
| Data tables (as images) | Tables rendered as images rather than PDF text (common in older papers) |
| Source documents | History extracts, economics data tables, literature passages reproduced as images |
| Photographs | Specimens, physical processes, artefacts (sciences, geography, art) |

### Extraction Requirements

- The pipeline MUST detect image regions within question boundaries using PDF image layer extraction and bounding box analysis.
- Images MUST be extracted as high-resolution PNG crops (minimum 150 DPI, target 300 DPI for print fidelity).
- Each extracted image becomes an `ImageAsset` record linked to its parent question.
- The pipeline MUST attempt to classify each image by type; classification confidence is stored; low-confidence classifications are flagged for admin review.
- Captions or labels beneath images are extracted as text where identifiable.
- An alt-text field is populated: either from a caption if present, or by an AI-generated description (e.g., "Bar chart showing population growth from 1990 to 2020"). This alt-text is used for full-text search indexing and for accessibility.

### Storage

- Images stored at: `questions/images/[question_id]/[image_id].png`
- `ImageAsset` metadata (type, dimensions, caption, alt-text, position) stored in the question database.

### Rendering

- Images render at their stored resolution in preview and PDF export.
- Images are centred within the question layout with caption text beneath.
- In the paper builder question selection panel, images are visible in question thumbnails and full previews so users can assess visual content before adding questions.

---

## Reference and Supplementary Documents

### Purpose

Many exam qualifications are accompanied by companion reference documents that are NOT questions but are required context for sitting or building a paper. The system must store, classify, and utilise these documents distinctly from question-bearing papers.

### Examples by Subject

| Subject | Reference Document Type | Examples |
|---------|------------------------|---------|
| Mathematics | Formula Sheet | AQA A-Level Maths formula booklet, Edexcel formula sheet, OCR MEI formulae |
| Sciences | Data / Periodic Table Sheet | AQA Physics data sheet, Edexcel Chemistry periodic table |
| Economics | Pre-release Material | Case study booklets, data packs (e.g., Economics Paper 3) |
| Geography | Resource Booklet | OS maps, statistical data, photograph collections |
| Languages | Stimulus / Reading Passage | Reading texts, listening transcripts |
| History | Source Booklet | Primary source extracts |

### Classification and Storage

- During ingestion, the pipeline MUST classify PDFs detected as companion documents as `document_type: ReferenceSupplement` on the `Resource` entity.
- A `ReferenceDocument` record is created and linked to the parent `Resource` (or the associated paper component if the parent is known).
- Reference documents are stored under `reference_docs/[board]/[subject_code]/`.
- Reference documents are NOT processed through question boundary detection.
- Formula sheets additionally trigger Formula Library extraction.

### Paper Builder Integration

When a user builds a custom paper, they may attach a reference supplement:

1. **Auto-suggested**: If all selected questions come from a paper that has an associated `ReferenceDocument`, the system suggests attaching it.
2. **Manual selection**: User browses available reference documents filtered by subject/board and selects one.
3. **Custom upload**: User uploads a custom reference document (PDF) to attach to the paper.
4. **Formula Sheet Builder**: User builds a bespoke formula sheet from the Formula Library instead of using an existing one.

The attached reference document renders as a clearly labelled separate section or appendix in the paper preview and exported PDF, with full mathematical typesetting where applicable.

### Reference Document in Paper Builder UI

- A "Reference Documents" panel in the paper builder workspace allows attaching, replacing, or removing a reference supplement.
- The attached document is indicated in the running paper summary ("Reference: AQA A-Level Maths Formula Booklet — attached").
- In the exported PDF, the reference supplement appears after the main question content, separated by a clear section break.

---

## Admin Interface

### Dashboard Views

1. **Crawl Health Dashboard**: Per-board panel showing last crawl time, success rate, new resources found, errors, structural anomaly status, robots.txt compliance status. Manual trigger buttons (full / incremental per board or all boards).

2. **Crawl Log Viewer**: Filterable list of all crawl runs with expandable detail: resources found, errors, skipped items, structural anomaly details.

3. **Resource Review Queue**: Resources flagged for low metadata confidence. Admin can approve, edit metadata, or reject.

4. **Question Review Queue**: Extracted questions flagged for low extraction confidence. Admin can: approve as-is, edit question boundaries, edit metadata/tags, reject.

5. **Spec Mapping Review Queue**: Questions with low-confidence AI spec point mappings. Admin reviews the proposed spec point(s) and approves, adjusts, or rejects.

6. **Examiner Insight Review Queue**: Auto-extracted examiner insights pending approval. Admin confirms, edits, or rejects before they are displayed to teachers.

7. **Specification Map Management**: Browse, search, add, edit, and version SpecificationPoint records. View coverage statistics: how many questions are mapped to each spec point.

8. **Private Corpus Upload**: Upload form for private PDFs. Fields: board, subject, qualification level, year, session, component, document type. On upload, triggers extraction pipeline.

9. **Storage Monitor**: Disk usage breakdown: public PDFs, private PDFs, question images, mark scheme content, exports, database. Per-segment totals.

10. **User Management**: Create/edit/disable user accounts. Assign roles. Manage student profiles (for tutor accounts).

### Admin Roles

| Role | Access |
|------|--------|
| Student | Public catalogue, favourites, question browser (read-only), downloads |
| Teacher | All above + paper builder (public questions only), mark scheme viewing, examiner insights |
| Elevated Teacher | All above + paper builder (public + private questions) |
| Administrator | All above + admin interface, private corpus upload, crawl management, spec map management, examiner insight review |

---

## User Interface Requirements

### Pages and Views

1. **Home / Search Page**: Prominent search bar, quick filters for board and subject, recently added papers, navigation to paper builder and collections.

2. **Catalogue Results Page**: Filterable, sortable list of source papers. Sidebar filters. Resources grouped by component. Availability badges. Pagination.

3. **Resource Detail View**: Full metadata display, download button, link to related resources (mark scheme, examiner report), available questions count (link to paper builder pre-filtered), pre-reform badge where applicable.

4. **Question Browser (read-only)**: Available to students for browsing and downloading individual question PDFs. No paper building capability.

5. **Favourites Page**: Saved resources with organise/remove/download options.

6. **Collections Page**: All named question collections with question counts, last modified date, share status. Create, edit, delete, and share collections.

7. **Paper Builder Page**: Three-panel layout per the full UX specification above.

8. **Preview Page / Panel**: Full-page preview of assembled paper. Navigation between pages. Export and Print buttons.

9. **My Drafts / My Papers Page**: List of saved paper builds with status (Draft / Final / Archived), version count, last modified date, edit and delete options.

10. **Admin Dashboard**: Accessible only to administrators. All admin views listed above.

### Responsive Design

- Minimum supported viewport: 1024px width.
- Mobile support is a lower priority; basic catalogue browsing should function at 768px.
- The paper builder and preview require a minimum 1200px wide viewport; mobile is not expected for these views.

### Key UI Interactions

- **Filter persistence**: Applied filters remain active until explicitly cleared.
- **URL-based state**: Filter state is encoded in the URL for bookmarking and sharing.
- **Instant feedback**: Loading states, result counts, and running mark totals update in real time.
- **Drag-and-drop**: Question reordering uses native HTML5 drag-and-drop with keyboard-accessible alternatives (arrow keys for movement).
- **Keyboard shortcuts**: Documented and accessible via `?` overlay.

### Accessibility (Platform Interface)

- Platform UI MUST comply with WCAG 2.1 Level AA.
- All interactive elements MUST be keyboard navigable.
- All images and icons MUST have appropriate alt text.
- Filter controls MUST be operable via screen reader.
- Colour contrast MUST meet 4.5:1 for normal text, 3:1 for large text.
- PDF export and preview accessibility features are addressed via the Large Print export variant. Full PDF accessibility (e.g., tagged PDFs for screen readers) is out of scope for initial release.

---

## Download Requirements

### Individual Downloads

- Direct PDF download from local store.
- Filename normalised to: `[Board]-[Subject]-[Year]-[Component]-[Type].pdf`.

### Download Packs (ZIP)

- User defines scope via catalogue filters or manual selection.
- System generates ZIP with folder structure:
  ```
  [Board]/
    [Subject]/
      [Year]/
        [Component]-PastPaper.pdf
        [Component]-MarkScheme.pdf
        [Component]-ExaminerReport.pdf
  ```
- Includes `manifest.txt` listing all contents with metadata.
- Packs are generated synchronously for scope up to 50 files; asynchronously for larger sets.
- Completed async packs are available on a "My Downloads" page (no email notification; local system only).
- Packs are saved to local disk and purged after 7 days.

---

## Edge Cases and Error Handling

### Broken Links (Source URLs)

- On 4xx/5xx, mark resource as "Unavailable". Retain last-known-good URL and last-accessible date.
- Attempt to find the resource at alternative URL patterns (board may have restructured).
- After 3 consecutive failed verification attempts across separate crawl cycles, archive the entry (do not delete).

### Renamed Files

- Detect via hash comparison. Update canonical URL. Maintain redirect history.

### Format Changes Across Years

- Maintain per-board, per-era parsing rules with version history.
- Support legacy subject code mappings.
- Flag low-confidence-parse resources for admin review.

### Board Website Redesign

- If a board's URL structure changes significantly between crawl cycles, the structural anomaly detector surfaces an alert in the Crawl Health Dashboard.
- The crawl adapter for that board is flagged as needing review; the admin can update the adapter configuration.
- Resources that cannot be reached due to the structural change are marked "Unavailable — Possible Structural Change" rather than simply "Unavailable."

### PDF Version Correction

- If a PDF at a known URL is updated (SHA-256 changes), the old version is archived as a HashVersion record.
- The new content is ingested and re-processed through the extraction pipeline.
- Admin is alerted that a known resource was updated.

### robots.txt Changes

- robots.txt is re-read at the start of each crawl cycle.
- If a board's robots.txt now disallows a previously crawled path, the system logs this change, pauses crawling that path, and alerts the admin dashboard.
- Operator override (with documented justification in the crawl config) is required before crawling a disallowed path.

### Regional Variants

- Clearly distinguish WJEC (Wales) and Eduqas (England) papers.
- Tag all resources with applicable region. Allow region filtering.

### Login-Gated Content

- Record in catalogue with status "Login Required". Provide link to exam board's resource page.
- Do NOT attempt to bypass or circumvent authentication.
- Do NOT pass user credentials to exam board sites.

### Non-PDF Resources

- Catalogue with a format indicator (Word, HTML, etc.).
- Link to the original resource in its native format.
- No conversion attempted.

### Ambiguous Question Boundaries

- Where the extraction pipeline cannot determine question boundaries with confidence >= 0.7, flag the entire question set from that PDF for admin review.
- Admin uses the review interface to manually confirm or correct boundaries.

### Multi-Part Group Integrity Failures

- If the extraction pipeline identifies a multi-part question group but cannot extract all parts with sufficient confidence, the entire group is flagged for admin review.
- Admin reviews and either approves the extracted parts or manually corrects the group boundaries.

### Partial or Corrupted PDFs

- Detect incomplete downloads via content-length header vs. actual bytes received.
- Retry download up to 3 times with backoff.
- If still incomplete, mark as "Download Failed" in the crawl log and retry on next crawl cycle.

---

## Security and Compliance

### Data Protection

- Comply with UK GDPR for all personal data (user accounts, preferences, usage logs, student profile names).
- Minimise data collection: basic catalogue browsing requires authentication but no personal data beyond a username.
- Provide account deletion capability.
- No data transmitted to third parties.
- Student profile data (names used by tutors) must be deletable and is stored only locally.

### Copyright and Legal

- **Operator-declared compliance**: This system is operated by an institutional examination centre with full legal access to UK examination board materials under regulatory board permissions. The development team implements accordingly and documents this declaration.
- Copyright attribution is displayed for all resources.
- A mechanism for rights holder takedown requests is implemented (admin can remove any resource from the catalogue and disk).
- Exam board materials are not modified, rebranded, or redistributed externally.
- The system serves a closed institutional user base, not the open public internet.
- Pre-reform questions are clearly labelled to prevent confusion with current-specification content.

### Crawler Ethics

- Honest User-Agent: `ExamPaperCollector/1.0`.
- robots.txt read, logged, and respected on all target domains. Operator override requires explicit documented configuration entry.
- No authentication bypass or credential use.
- Rate limiting enforced to avoid undue server load.
- Crawl targets only publicly reachable pages.

### Platform Security

- All admin routes protected by role-based access control.
- Private corpus files served only to authorised roles; filesystem paths not exposed in URLs.
- Input validation on all search, filter, and upload inputs.
- No external API calls at runtime; fully air-gapped from the internet during normal operation.
- Mark scheme content and examiner insights are access-controlled: students cannot access raw mark scheme content or examiner reports directly through the API.

---

## Performance and Scale

### Expected Scale

| Metric | Estimate | Notes |
|--------|----------|-------|
| Total source PDFs | 50,000 - 200,000 | Across all boards, subjects, years |
| Questions in DB | 2,000,000 - 10,000,000 | Estimated 10-50 questions per paper |
| Specification points | ~5,000-20,000 | Across all boards, subjects, levels, and spec versions |
| Catalogue growth rate | ~5,000-10,000 new PDFs/year | Seasonal peaks |
| Concurrent users | 500 | Peak during revision season April-June |
| Storage (PDFs) | 500GB - 2TB | Average PDF 500KB-5MB |
| Storage (question images) | 200GB - 1TB | Estimated |
| Storage (mark scheme content) | ~400GB at full scale | Estimated |

### Performance Targets

| Operation | Target |
|-----------|--------|
| Homepage load | < 2 seconds |
| Catalogue search results | < 1 second |
| Paper builder question filter results | < 1 second |
| Full-text question search results | < 2 seconds |
| Preview render (up to 30 questions) | < 2 seconds |
| PDF export (up to 30 questions) | < 10 seconds |
| Large print PDF export | < 15 seconds |
| Batch variant generation (5 variants, 30 questions each) | < 60 seconds |
| ZIP pack generation (up to 50 files) | < 30 seconds |
| ZIP pack generation (50+ files) | Async, available within 5 minutes |
| Full crawl (all boards) | Complete within 48 hours |
| Question extraction (per PDF) | < 60 seconds average |
| Spec mapping (per question, AI-assisted) | < 5 seconds |

---

## Development Priority Order

Functionality is the explicit priority. UI refinement and visual polish are secondary. The system is a multi-phase platform; the recommended build sequence is:

**Phase 1 — Crawler + Ingestion Pipeline + Local Storage**
- Local disk storage architecture (directory structure, access controls, database setup)
- Crawler subsystem: board adapters, scheduling, robots.txt handling, deduplication (SHA-256), crawl logging
- PDF metadata extraction: filename parsing, page content analysis, confidence scoring, reference supplement detection
- Crawl health dashboard (admin)

**Phase 2 — Question Extraction (Text, Equations, Images, Multi-Part Grouping)**
- PDF text extraction with position data
- Question boundary detection and confidence scoring
- QuestionGroup detection: multi-part grouping and shared-stimulus grouping
- Image region extraction and classification (ImageAsset)
- Equation/formula extraction: LaTeX/MathML structured storage and high-res fallback crops
- Extraction rule versioning and re-runnability

**Phase 3 — Metadata Tagging**
- Per-question metadata tagging: board, subject, year, type, marks, topic tags
- Pre-reform flag assignment
- Confidence scoring and flagging for admin review
- Admin review queue for questions and resources

**Phase 4 — Specification Mapping**
- SpecificationPoint entity and library (initial seed data for all target boards/subjects/levels)
- AI-assisted spec mapping pipeline
- Spec mapping confidence scoring and review queue
- Spec Map management admin view
- Legacy (pre-reform) vs current spec version handling

**Phase 5 — Mark Scheme Pairing + Examiner Report Processing**
- Mark scheme content extraction and per-question pairing
- ExaminerInsight extraction from examiner report PDFs
- ExaminerInsight review queue (admin)
- Reference document handling: ReferenceDocument records, Formula Library extraction from formula sheets
- Admin management for reference documents and formula library entries

**Phase 6 — Question Browser + Search + Filtering (Core UI)**
- Catalogue search and filtering UI
- Full-text question search (including equations via LaTeX text, image alt-text)
- Question browser with filter chips (all defined filters)
- Question card rendering: thumbnail, metadata badges, spec point tags, usage indicators
- Hover/expand card with full question preview, mark scheme toggle, examiner insight indicator
- Equation rendering integration (KaTeX) in question browser
- Favourites (starred questions) and Collections (named sets)

**Phase 7 — Paper Builder Core (Canvas, Drag-Drop, Sections, Marks Counter)**
- Three-panel paper builder layout
- Drag-from-browser-to-canvas interaction
- Canvas question list with drag-to-reorder, delete, auto-renumber
- Live marks counter
- Section management (create, rename, reorder, per-section marks)
- Multi-part QuestionGroup integrity enforcement (auto-add, warn-on-remove)
- Answer space auto-calibration with user override
- Smart Suggest and duplicate detection
- Draft save and load
- Usage tracking recording on export

**Phase 8 — Preview + PDF Export Engine**
- Visual preview system: A4 CSS layout, live updates, page break representation
- Question type rendering in preview (MCQ, Structured, ExtendedWriting, DiagramBased, Calculation, DataResponse)
- Equation rendering in preview (KaTeX/MathJax)
- Image rendering in preview
- PDF export engine: headless browser render path
- Print-ready PDF and screen-optimised PDF exports
- Reference supplement appendix in export

**Phase 9 — Cover Page, Watermarking, Branding**
- Cover Page Builder with all configurable fields
- Candidate details box
- School/centre name and logo upload
- Confidentiality marking options
- Watermarking (page-level watermark in export)
- Draft/Final status with watermark behaviour

**Phase 10 — QA Mode, Version History, Batch Generation**
- Paper QA / Review Mode with all defined checks, pass/fail indicators, export blocking on critical failures
- Version history: auto-save, named versions, version list panel
- Diff view between versions
- Restore from previous version
- Batch variant generation (N variants, randomised order)
- Different-paper batch generation (N non-repeating papers from same filter criteria)

**Phase 11 — Differentiation Tools, Large Print, Accessibility Variants**
- Tiered Paper mode (Foundation / Higher assignment per question)
- Foundation and Higher PDF exports from one build session
- Large Print PDF export (increased font, line spacing, JCQ-compliant layout)

**Phase 12 — Collections, Favourites, Usage Tracking**
- Collections: create, name, add questions, share
- Per-student usage tracking (StudentProfile and tutor mode)
- "Not used recently" filter using usage tracking data
- Usage display on question cards (last used date, times used)
- Export format panel (all format options: JSON build file, interleaved, mark scheme, large print, tiered)
- Time estimation display and QA check

**Phase 13 — Spec Coverage Heatmap, Analytics**
- Specification Coverage Heatmap: visual grid, colour-coded by coverage status
- Live spec coverage in paper builder right panel
- Standalone spec coverage admin report
- Per-paper spec coverage report as optional export

**Phase 14 — Admin Interface (Crawl Dashboard, Review Queues, User Management)**
- Full admin dashboard with all queue views (resource review, question review, spec mapping review, examiner insight review)
- Crawl health dashboard with structural anomaly alerts
- Specification Map management view
- Private corpus upload
- Storage monitor
- User management and role assignment
- Keyboard shortcuts implementation and help overlay
- UI polish and responsive refinement

---

## Assumptions Made

1. All six target exam boards have publicly accessible listing pages for past papers; some individual resources may require login.
2. The system is hosted on a local server within the institution's network; it does not serve the open public internet.
3. Primary qualifications in scope: GCSE, AS-Level, A-Level, IGCSE. BTEC, Cambridge Nationals, and vocational qualifications are out of initial scope.
4. The system is accessed via modern desktop browsers (Chrome, Firefox, Safari, Edge — last 2 major versions).
5. No mobile native app is required. Paper builder is desktop-only. Catalogue browsing is responsive to 768px.
6. No real-time notifications or email delivery; everything is local and synchronous or polled.
7. SQLite or an embedded database is sufficient for initial scale; migration path to PostgreSQL is documented but not required at launch.
8. The operator provides the hardware with adequate local disk capacity per the storage estimates above.
9. Question extraction will not be perfect at launch; the admin review queue is a first-class production workflow, not a temporary workaround.
10. Non-PDF resources (Word, HTML) are out of scope for extraction; they are linked only.
11. The 2017 curriculum reform is the primary version boundary for the English specification point library. Pre-reform papers are a recognised and useful resource but are clearly distinguished.
12. AI-assisted spec mapping and examiner insight extraction will require a locally deployable AI model or an offline embedding pipeline; no external AI API calls are made at runtime (consistent with NFR-007).
13. Specification point data must be seeded manually from published exam board specifications; it cannot be scraped automatically as it is typically published as PDF or Word documents rather than machine-readable formats.
14. For the initial release, per-student usage tracking is a single-user feature (one tutor account tracks one set of student profiles); cross-user student tracking (e.g., multiple tutors sharing a student record) is out of scope.

---

## Clarifications Received

All clarification questions from the initial drafts have been resolved. Summary of answers received:

| # | Topic | Resolution |
|---|-------|------------|
| 1 | Crawl frequency | Weekly full crawl + daily incremental during exam season (April-June, Oct-Nov); per-board schedule configurable |
| 2 | Authentication / access | No credential passing. Autonomous scrape from publicly accessible sources only. Operator-declared institutional compliance with regulatory board permissions. |
| 3 | Concurrent users | 500 confirmed |
| 4 | Crawler User-Agent | Honest identification: `ExamPaperCollector/1.0` — appropriate for regulated institutional operator |
| 5 | Admin interface + scope | Major architectural pivot: system is an exam paper building platform. Admin manages private corpus. Full question extraction pipeline, paper builder, visual preview, and PDF export required. |
| 6 | Download delivery | Local disk only. No email or notification. Downloads available immediately or via "My Downloads" page for async packs. |
| 7 | Storage model | Store copies locally on disk. Public/private segment separation. |
| 8 | Login-gated | No credential passing. Login-gated content flagged only. System operates autonomously on public resources. |
| 9 | Non-PDF resources | Link to originals in native format. No conversion. |
| 10 | PDF accessibility | Large print variant in scope. Full tagged PDF accessibility (screen reader) out of scope for initial release. Platform UI meets WCAG 2.1 AA. |
| 11 | Legal basis | Operator-declared full compliance under UK examination regulatory boards. Documented as operator-asserted. |
| 12 | Spec mapping | AI-assisted, locally deployed; no external API dependency. Admin review queue for low-confidence mappings. |
| 13 | Mark scheme pairing | Per-question pairing from corresponding mark scheme PDFs. Mark scheme PDF export is a first-class export format. |
| 14 | Examiner insights | Extracted from examiner report PDFs. Admin review before teacher display. Never shown on student output. |
| 15 | Differentiation tools | Tiered Paper mode (Foundation/Higher) produces two PDFs from one build session. In scope. |

---

## Review and Acceptance Checklist

### Content Quality
- [x] Focused on user needs and business value
- [x] Written for stakeholders and development team
- [x] All mandatory sections completed
- [x] No [NEEDS CLARIFICATION] markers remain
- [x] All four user persona full journeys documented

### Requirement Completeness
- [x] User stories defined with acceptance criteria
- [x] Functional requirements are testable
- [x] Data model fully specified (all entities including new: SpecificationPoint, QuestionGroup, PaperBuild, PaperVersion, Collection, ExaminerInsight)
- [x] Edge cases documented (including new: robots.txt changes, board redesign, PDF version corrections, pre-reform questions)
- [x] Error handling defined
- [x] Security and compliance addressed
- [x] Performance targets specified
- [x] Accessibility requirements defined
- [x] All clarifications resolved
- [x] Development priority order stated (14 phases)

### Specification Readiness
- [x] Self-contained and understandable without external context
- [x] Consistent terminology throughout
- [x] Assumptions documented (14 assumptions)
- [x] Architectural pivot (exam paper builder) fully reflected
- [x] Private/public corpus segmentation defined
- [x] Question extraction pipeline specified (12-stage pipeline)
- [x] PDF export engine specified
- [x] Maths equation extraction and rendering specified (LaTeX/MathML/fallback image; KaTeX/MathJax render)
- [x] Image-within-question extraction and classification specified
- [x] Reference supplement document type defined and classified
- [x] ReferenceDocument and FormulaLibraryEntry entities specified
- [x] Formula Sheet Builder feature specified
- [x] Curriculum/Specification Mapping fully specified (SpecificationPoint entity, AI tagging, admin review, pre-reform handling)
- [x] Mark Scheme Pairing fully specified (per-question content, export modes, QA check integration)
- [x] Examiner Report Insights fully specified (extraction, ExaminerInsight entity, display rules, admin review queue)
- [x] Question Context Integrity Rules fully specified (multi-part and shared-stimulus groups, auto-add behaviour, canvas ordering)
- [x] Paper Builder full UX specified (three-panel layout, filter chips, question card design, canvas behaviour, smart suggest, duplicate detection)
- [x] Section Management specified
- [x] Cover Page Builder fully specified
- [x] Differentiation Tools (Tiered Paper mode) fully specified
- [x] Large Print / Accessibility Variants specified
- [x] Watermarking and Branding specified (Draft/Final status, confidentiality marking)
- [x] Batch Paper Generation specified (variant mode and different-paper mode)
- [x] Version History fully specified (auto-save, named versions, diff view, restore)
- [x] Export Formats fully specified (all 7 format types)
- [x] Time Estimation specified
- [x] Paper QA / Review Mode fully specified (all checks, blocking vs. warning, report display)
- [x] Full-Text Question Search specified
- [x] Favourites and Collections specified
- [x] Usage Tracking specified (global and per-student)
- [x] Specification Coverage Heatmap specified
- [x] Keyboard Shortcuts specified
- [x] Crawler edge cases expanded (robots.txt, board redesign, PDF versioning, crawl health dashboard)
- [x] Question Database Schema updated with all new fields (spec_points, examiner_insights, usage_count, last_used_at, difficulty_indicator, question_group_id, mark_scheme_content, has_equation, alt_text on ImageAsset)
- [x] Development priority restructured into 14 logical phases
- [x] Ready for implementation planning
