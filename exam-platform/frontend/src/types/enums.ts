/**
 * types/enums.ts — TypeScript enum types matching Python backend enums.
 *
 * Keep in sync with app/models/__init__.py.
 */

export enum ExamBoard {
  AQA = "AQA",
  OCR = "OCR",
  EDEXCEL = "EDEXCEL",
  WJEC = "WJEC",
  CCEA = "CCEA",
  CAIE = "CAIE",
}

export enum QualificationLevel {
  GCSE = "GCSE",
  AS_LEVEL = "AS_LEVEL",
  A_LEVEL = "A_LEVEL",
  IGCSE = "IGCSE",
}

export enum DocumentType {
  PAST_PAPER = "PastPaper",
  MARK_SCHEME = "MarkScheme",
  EXAMINER_REPORT = "ExaminerReport",
  SPECIMEN_PAPER = "SpecimenPaper",
  GRADE_BOUNDARIES = "GradeBoundaries",
  REFERENCE_SUPPLEMENT = "ReferenceSupplement",
}

export enum QuestionType {
  MCQ = "MCQ",
  STRUCTURED = "Structured",
  EXTENDED_WRITING = "ExtendedWriting",
  DIAGRAM_BASED = "DiagramBased",
  CALCULATION = "Calculation",
  DATA_RESPONSE = "DataResponse",
}

export enum Tier {
  FOUNDATION = "Foundation",
  HIGHER = "Higher",
  CORE = "Core",
  EXTENDED = "Extended",
}

export enum Session {
  JANUARY = "January",
  MAY_JUNE = "MayJune",
  OCTOBER_NOVEMBER = "OctoberNovember",
  SPECIMEN = "Specimen",
}

export enum AvailabilityStatus {
  AVAILABLE = "Available",
  LOGIN_REQUIRED = "LoginRequired",
  UNAVAILABLE = "Unavailable",
  MOVED = "Moved",
}

export enum ExtractionStatus {
  PENDING = "Pending",
  IN_PROGRESS = "InProgress",
  COMPLETED = "Completed",
  FAILED = "Failed",
  FLAGGED_FOR_REVIEW = "FlaggedForReview",
}

export enum UserRole {
  STUDENT = "Student",
  TEACHER = "Teacher",
  ELEVATED_TEACHER = "ElevatedTeacher",
  ADMINISTRATOR = "Administrator",
}

export enum MarkSchemeStatus {
  PAIRED = "Paired",
  NO_PAIR_FOUND = "NoPairFound",
  PAIRING_FAILED = "PairingFailed",
}

export enum ReviewStatus {
  PENDING_REVIEW = "PendingReview",
  ADMIN_APPROVED = "AdminApproved",
  ADMIN_REJECTED = "AdminRejected",
}
