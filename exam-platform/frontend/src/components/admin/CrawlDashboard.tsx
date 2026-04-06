/**
 * CrawlDashboard.tsx — Admin crawl health dashboard.
 *
 * Shows per-board crawl health panels with manual trigger buttons.
 * Phase 15: Added subject selector for targeted crawls + crawl history.
 * Auto-refreshes every 30 seconds.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { BoardHealthPanel, type BoardHealth } from "./BoardHealthPanel";
import { SubjectSelector } from "../setup/SubjectSelector";
import type { SubjectSelection } from "../../store/setupStore";
import { CrawlHistoryTable } from "./CrawlHistoryTable";

import { getAuthHeaders, API_BASE } from "../../services/api";

const REFRESH_INTERVAL_MS = 30_000;

interface CrawlHealthResponse {
  boards: BoardHealth[];
  total_resources: number;
  last_updated: string;
}

async function fetchCrawlHealth(): Promise<CrawlHealthResponse> {
  const res = await fetch(`${API_BASE}/admin/crawl/health`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function triggerCrawl(board: string, crawlType: "full" | "incremental"): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/crawl/trigger`, { method: "POST", headers: getAuthHeaders(),
    body: JSON.stringify({ board, crawl_type: crawlType }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

async function triggerAllCrawls(crawlType: "full" | "incremental"): Promise<void> {
  const res = await fetch(`${API_BASE}/admin/crawl/trigger`, { method: "POST", headers: getAuthHeaders(),
    body: JSON.stringify({ board: "all", crawl_type: crawlType }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

export function CrawlDashboard() {
  const [data, setData] = useState<CrawlHealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Phase 15: Subject selector state
  const [selectedSubjects, setSelectedSubjects] = useState<SubjectSelection[]>([]);
  const [crawlType, setCrawlType] = useState<"incremental" | "full">("incremental");
  const [isTriggeringSubject, setIsTriggeringSubject] = useState(false);
  const [triggerError, setTriggerError] = useState<string | null>(null);

  const loadHealth = useCallback(async () => {
    try {
      const result = await fetchCrawlHealth();
      setData(result);
      setLastRefresh(new Date());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHealth();
    intervalRef.current = setInterval(loadHealth, REFRESH_INTERVAL_MS);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [loadHealth]);

  const handleTrigger = async (board: string, crawlType: "full" | "incremental") => {
    await triggerCrawl(board, crawlType);
    // Refresh after a short delay to pick up running status
    setTimeout(loadHealth, 1500);
  };

  const handleTriggerAll = async (crawlType: "full" | "incremental") => {
    await triggerAllCrawls(crawlType);
    setTimeout(loadHealth, 1500);
  };

  const handleRunCrawl = async () => {
    if (selectedSubjects.length === 0) return;
    setIsTriggeringSubject(true);
    setTriggerError(null);
    try {
      const payload =
        selectedSubjects.length > 0
          ? { subjects: selectedSubjects, crawl_type: crawlType }
          : { board: "all", crawl_type: crawlType };
      await fetch(`${API_BASE}/admin/crawl/trigger`, { method: "POST", headers: getAuthHeaders(),
        body: JSON.stringify(payload),
      });
      setTimeout(loadHealth, 1500);
    } catch (e) {
      setTriggerError(e instanceof Error ? e.message : "Trigger failed");
    } finally {
      setIsTriggeringSubject(false);
    }
  };

  return (
    <section aria-label="Crawl health dashboard">
      {/* Phase 15: New Crawl Panel */}
      <div className="mb-6 bg-white border border-gray-200 rounded-xl p-5">
        <h3 className="text-base font-semibold text-gray-900 mb-4">New Crawl</h3>

        <SubjectSelector
          selectedSubjects={selectedSubjects}
          onChange={setSelectedSubjects}
        />

        <div className="mt-4 flex items-center gap-4">
          <div className="flex items-center gap-2">
            <label className="text-sm text-gray-600 font-medium">Crawl type:</label>
            <button
              type="button"
              onClick={() => setCrawlType(crawlType === "incremental" ? "full" : "incremental")}
              className={`text-sm px-3 py-1 rounded-full border ${
                crawlType === "incremental"
                  ? "border-blue-600 text-blue-600 bg-blue-50"
                  : "border-gray-700 text-gray-700 bg-gray-100"
              }`}
            >
              {crawlType === "incremental" ? "Incremental" : "Full"}
            </button>
          </div>

          <button
            type="button"
            onClick={handleRunCrawl}
            disabled={selectedSubjects.length === 0 || isTriggeringSubject}
            className="flex items-center gap-2 px-5 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isTriggeringSubject && (
              <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
            )}
            Run Crawl Now
          </button>
        </div>

        {triggerError && (
          <p className="mt-2 text-sm text-red-600">{triggerError}</p>
        )}
      </div>

      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Crawl Dashboard</h2>
          {lastRefresh && (
            <p className="text-xs text-gray-500 mt-0.5">
              Last refreshed: {lastRefresh.toLocaleTimeString("en-GB")} (auto-refreshes every 30s)
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => handleTriggerAll("incremental")}
            className="text-sm bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
          >
            Incremental (all boards)
          </button>
          <button
            onClick={() => handleTriggerAll("full")}
            className="text-sm bg-gray-700 text-white px-4 py-2 rounded hover:bg-gray-900"
          >
            Full crawl (all boards)
          </button>
          <button
            onClick={loadHealth}
            className="text-sm border border-gray-300 text-gray-700 px-4 py-2 rounded hover:bg-gray-50"
          >
            Refresh
          </button>
        </div>
      </div>

      {loading && (
        <div role="status" className="text-center py-12 text-gray-500">
          Loading crawl health data...
        </div>
      )}

      {error && !loading && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-4 text-red-700 text-sm">
          Failed to load crawl health: {error}
          <button onClick={loadHealth} className="ml-3 underline">Retry</button>
        </div>
      )}

      {data && (
        <>
          <div className="mb-3 text-sm text-gray-600">
            Total resources in database:{" "}
            <strong className="text-gray-900">{data.total_resources.toLocaleString()}</strong>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {data.boards.map((board) => (
              <BoardHealthPanel
                key={board.board}
                health={board}
                onTrigger={handleTrigger}
              />
            ))}
          </div>
        </>
      )}

      {/* Crawl History */}
      <div className="mt-8">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Crawl History</h3>
        <CrawlHistoryTable />
      </div>
    </section>
  );
}
