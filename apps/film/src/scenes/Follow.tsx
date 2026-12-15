// Beat 3: the reference followed down to its target, as the target read while it was in force.
import { AbsoluteFill } from "remotion";
import { Arrow, CitingText } from "../Citing";
import { COPY } from "../film";
import { color, font, s } from "../theme";
import { Label, LEFT, Panel } from "../ui";

/** The citing text, small, at the top of the frame: where beats 3 and 5 start from. */
export function CitingHead() {
  return (
    <>
      <Label style={{ left: LEFT, top: 120 }}>{COPY.citing.label}</Label>
      <div style={{ position: "absolute", left: LEFT, top: 170 }}>
        <CitingText size={44} width={1620} />
      </div>
    </>
  );
}

/** The target's panel; `children` go over it (the repeal marks in beat 4). */
export function TargetPanel({ at, top, faded = 0 }: { at: number; top: number; faded?: number }) {
  return (
    <Panel at={at} style={{ left: LEFT, top, width: 1620, padding: "40px 48px" }}>
      <div style={{ fontFamily: font.mono, fontSize: 24, letterSpacing: "0.02em", color: color.ink2, marginBottom: 22 }}>{COPY.follow.label}</div>
      <div
        style={{
          fontFamily: font.text,
          fontWeight: 500,
          fontSize: 46,
          lineHeight: 1.3,
          letterSpacing: "-0.01em",
          color: faded > 0 ? `rgba(250,250,250,${1 - 0.7 * faded})` : color.ink,
          textDecoration: faded > 0.5 ? "line-through" : "none",
          textDecorationThickness: 2,
        }}
      >
        {COPY.follow.text}
      </div>
    </Panel>
  );
}

export function Follow() {
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      <CitingHead />
      <Arrow at={s(0.8)} x={LEFT + 24} y={330} length={150} />
      <TargetPanel at={s(1.6)} top={500} />
      <Label at={s(3.2)} style={{ left: LEFT, top: 900, color: color.ink3 }}>{COPY.follow.since}</Label>
    </AbsoluteFill>
  );
}
