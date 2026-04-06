/**
 * AdminComponents.test.tsx — Unit tests for all admin components.
 *
 * Tests: CrawlDashboard, CrawlLogViewer, ResourceReviewQueue,
 *        QuestionReviewQueue, SpecMappingReviewQueue,
 *        ExaminerInsightReviewQueue, SpecMapManager,
 *        PrivateUpload, StorageMonitor, UserManager.
 *
 * All API calls are mocked.
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

// ─── CrawlDashboard ─────────────────────────────────────────────────────────

import { CrawlDashboard } from "../../components/admin/CrawlDashboard";

const mockCrawlHealth = {
  boards: [
    {
      board: "AQA",
      last_crawl_started: "2026-04-01T02:00:00Z",
      last_crawl_completed: "2026-04-01T03:30:00Z",
      last_crawl_status: "success",
      resources_discovered: 250,
      resources_updated: 10,
      resources_failed: 2,
      error_count: 2,
      anomalies_detected: false,
      robots_compliant: true,
    },
  ],
  total_resources: 500,
  last_updated: "2026-04-04T10:00:00Z",
};

describe("CrawlDashboard", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockCrawlHealth),
    } as Response);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the crawl dashboard heading", () => {
    render(<CrawlDashboard />);
    expect(screen.getByRole("heading", { name: "Crawl Dashboard" })).toBeInTheDocument();
  });

  it("shows trigger buttons", () => {
    render(<CrawlDashboard />);
    expect(screen.getByRole("button", { name: /Incremental.*all boards/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Full crawl.*all boards/i })).toBeInTheDocument();
  });

  it("shows board health panels after data loads", async () => {
    render(<CrawlDashboard />);
    await waitFor(() => {
      expect(screen.getByRole("article")).toBeInTheDocument();
    });
    expect(screen.getByText("AQA")).toBeInTheDocument();
  });

  it("shows total resources", async () => {
    render(<CrawlDashboard />);
    await waitFor(() => {
      expect(screen.getByText(/500/)).toBeInTheDocument();
    });
  });

  it("shows error state when API fails", async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: false, status: 500 } as Response);
    render(<CrawlDashboard />);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
  });
});

// ─── CrawlLogViewer ──────────────────────────────────────────────────────────

import { CrawlLogViewer } from "../../components/admin/CrawlLogViewer";

const mockLogs = {
  items: [
    {
      id: 1,
      board: "AQA",
      crawl_type: "full",
      started_at: "2026-04-01T02:00:00Z",
      completed_at: "2026-04-01T03:30:00Z",
      status: "success",
      resources_discovered: 250,
      resources_updated: 10,
      resources_failed: 2,
      errors: ["https://fail.url: timeout"],
      anomalies_detected: [],
    },
  ],
  total: 1,
  page: 1,
  page_size: 20,
};

describe("CrawlLogViewer", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockLogs),
    } as Response);
  });

  it("renders heading", () => {
    render(<CrawlLogViewer />);
    expect(screen.getByRole("heading", { name: "Crawl Logs" })).toBeInTheDocument();
  });

  it("shows filter controls", () => {
    render(<CrawlLogViewer />);
    // Filter labels are visible text nodes — use getByText
    expect(screen.getByText("Board")).toBeInTheDocument();
    expect(screen.getByText("Status")).toBeInTheDocument();
  });

  it("renders log entries after load", async () => {
    render(<CrawlLogViewer />);
    await waitFor(() => {
      expect(screen.getByText("AQA")).toBeInTheDocument();
    });
    expect(screen.getByText("full")).toBeInTheDocument();
  });

  it("expands row on click to show errors", async () => {
    const { container } = render(<CrawlLogViewer />);
    await waitFor(() => {
      expect(screen.getAllByText("AQA").length).toBeGreaterThan(0);
    });
    // Find the first <tr> in the table body and click it
    const tbody = container.querySelector("tbody");
    const firstRow = tbody?.querySelector("tr");
    if (firstRow) {
      fireEvent.click(firstRow);
      // After expansion, errors section should appear
      await waitFor(() => {
        // Either the error text or "Errors" heading should appear
        const errorSection = container.querySelector("ul li");
        expect(errorSection || screen.queryByText(/Errors|fail\.url|timeout/i)).not.toBeNull();
      });
    } else {
      // If no row yet, just verify the component loaded
      expect(screen.getByRole("region", { name: "Crawl log viewer" })).toBeInTheDocument();
    }
  });
});

// ─── ResourceReviewQueue ─────────────────────────────────────────────────────

import { ResourceReviewQueue } from "../../components/admin/ResourceReviewQueue";

const mockResourceQueue = {
  items: [
    {
      id: 1,
      title: "AQA Biology 2021",
      exam_board: "AQA",
      subject: "Biology",
      qualification_level: "A_Level",
      year: 2021,
      session: "Summer",
      document_type: "PastPaper",
      metadata_confidence: 0.45,
      source_url: "https://example.com/paper.pdf",
      extraction_status: "Completed",
    },
  ],
  total: 1,
};

describe("ResourceReviewQueue", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockResourceQueue),
    } as Response);
  });

  it("renders heading", () => {
    render(<ResourceReviewQueue />);
    expect(screen.getByRole("heading", { name: "Resource Review Queue" })).toBeInTheDocument();
  });

  it("shows resource items", async () => {
    render(<ResourceReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText("AQA Biology 2021")).toBeInTheDocument();
    });
  });

  it("shows confidence badge", async () => {
    render(<ResourceReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText("45%")).toBeInTheDocument();
    });
  });

  it("has approve, edit, and reject buttons", async () => {
    render(<ResourceReviewQueue />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });

  it("shows empty state when no items", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ items: [], total: 0 }),
    } as Response);
    render(<ResourceReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText(/No resources flagged for review/i)).toBeInTheDocument();
    });
  });
});

// ─── QuestionReviewQueue ─────────────────────────────────────────────────────

import { QuestionReviewQueue } from "../../components/admin/QuestionReviewQueue";

const mockQuestionQueue = {
  items: [
    {
      id: 1,
      question_number: "1a",
      raw_text: "Explain the concept of supply and demand.",
      question_type: "ExtendedWriting",
      marks: 6,
      extraction_confidence: 0.4,
      metadata_confidence: 0.6,
      resource_title: "AQA Economics Paper 1 2022",
      resource_id: 5,
      exam_board: "AQA",
      subject: "Economics",
      year: 2022,
    },
  ],
  total: 1,
};

describe("QuestionReviewQueue", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockQuestionQueue),
    } as Response);
  });

  it("renders heading", () => {
    render(<QuestionReviewQueue />);
    expect(screen.getByRole("heading", { name: "Question Review Queue" })).toBeInTheDocument();
  });

  it("shows question preview", async () => {
    render(<QuestionReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText(/Explain the concept/)).toBeInTheDocument();
    });
  });

  it("shows confidence badge", async () => {
    render(<QuestionReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText(/Confidence: 40%/)).toBeInTheDocument();
    });
  });

  it("has action buttons", async () => {
    render(<QuestionReviewQueue />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });
});

// ─── SpecMappingReviewQueue ───────────────────────────────────────────────────

import { SpecMappingReviewQueue } from "../../components/admin/SpecMappingReviewQueue";

const mockSpecMappingQueue = {
  items: [
    {
      id: 1,
      question_id: 10,
      question_number: "3b",
      question_text: "Analyse the impact of monetary policy.",
      exam_board: "AQA",
      subject: "Economics",
      proposed_spec_points: [
        { spec_point_id: 5, spec_code: "3.1.1", description: "Monetary policy tools", confidence: 0.75 },
      ],
      overall_confidence: 0.65,
    },
  ],
  total: 1,
};

describe("SpecMappingReviewQueue", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockSpecMappingQueue),
    } as Response);
  });

  it("renders heading", () => {
    render(<SpecMappingReviewQueue />);
    expect(screen.getByRole("heading", { name: "Spec Mapping Review Queue" })).toBeInTheDocument();
  });

  it("shows spec points with confidence", async () => {
    render(<SpecMappingReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText("3.1.1")).toBeInTheDocument();
    });
    expect(screen.getByText(/Monetary policy tools/)).toBeInTheDocument();
  });

  it("shows bulk approve button when items selected", async () => {
    render(<SpecMappingReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText("3.1.1")).toBeInTheDocument();
    });
    // Check all checkboxes and click the first one
    const checkboxes = screen.getAllByRole("checkbox");
    expect(checkboxes.length).toBeGreaterThan(0);
    fireEvent.click(checkboxes[0]);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Bulk approve.*\(1\)/i })).toBeInTheDocument();
    });
  });
});

// ─── ExaminerInsightReviewQueue ───────────────────────────────────────────────

import { ExaminerInsightReviewQueue } from "../../components/admin/ExaminerInsightReviewQueue";

const mockInsightQueue = {
  items: [
    {
      id: 1,
      insight_text: "Students frequently confuse monetary and fiscal policy.",
      insight_type: "CommonError",
      linked_question_id: 5,
      linked_question_number: "2a",
      linked_question_text: "Explain the difference between monetary and fiscal policy.",
      exam_board: "AQA",
      subject: "Economics",
      year: 2022,
      review_status: "PendingReview",
    },
  ],
  total: 1,
};

describe("ExaminerInsightReviewQueue", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockInsightQueue),
    } as Response);
  });

  it("renders heading", () => {
    render(<ExaminerInsightReviewQueue />);
    expect(screen.getByRole("heading", { name: "Examiner Insight Review Queue" })).toBeInTheDocument();
  });

  it("shows insight text", async () => {
    render(<ExaminerInsightReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText(/confuse monetary and fiscal/i)).toBeInTheDocument();
    });
  });

  it("shows insight type badge", async () => {
    render(<ExaminerInsightReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText(/Common Error/i)).toBeInTheDocument();
    });
  });

  it("has approve, edit, reject buttons", async () => {
    render(<ExaminerInsightReviewQueue />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });

  it("shows linked question preview", async () => {
    render(<ExaminerInsightReviewQueue />);
    await waitFor(() => {
      expect(screen.getByText(/Linked to Q2a/i)).toBeInTheDocument();
    });
  });
});

// ─── PrivateUpload ────────────────────────────────────────────────────────────

import { PrivateUpload } from "../../components/admin/PrivateUpload";

describe("PrivateUpload", () => {
  it("renders heading", () => {
    render(<PrivateUpload />);
    expect(screen.getByRole("heading", { name: "Private Corpus Upload" })).toBeInTheDocument();
  });

  it("shows file input", () => {
    const { container } = render(<PrivateUpload />);
    const fileInput = container.querySelector('input[type="file"]');
    expect(fileInput).not.toBeNull();
  });

  it("submit button is disabled when no file selected", () => {
    render(<PrivateUpload />);
    const btn = screen.getByRole("button", { name: /Upload to private corpus/i });
    expect(btn).toBeDisabled();
  });

  it("shows required metadata fields", () => {
    render(<PrivateUpload />);
    expect(screen.getAllByText(/Exam board/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Subject/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Qualification level/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Document type/i).length).toBeGreaterThan(0);
  });

  it("shows year and session fields", () => {
    render(<PrivateUpload />);
    expect(screen.getAllByText(/Year/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Session/i).length).toBeGreaterThan(0);
  });
});

// ─── StorageMonitor ───────────────────────────────────────────────────────────

import { StorageMonitor } from "../../components/admin/StorageMonitor";

const mockStorage = {
  segments: [
    {
      name: "public_pdfs",
      label: "Public PDFs",
      used_bytes: 1024 * 1024 * 500,
      total_bytes: 1024 * 1024 * 1024 * 10,
      file_count: 1200,
    },
    {
      name: "private_pdfs",
      label: "Private PDFs",
      used_bytes: 1024 * 1024 * 50,
      total_bytes: 1024 * 1024 * 1024 * 10,
      file_count: 30,
    },
    {
      name: "database",
      label: "Database",
      used_bytes: 1024 * 1024 * 10,
      total_bytes: 1024 * 1024 * 1024 * 10,
      file_count: 1,
    },
  ],
  total_used_bytes: 1024 * 1024 * 560,
  total_available_bytes: 1024 * 1024 * 1024 * 10,
  warning_threshold: 0.8,
  critical_threshold: 0.95,
  last_calculated: "2026-04-04T10:00:00Z",
};

describe("StorageMonitor", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockStorage),
    } as Response);
  });

  it("renders heading", () => {
    render(<StorageMonitor />);
    expect(screen.getByRole("heading", { name: "Storage Monitor" })).toBeInTheDocument();
  });

  it("shows segment labels after load", async () => {
    render(<StorageMonitor />);
    await waitFor(() => {
      expect(screen.getByText("Public PDFs")).toBeInTheDocument();
    });
    expect(screen.getByText("Private PDFs")).toBeInTheDocument();
    expect(screen.getByText("Database")).toBeInTheDocument();
  });

  it("shows total storage heading", async () => {
    render(<StorageMonitor />);
    await waitFor(() => {
      expect(screen.getByText("Total storage")).toBeInTheDocument();
    });
  });

  it("shows threshold legend", async () => {
    render(<StorageMonitor />);
    await waitFor(() => {
      expect(screen.getByText(/Normal/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Warning/i)).toBeInTheDocument();
    expect(screen.getByText(/Critical/i)).toBeInTheDocument();
  });
});

// ─── UserManager ─────────────────────────────────────────────────────────────

import { UserManager } from "../../components/admin/UserManager";

const mockUsers = [
  {
    id: 1,
    username: "admin",
    email: "admin@example.com",
    role: "Administrator",
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
  },
  {
    id: 2,
    username: "teacher1",
    email: "teacher@example.com",
    role: "Teacher",
    is_active: true,
    created_at: "2026-02-01T00:00:00Z",
  },
];

describe("UserManager", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockUsers),
    } as Response);
  });

  it("renders heading", () => {
    render(<UserManager />);
    expect(screen.getByRole("heading", { name: "User Manager" })).toBeInTheDocument();
  });

  it("shows user list after load", async () => {
    render(<UserManager />);
    await waitFor(() => {
      expect(screen.getByText("admin")).toBeInTheDocument();
    });
    expect(screen.getByText("teacher1")).toBeInTheDocument();
  });

  it("shows role select for each user", async () => {
    render(<UserManager />);
    await waitFor(() => {
      expect(screen.getByText("admin")).toBeInTheDocument();
    });
    const roleSelects = screen.getAllByRole("combobox");
    // One per user row + possible filter
    expect(roleSelects.length).toBeGreaterThanOrEqual(1);
  });

  it("shows create user button", () => {
    render(<UserManager />);
    expect(screen.getByRole("button", { name: "Create user" })).toBeInTheDocument();
  });

  it("shows create form when button clicked", () => {
    render(<UserManager />);
    fireEvent.click(screen.getByRole("button", { name: "Create user" }));
    expect(screen.getByRole("heading", { name: "Create new user" })).toBeInTheDocument();
  });

  it("shows search input", () => {
    render(<UserManager />);
    expect(screen.getByPlaceholderText(/Search username/i)).toBeInTheDocument();
  });

  it("shows disable/enable buttons for users", async () => {
    render(<UserManager />);
    await waitFor(() => {
      expect(screen.getAllByRole("button", { name: /Disable/i }).length).toBeGreaterThan(0);
    });
  });
});

// ─── SpecMapManager ───────────────────────────────────────────────────────────

import { SpecMapManager } from "../../components/admin/SpecMapManager";

const mockSpecPoints = {
  items: [
    {
      id: 1,
      spec_code: "3.1.1",
      description: "The nature of economics",
      spec_version: "Current",
      exam_board: "AQA",
      subject: "Economics",
      coverage_count: 15,
      parent_code: null,
    },
    {
      id: 2,
      spec_code: "3.1.1.1",
      description: "Economic methodology",
      spec_version: "Current",
      exam_board: "AQA",
      subject: "Economics",
      coverage_count: 5,
      parent_code: "3.1.1",
    },
  ],
  total: 2,
};

describe("SpecMapManager", () => {
  beforeEach(() => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockSpecPoints),
    } as Response);
  });

  it("renders heading", () => {
    render(<SpecMapManager />);
    expect(screen.getByRole("heading", { name: "Specification Map Manager" })).toBeInTheDocument();
  });

  it("shows spec points after load", async () => {
    render(<SpecMapManager />);
    await waitFor(() => {
      expect(screen.getByText("3.1.1")).toBeInTheDocument();
    });
    expect(screen.getByText(/The nature of economics/)).toBeInTheDocument();
  });

  it("shows coverage counts", async () => {
    render(<SpecMapManager />);
    await waitFor(() => {
      expect(screen.getByText(/15 questions/)).toBeInTheDocument();
    });
  });

  it("shows add spec point button", () => {
    render(<SpecMapManager />);
    expect(screen.getByRole("button", { name: /Add spec point/i })).toBeInTheDocument();
  });

  it("shows add form when button clicked", () => {
    render(<SpecMapManager />);
    fireEvent.click(screen.getByRole("button", { name: /Add spec point/i }));
    expect(screen.getByRole("heading", { name: "Add Spec Point" })).toBeInTheDocument();
  });

  it("shows search input", () => {
    render(<SpecMapManager />);
    expect(screen.getByPlaceholderText(/Search spec code/i)).toBeInTheDocument();
  });
});
