/**
 * AdminPage.tsx — Admin landing page with dashboard and sub-section navigation.
 *
 * Summary cards: crawl health, review queue counts, storage, user count.
 * Navigation to individual admin views.
 * No authentication required — single operator, local deployment.
 */

import { useCallback, useEffect, useState } from "react";
import { CrawlDashboard } from "../components/admin/CrawlDashboard";
import { CrawlLogViewer } from "../components/admin/CrawlLogViewer";
import { FixtureManager } from "../components/admin/FixtureManager";
import { ResourceReviewQueue } from "../components/admin/ResourceReviewQueue";
import { QuestionReviewQueue } from "../components/admin/QuestionReviewQueue";
import { SpecMappingReviewQueue } from "../components/admin/SpecMappingReviewQueue";
import { ExaminerInsightReviewQueue } from "../components/admin/ExaminerInsightReviewQueue";
import { SpecMapManager } from "../components/admin/SpecMapManager";
import { PrivateUpload } from "../components/admin/PrivateUpload";
import { StorageMonitor } from "../components/admin/StorageMonitor";
import { UserManager } from "../components/admin/UserManager";
import { useKeyboardShortcuts } from "../hooks/useKeyboardShortcuts";
import { ShortcutsHelp } from "../components/shared/ShortcutsHelp";

import { API_BASE } from "../services/api";

type AdminSection =
  | "overview"
  | "crawl"
  | "logs"
  | "resources"
  | "questions"
  | "spec-mappings"
  | "insights"
  | "spec-manager"
  | "upload"
  | "storage"
  | "users"
  | "data-management";

interface DashboardSummary {
  review_queues: {
    resources: number;
    questions: number;
    spec_mappings: number;
    examiner_insights: number;
  };
  totals: {
    resources: number;
    questions: number;
    users: number;
  };
}

