import { useCallback, useEffect, useState } from "react";
import { type AnalysisStatus, errorMessage, fetchAnalysis } from "../api/client";

const POLL_MS = 1000;

/**
 * Keeps the progress of the background analysis up to date while there is work left.
 * A new version looks if there is work again.
 */
export function useAnalysis(importing: boolean, version: string) {
  const [analysis, setAnalysis] = useState<AnalysisStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  const update = useCallback(async (request: Promise<AnalysisStatus>) => {
    try {
      setAnalysis(await request);
      setError(null);
    } catch (reason) {
      setError(errorMessage(reason));
    }
  }, []);

  // Idle with sounds waiting is the short moment before the analysis starts.
  const active =
    importing ||
    analysis?.state === "running" ||
    (analysis?.state === "idle" && analysis.waiting > 0);

  useEffect(() => {
    const first = setTimeout(() => void update(fetchAnalysis()), 0);
    const timer = active ? setInterval(() => void update(fetchAnalysis()), POLL_MS) : undefined;
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [active, update, version]);

  return { analysis, error, update };
}
