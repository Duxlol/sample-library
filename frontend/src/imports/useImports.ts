import { useCallback, useEffect, useState } from "react";
import { errorMessage, fetchImports, type Import } from "../api/client";

const POLL_MS = 500;
// The backend looks for new sounds by itself.
const IDLE_POLL_MS = 3000;

/**
 * Keeps the imported folders up to date, more often while one of them is being read.
 * They are null until the backend has answered once.
 */
export function useImports() {
  const [imports, setImports] = useState<Import[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [started, setStarted] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);
  const running = (imports ?? []).some((item) => item.status === "running");

  const refresh = useCallback(async () => {
    try {
      setImports(await fetchImports());
      setError(null);
    } catch (reason) {
      setError(errorMessage(reason));
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(() => void refresh(), 0);
    return () => {
      clearTimeout(first);
    };
  }, [refresh]);

  useEffect(() => {
    const timer = setInterval(() => void refresh(), running ? POLL_MS : IDLE_POLL_MS);
    return () => {
      clearInterval(timer);
    };
  }, [running, refresh]);

  /** Starts or stops an import, and says why when that does not work. */
  const run = useCallback(
    async (action: () => Promise<Import | null>) => {
      try {
        await action();
        setProblem(null);
      } catch (reason) {
        setProblem(errorMessage(reason));
      }
      await refresh();
      setStarted((count) => count + 1);
    },
    [refresh],
  );

  return { imports, running, error, refresh, problem, run, started };
}
