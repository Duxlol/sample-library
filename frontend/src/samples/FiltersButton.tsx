interface Props {
  open: boolean;
  onClick: () => void;
}

/** Opens and closes the small window's filters. */
export function FiltersButton({ open, onClick }: Props) {
  return (
    <button
      aria-label="Filters"
      title="Filters"
      aria-expanded={open}
      onClick={onClick}
      className={`grid size-11.5 shrink-0 place-items-center rounded-xl ${
        open ? "bg-ink text-window" : "bg-raised hover:bg-selected"
      }`}
    >
      <svg
        aria-hidden
        viewBox="0 0 20 20"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        className="size-5"
      >
        <path d="M3 6h8M15 6h2M3 14h2M9 14h8" />
        <circle cx="13" cy="6" r="2" />
        <circle cx="7" cy="14" r="2" />
      </svg>
    </button>
  );
}
