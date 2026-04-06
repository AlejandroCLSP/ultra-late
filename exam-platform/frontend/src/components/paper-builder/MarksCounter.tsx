/**
 * MarksCounter.tsx — Live marks and estimated duration counter.
 *
 * Displays prominently at the top of the canvas:
 *   "Total: N marks | Est. N minutes"
 *
 * Updates instantly as questions are added/removed.
 */

import React from "react";
import { useBuilderStore } from "../../store/builderStore";

interface MarksCounterProps {
  className?: string;
}

const MarksCounter: React.FC<MarksCounterProps> = ({ className = "" }) => {
  const totalMarks = useBuilderStore((s) => s.totalMarks);
  const estimatedDurationMinutes = useBuilderStore(
    (s) => s.estimatedDurationMinutes
  );

  return (
    <div
      className={`flex items-center gap-4 px-4 py-2 bg-indigo-50 border border-indigo-200 rounded-lg ${className}`}
      data-testid="marks-counter"
    >
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium text-indigo-700">Total marks:</span>
        <span
          className="text-xl font-bold text-indigo-900"
          data-testid="total-marks"
        >
          {totalMarks}
        </span>
      </div>
      <div className="w-px h-6 bg-indigo-300" />
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium text-indigo-700">Est. time:</span>
        <span
          className="text-xl font-bold text-indigo-900"
          data-testid="estimated-duration"
        >
          {estimatedDurationMinutes} min
        </span>
      </div>
    </div>
  );
};

export default MarksCounter;
