/**
 * SpecMappingReviewQueue.tsx — Admin queue for spec mapping review.
 *
 * Questions with low-confidence spec mappings.
 * Per question: question text, proposed spec points with confidence scores.
 * Admin: approve, adjust (select different spec points), reject.
 * Bulk approve for high-confidence batches.
 */

import { useCallback, useEffect, useState } from "react";

interface SpecMappingItem {
  id: number;
  question_id: number;
  question_number: string;
  question_text: string;
  exam_board: string;
  subject: string;
  proposed_spec_points: Array<{
    spec_point_id: number;
    spec_code: string;
    description: string;
    confidence: number;
  }>;
  overall_confidence: number;
}

interface SpecMappingQueueResponse {
  items: SpecMappingItem[];
  total: number;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function fetchSpecMappings(): Promise<SpecMappingQueueResponse> {
  const res = await fetch(`${API_BASE}/admin/review/spec-mappings`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function approveMapping(id: number, specPointIds: number[]): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/spec-mappings/${id}/approve`, { method: "POST", headers: getAuthHeaders(),
    body: JSON.stringify({ spec_point_ids: specPointIds }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function rejectMapping(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/spec-mappings/${id}/reject`, { method: "POST", headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function bulkApprove(ids: number[]): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/review/spec-mappings/bulk-approve`, { method: "POST", headers: getAuthHeaders(),
    body: JSON.stringify({ ids }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

interface MappingCardProps {
  item: SpecMappingItem;
  selected: boolean;
  onToggleSelect: () => void;
  onAction: () => void;
}

function MappingCard({ item, selected, onToggleSelect, onAction }: MappingCardProps) {
  const [saving, setSaving] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [selectedPoints, setSelectedPoints] = useState<Set<number>>(
    new Set(item.proposed_spec_points.map((p) => p.spec_point_id))
  );

  const confidencePct = Math.round(item.overall_confidence * 100);
  const cls =
    item.overall_confidence >= 0.85 ? "bg-green-100 text-green-800" :
    item.overall_confidence >= 0.7 ? "bg-yellow-100 text-yellow-800" :
    "bg-red-100 text-red-800";

  const togglePoint = (id: number) => {
    setSelectedPoints((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleApprove = async () => {
    setSaving(true);
    try {
      await approveMapping(item.id, Array.from(selectedPoints));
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
      await rejectMapping(item.id);
      setActionMsg("Rejected");
      onAction();
    } catch {
      setActionMsg("Failed");
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="border border-gray-200 rounded-lg bg-white overflow-hidden">
      <div className="flex items-center gap-3 px-4 py-2 bg-gray-50 border-b border-gray-200">
        <input
          type="checkbox"
          checked={selected}
          onChange={onToggleSelect}
          aria-label={`Select mapping for Q${item.question_number}`}
          className="h-4 w-4 rounded border-gray-300"
        />
        <span className="text-sm font-medium text-gray-900">Q{item.question_number}</span>
        <span className="text-sm text-gray-500">{item.exam_board} · {item.subject}</span>
        <span className={`ml-auto text-xs px-2 py-0.5 rounded font-medium ${cls}`}>
          {confidencePct}%
        </span>
      </div>
      <div className="p-4">
        <p className="text-sm text-gray-800 mb-3 line-clamp-2">{item.question_text}</p>
        <div className="space-y-1 mb-3">
          <p className="text-xs font-medium text-gray-500 mb-1">Proposed spec points (check to include)</p>
          {item.proposed_spec_points.map((pt) => (
            <label
              key={pt.spec_point_id}
              className="flex items-start gap-2 text-xs cursor-pointer"
            >
              <input
                type="checkbox"
                checked={selectedPoints.has(pt.spec_point_id)}
                onChange={() => togglePoint(pt.spec_point_id)}
                className="mt-0.5 h-3.5 w-3.5 rounded border-gray-300"
              />
              <span>
                <span className="font-mono text-gray-700">{pt.spec_code}</span>
                {" — "}
                <span className="text-gray-600">{pt.description}</span>
                {" "}
                <span className="text-gray-400">({Math.round(pt.confidence * 100)}%)</span>
              </span>
            </label>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleApprove}
            disabled={saving || selectedPoints.size === 0}
            className="text-xs bg-green-600 text-white px-3 py-1.5 rounded hover:bg-green-700 disabled:opacity-50"
          >
            Approve selected
          </button>
          <button
            onClick={handleReject}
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

export function SpecMappingReviewQueue() {
  const [data, setData] = useState<SpecMappingQueueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [bulkMsg, setBulkMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchSpecMappings();
      setData(result);
      setSelectedIds(new Set());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleBulkApprove = async () => {
    if (selectedIds.size === 0) return;
    try {
      await bulkApprove(Array.from(selectedIds));
      setBulkMsg(`Bulk approved ${selectedIds.size} items`);
      load();
    } catch {
      setBulkMsg("Bulk approve failed");
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  // High-confidence items selectable for bulk approve
  const highConfidenceIds = data?.items
    .filter((i) => i.overall_confidence >= 0.85)
    .map((i) => i.id) ?? [];

  const selectAllHighConf = () => {
    setSelectedIds(new Set(highConfidenceIds));
  };

  return (
    <section aria-label="Spec mapping review queue">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Spec Mapping Review Queue</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            Low-confidence spec point assignments
            {data ? ` — ${data.total} items` : ""}
          </p>
        </div>
        <div className="flex gap-2">
          {highConfidenceIds.length > 0 && (
            <button
              onClick={selectAllHighConf}
              className="text-xs border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50"
            >
              Select {highConfidenceIds.length} high-conf.
            </button>
          )}
          {selectedIds.size > 0 && (
            <button
              onClick={handleBulkApprove}
              className="text-xs bg-green-600 text-white px-3 py-1.5 rounded hover:bg-green-700"
            >
              Bulk approve ({selectedIds.size})
            </button>
          )}
          <button onClick={load} className="text-sm border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50">
            Refresh
          </button>
        </div>
      </div>

      {bulkMsg && (
        <div role="status" className="mb-3 text-sm text-green-700 bg-green-50 border border-green-200 rounded p-2">
          {bulkMsg}
        </div>
      )}

      {loading && <div className="text-center py-8 text-gray-500">Loading...</div>}
      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm mb-4">
          {error} <button onClick={load} className="underline ml-2">Retry</button>
        </div>
      )}

      {data && (
        data.items.length === 0 ? (
          <div className="text-center py-12 text-gray-400">No spec mappings pending review.</div>
        ) : (
          <div className="space-y-4">
            {data.items.map((item) => (
              <MappingCard
                key={item.id}
                item={item}
                selected={selectedIds.has(item.id)}
                onToggleSelect={() => toggleSelect(item.id)}
                onAction={load}
              />
            ))}
          </div>
        )
      )}
    </section>
  );
}
