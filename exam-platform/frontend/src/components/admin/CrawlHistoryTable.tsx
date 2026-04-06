/**
 * components/admin/CrawlHistoryTable.tsx — Paginated crawl log history table.
 *
 * Shows crawl logs with filtering by board and status.
 * Running crawl rows expand to show CrawlProgressPanel inline.
 */

import { useEffect, useState } from "react";
import { api } from "../../services/api";
import { CrawlProgressPanel } from "./CrawlProgressPanel";

interface CrawlLogRow {
  id: number;
  board: string;
  crawl_type: string;
  started_at: string | null;
  completed_at: string | null;
  status: string | null;
  resources_discovered: number | null;
  resources_updated: number | null;
  resources_failed: number | null;
}

const PAGE_SIZE = 20;

export function CrawlHistoryTable() {
  const [logs, setLogs] = useState<CrawlLogRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [boardFilter, setBoardFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const fetchLogs = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (boardFilter) params.set("board", boardFilter);
      if (statusFilter) params.set("status", statusFilter);
      params.set("page", String(page));
      params.set("page_size", String(PAGE_SIZE));
      const data = await api.get<CrawlLogRow[]>(`/admin/crawl/logs?${params.toString()}`);
      setLogs(data);
    } catch {
      setLogs([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [page, boardFilter, statusFilter]);

  const formatDate = (dt: string | null) => {
    if (!dt) return "—";
    return new Date(dt).toLocaleString();
  };

  const statusColor = (status: string | null) => {
    if (status === "Running") return "text-blue-600 bg-blue-50";
    if (status === "Completed") return "text-green-600 bg-green-50";
    if (status === "Failed") return "text-red-600 bg-red-50";
    return "text-gray-500 bg-gray-50";
  };

  return (
    <div className="space-y-3">
      {/* Filters */}
      <div className="flex gap-3">
        <select
          value={boardFilter}
          onChange={(e) => { setBoardFilter(e.target.value); setPage(1); }}
          className="text-sm border border-gray-300 rounded-md px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Boards</option>
          <option value="AQA">AQA</option>
          <option value="OCR">OCR</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          className="text-sm border border-gray-300 rounded-md px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Statuses</option>
          <option value="Running">Running</option>
          <option value="Completed">Completed</option>
          <option value="Failed">Failed</option>
        </select>
      </div>

      {/* Table */}
      {loading ? (
        <div className="text-center py-8 text-gray-400 text-sm">Loading...</div>
      ) : logs.length === 0 ? (
        <div className="text-center py-8 text-gray-400 text-sm">No crawl logs found.</div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 text-left text-xs font-medium text-gray-500 uppercase">
                <th className="pb-2 pr-4">ID</th>
                <th className="pb-2 pr-4">Board</th>
                <th className="pb-2 pr-4">Type</th>
                <th className="pb-2 pr-4">Started</th>
                <th className="pb-2 pr-4">Status</th>
                <th className="pb-2 pr-4">PDFs Found</th>
                <th className="pb-2">Questions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {logs.map((log) => (
                <>
                  <tr
                    key={log.id}
                    className={`cursor-pointer hover:bg-gray-50 transition-colors ${
                      log.status === "Running" ? "border-l-4 border-blue-500" : ""
                    }`}
                    onClick={() =>
                      log.status === "Running"
                        ? setExpandedId(expandedId === log.id ? null : log.id)
                        : undefined
                    }
                  >
                    <td className="py-2 pr-4 text-gray-400">#{log.id}</td>
                    <td className="py-2 pr-4 font-medium">{log.board}</td>
                    <td className="py-2 pr-4 text-gray-500">{log.crawl_type}</td>
                    <td className="py-2 pr-4 text-gray-500">{formatDate(log.started_at)}</td>
                    <td className="py-2 pr-4">
                      <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${statusColor(log.status)}`}>
                        {log.status === "Running" && (
                          <span className="inline-block w-2 h-2 bg-blue-500 rounded-full mr-1 animate-pulse" />
                        )}
                        {log.status || "Unknown"}
                      </span>
                    </td>
                    <td className="py-2 pr-4 text-gray-500">
                      {log.resources_discovered ?? "—"}
                    </td>
                    <td className="py-2 text-gray-500">—</td>
                  </tr>
                  {expandedId === log.id && log.status === "Running" && (
                    <tr key={`${log.id}-progress`}>
                      <td colSpan={7} className="py-3 px-4 bg-blue-50">
                        <CrawlProgressPanel crawlId={log.id} />
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      <div className="flex items-center justify-between pt-2">
        <span className="text-xs text-gray-400">
          Page {page}
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={page === 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="text-xs px-3 py-1.5 border border-gray-300 rounded-md disabled:opacity-40 hover:bg-gray-50"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={logs.length < PAGE_SIZE}
            onClick={() => setPage((p) => p + 1)}
            className="text-xs px-3 py-1.5 border border-gray-300 rounded-md disabled:opacity-40 hover:bg-gray-50"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