async function fetchDashboard(): Promise<DashboardSummary> {
  const res = await fetch(`${API_BASE}/admin/dashboard`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function SummaryCard({
  label,
  value,
  sublabel,
  onClick,
  alert,
}: {
  label: string;
  value: number | string;
  sublabel?: string;
  onClick?: () => void;
  alert?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        text-left w-full border rounded-lg p-4 bg-white transition-colors
        ${onClick ? "hover:border-blue-300 cursor-pointer" : "cursor-default"}
        ${alert ? "border-yellow-300 bg-yellow-50" : "border-gray-200"}
      `}
      disabled={!onClick}
    >
      <div className={`text-2xl font-bold mb-1 ${alert ? "text-yellow-700" : "text-gray-900"}`}>
        {typeof value === "number" ? value.toLocaleString() : value}
      </div>
      <div className="text-sm font-medium text-gray-700">{label}</div>
      {sublabel && <div className="text-xs text-gray-400 mt-0.5">{sublabel}</div>}
    </button>
  );
}

const NAV_ITEMS: { section: AdminSection; label: string; group: string }[] = [
  { section: "overview", label: "Overview", group: "Dashboard" },
  { section: "crawl", label: "Crawl", group: "Crawler" },
  { section: "resources", label: "Resources", group: "Review Queues" },
  { section: "questions", label: "Questions", group: "Review Queues" },
  { section: "spec-mappings", label: "Spec Mappings", group: "Review Queues" },
  { section: "insights", label: "Examiner Insights", group: "Review Queues" },
  { section: "spec-manager", label: "Spec Points", group: "Management" },
  { section: "upload", label: "Private Upload", group: "Management" },
  { section: "storage", label: "Storage", group: "Management" },
  { section: "users", label: "Users", group: "Management" },
  { section: "data-management", label: "Data Management", group: "Management" },
];

const GROUPS = ["Dashboard", "Crawler", "Review Queues", "Management"];

export function AdminPage() {
  const [section, setSection] = useState<AdminSection>("overview");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);

  const loadSummary = useCallback(async () => {
    try {
      const data = await fetchDashboard();
      setSummary(data);
    } catch {
      // Non-fatal — summary cards will be absent
    }
  }, []);

  useEffect(() => { loadSummary(); }, [loadSummary]);

  const { isHelpOpen, closeHelp } = useKeyboardShortcuts({
    context: "admin",
    onAction: () => {},
  });

  return (
    <>
      <ShortcutsHelp isOpen={isHelpOpen} onClose={closeHelp} />

      {/* Skip nav for WCAG */}
      <a href="#admin-main" className="skip-nav">Skip to main content</a>

      <div className="min-h-screen bg-gray-50">
        {/* Admin header */}
        <header className="bg-white border-b border-gray-200 px-6 py-3">
          <h1 className="text-lg font-bold text-gray-900">Admin Panel</h1>
          <p className="text-xs text-gray-500 mt-0.5">
            Local deployment — no authentication required
          </p>
        </header>

        <div className="flex">
          {/* Sidebar nav */}
          <nav
            aria-label="Admin navigation"
            className="w-48 flex-shrink-0 bg-white border-r border-gray-200 min-h-[calc(100vh-52px)] py-4"
          >
            {GROUPS.map((group) => {
              const items = NAV_ITEMS.filter((n) => n.group === group);
              return (
                <div key={group} className="mb-4">
                  <p className="px-4 text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">
                    {group}
                  </p>
                  {items.map((item) => (
                    <button
                      key={item.section}
                      onClick={() => setSection(item.section)}
                      className={`
                        w-full text-left px-4 py-1.5 text-sm transition-colors
                        ${section === item.section
                          ? "bg-blue-50 text-blue-700 font-medium"
                          : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
                        }
                      `}
                      aria-current={section === item.section ? "page" : undefined}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              );
            })}
          </nav>

          {/* Main content */}
          <main id="admin-main" className="flex-1 p-6 min-w-0">
            {section === "overview" && (
              <div>
                <h2 className="text-xl font-bold text-gray-900 mb-4">Admin Overview</h2>

                {summary ? (
                  <div className="space-y-4">
                    {/* Review queues */}
                    <div>
                      <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-2">
                        Review Queues
                      </h3>
                      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                        <SummaryCard
                          label="Resources pending"
                          value={summary.review_queues.resources}
                          sublabel="Low metadata confidence"
                          onClick={() => setSection("resources")}
                          alert={summary.review_queues.resources > 0}
                        />
                        <SummaryCard
                          label="Questions pending"
                          value={summary.review_queues.questions}
                          sublabel="Low extraction confidence"
                          onClick={() => setSection("questions")}
                          alert={summary.review_queues.questions > 0}
                        />
                        <SummaryCard
                          label="Spec mappings"
                          value={summary.review_queues.spec_mappings}
                          sublabel="Awaiting review"
                          onClick={() => setSection("spec-mappings")}
                          alert={summary.review_queues.spec_mappings > 0}
                        />
                        <SummaryCard
                          label="Insights pending"
                          value={summary.review_queues.examiner_insights}
                          sublabel="Awaiting approval"
                          onClick={() => setSection("insights")}
                          alert={summary.review_queues.examiner_insights > 0}
                        />
                      </div>
                    </div>

                    {/* Platform totals */}
                    <div>
                      <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-2">
                        Platform Totals
                      </h3>
                      <div className="grid grid-cols-3 gap-3">
                        <SummaryCard
                          label="Total resources"
                          value={summary.totals.resources}
                          sublabel="In database"
                          onClick={() => setSection("resources")}
                        />
                        <SummaryCard
                          label="Total questions"
                          value={summary.totals.questions}
                          sublabel="Extracted"
                          onClick={() => setSection("questions")}
                        />
                        <SummaryCard
                          label="Users"
                          value={summary.totals.users}
                          sublabel="Registered accounts"
                          onClick={() => setSection("users")}
                        />
                      </div>
                    </div>

                    {/* Quick links */}
                    <div>
                      <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-2">
                        Quick Actions
                      </h3>
                      <div className="flex gap-3 flex-wrap">
                        <button
                          onClick={() => setSection("crawl")}
                          className="text-sm border border-gray-200 rounded-lg px-4 py-2 bg-white hover:border-blue-300 text-gray-700"
                        >
                          View crawl health
                        </button>
                        <button
                          onClick={() => setSection("upload")}
                          className="text-sm border border-gray-200 rounded-lg px-4 py-2 bg-white hover:border-blue-300 text-gray-700"
                        >
                          Upload private PDF
                        </button>
                        <button
                          onClick={() => setSection("storage")}
                          className="text-sm border border-gray-200 rounded-lg px-4 py-2 bg-white hover:border-blue-300 text-gray-700"
                        >
                          Check storage
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="text-center py-12 text-gray-400">
                    Loading dashboard summary...
                  </div>
                )}
              </div>
            )}

            {section === "crawl" && <CrawlDashboard />}
            {section === "logs" && <CrawlLogViewer />}
            {section === "resources" && <ResourceReviewQueue />}
            {section === "questions" && <QuestionReviewQueue />}
            {section === "spec-mappings" && <SpecMappingReviewQueue />}
            {section === "insights" && <ExaminerInsightReviewQueue />}
            {section === "spec-manager" && <SpecMapManager />}
            {section === "upload" && <PrivateUpload />}
            {section === "storage" && <StorageMonitor />}
            {section === "users" && <UserManager />}
            {section === "data-management" && (
              <div>
                <h2 className="text-xl font-bold text-gray-900 mb-4">Data Management</h2>
                <FixtureManager />
              </div>
            )}
          </main>
        </div>
      </div>
    </>
  );
}
