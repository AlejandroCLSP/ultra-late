/**
 * components/shared/OnboardingChecklist.tsx — Floating onboarding checklist widget.
 *
 * Shown to Administrator users only. Tracks 4 setup milestones.
 * Collapses/expands and dismisses permanently to localStorage.
 */

import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import type { SystemStatusResponse } from "../../services/system";
import { getSystemStatus } from "../../services/system";

interface OnboardingChecklistProps {
  systemStatus: SystemStatusResponse;
}

const POLL_INTERVAL_MS = 60_000;

interface ChecklistItem {
  label: string;
  done: boolean;
  link: string;
}

function buildItems(status: SystemStatusResponse): ChecklistItem[] {
  return [
    {
      label: "Create admin account",
      done: status.has_admin_user,
      link: "/setup",
    },
    {
      label: "Run first crawl",
      done: status.has_real_resources,
      link: "/admin",
    },
    {
      label: "Review extracted questions",
      done: status.reviewed_question_count > 0,
      link: "/admin",
    },
    {
      label: "Build your first paper",
      done: status.paper_count > 0,
      link: "/builder",
    },
  ];
}

export function OnboardingChecklist({ systemStatus: initialStatus }: OnboardingChecklistProps) {
  const [status, setStatus] = useState<SystemStatusResponse>(initialStatus);
  const [dismissed, setDismissed] = useState(false);
  const [isExpanded, setIsExpanded] = useState(
    localStorage.getItem("onboarding_checklist_collapsed") !== "true"
  );
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Poll every 60 seconds
  useEffect(() => {
    intervalRef.current = setInterval(() => {
      getSystemStatus()
        .then((s) => setStatus(s))
        .catch(() => {/* ignore */});
    }, POLL_INTERVAL_MS);

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, []);

  // Persist collapsed state
  const toggleExpanded = () => {
    const next = !isExpanded;
    setIsExpanded(next);
    localStorage.setItem("onboarding_checklist_collapsed", String(!next));
  };

  const dismiss = () => {
    localStorage.setItem("onboarding_dismissed", "true");
    setDismissed(true);
  };

  const items = buildItems(status);
  const completedCount = items.filter((i) => i.done).length;
  const allComplete = completedCount === items.length;

  if (dismissed) return null;

  if (!isExpanded) {
    return (
      <button
        type="button"
        onClick={toggleExpanded}
        aria-expanded={false}
        aria-label={`${completedCount} of 4 setup steps complete`}
        className="fixed bottom-4 right-4 z-50 bg-white border border-gray-200 rounded-full shadow-lg px-3 py-2 flex items-center gap-2 hover:shadow-xl transition-shadow"
      >
        {/* Progress ring (simple SVG) */}
        <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
          <circle cx="14" cy="14" r="11" fill="none" stroke="#e5e7eb" strokeWidth="3" />
          <circle
            cx="14"
            cy="14"
            r="11"
            fill="none"
            stroke="#2563eb"
            strokeWidth="3"
            strokeDasharray={`${(completedCount / 4) * 69.1} 69.1`}
            strokeLinecap="round"
            transform="rotate(-90 14 14)"
          />
          <text x="14" y="18" textAnchor="middle" fontSize="9" fill="#374151" fontWeight="600">
            {completedCount}/4
          </text>
        </svg>
        <span className="text-xs font-medium text-gray-700">{completedCount}/4 complete</span>
      </button>
    );
  }

  return (
    <div className="fixed bottom-4 right-4 z-50 w-72 bg-white border border-gray-200 rounded-xl shadow-xl overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 bg-blue-600 text-white">
        <span className="text-sm font-semibold">Getting Started</span>
        <button
          type="button"
          onClick={toggleExpanded}
          aria-expanded={true}
          aria-label="Collapse checklist"
          className="text-blue-200 hover:text-white transition-colors"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </button>
      </div>

      {/* Items */}
      <div className="px-4 py-3 space-y-2" role="list">
        {items.map((item, i) => (
          <div key={i} className="flex items-center gap-3" role="listitem" aria-checked={item.done}>
            <div
              className={`w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 ${
                item.done ? "bg-green-500" : "bg-gray-100"
              }`}
            >
              {item.done ? (
                <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                </svg>
              ) : (
                <div className="w-2 h-2 rounded-full bg-gray-300" />
              )}
            </div>
            {item.done ? (
              <span className="text-xs text-gray-400 line-through">{item.label}</span>
            ) : (
              <Link
                to={item.link}
                className="text-xs text-blue-600 hover:text-blue-700 hover:underline"
              >
                {item.label}
              </Link>
            )}
          </div>
        ))}
      </div>

      {/* All complete message */}
      {allComplete && (
        <div className="px-4 py-3 border-t border-gray-100 bg-green-50">
          <p className="text-xs text-green-700 font-medium mb-2">Setup complete!</p>
          <button
            type="button"
            onClick={dismiss}
            className="text-xs text-green-600 hover:text-green-700 underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Footer progress */}
      {!allComplete && (
        <div className="px-4 py-2 border-t border-gray-100 bg-gray-50">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-gray-500">{completedCount}/4 steps complete</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-1">
            <div
              className="bg-blue-500 h-1 rounded-full transition-all"
              style={{ width: `${(completedCount / 4) * 100}%` }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
