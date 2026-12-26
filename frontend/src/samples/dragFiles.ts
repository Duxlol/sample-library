import { Channel, invoke } from "@tauri-apps/api/core";
import type { Sample } from "../api/client";
import { kindColor } from "./kinds";

let lastDragged: string[] = [];
let droppedInside = false;

/** Whether these files are the sounds that were last dragged out of this window. */
export function isOwnDrag(paths: string[]): boolean {
  return paths.length > 0 && paths.every((path) => lastDragged.includes(path));
}

/** The dragged sounds were let go over this window, so they were not used anywhere. */
export function ownDragDroppedInside() {
  droppedInside = true;
}

/**
 * Drags the original files out of the window, as File Explorer would.
 * Calls onDropped when they land in another program.
 */
export function dragFiles(samples: Sample[], onDropped: () => void): Promise<void> {
  lastDragged = samples.map(({ filepath }) => filepath);
  droppedInside = false;
  return invoke("plugin:drag|start_drag", {
    item: lastDragged,
    image: drawLabel(samples),
    // It cannot tell which program took the files.
    onEvent: new Channel<{ result: "Dropped" | "Cancel" }>(({ result }) => {
      if (result === "Dropped" && !droppedInside) onDropped();
    }),
  });
}

/** The picture under the mouse while dragging. */
function drawLabel(samples: Sample[]): string {
  const [first, another] = samples;
  const label = another ? `${String(samples.length)} sounds` : (first?.filename ?? "");
  const canvas = document.createElement("canvas");
  canvas.width = 240;
  canvas.height = 28;
  const context = canvas.getContext("2d");
  if (context) {
    context.fillStyle = kindColor(first?.category ?? null);
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = "#211c2b";
    context.font = "13px Segoe UI";
    context.fillText(label, 10, 19);
  }
  return canvas.toDataURL("image/png");
}
