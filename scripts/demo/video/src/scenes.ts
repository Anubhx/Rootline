import shots from "./shots.json";

export type Box = { x: number; y: number; w: number; h: number };
/** Camera position: zoom factor and the point of the screen (CSS px) held in the middle. */
export type View = { z: number; x: number; y: number };
export type Scene = {
  shot: string;
  seconds: number;
  caption: string;
  from: View;
  to: View;
  /** Dim everything but this box. */
  spot?: Box;
  /** Pointer travels to the middle of this box and clicks it. */
  click?: Box;
};

const box = (shot: string, key: string) => (shots as unknown as Record<string, Record<string, Box>>)[shot][key];
const at = (z: number, x: number, y: number): View => ({ z, x, y });
const full = at(1, 640, 400);

export const scenes: Scene[] = [
  { shot: "home", seconds: 3.4, caption: "Every alert, with the last change made before it", from: full, to: at(1.12, 640, 380), click: box("home", "open") },
  { shot: "incident", seconds: 3.6, caption: "The hour before the alert, on one time axis", from: at(1.05, 640, 380), to: at(1.04, 640, 400), click: box("incident", "run") },
  { shot: "running", seconds: 2.2, caption: "Code does the time correlation", from: full, to: at(1.35, 474, 400) },
  { shot: "verdict", seconds: 3.6, caption: "A likely cause, a confidence level and the reason for it", from: full, to: at(1.33, 481, 320), spot: { x: 24, y: 189, w: 888, h: 206 } },
  { shot: "timeline", seconds: 3.2, caption: "What happened, in order", from: at(1.1, 582, 400), to: at(1.33, 481, 400), spot: box("timeline", "timeline") },
  { shot: "cite", seconds: 1.8, caption: "Every claim is numbered", from: at(1.2, 533, 380), to: at(1.4, 457, 390), click: box("cite", "cite") },
  { shot: "drawer", seconds: 3.0, caption: "One click opens the raw record", from: at(1.25, 900, 300), to: at(1.55, 1000, 290) },
  { shot: "approve", seconds: 2.4, caption: "Changing a system waits for a person", from: full, to: at(1.35, 474, 380), click: box("approve", "approve") },
  { shot: "reason", seconds: 2.6, caption: "An approval needs a written reason", from: at(1.2, 640, 400), to: at(1.45, 640, 420), click: box("reason", "confirm") },
  { shot: "approved", seconds: 2.6, caption: "The decision goes on the audit trail", from: at(1.15, 556, 400), to: at(1.33, 481, 400), spot: box("approved", "done") },
  { shot: "inconclusive", seconds: 3.6, caption: "Missing data means inconclusive, not a guess", from: full, to: at(1.18, 542, 340), spot: { x: 24, y: 189, w: 888, h: 280 } },
];
