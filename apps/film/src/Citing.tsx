// The citing provision's text with the reference in it marked: shared by the scenes that show it.
import { useCurrentFrame } from "remotion";
import { COPY } from "./film";
import { color, font, progress, s } from "./theme";

interface CitingTextProps {
  /** Font size in px. */
  size: number;
  /** Frame the words start resolving; omit to show them at once. */
  at?: number;
  /** Frame the reference is marked (the rest dims, the reference is underlined); omit for marked from the start. */
  markAt?: number;
  width: number;
}

/** „За сделките … по чл. 6, ал. 4.“, word by word, then the reference picked out. */
export function CitingText({ size, at, markAt, width }: CitingTextProps) {
  const frame = useCurrentFrame();
  const c = COPY.citing;
  const mark = markAt === undefined ? 1 : progress(frame, markAt, markAt + s(0.8));
  const words = c.before.split(/(?<= )/);
  const wordIn = (i: number) => (at === undefined ? 1 : progress(frame, at + i * 2, at + i * 2 + s(0.5)));
  const dim = `rgba(250,250,250,${1 - 0.62 * mark})`;
  return (
    <div style={{ width, fontFamily: font.text, fontWeight: 500, fontSize: size, lineHeight: 1.3, letterSpacing: "-0.015em", color: color.ink }}>
      {words.map((w, i) => (
        <span key={i} style={{ opacity: wordIn(i), color: dim }}>
          {w}
        </span>
      ))}
      <span style={{ position: "relative", whiteSpace: "nowrap", opacity: wordIn(words.length), color: color.ink }}>
        {c.quote}
        <span style={{ position: "absolute", left: 0, bottom: -size * 0.08, height: Math.max(2, size / 22), width: `${mark * 100}%`, background: color.ink }} />
      </span>
      <span style={{ opacity: wordIn(words.length + 1), color: dim }}>{c.after}</span>
    </div>
  );
}

/** A hairline arrow pointing down, drawn from the top; `stop` ends it in a bar instead of a head. */
export function Arrow({ at, x, y, length, stop = false }: { at: number; x: number; y: number; length: number; stop?: boolean }) {
  const frame = useCurrentFrame();
  const p = progress(frame, at, at + s(0.9));
  const end = length * p;
  const head = progress(frame, at + s(0.7), at + s(1.0));
  return (
    <svg style={{ position: "absolute", left: x - 20, top: y, overflow: "visible" }} width={40} height={length}>
      <line x1={20} y1={0} x2={20} y2={end} stroke={color.ink} strokeWidth={2} />
      {stop ? (
        <line x1={4} y1={length} x2={36} y2={length} stroke={color.ink} strokeWidth={2} opacity={head} />
      ) : (
        <path d={`M8 ${length - 14} L20 ${length} L32 ${length - 14}`} fill="none" stroke={color.ink} strokeWidth={2} opacity={head} />
      )}
    </svg>
  );
}
