/**
 * components/question-browser/StudentContext.tsx — Student context selector.
 *
 * Dropdown in the question browser: "Student context: [dropdown | None]".
 *
 * When a student is selected:
 *   - Passes student_id to the question list query
 *   - Filter chip "Not used with [Name] in N months" becomes available
 *   - Question cards show "Already seen by [Name]" indicator
 */

import { useState, useEffect } from "react";
import { studentsService, type StudentProfile } from "../../services/collections";

export interface StudentContextValue {
  studentId: number | null;
  studentName: string | null;
  notUsedWithStudentMonths: number | null;
}

interface StudentContextProps {
  value: StudentContextValue;
  onChange: (ctx: StudentContextValue) => void;
}

const MONTH_OPTIONS = [
  { label: "3 months", value: 3 },
  { label: "6 months", value: 6 },
  { label: "1 year", value: 12 },
  { label: "2 years", value: 24 },
];

export function StudentContext({ value, onChange }: StudentContextProps) {
  const [students, setStudents] = useState<StudentProfile[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    studentsService.list()
      .then((data) => {
        if (!cancelled) setStudents(data);
      })
      .catch(() => {
        // Students endpoint may not be available if not authenticated — silently skip
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  const handleStudentSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const selectedId = e.target.value ? parseInt(e.target.value) : null;
    const selectedStudent = students.find((s) => s.id === selectedId);
    onChange({
      studentId: selectedId,
      studentName: selectedStudent?.student_name ?? null,
      notUsedWithStudentMonths: selectedId ? value.notUsedWithStudentMonths : null,
    });
  };

  const handleMonthsSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onChange({
      ...value,
      notUsedWithStudentMonths: e.target.value ? parseInt(e.target.value) : null,
    });
  };

  const handleCreateStudent = async () => {
    if (!newName.trim()) return;
    try {
      const created = await studentsService.create(newName.trim());
      setStudents((prev) => [...prev, created]);
      setNewName("");
      setCreating(false);
      onChange({
        studentId: created.id,
        studentName: created.student_name,
        notUsedWithStudentMonths: null,
      });
    } catch {
      // Handle creation failure silently for now
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2 px-4 py-2 bg-amber-50 border-b border-amber-100">
      <span className="text-xs font-medium text-amber-800">Student context:</span>

      {loading ? (
        <span className="text-xs text-gray-400">Loading students...</span>
      ) : (
        <select
          value={value.studentId ?? ""}
          onChange={handleStudentSelect}
          className="text-sm border border-amber-200 bg-white rounded px-2 py-1 focus:ring-2 focus:ring-amber-400"
          aria-label="Select student context"
        >
          <option value="">None</option>
          {students.map((s) => (
            <option key={s.id} value={s.id}>
              {s.student_name}
            </option>
          ))}
        </select>
      )}

      {value.studentId && (
        <>
          <span className="text-xs text-amber-700">not used with student in:</span>
          <select
            value={value.notUsedWithStudentMonths ?? ""}
            onChange={handleMonthsSelect}
            className="text-sm border border-amber-200 bg-white rounded px-2 py-1 focus:ring-2 focus:ring-amber-400"
            aria-label="Not used with student in N months"
          >
            <option value="">Any time</option>
            {MONTH_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </>
      )}

      {/* Quick-add student */}
      {creating ? (
        <div className="flex items-center gap-1">
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Student name"
            className="text-sm border border-amber-300 rounded px-2 py-1 w-32 focus:ring-2 focus:ring-amber-400"
            onKeyDown={(e) => e.key === "Enter" && handleCreateStudent()}
            autoFocus
            aria-label="New student name"
          />
          <button
            onClick={handleCreateStudent}
            className="text-xs bg-amber-600 text-white px-2 py-1 rounded hover:bg-amber-700"
          >
            Add
          </button>
          <button
            onClick={() => { setCreating(false); setNewName(""); }}
            className="text-xs text-gray-500 hover:text-gray-700 px-1"
          >
            Cancel
          </button>
        </div>
      ) : (
        <button
          onClick={() => setCreating(true)}
          className="text-xs text-amber-700 hover:text-amber-900 underline"
        >
          + New student
        </button>
      )}

      {value.studentId && (
        <button
          onClick={() => onChange({ studentId: null, studentName: null, notUsedWithStudentMonths: null })}
          className="text-xs text-gray-400 hover:text-gray-600 ml-auto"
          aria-label="Clear student context"
        >
          Clear
        </button>
      )}
    </div>
  );
}
