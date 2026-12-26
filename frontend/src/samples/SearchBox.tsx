import { useEffect, useRef } from "react";
import type { Filters } from "./filters";

interface Props {
  filters: Filters;
  onChange: (changes: Partial<Filters>) => void;
  placeholder?: string;
  autoFocus?: boolean;
}

export function SearchBox({
  filters,
  onChange,
  placeholder = "Search a name or describe a sound",
  autoFocus = false,
}: Props) {
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!autoFocus) return;
    input.current?.focus();
    input.current?.select();
  }, [autoFocus]);

  useEffect(() => {
    const focus = (event: KeyboardEvent) => {
      const typing = event.target instanceof HTMLInputElement;
      const findKey = event.ctrlKey && event.key.toLowerCase() === "f";
      if (!findKey && (event.key !== "/" || typing)) return;
      event.preventDefault();
      input.current?.focus();
      input.current?.select();
    };
    window.addEventListener("keydown", focus);
    return () => {
      window.removeEventListener("keydown", focus);
    };
  }, []);

  return (
    <input
      ref={input}
      type="search"
      aria-label="Search"
      aria-keyshortcuts="Control+F /"
      title="Ctrl+F or / to search, Enter to search by description, Esc to stop the sound and go to the list"
      placeholder={placeholder}
      value={filters.search}
      onChange={(event) => {
        onChange({ search: event.target.value, description: null, similar: null });
      }}
      onKeyDown={(event) => {
        if (event.key !== "Enter") return;
        onChange({ description: filters.search.trim() || null, similar: null });
      }}
      className="h-11.5 min-w-60 flex-1 rounded-xl bg-field px-4 text-lg placeholder:text-dim"
    />
  );
}
