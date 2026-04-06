/**
 * StorageMonitor.tsx — Disk usage breakdown with visual bar charts.
 *
 * Shows: public PDFs, private PDFs, question images, mark schemes,
 * exports, database. Warning at 80%/95% capacity.
 */

import { useCallback, useEffect, useState } from "react";

interface StorageSegment {
  name: string;
  label: string;
  used_bytes: number;
  total_bytes: number;
  file_count: number;
}

interface StorageResponse {
  segments: StorageSegment[];
  total_used_bytes: number;
  total_available_bytes: number;
  warning_threshold: number;
  critical_threshold: number;
  last_calculated: string;
}

import { getAuthHeaders, API_BASE } from "../../services/api";


async function fetchStorageStats(): Promise<StorageResponse> {
  const res = await fetch(`${API_BASE}/admin/storage`, { headers: getAuthHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

function usagePercent(used: number, total: number): number {
  if (total === 0) return 0;
  return Math.min(100, (used / total) * 100);
}

interface StorageBarProps {
  segment: StorageSegment;
  warningThreshold: number;
  criticalThreshold: number;
}

function StorageBar({ segment, warningThreshold, criticalThreshold }: StorageBarProps) {
  const pct = usagePercent(segment.used_bytes, segment.total_bytes);
  const isWarning = pct >= warningThreshold * 100 && pct < criticalThreshold * 100;
  const isCritical = pct >= criticalThreshold * 100;

  const barColor = isCritical
    ? "bg-red-500"
    : isWarning
    ? "bg-yellow-500"
    : "bg-blue-500";

  const textColor = isCritical
    ? "text-red-700"
    : isWarning
    ? "text-yellow-700"
    : "text-gray-700";

  return (
    <div className="mb-4">
      <div className="flex items-center justify-between mb-1">
        <span className="text-sm font-medium text-gray-900">{segment.label}</span>
        <div className="flex items-center gap-3 text-xs">
          <span className="text-gray-500">{segment.file_count.toLocaleString()} files</span>
          <span className={`font-medium ${textColor}`}>
            {formatBytes(segment.used_bytes)}
            {segment.total_bytes > 0 && ` / ${formatBytes(segment.total_bytes)}`}
          </span>
          {segment.total_bytes > 0 && (
            <span className={`font-semibold ${textColor}`}>{pct.toFixed(1)}%</span>
          )}
        </div>
      </div>
      {segment.total_bytes > 0 && (
        <div className="w-full bg-gray-200 rounded-full h-3" role="progressbar"
          aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}
          aria-label={`${segment.label} usage: ${pct.toFixed(1)}%`}
        >
          <div
            className={`h-3 rounded-full transition-all ${barColor}`}
            style={{ width: `${pct}%` }}
          />
        </div>
      )}
      {isCritical && (
        <p role="alert" className="text-xs text-red-600 mt-1 flex items-center gap-1">
          <span aria-hidden="true">!</span>
          Critical: storage above {Math.round(criticalThreshold * 100)}% capacity
        </p>
      )}
      {isWarning && (
        <p role="alert" className="text-xs text-yellow-600 mt-1 flex items-center gap-1">
          <span aria-hidden="true">!</span>
          Warning: storage above {Math.round(warningThreshold * 100)}% capacity
        </p>
      )}
    </div>
  );
}

export function StorageMonitor() {
  const [data, setData] = useState<StorageResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchStorageStats();
      setData(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const overallPct = data
    ? usagePercent(data.total_used_bytes, data.total_available_bytes)
    : 0;

  return (
    <section aria-label="Storage monitor">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Storage Monitor</h2>
          <p className="text-sm text-gray-500 mt-0.5">Disk usage by segment</p>
        </div>
        <button onClick={load} className="text-sm border border-gray-300 text-gray-700 px-3 py-1.5 rounded hover:bg-gray-50">
          Refresh
        </button>
      </div>

      {loading && <div className="text-center py-8 text-gray-500">Calculating storage...</div>}
      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded p-3 text-red-700 text-sm mb-4">
          {error} <button onClick={load} className="underline ml-2">Retry</button>
        </div>
      )}

      {data && (
        <div className="space-y-4">
          {/* Overall summary */}
          <div className="border border-gray-200 rounded-lg p-4 bg-white">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-semibold text-gray-900">Total storage</h3>
              <div className="text-sm text-gray-600">
                <strong>{formatBytes(data.total_used_bytes)}</strong> used of{" "}
                {data.total_available_bytes > 0 ? formatBytes(data.total_available_bytes) : "unknown"}
              </div>
            </div>
            {data.total_available_bytes > 0 && (
              <div className="w-full bg-gray-200 rounded-full h-4" role="progressbar"
                aria-valuenow={Math.round(overallPct)} aria-valuemin={0} aria-valuemax={100}
                aria-label={`Total storage usage: ${overallPct.toFixed(1)}%`}
              >
                <div
                  className={`h-4 rounded-full transition-all ${
                    overallPct >= data.critical_threshold * 100 ? "bg-red-500" :
                    overallPct >= data.warning_threshold * 100 ? "bg-yellow-500" : "bg-blue-500"
                  }`}
                  style={{ width: `${overallPct}%` }}
                />
              </div>
            )}
            <p className="text-xs text-gray-400 mt-2">
              Last calculated:{" "}
              {new Date(data.last_calculated).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" })}
            </p>
          </div>

          {/* Per-segment breakdown */}
          <div className="border border-gray-200 rounded-lg p-4 bg-white">
            <h3 className="text-sm font-semibold text-gray-900 mb-4">Segment breakdown</h3>
            {data.segments.map((seg) => (
              <StorageBar
                key={seg.name}
                segment={seg}
                warningThreshold={data.warning_threshold}
                criticalThreshold={data.critical_threshold}
              />
            ))}
          </div>

          {/* Thresholds legend */}
          <div className="flex gap-4 text-xs text-gray-500">
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-blue-500 inline-block" />
              Normal (&lt;{Math.round(data.warning_threshold * 100)}%)
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-yellow-500 inline-block" />
              Warning ({Math.round(data.warning_threshold * 100)}–{Math.round(data.critical_threshold * 100 - 1)}%)
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-red-500 inline-block" />
              Critical ({Math.round(data.critical_threshold * 100)}%+)
            </span>
          </div>
        </div>
      )}
    </section>
  );
}
