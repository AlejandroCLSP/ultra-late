/**
 * ResourceReviewQueue.tsx — Admin review queue for low-confidence resources.
 *
 * Lists resources flagged for low metadata confidence.
 * Per resource: current metadata, confidence score, source URL.
 * Admin actions: approve, edit metadata (inline form), reject (mark unavailable).
 */

import { useCallback, useEffect, useState } from "react";

interface ResourceItem {
  id: number;
  title: string;
  exam_board: string;
  subject: string;
  qualification_level: string;
  year: number | null;
  session: string | null;
  document_type: string;
  metadata_confidence: number;
  source_url: string;
  extraction_status: string;
}

interface ResourceQueueResponse {
  items: ResourceItem[];
  total: number;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function fetchFlaggedResources(): Promise<ResourceQueueResponse> {
  const res = await fetch(`${API_BASE}/admin/review/resources?confidence_max=0.7`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function approveResource(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/resources/${id}/approve`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function rejectResource(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/resources/${id}/reject`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function editResource(id: number, updates: Partial<ResourceItem>): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/resources/${id}`, { method: "PUT", headers: getAuthHeaders(),
    body: JSON.stringify(updates),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

function ConfidenceBadge({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const cls =
    score >= 0.85 ? "bg-green-100 text-green-800" :
    score >= 0.7 ? "bg-yellow-100 text-yellow-800" :
    "bg-red-100 text-red-800";
  return (
    <span className={`text-xs px-2 py-0.5 rounded font-medium ${cls}`}>
      {pct}%
    </span>
  );
}

interface ResourceRowProps {
  item: ResourceItem;
  onAction: () => void;
}

function ResourceRow({ item, onAction }: ResourceRowProps) {
  const [editing, setEditing] = useState(false);
  const [editData, setEditData] = useState({ ...item });
  const [saving, setSaving] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const handleApprove = async () => {
    setSaving(true);
    try {
      await approveResource(item.id);
      setActionMsg("Approved");
      onAction();
    } catch {
      setActionMsg("Failed");
    } finally {
      setSaving(false);
    }
  };

  const handleReject = async () => {
    setSaving(true);
    try {
      await rejectResource(item.id);
      setActionMsg("Rejected");
      onAction();
    } catch {
      setActionMsg("Failed");
    } finally {
      setSaving(false);
    }
  };

  const handleSaveEdit = async () => {
    setSaving(true);
    try {
      await editResource(item.id, editData);
      setEditing(false);
      setActionMsg("Saved");
      onAction();
    } catch {
      setActionMsg("Save failed");
    } finally {
      setSaving(false);
    }
  };

  if (editing) {
    return (
      <li className="border border-blue-200 rounded-lg p-4 bg-blue-50 space-y-2">
        <div className="grid grid-cols-2 gap-3 text-sm">
          {(["title", "subject", "exam_board", "qualification_level", "document_type"] as const).map((field) => (
            <div key={field}>
              <label className="block text-xs text-gray-500 mb-0.5 capitalize">{field.replace(/_/g, " ")}</label>
              <input
                className="w-full border border-gray-300 rounded px-2 py-1 text-sm"
                value={String(editData[field] ?? "")}
                onChange={(e) => setEditData({ ...editData, [field]: e.target.value })}
              />
            </div>
          ))}
          <div>
            <label className="block text-xs text-gray-500 mb-0.5">Year</label>
            <input
              type="number"
              className="w-full border border-gray-300 rounded px-2 py-1 text-sm"
              value={editData.year ?? ""}
              onChange={(e) => setEditData({ ...editData, year: Number(e.target.value) || null })}
            />
          </div>
        </div>
        <div className="flex gap-2 mt-2">
          <button onClick={handleSaveEdit} disabled={saving} className="text-xs bg-green-600 text-white px-3 py-1 rounded hover:bg-green-700 disabled:opacity-50">
            Save
          </button>
          <button onClick={() => setEditing(false)} className="text-xs border border-gray-300 text-gray-700 px-3 py-1 rounded hover:bg-gray-50">
            Cancel
          </button>
        </div>
      </li>
    );
  }

  return (
    <li className="border border-gray-200 rounded-lg p-4 bg-white">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <p className="font-medium text-gray-900 text-sm truncate">{item.title}</p>
            <ConfidenceBadge score={item.metadata_confidence} />
          </div>
          <p className="text-xs text-gray-500 mt-0.5">
            {item.exam_board} · {item.subject} · {item.qualification_level} · {item.document_type}
            {item.year ? ` · ${item.year}` : ""}
            {item.session ? ` · ${item.session}` : ""}
          </p>
          <a
            href={item.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-blue-600 hover:underline truncate block mt-0.5"
          >
            {item.source_url}
          </a>
        </div>
        <div className="flex gap-2 flex-shrink-0">
          <button
            onClick={handleApprove}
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
            onClick={handleReject}
            disabled={saving}
            className="text-xs border border-red-300 text-red-700 px-3 py-1.5 rounded hover:bg-red-50 disabled:opacity-50"
          >
            Reject
          </button>
        </div>
      </div>
      {actionMsg && <p role="status" className="text-xs text-gray-500 mt-1">{actionMsg}</p>}
    </li>
  );
}

export function ResourceReviewQueue() {
  const [data, setData] = useState<ResourceQueueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchFlaggedResources();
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
    <section aria-label="Resource review queue">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Resource Review Queue</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            Resources with metadata confidence below 70%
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
          <div className="text-center py-12 text-gray-400">
            No resources flagged for review.
          </div>
        ) : (
          <ul className="space-y-3">
            {data.items.map((item) => (
              <ResourceRow key={item.id} item={item} onAction={load} />
            ))}
          </ul>
        )
      )}
    </section>
  );
}
