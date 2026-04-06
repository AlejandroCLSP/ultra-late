/**
 * ExaminerInsightReviewQueue.tsx — Admin queue for extracted examiner insights.
 *
 * Insights pending approval before becoming teacher-visible.
 * Per insight: insight text, type, linked question preview.
 * Admin: confirm (approve as-is), edit (modify text/type), reject.
 */

import { useCallback, useEffect, useState } from "react";

const INSIGHT_TYPES = [
  "CommonError",
  "Misconception",
  "ExaminerAdvice",
  "HighPerformance",
  "Other",
] as const;

type InsightType = typeof INSIGHT_TYPES[number];

interface InsightItem {
  id: number;
  insight_text: string;
  insight_type: InsightType;
  linked_question_id: number | null;
  linked_question_number: string | null;
  linked_question_text: string | null;
  exam_board: string;
  subject: string;
  year: number | null;
  review_status: "PendingReview" | "AdminApproved" | "AdminRejected";
}

interface InsightQueueResponse {
  items: InsightItem[];
  total: number;
}

import { getAuthHeaders, API_BASE } from "../../services/api";

async function fetchInsights(): Promise<InsightQueueResponse> {
  const res = await fetch(`${API_BASE}/admin/review/examiner-insights`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function approveInsight(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/examiner-insights/${id}/approve`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function rejectInsight(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/examiner-insights/${id}/reject`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function editInsight(id: number, text: string, type: InsightType): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/examiner-insights/${id}`, {
    method: "PUT",
    headers: getAuthHeaders(),
    body: JSON.stringify({ insight_text: text, insight_type: type }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

const insightTypeColors: Record<InsightType, string> = {
  CommonError: "bg-red-100 text-red-700",
  Misconception: "bg-orange-100 text-orange-700",
  ExaminerAdvice: "bg-blue-100 text-blue-700",
  HighPerformance: "bg-green-100 text-green-700",
  Other: "bg-gray-100 text-gray-600",
};

interface InsightCardProps {
  item: InsightItem;
  onAction: () => void;
}

function InsightCard({ item, onAction }: InsightCardProps) {
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(item.insight_text);
  const [editType, setEditType] = useState<InsightType>(item.insight_type);
  const [saving, setSaving] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const handle = async (action: "approve" | "reject" | "edit") => {
    setSaving(true);
    try {
      if (action === "approve") await approveInsight(item.id);
      else if (action === "reject") await rejectInsight(item.id);
      else {
        await editInsight(item.id, editText, editType);
        await approveInsight(item.id);
        setEditing(false);
      }
      setActionMsg(action === "reject" ? "Rejected" : "Approved");
      onAction();
    } catch {
      setActionMsg("Action failed");
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="border border-gray-200 rounded-lg bg-white overflow-hidden">
      <div className="flex items-center gap-2 px-4 py-2 bg-gray-50 border-b border-gray-200">
        <span className={`text-xs px-2 py-0.5 rounded font-medium ${insightTypeColors[item.insight_type]}`}>
          {item.insight_type.replace(/([A-Z])/g, " $1").trim()}
        </span>
        <span className="text-xs text-gray-500">
          {item.exam_board} · {item.subject} {item.year ?? ""}
        </span>
      </div>

      <div className="p-4">
        {/* Insight text */}
        {editing ? (
          <div className="mb-3 space-y-2">
            <div>
              <label className="block text-xs text-gray-500 mb-1">Type</label>
              <select
                value={editType}
                onChange={(e) => setEditType(e.target.value as InsightType)}
                className="text-sm border border-gray-300 rounded px-2 py-1 w-full"
              >
                {INSIGHT_TYPES.map((t) => (
                  <option key={t} value={t}>{t.replace(/([A-Z])/g, " $1").trim()}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs text-gray-500 mb-1">Insight text</label>
              <textarea
                value={editText}
                onChange={(e) => setEditText(e.target.value)}
                rows={4}
                className="w-full text-sm border border-gray-300 rounded px-2 py-1 resize-none"
              />
            </div>
          </div>
        ) : (
          <p className="text-sm text-gray-800 mb-3">{item.insight_text}</p>
        )}

        {/* Linked question */}
        {item.linked_question_id && (
          <div className="bg-gray-50 rounded p-2 mb-3">
            <p className="text-xs text-gray-500 mb-1">
              Linked to Q{item.linked_question_number}
            </p>
            <p className="text-xs text-gray-700 line-clamp-2">
              {item.linked_question_text ?? "No question text available"}
            </p>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-2">
          {editing ? (
            <>
              <button
                onClick={() => handle("edit")}
                disabled={saving}
                className="text-xs bg-green-600 text-white px-3 py-1.5 rounded hover:bg-green-700 disabled:opacity-50"
              >
                Save and approve
              </button>
              <button
                onClick={() => { setEditing(false); setEditText(item.insight_text); setEditType(item.insight_type); }}
                disabled={saving}
                className="text-xs border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50 disabled:opacity-50"
              >
                Cancel
              </button>
            </>
          ) : (
            <>
              <button
                onClick={() => handle("approve")}
                disabled={saving}
                className="text-xs bg-green-600 text-white px-3 py-1.5 rounded hover:bg-green-700 disabled:opacity-50"
              >
                Approve
              </button>
              <button
                onClick={() => setEditing(true)}
                disabled={saving}
                className="text-xs border border-blue-300 text-blue-700 px-3 py-1.5 rounded hover:bg-blue-50 disabled:opacity-50"
              >
                Edit
              </button>
              <button
                onClick={() => handle("reject")}
                disabled={saving}
                className="text-xs border border-red-300 text-red-700 px-3 py-1.5 rounded hover:bg-red-50 disabled:opacity-50"
              >
                Reject
              </button>
            </>
          )}
          {actionMsg && <span role="status" className="text-xs text-gray-500 ml-1">{actionMsg}</span>}
        </div>
      </div>
    </article>
  );
}

export function ExaminerInsightReviewQueue() {
  const [data, setData] = useState<InsightQueueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchInsights();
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
    <section aria-label="Examiner insight review queue">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Examiner Insight Review Queue</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            Extracted insights awaiting approval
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
          <div className="text-center py-12 text-gray-400">No insights pending review.</div>
        ) : (
          <div className="space-y-4">
            {data.items.map((item) => (
              <InsightCard key={item.id} item={item} onAction={load} />
            ))}
          </div>
        )
      )}
    </section>
  );
}
