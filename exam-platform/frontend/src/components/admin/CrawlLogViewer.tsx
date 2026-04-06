/**
 * CrawlLogViewer.tsx — Filterable list of crawl run logs.
 *
 * Supports filtering by board, date range, and status.
 * Expandable per-run detail: resources discovered, updated, failed, errors.
 */

import { useCallback, useEffect, useState } from "react";

export interface CrawlLogEntry {
  id: number;
  board: string;
  crawl_type: "full" | "incremental";
  started_at: string;
  completed_at: string | null;
  status: "success" | "failed" | "running" | "aborted";
  resources_discovered: number;
  resources_updated: number;
  resources_failed: number;
  errors: string[];
  anomalies_detected: string[];
}

interface CrawlLogsResponse {
  items: CrawlLogEntry[];
  total: number;
  page: number;
  page_size: number;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function fetchCrawlLogs(params: {
  board?: string;
  status?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
}): Promise<CrawlLogsResponse> {
  const q = new URLSearchParams();
  if (params.board) q.set("board", params.board);
  if (params.status) q.set("status", params.status);
  if (params.date_from) q.set("date_from", params.date_from);
  if (params.date_to) q.set("date_to", params.date_to);
  q.set("page", String(params.page ?? 1));
  const res = await fetch(`${API_BASE}/admin/crawl/logs?${q}`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function statusClass(status: CrawlLogEntry["status"]): string {
  return {
    success: "bg-green-100 text-green-800",
    failed: "bg-red-100 text-red-800",
    running: "bg-blue-100 text-blue-800",
    aborted: "bg-yellow-100 text-yellow-800",
  }[status] ?? "bg-gray-100 text-gray-600";
}

function formatDuration(start: string, end: string | null): string {
  if (!end) return "In progress";
  const ms = new Date(end).getTime() - new Date(start).getTime();
  const s = Math.floor(ms / 1000);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  return `${m}m ${s % 60}s`;
}

function CrawlLogRow({ entry }: { entry: CrawlLogEntry }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <>
      <tr
        className="hover:bg-gray-50 cursor-pointer"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
      >
        <td className="px-4 py-2 text-sm text-gray-900 font-medium uppercase">{entry.board}</td>
        <td className="px-4 py-2 text-sm text-gray-700 capitalize">{entry.crawl_type}</td>
        <td className="px-4 py-2 text-sm text-gray-700">
          {new Date(entry.started_at).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" })}
        </td>
        <td className="px-4 py-2 text-sm text-gray-700">
          {formatDuration(entry.started_at, entry.completed_at)}
        </td>
        <td className="px-4 py-2">
          <span className={`text-xs px-2 py-0.5 rounded font-medium ${statusClass(entry.status)}`}>
            {entry.status}
          </span>
        </td>
        <td className="px-4 py-2 text-sm text-gray-700">{entry.resources_discovered}</td>
        <td className="px-4 py-2 text-sm text-gray-700">{entry.resources_updated}</td>
        <td className="px-4 py-2 text-sm">
          <span className={entry.resources_failed > 0 ? "text-red-700 font-medium" : "text-gray-700"}>
            {entry.resources_failed}
          </span>
        </td>
        <td className="px-4 py-2 text-sm text-gray-500">{expanded ? "▲" : "▼"}</td>
      </tr>
      {expanded && (
        <tr className="bg-gray-50">
          <td colSpan={9} className="px-6 py-3">
            {entry.errors.length > 0 && (
              <div className="mb-2">
                <p className="text-xs font-semibold text-red-700 mb-1">Errors ({entry.errors.length})</p>
                <ul className="list-disc list-inside space-y-0.5">
                  {entry.errors.map((e, i) => (
                    <li key={i} className="text-xs text-red-600">{e}</li>
                  ))}
                </ul>
              </div>
            )}
            {entry.anomalies_detected.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-yellow-700 mb-1">
                  Anomalies ({entry.anomalies_detected.length})
                </p>
                <ul className="list-disc list-inside space-y-0.5">
                  {entry.anomalies_detected.map((a, i) => (
                    <li key={i} className="text-xs text-yellow-700">{a}</li>
                  ))}
                </ul>
              </div>
            )}
            {entry.errors.length === 0 && entry.anomalies_detected.length === 0 && (
              <p className="text-xs text-gray-500">No errors or anomalies recorded.</p>
            )}
          </td>
        </tr>
      )}
    </>
  );
}

export function CrawlLogViewer() {
  const [logs, setLogs] = useState<CrawlLogsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [board, setBoard] = useState("");
  const [status, setStatus] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchCrawlLogs({ board, status, date_from: dateFrom, date_to: dateTo, page });
      setLogs(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [board, status, dateFrom, dateTo, page]);

  useEffect(() => { load(); }, [load]);

  const totalPages = logs ? Math.ceil(logs.total / (logs.page_size || 20)) : 1;

  return (
    <section aria-label="Crawl log viewer">
      <h2 className="text-xl font-bold text-gray-900 mb-4">Crawl Logs</h2>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-4 p-3 bg-gray-50 rounded border border-gray-200">
        <div>
          <label className="block text-xs text-gray-500 mb-1">Board</label>
          <select
            value={board}
            onChange={(e) => { setBoard(e.target.value); setPage(1); }}
            className="text-sm border border-gray-300 rounded px-2 py-1"
          >
            <option value="">All boards</option>
            <option value="aqa">AQA</option>
            <option value="ocr">OCR</option>
            <option value="edexcel">Edexcel</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Status</label>
          <select
            value={status}
            onChange={(e) => { setStatus(e.target.value); setPage(1); }}
            className="text-sm border border-gray-300 rounded px-2 py-1"
          >
            <option value="">All statuses</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
            <option value="running">Running</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">From</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => { setDateFrom(e.target.value); setPage(1); }}
            className="text-sm border border-gray-300 rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">To</label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => { setDateTo(e.target.value); setPage(1); }}
            className="text-sm border border-gray-300 rounded px-2 py-1"
          />
        </div>
      </div>

      {loading && <div className="text-center py-8 text-gray-500">Loading logs...</div>}
      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm mb-4">
          {error} <button onClick={load} className="underline ml-2">Retry</button>
        </div>
      )}

      {logs && (
        <>
          <div className="overflow-x-auto rounded border border-gray-200">
            <table className="min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr>
                  {["Board", "Type", "Started", "Duration", "Status", "Discovered", "Updated", "Failed", ""].map((h) => (
                    <th key={h} className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200 bg-white">
                {logs.items.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="text-center py-8 text-gray-400">No crawl logs found.</td>
                  </tr>
                ) : (
                  logs.items.map((entry) => <CrawlLogRow key={entry.id} entry={entry} />)
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-3">
              <p className="text-xs text-gray-500">
                Showing {logs.items.length} of {logs.total} entries
              </p>
              <div className="flex gap-1">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page <= 1}
                  className="text-xs px-3 py-1 border border-gray-300 rounded disabled:opacity-50"
                >
                  Previous
                </button>
                <span className="text-xs px-3 py-1">Page {page} of {totalPages}</span>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page >= totalPages}
                  className="text-xs px-3 py-1 border border-gray-300 rounded disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
