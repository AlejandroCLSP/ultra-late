/**
 * components/admin/FixtureManager.tsx — Fixture data management panel.
 *
 * Provides:
 *   - "Clear Test Data" button with confirmation dialog
 *   - "Show fixture data in catalogue" toggle
 */

import { useEffect, useState } from "react";
import { getSystemStatus } from "../../services/system";
import { getSystemConfig, updateSystemConfig } from "../../services/system";
import { api } from "../../services/api";

export function FixtureManager() {
  const [fixtureCount, setFixtureCount] = useState<number | null>(null);
  const [showFixtures, setShowFixtures] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [purging, setPurging] = useState(false);
  const [purgeSuccess, setPurgeSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Get fixture count from system status
    getSystemStatus()
      .then((s) => setFixtureCount(s.fixture_resource_count))
      .catch(() => setFixtureCount(0));

    // Get show_fixtures_in_catalogue toggle state
    getSystemConfig()
      .then((config) => setShowFixtures(config.show_fixtures_in_catalogue === "true"))
      .catch(() => {/* ignore */});
  }, []);

  const handlePurge = async () => {
    setPurging(true);
    setError(null);
    try {
      await api.delete<{ deleted_count: number }>("/admin/fixtures");
      setPurgeSuccess(true);
      setFixtureCount(0);
      setConfirming(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Purge failed");
    } finally {
      setPurging(false);
    }
  };

  const handleToggle = async () => {
    const next = !showFixtures;
    setShowFixtures(next);
    try {
      await updateSystemConfig({ show_fixtures_in_catalogue: String(next) });
    } catch {
      setShowFixtures(!next); // revert on error
    }
  };

  return (
    <div className="space-y-4">
      <h3 className="text-sm font-semibold text-gray-700">Test Data</h3>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Purge button */}
      <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg border border-gray-200">
        <div>
          <p className="text-sm font-medium text-gray-700">Clear Test Data</p>
          <p className="text-xs text-gray-500 mt-0.5">
            {fixtureCount !== null
              ? `${fixtureCount} fixture resource${fixtureCount !== 1 ? "s" : ""} found`
              : "Checking..."}
          </p>
        </div>
        {purgeSuccess || fixtureCount === 0 ? (
          <button
            type="button"
            disabled
            className="text-sm px-4 py-2 bg-gray-100 text-gray-400 rounded-lg cursor-not-allowed"
          >
            No test data found
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setConfirming(true)}
            className="text-sm px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
          >
            Clear Test Data
          </button>
        )}
      </div>

      {/* Toggle */}
      <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg border border-gray-200">
        <div>
          <p className="text-sm font-medium text-gray-700">Show fixture data in catalogue</p>
          <p className="text-xs text-gray-500 mt-0.5">
            When enabled, test resources are visible in the public catalogue.
          </p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={showFixtures}
          onClick={handleToggle}
          className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
            showFixtures ? "bg-blue-600" : "bg-gray-200"
          }`}
        >
          <span
            className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
              showFixtures ? "translate-x-6" : "translate-x-1"
            }`}
          />
        </button>
      </div>

      {/* Confirmation dialog */}
      {confirming && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="bg-white rounded-xl shadow-2xl max-w-sm w-full mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Confirm Delete</h3>
            <p className="text-sm text-gray-600 mb-4">
              This will permanently delete {fixtureCount} fixture resource
              {fixtureCount !== 1 ? "s" : ""} and their associated data. This action cannot be undone.
            </p>
            <div className="flex gap-3 justify-end">
              <button
                type="button"
                onClick={() => setConfirming(false)}
                disabled={purging}
                className="px-4 py-2 text-sm border border-gray-300 rounded-lg hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handlePurge}
                disabled={purging}
                className="px-4 py-2 text-sm bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50"
              >
                {purging ? "Deleting..." : "Delete All Fixtures"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
