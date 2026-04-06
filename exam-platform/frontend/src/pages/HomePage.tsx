/**
 * pages/HomePage.tsx — Platform home/landing page.
 *
 * Shows hero, quick stats (when data exists), getting-started steps (when empty),
 * and recent papers section.
 */

import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuthStore } from "../store/authStore";
import { UserRole } from "../types/enums";
import type { SystemStatusResponse } from "../services/system";
import { catalogueService } from "../services/catalogue";
import type { ResourceListItem } from "../types/resource";
import { ResourceCard } from "../components/catalogue/ResourceCard";
import { LoadingSpinner } from "../components/shared/LoadingSpinner";

interface HomePageProps {
  systemStatus: SystemStatusResponse | null;
  statusLoaded: boolean;
}

export function HomePage({ systemStatus, statusLoaded }: HomePageProps) {
  const { isAuthenticated, user } = useAuthStore();
  const navigate = useNavigate();
  const [recentPapers, setRecentPapers] = useState<ResourceListItem[]>([]);
  const [papersLoading, setPapersLoading] = useState(false);

  const isAdmin = user?.role === UserRole.ADMINISTRATOR;
  const isTeacherOrAdmin =
    user?.role === UserRole.TEACHER ||
    user?.role === UserRole.ELEVATED_TEACHER ||
    user?.role === UserRole.ADMINISTRATOR;

  const hasRealResources = systemStatus?.has_real_resources ?? false;

  useEffect(() => {
    if (hasRealResources) {
      setPapersLoading(true);
      catalogueService
        .search({ page: 1, page_size: 6 })
        .then((res) => setRecentPapers(res.results.slice(0, 6)))
        .catch(() => setRecentPapers([]))
        .finally(() => setPapersLoading(false));
    }
  }, [hasRealResources]);

  const adminChecks = {
    hasAdmin: systemStatus?.has_admin_user ?? false,
    hasResources: systemStatus?.has_real_resources ?? false,
    hasPapers: (systemStatus?.paper_count ?? 0) > 0,
  };

  if (!statusLoaded) {
    return (
      <div className="flex items-center justify-center min-h-64">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-12">
      {/* Hero Section */}
      <section className="text-center space-y-6 py-8">
        <h1 className="text-4xl font-bold text-gray-900">
          {systemStatus ? "Exam Platform" : "Exam Platform"}
        </h1>
        <p className="text-xl text-gray-500 max-w-2xl mx-auto">
          Browse, extract, and build UK exam papers from AQA, OCR, and more.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-3">
          <Link
            to="/catalogue"
            className="px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors"
          >
            Browse Papers
          </Link>
          {isAuthenticated && isTeacherOrAdmin && (
            <Link
              to="/builder"
              className="px-6 py-3 border border-blue-600 text-blue-600 font-medium rounded-lg hover:bg-blue-50 transition-colors"
            >
              Build a Paper
            </Link>
          )}
          {isAuthenticated && isAdmin && (
            <Link
              to="/admin"
              className="px-6 py-3 border border-gray-300 text-gray-700 font-medium rounded-lg hover:bg-gray-50 transition-colors"
            >
              Admin Setup
            </Link>
          )}
        </div>
      </section>

      {/* Quick Stats (shown when data exists) */}
      {hasRealResources && systemStatus && (
        <section>
          <h2 className="text-lg font-semibold text-gray-700 mb-4 sr-only">Platform Statistics</h2>
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-6 text-center shadow-sm">
              <div className="text-3xl font-bold text-blue-600">
                {systemStatus.real_resource_count.toLocaleString()}
              </div>
              <div className="text-sm text-gray-500 mt-1">Papers</div>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-6 text-center shadow-sm">
              <div className="text-3xl font-bold text-blue-600">
                {systemStatus.total_questions.toLocaleString()}
              </div>
              <div className="text-sm text-gray-500 mt-1">Questions</div>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-6 text-center shadow-sm">
              <div className="text-3xl font-bold text-blue-600">
                {systemStatus.distinct_subjects}
              </div>
              <div className="text-sm text-gray-500 mt-1">Subjects</div>
            </div>
          </div>
        </section>
      )}

      {/* Getting Started (shown when no real resources) */}
      {!hasRealResources && (
        <section className="bg-blue-50 rounded-xl p-8">
          <h2 className="text-xl font-bold text-gray-900 mb-6">Getting Started</h2>
          <div className="space-y-4">
            {[
              {
                step: 1,
                label: "Set up your admin account",
                done: adminChecks.hasAdmin,
                link: adminChecks.hasAdmin ? null : (!systemStatus?.has_admin_user ? "/setup" : "/register"),
                linkLabel: "Create Account",
              },
              {
                step: 2,
                label: "Run a crawl to fetch past papers",
                done: adminChecks.hasResources,
                link: adminChecks.hasAdmin && !adminChecks.hasResources ? "/admin" : null,
                linkLabel: "Go to Admin Panel",
              },
              {
                step: 3,
                label: "Build custom papers from extracted questions",
                done: adminChecks.hasPapers,
                link: adminChecks.hasResources && !adminChecks.hasPapers ? "/builder" : null,
                linkLabel: "Open Builder",
              },
            ].map(({ step, label, done, link, linkLabel }) => (
              <div key={step} className="flex items-center gap-4">
                <div
                  className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                    done ? "bg-green-500" : "bg-gray-200"
                  }`}
                >
                  {done ? (
                    <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                    </svg>
                  ) : (
                    <span className="text-sm font-bold text-gray-500">{step}</span>
                  )}
                </div>
                <div className="flex-1">
                  <span className={`text-sm font-medium ${done ? "text-gray-400 line-through" : "text-gray-800"}`}>
                    {label}
                  </span>
                </div>
                {link && !done && (
                  <Link
                    to={link}
                    className="text-sm text-blue-600 hover:text-blue-700 font-medium"
                  >
                    {linkLabel}
                  </Link>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Recent Papers (shown when data exists) */}
      {hasRealResources && (
        <section>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-bold text-gray-900">Recent Papers</h2>
            <Link to="/catalogue" className="text-sm text-blue-600 hover:text-blue-700">
              View all
            </Link>
          </div>
          {papersLoading ? (
            <div className="flex justify-center py-8">
              <LoadingSpinner />
            </div>
          ) : recentPapers.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {recentPapers.map((paper) => (
                <ResourceCard key={paper.id} resource={paper} />
              ))}
            </div>
          ) : null}
        </section>
      )}
    </div>
  );
}
