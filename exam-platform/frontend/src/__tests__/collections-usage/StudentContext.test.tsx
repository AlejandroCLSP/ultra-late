/**
 * Phase 12 — Unit tests for StudentContext component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { StudentContext } from "../../components/question-browser/StudentContext";
import type { StudentContextValue } from "../../components/question-browser/StudentContext";

// Mock the students service
vi.mock("../../services/collections", () => ({
  studentsService: {
    list: vi.fn().mockResolvedValue([
      { id: 1, user_id: 10, student_name: "Alice Smith", created_at: "2026-01-01T00:00:00Z" },
      { id: 2, user_id: 10, student_name: "Bob Jones", created_at: "2026-01-02T00:00:00Z" },
    ]),
    create: vi.fn().mockResolvedValue({
      id: 3, user_id: 10, student_name: "New Student", created_at: "2026-04-04T00:00:00Z",
    }),
  },
}));

const defaultValue: StudentContextValue = {
  studentId: null,
  studentName: null,
  notUsedWithStudentMonths: null,
};

describe("StudentContext", () => {
  const mockOnChange = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders the student context label", async () => {
    render(<StudentContext value={defaultValue} onChange={mockOnChange} />);
    await waitFor(() => {
      expect(screen.getByText(/student context/i)).toBeInTheDocument();
    });
  });

  it("renders student dropdown with options after loading", async () => {
    render(<StudentContext value={defaultValue} onChange={mockOnChange} />);
    await waitFor(() => {
      const select = screen.getByRole("combobox", { name: /select student context/i });
      expect(select).toBeInTheDocument();
    });
  });

  it("shows student names in dropdown", async () => {
    render(<StudentContext value={defaultValue} onChange={mockOnChange} />);
    await waitFor(() => {
      expect(screen.getByText("Alice Smith")).toBeInTheDocument();
      expect(screen.getByText("Bob Jones")).toBeInTheDocument();
    });
  });

  it("shows + New student button", async () => {
    render(<StudentContext value={defaultValue} onChange={mockOnChange} />);
    await waitFor(() => {
      expect(screen.getByText(/\+ new student/i)).toBeInTheDocument();
    });
  });

  it("shows not-used filter when student is selected", async () => {
    const withStudent: StudentContextValue = {
      studentId: 1,
      studentName: "Alice Smith",
      notUsedWithStudentMonths: null,
    };
    render(<StudentContext value={withStudent} onChange={mockOnChange} />);
    await waitFor(() => {
      const monthSelect = screen.getByRole("combobox", {
        name: /not used with student in n months/i,
      });
      expect(monthSelect).toBeInTheDocument();
    });
  });

  it("shows Clear button when student is selected", async () => {
    const withStudent: StudentContextValue = {
      studentId: 1,
      studentName: "Alice Smith",
      notUsedWithStudentMonths: null,
    };
    render(<StudentContext value={withStudent} onChange={mockOnChange} />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /clear student context/i })).toBeInTheDocument();
    });
  });
});
