/**
 * SpecMapManager.tsx — Browse, search, add, edit, version SpecificationPoint records.
 *
 * Tree view showing hierarchical structure.
 * Per spec point: code, description, version, coverage count.
 * Inline edit. "Add Spec Point" form.
 */

import { useCallback, useEffect, useState } from "react";

interface SpecPoint {
  id: number;
  spec_code: string;
  description: string;
  spec_version: string;
  exam_board: string;
  subject: string;
  coverage_count: number;
  parent_code: string | null;
}

interface SpecPointsResponse {
  items: SpecPoint[];
  total: number;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function fetchSpecPoints(params: { search?: string; board?: string; subject?: string }): Promise<SpecPointsResponse> {
  const q = new URLSearchParams();
  if (params.search) q.set("search", params.search);
  if (params.board) q.set("board", params.board);
  if (params.subject) q.set("subject", params.subject);
  const res = await fetch(`${API_BASE}/admin/spec-points?${q}`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function updateSpecPoint(id: number, data: Partial<SpecPoint>): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/spec-points/${id}`, { method: "PUT", headers: getAuthHeaders(),
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function createSpecPoint(data: Omit<SpecPoint, "id" | "coverage_count">): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/spec-points`, { method: "POST", headers: getAuthHeaders(),
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

interface SpecPointRowProps {
  point: SpecPoint;
  depth: number;
  onUpdate: () => void;
}

function SpecPointRow({ point, depth, onUpdate }: SpecPointRowProps) {
  const [editing, setEditing] = useState(false);
  const [editData, setEditData] = useState({ ...point });
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateSpecPoint(point.id, editData);
      setEditing(false);
      onUpdate();
    } finally {
      setSaving(false);
    }
  };

  if (editing) {
    return (
      <li className="border border-blue-200 rounded p-3 bg-blue-50 mb-1" style={{ marginLeft: depth * 20 }}>
        <div className="grid grid-cols-2 gap-2 text-xs mb-2">
          <div>
            <label className="block text-gray-500 mb-0.5">Spec code</label>
            <input
              value={editData.spec_code}
              onChange={(e) => setEditData({ ...editData, spec_code: e.target.value })}
              className="w-full border border-gray-300 rounded px-2 py-1"
            />
          </div>
          <div>
            <label className="block text-gray-500 mb-0.5">Version</label>
            <input
              value={editData.spec_version}
              onChange={(e) => setEditData({ ...editData, spec_version: e.target.value })}
              className="w-full border border-gray-300 rounded px-2 py-1"
            />
          </div>
          <div className="col-span-2">
            <label className="block text-gray-500 mb-0.5">Description</label>
            <textarea
              value={editData.description}
              onChange={(e) => setEditData({ ...editData, description: e.target.value })}
              rows={2}
              className="w-full border border-gray-300 rounded px-2 py-1 resize-none"
            />
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={handleSave} disabled={saving} className="text-xs bg-green-600 text-white px-3 py-1 rounded disabled:opacity-50">Save</button>
          <button onClick={() => setEditing(false)} className="text-xs border border-gray-300 text-gray-700 px-3 py-1 rounded">Cancel</button>
        </div>
      </li>
    );
  }

  return (
    <li
      className="flex items-center justify-between py-2 px-3 hover:bg-gray-50 rounded group"
      style={{ paddingLeft: 12 + depth * 20 }}
    >
      <div className="flex-1 min-w-0">
        <span className="font-mono text-xs text-blue-700 mr-2">{point.spec_code}</span>
        <span className="text-sm text-gray-800">{point.description}</span>
        <span className="ml-2 text-xs text-gray-400">v{point.spec_version}</span>
      </div>
      <div className="flex items-center gap-3 ml-4 flex-shrink-0">
        <span className="text-xs text-gray-500">{point.coverage_count} questions</span>
        <button
          onClick={() => setEditing(true)}
          className="text-xs text-blue-600 hover:underline opacity-0 group-hover:opacity-100 transition-opacity"
        >
          Edit
        </button>
      </div>
    </li>
  );
}

interface AddSpecPointFormProps {
  onCreated: () => void;
  onCancel: () => void;
}

function AddSpecPointForm({ onCreated, onCancel }: AddSpecPointFormProps) {
  const [formData, setFormData] = useState({
    spec_code: "",
    description: "",
    spec_version: "Current",
    exam_board: "",
    subject: "",
    parent_code: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await createSpecPoint({
        spec_code: formData.spec_code,
        description: formData.description,
        spec_version: formData.spec_version,
        exam_board: formData.exam_board,
        subject: formData.subject,
        parent_code: formData.parent_code || null,
      });
      onCreated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create spec point");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="border border-gray-200 rounded-lg p-4 bg-white mb-4">
      <h3 className="text-sm font-semibold text-gray-900 mb-3">Add Spec Point</h3>
      <div className="grid grid-cols-2 gap-3 text-sm mb-3">
        {(["spec_code", "exam_board", "subject", "spec_version", "parent_code"] as const).map((field) => (
          <div key={field}>
            <label className="block text-xs text-gray-500 mb-0.5 capitalize">{field.replace(/_/g, " ")}</label>
            <input
              value={formData[field]}
              onChange={(e) => setFormData({ ...formData, [field]: e.target.value })}
              required={field !== "parent_code"}
              className="w-full border border-gray-300 rounded px-2 py-1 text-sm"
            />
          </div>
        ))}
        <div className="col-span-2">
          <label className="block text-xs text-gray-500 mb-0.5">Description</label>
          <textarea
            value={formData.description}
            onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            required
            rows={2}
            className="w-full border border-gray-300 rounded px-2 py-1 text-sm resize-none"
          />
        </div>
      </div>
      {error && <p className="text-xs text-red-600 mb-2">{error}</p>}
      <div className="flex gap-2">
        <button type="submit" disabled={saving} className="text-xs bg-blue-600 text-white px-3 py-1.5 rounded hover:bg-blue-700 disabled:opacity-50">
          {saving ? "Creating..." : "Create spec point"}
        </button>
        <button type="button" onClick={onCancel} className="text-xs border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50">
          Cancel
        </button>
      </div>
    </form>
  );
}

export function SpecMapManager() {
  const [data, setData] = useState<SpecPointsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [board, setBoard] = useState("");
  const [subject, setSubject] = useState("");
  const [showAddForm, setShowAddForm] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchSpecPoints({ search, board, subject });
      setData(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [search, board, subject]);

  useEffect(() => { load(); }, [load]);

  // Build a tree view: group by parent_code
  const buildTree = (items: SpecPoint[]) => {
    const roots = items.filter((p) => !p.parent_code);
    const children = items.filter((p) => p.parent_code);
    return { roots, children };
  };

  const renderTree = (points: SpecPoint[], allChildren: SpecPoint[], parentCode: string | null, depth: number): JSX.Element[] => {
    const level = points.filter((p) => p.parent_code === parentCode || (!parentCode && !p.parent_code));
    return level.flatMap((p) => [
      <SpecPointRow key={p.id} point={p} depth={depth} onUpdate={load} />,
      ...renderTree(allChildren, allChildren, p.spec_code, depth + 1),
    ]);
  };

  return (
    <section aria-label="Specification map manager">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Specification Map Manager</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            Browse, search, and manage spec points
            {data ? ` — ${data.total} points` : ""}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setShowAddForm((v) => !v)}
            className="text-sm bg-blue-600 text-white px-3 py-1.5 rounded hover:bg-blue-700"
          >
            {showAddForm ? "Cancel" : "Add spec point"}
          </button>
          <button onClick={load} className="text-sm border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50">
            Refresh
          </button>
        </div>
      </div>

      {showAddForm && (
        <AddSpecPointForm
          onCreated={() => { setShowAddForm(false); load(); }}
          onCancel={() => setShowAddForm(false)}
        />
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-4 p-3 bg-gray-50 rounded border border-gray-200">
        <input
          type="search"
          placeholder="Search spec code or description..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 min-w-48 text-sm border border-gray-300 rounded px-3 py-1.5"
        />
        <input
          placeholder="Board (e.g. AQA)"
          value={board}
          onChange={(e) => setBoard(e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1.5 w-28"
        />
        <input
          placeholder="Subject"
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
          className="text-sm border border-gray-300 rounded px-2 py-1.5 w-32"
        />
      </div>

      {loading && <div className="text-center py-8 text-gray-500">Loading...</div>}
      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm mb-4">
          {error} <button onClick={load} className="underline ml-2">Retry</button>
        </div>
      )}

      {data && (
        data.items.length === 0 ? (
          <div className="text-center py-12 text-gray-400">No spec points found.</div>
        ) : (
          <div className="border border-gray-200 rounded-lg overflow-hidden bg-white">
            <ul className="divide-y divide-gray-100">
              {(() => {
                const { roots, children } = buildTree(data.items);
                return renderTree(roots, children, null, 0);
              })()}
            </ul>
          </div>
        )
      )}
    </section>
  );
}
