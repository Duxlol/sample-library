import { useMemo, useState } from "react";
import type { Sample } from "../api/client";
import { useProject } from "../project/useProject";
import { useDebounced } from "../useDebounced";
import { type Filters, NO_FILTERS } from "./filters";

const TYPING_PAUSE_MS = 150;

/** The filters as they are shown, and as they are searched for once the typing stops. */
export function useFilters() {
  const [project, changeProject] = useProject();
  const [picked, setFilters] = useState(NO_FILTERS);
  // Clearing the filters does not change the project.
  const filters = useMemo(() => ({ ...picked, project }), [picked, project]);
  const search = useDebounced(filters.search, TYPING_PAUSE_MS);
  const bpmMin = useDebounced(filters.bpmMin, TYPING_PAUSE_MS);
  const bpmMax = useDebounced(filters.bpmMax, TYPING_PAUSE_MS);
  const settledBpm = useDebounced(project.bpm, TYPING_PAUSE_MS);
  const settled = useMemo(
    () => ({
      ...filters,
      search,
      bpmMin,
      bpmMax,
      project: { ...filters.project, bpm: settledBpm },
    }),
    [filters, search, bpmMin, bpmMax, settledBpm],
  );
  const change = (changes: Partial<Filters>) => {
    setFilters((current) => ({ ...current, ...changes }));
  };
  const findSimilar = ({ id, filename }: Sample) => {
    change({ similar: { id, filename }, search: "", description: null });
  };
  return { filters, settled, change, findSimilar, setFilters, changeProject };
}
