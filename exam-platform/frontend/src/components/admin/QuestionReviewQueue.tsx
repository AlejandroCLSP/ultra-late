/**
 * QuestionReviewQueue.tsx — Admin review queue for flagged questions.
 *
 * Questions with low extraction confidence (< 0.7).
 * Per question: rendered preview, extraction metadata, confidence score.
 * Admin actions: approve, edit boundaries/metadata, reject.
 */

import { useCallback, useEffect, useState } from "react";

interface FlaggedQuestion {
  id: number;
  question_number: string;
  raw_text: string;
  question_type: string;
  marks: number | null;
  extraction_confidence: number;
  metadata_confidence: number;
  resource_title: string;
  resource_id: number;
  exam_board: string;
  subject: string;
  year: number | null;
}

interface QuestionQueueResponse {
  items: FlaggedQuestion[];
  total: number;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function fetchFlaggedQuestions(): Promise<QuestionQueueResponse> {
  const res = await fetch(`${API_BASE}/admin/review/questions?confidence_max=0.7`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function approveQuestion(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/questions/${id}/approve`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function rejectQuestion(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/questions/${id}/reject`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

interface QuestionCardProps {
  question: FlaggedQuestion;
  onAction: () => void;
}

function QuestionCard({ question, onAction }: QuestionCardProps) {
  const [saving, setSaving] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [editMarks, setEditMarks] = useState(String(question.marks ?? ""));
  const [editType, setEditType] = useState(question.question_type);

  const confidencePct = Math.round(question.extraction_confidence * 100);
  const confidenceCls =
    question.extraction_confidence >= 0.7 ? "bg-green-100 text-green-800" :
    question.extraction_confidence >= 0.5 ? "bg-yellow-100 text-yellow-800" :
    "bg-red-100 text-red-800";

  const handle = async (action: "approve" | "reject") => {
    setSaving(true);
    try {
      if (action === "approve") await approveQuestion(question.id);
      else await rejectQuestion(question.id);
      setActionMsg(action === "approve" ? "Approved" : "Rejected");
      onAction();
    } catch {
      setActionMsg("Action failed");
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="border border-gray-200 rounded-lg overflow-hidden bg-white">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 bg-gray-50 border-b border-gray-200">
        <div className="flex items-center gap-2 text-sm">
          <span className="font-medium text-gray-900">Q{question.question_number}</span>
          <span className="text-gray-400">·</span>
          <span className="text-gray-600">{question.resource_title}</span>
          <span className="text-gray-400">·</span>
          <span className="text-gray-600">{question.exam_board} {question.subject} {question.year ?? ""}</span>
        </div>
        <span className={`text-xs px-2 py-0.5 rounded font-medium ${confidenceCls}`}>
          Confidence: {confidencePct}%
        </span>
      </div>

      {/* Content */}
      <div className="p-4">
        <div className="bg-gray-50 rounded p-3 text-sm text-gray-800 font-mono leading-relaxed max-h-32 overflow-y-auto mb-3">
          {question.raw_text || <span className="text-gray-400 italic">No text extracted</span>}
        </div>

        {/* Metadata */}
        {!editing ? (
          <dl className="grid grid-cols-3 gap-2 text-xs mb-3">
            <div>
              <dt className="text-gray-500">Type</dt>
              <dd className="text-gray-900 font-medium capitalize">{question.question_type.replace(/_/g, " ")}</dd>
            </div>
            <div>
              <dt className="text-gray-500">Marks</dt>
              <dd className="text-gray-900 font-medium">{question.marks ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-gray-500">Metadata conf.</dt>
              <dd className="text-gray-900 font-medium">{Math.round(question.metadata_confidence * 100)}%</dd>
            </div>
          </dl>
        ) : (
          <div className="grid grid-cols-2 gap-2 text-xs mb-3">
            <div>
              <label className="block text-gray-500 mb-0.5">Question type</label>
              <select
                value={editType}
                onChange={(e) => setEditType(e.target.value)}
                className="w-full border border-gray-300 rounded px-2 py-1"
              >
                {["MCQ", "Structured", "ExtendedWriting", "DiagramBased", "Calculation", "DataResponse"].map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-gray-500 mb-0.5">Marks</label>
              <input
                type="number"
                value={editMarks}
                onChange={(e) => setEditMarks(e.target.value)}
                className="w-full border border-gray-300 rounded px-2 py-1"
              />
            </div>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => handle("approve")}
            disabled={saving}
            className="text-xs bg-green-600 text-white px-3 py-1.5 rounded hover:bg-green-700 disabled:opacity-50"
          >
            Approve
          </button>
          <button
            onClick={() => setEditing((v) => !v)}
            disabled={saving}
            className="text-xs border border-blue-300 text-blue-700 px-3 py-1.5 rounded hover:bg-blue-50 disabled:opacity-50"
          >
            {editing ? "Cancel edit" : "Edit"}
          </button>
          <button
            onClick={() => handle("reject")}
            disabled={saving}
            className="text-xs border border-red-300 text-red-700 px-3 py-1.5 rounded hover:bg-red-50 disabled:opacity-50"
          >
            Reject
          </button>
          {actionMsg && <span role="status" className="text-xs text-gray-500 ml-1">{actionMsg}</span>}
        </div>
      </div>
    </article>
  );
}

export function QuestionReviewQueue() {
  const [data, setData] = useState<QuestionQueueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchFlaggedQuestions();
      setData(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  return (
    <section aria-label="Question review queue">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Question Review Queue</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            Questions with extraction confidence below 70%
            {data ? ` — ${data.total} items` : ""}
          </p>
        </div>
        <button onClick={load} className="text-sm border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50">
          Refresh
        </button>
      </div>

      {loading && <div className="text-center py-8 text-gray-500">Loading...</div>}
      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm mb-4">
          {error} <button onClick={load} className="underline ml-2">Retry</button>
        </div>
      )}

      {data && (
        data.items.length === 0 ? (
          <div className="text-center py-12 text-gray-400">No questions flagged for review.</div>
        ) : (
          <div className="space-y-4">
            {data.items.map((q) => <QuestionCard key={q.id} question={q} onAction={load} />)}
          </div>
        )
      )}
    </section>
  );
}
