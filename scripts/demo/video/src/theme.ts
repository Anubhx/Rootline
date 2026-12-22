// Mirrors the app tokens in apps/web/app/globals.css.
import { Easing } from "remotion";
import { loadFont } from "@remotion/google-fonts/IBMPlexSans";

export const font = loadFont("normal", { weights: ["400", "600", "700"], subsets: ["latin"] }).fontFamily;

export const theme = {
  colors: {
    stage: "#0F172A",
    stageLift: "#1B2740",
    window: "#F8FAFC",
    edge: "#334155",
    text: "#F8FAFC",
    dim: "#94A3B8",
    primary: "#2563EB",
    primaryOnDark: "#60A5FA",
    scrim: "rgba(15, 23, 42, 0.34)",
  },
  ease: {
    out: Easing.bezier(0.16, 1, 0.3, 1),
    inOut: Easing.bezier(0.65, 0, 0.35, 1),
    in: Easing.bezier(0.7, 0, 0.84, 0),
  },
  spring: {
    snappy: { damping: 18, stiffness: 160, mass: 0.6 },
    camera: { damping: 200, stiffness: 60, mass: 1 },
  },
} as const;
