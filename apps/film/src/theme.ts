// The look of every scene: the site's faces and the Alethia grayscale, hairlines, no gradients.
// Geist and Geist Mono carry the Bulgarian text (Cyrillic); Space Grotesk has no Cyrillic, so it is
// used only for the Latin address, as the site uses it only for its Latin lockup.
import { loadFont as loadGeist } from "@remotion/google-fonts/Geist";
import { loadFont as loadMono } from "@remotion/google-fonts/GeistMono";
import { loadFont as loadGrotesk } from "@remotion/google-fonts/SpaceGrotesk";
import { Easing, interpolate } from "remotion";
import timeline from "./timeline.json";

const geist = loadGeist("normal", { weights: ["400", "500", "600"], subsets: ["cyrillic", "latin"] });
const mono = loadMono("normal", { weights: ["400", "500"], subsets: ["cyrillic", "latin"] });
const grotesk = loadGrotesk("normal", { weights: ["500", "600"], subsets: ["latin"] });

export const FPS = timeline.fps;
export const WIDTH = timeline.width;
export const HEIGHT = timeline.height;

export const color = {
  bg: "#050505",
  ink: "#fafafa",
  ink2: "#a3a3a3",
  ink3: "#5c5c5c",
  line: "#2a2a2a",
};

export const font = {
  text: geist.fontFamily,
  mono: mono.fontFamily,
  latin: grotesk.fontFamily,
};

/** The house ease: fast start, long soft landing. */
export const easeOut = Easing.bezier(0.16, 1, 0.3, 1);
/** A gentle in-out for moves. */
export const easeInOut = Easing.bezier(0.65, 0, 0.35, 1);

/** Seconds to frames. */
export const s = (seconds: number): number => Math.round(seconds * FPS);

/** 0→1 progress between two frames, eased and clamped. */
export function progress(frame: number, from: number, to: number, easing = easeOut): number {
  return interpolate(frame, [from, to], [0, 1], { easing, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
}
