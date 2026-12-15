// Beat 4: the Държавен вестник issue that repealed the target, with its own words; the target
// is struck through and stamped with the day it ended.
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { COPY } from "../film";
import { color, font, progress, s } from "../theme";
import { Label, LEFT, Panel } from "../ui";
import { TargetPanel } from "./Follow";

const STRIKE = s(4.2);

export function Gazette() {
  const frame = useCurrentFrame();
  const g = COPY.gazette;
  const faded = progress(frame, STRIKE, STRIKE + s(0.8));
  const stamp = progress(frame, STRIKE + s(0.4), STRIKE + s(0.8));
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      <TargetPanel at={0} top={110} faded={faded} />
      <div
        style={{
          position: "absolute",
          right: LEFT + 48,
          top: 140,
          fontFamily: font.mono,
          fontSize: 24,
          color: color.ink,
          border: `1px dashed ${color.ink2}`,
          padding: "6px 16px",
          opacity: stamp,
          transform: `scale(${1.15 - 0.15 * stamp})`,
        }}
      >
        {g.stamp}
      </div>
      <Panel at={s(0.9)} style={{ left: LEFT, top: 540, width: 1620, padding: "40px 48px", borderColor: color.ink3 }}>
        <div style={{ fontFamily: font.mono, fontSize: 24, color: color.ink2, display: "flex", justifyContent: "space-between" }}>
          <span>{g.label}</span>
          <span>{g.date}</span>
        </div>
        <div style={{ fontFamily: font.text, fontWeight: 600, fontSize: 72, letterSpacing: "-0.03em", color: color.ink, marginTop: 18 }}>{g.issue}</div>
        <div style={{ fontFamily: font.text, fontWeight: 500, fontSize: 52, letterSpacing: "-0.015em", color: color.ink, marginTop: 26, opacity: progress(frame, s(2.2), s(3.0)) }}>{g.quote}</div>
      </Panel>
      <Label at={s(3.0)} style={{ left: LEFT, top: 950, color: color.ink3 }}>{g.by}</Label>
    </AbsoluteFill>
  );
}
