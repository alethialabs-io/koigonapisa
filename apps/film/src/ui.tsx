// Shared pieces: a mono label, a headline that resolves out of blur, a hairline panel.
import type { CSSProperties, ReactNode } from "react";
import { useCurrentFrame } from "remotion";
import { color, font, progress, s } from "./theme";

/** The left edge and headline line every scene shares, so nothing jumps between cuts. */
export const LEFT = 150;
export const HEADLINE_TOP = 140;

/** A small mono label, the system's caption voice. */
export function Label({ children, style, at = 0 }: { children: ReactNode; style?: CSSProperties; at?: number }) {
  const frame = useCurrentFrame();
  const p = progress(frame, at, at + s(0.6));
  return (
    <div
      style={{
        position: "absolute",
        fontFamily: font.mono,
        fontSize: 24,
        letterSpacing: "0.02em",
        color: color.ink2,
        opacity: p,
        transform: `translateY(${(1 - p) * 8}px)`,
        whiteSpace: "nowrap",
        ...style,
      }}
    >
      {children}
    </div>
  );
}

/** A headline: each line resolves out of blur in turn and holds. Lines from `quietFrom` are grey. */
export function Card({ lines, at = 0, size = 84, quietFrom, style }: { lines: string[]; at?: number; size?: number; quietFrom?: number; style?: CSSProperties }) {
  const frame = useCurrentFrame();
  return (
    <div style={{ position: "absolute", fontFamily: font.text, fontWeight: 600, fontSize: size, lineHeight: 1.08, letterSpacing: "-0.03em", color: color.ink, ...style }}>
      {lines.map((line, i) => {
        const p = progress(frame, at + i * s(0.3), at + i * s(0.3) + s(1.1));
        return (
          <div
            key={line}
            style={{
              opacity: p,
              filter: `blur(${(1 - p) * 14}px)`,
              transform: `translateY(${(1 - p) * 18}px)`,
              color: quietFrom !== undefined && i >= quietFrom ? color.ink3 : color.ink,
            }}
          >
            {line}
          </div>
        );
      })}
    </div>
  );
}

/** A hairline panel that fades and lifts in. */
export function Panel({ at, children, style }: { at: number; children: ReactNode; style?: CSSProperties }) {
  const frame = useCurrentFrame();
  const p = progress(frame, at, at + s(0.7));
  return (
    <div
      style={{
        position: "absolute",
        border: `1px solid ${color.line}`,
        background: color.bg,
        boxSizing: "border-box",
        opacity: p,
        transform: `translateY(${(1 - p) * 24}px)`,
        ...style,
      }}
    >
      {children}
    </div>
  );
}

/** A number that counts up to `to` between two frames, with a space for thousands. */
export function Count({ to, from, until }: { to: number; from: number; until: number }) {
  const frame = useCurrentFrame();
  const n = Math.round(to * progress(frame, from, until));
  return <>{String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ")}</>;
}
