import { useState } from "react";

const PERIOD_MS = 1000;
const STEP_MS = 130;
// The bars of public/logo.svg.
const BARS = [
  { height: 50, color: "#f49a72" },
  { height: 110, color: "#e2c257" },
  { height: 180, color: "#ee8ebc" },
  { height: 134, color: "#74aaf5" },
  { height: 74, color: "#4fc9d6" },
];

/** The logo's bars, moving like a level meter. */
export function MovingLogo() {
  // Follows the clock, because the startup screen is drawn a second time once the backend answers.
  // The bars would jump back to their first position then.
  const [start] = useState(() => performance.now() % PERIOD_MS);

  return (
    <div aria-hidden className="flex h-45 items-center gap-4.5">
      {BARS.map(({ height, color }, index) => (
        <div key={color} className="flex items-center" style={{ height }}>
          <div
            className="h-full w-6 rounded-full motion-safe:animate-level"
            style={{
              backgroundColor: color,
              animationDelay: `${String(index * STEP_MS - start - PERIOD_MS)}ms`,
            }}
          />
        </div>
      ))}
    </div>
  );
}
