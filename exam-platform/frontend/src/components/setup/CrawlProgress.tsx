/**
 * components/setup/CrawlProgress.tsx — Setup wizard Step 4 crawl progress.
 *
 * Wraps CrawlProgressPanel with wizard-specific UI.
 * Shows "Continue to Dashboard" after crawl completes or 10 seconds elapse.
 */

import { useEffect, useState } from "react";
import { CrawlProgressPanel } from "../admin/CrawlProgressPanel";

interface CrawlProgressProps {
  crawlId: number;
  onContinue: () => void;
}

const SKIP_WAIT_MS = 10_000;

export function CrawlProgress({ crawlId, onContinue }: CrawlProgressProps) {
  const [showContinue, setShowContinue] = useState(false);

  // Show Continue button after 10 seconds regardless of crawl state
  useEffect(() => {
    const timer = setTimeout(() => setShowContinue(true), SKIP_WAIT_MS);
    return () => clearTimeout(timer);
  }, []);

  const handleComplete = () => {
    setShowContinue(true);
  };

  return (
    <div className="space-y-6">
      <CrawlProgressPanel crawlId={crawlId} onComplete={handleComplete} />

      {showContinue && (
        <div className="flex justify-center pt-4">
          <button
            type="button"
            onClick={onContinue}
            className="px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors"
          >
            Continue to Dashboard
          </button>
        </div>
      )}

      {!showContinue && (
        <p className="text-center text-sm text-gray-400">
          You can continue to the dashboard in a moment...
        </p>
      )}
    </div>
  );
}
