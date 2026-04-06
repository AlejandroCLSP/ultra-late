/**
 * BoardHealthPanel.tsx — Per-board crawl health panel for the admin dashboard.
 *
 * Shows: last crawl time, success rate, new resources found, error count,
 * anomaly status, robots.txt compliance. Provides manual trigger buttons
 * (full / incremental).
 */

import { useState } from "react";

export interface BoardHealth {
  board: string;
  last_crawl_started: string | null;
  last_crawl_completed: string | null;
  last_crawl_status: "success" | "failed" | "running" | "never";
  resources_discovered: number;
  resources_updated: number;
  resources_failed: number;
  error_count: number;
  anomalies_detected: boolean;
  robots_compliant: boolean;
}

interface BoardHealthPanelProps {
  health: BoardHealth;
  onTrigger: (board: string, crawlType: "full" | "incremental") => Promise<void>;
}

function statusBadge(status: BoardHealth["last_crawl_status"]) {
  const map: Record<BoardHealth["last_crawl_status"], { label: string; cls: string }> = {
    success: { label: "Success", cls: "bg-green-100 text-green-800" },
    failed: { label: "Failed", cls: "bg-red-100 text-red-800" },
    running: { label: "Running", cls: "bg-blue-100 text-blue-800" },
    never: { label: "Never run", cls: "bg-gray-100 text-gray-600" },
  };
  const { label, cls } = map[status] ?? map.never;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${cls}`}>
      {label}
    </span>
  );
}

function formatTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" });
}

export function BoardHealthPanel({ health, onTrigger }: BoardHealthPanelProps) {
  const [triggering, setTriggering] = useState(false);
  const [triggerMessage, setTriggerMessage] = useState<string | null>(null);

  const handleTrigger = async (type: "full" | "incremental") => {
    setTriggering(true);
    setTriggerMessage(null);
    try {
      await onTrigger(health.board, type);
      setTriggerMessage(`${type} crawl triggered`);
    } catch {
      setTriggerMessage("Failed to trigger crawl");
    } finally {
      setTriggering(false);
    }
  };

  return (
    <article
      className="border border-gray-200 rounded-lg p-4 bg-white shadow-sm"
      aria-label={`${health.board} crawl health`}
    >
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-base font-semibold text-gray-900 uppercase tracking-wide">
          {health.board}
        </h3>
        {statusBadge(health.last_crawl_status)}
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm mb-4">
        <dt className="text-gray-500">Last crawl</dt>
        <dd className="text-gray-900 font-medium">
          {formatTime(health.last_crawl_started)}
        </dd>

        <dt className="text-gray-500">Completed</dt>
        <dd className="text-gray-900">{formatTime(health.last_crawl_completed)}</dd>

        <dt className="text-gray-500">New resources</dt>
        <dd className="text-gray-900">{health.resources_discovered}</dd>

        <dt className="text-gray-500">Updated</dt>
        <dd className="text-gray-900">{health.resources_updated}</dd>

        <dt className="text-gray-500">Failed</dt>
        <dd className={health.resources_failed > 0 ? "text-red-700 font-medium" : "text-gray-900"}>
          {health.resources_failed}
        </dd>

        <dt className="text-gray-500">Errors</dt>
        <dd className={health.error_count > 0 ? "text-red-700 font-medium" : "text-gray-900"}>
          {health.error_count}
        </dd>

        <dt className="text-gray-500">Anomalies</dt>
        <dd>
          {health.anomalies_detected ? (
            <span className="text-yellow-700 font-medium">Detected</span>
          ) : (
            <span className="text-gray-900">None</span>
          )}
        </dd>

        <dt className="text-gray-500">robots.txt</dt>
        <dd>
          {health.robots_compliant ? (
            <span className="text-green-700">Compliant</span>
          ) : (
            <span className="text-red-700 font-medium">Non-compliant</span>
          )}
        </dd>
      </dl>

      <div className="flex gap-2">
        <button
          onClick={() => handleTrigger("incremental")}
          disabled={triggering}
          className="flex-1 text-xs bg-blue-600 text-white px-3 py-1.5 rounded hover:bg-blue-700 disabled:opacity-50"
          aria-label={`Trigger incremental crawl for ${health.board}`}
        >
          Incremental
        </button>
        <button
          onClick={() => handleTrigger("full")}
          disabled={triggering}
          className="flex-1 text-xs bg-gray-700 text-white px-3 py-1.5 rounded hover:bg-gray-900 disabled:opacity-50"
          aria-label={`Trigger full crawl for ${health.board}`}
        >
          Full crawl
        </button>
      </div>

      {triggerMessage && (
        <p role="status" className="mt-2 text-xs text-center text-gray-600">
          {triggerMessage}
        </p>
      )}
    </article>
  );
}
