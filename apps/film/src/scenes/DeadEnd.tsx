// Beat 5: back to the citing text. The reference now ends in a bar over an empty frame where the
// target was; the verdict, that the citing text is still in force, and that it is machine-checked.
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Arrow } from "../Citing";
import { COPY } from "../film";
import { color, font, progress, s } from "../theme";
import { Card, Label, LEFT } from "../ui";
import { CitingHead } from "./Follow";

export function DeadEnd() {
  const frame = useCurrentFrame();
  const d = COPY.deadEnd;
  const empty = progress(frame, s(1.2), s(1.8));
  const check = progress(frame, s(5.0), s(5.6));
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      <CitingHead />
      <Arrow at={s(0.4)} x={LEFT + 24} y={330} length={110} stop />
      <div style={{ position: "absolute", left: LEFT, top: 470, width: 1620, height: 150, border: `1px dashed ${color.ink3}`, opacity: empty, display: "flex", alignItems: "center", padding: "0 48px", boxSizing: "border-box", fontFamily: font.mono, fontSize: 26, color: color.ink3 }}>
        {d.path}
      </div>
      <Card lines={[d.title, d.kind]} at={s(2.0)} size={84} quietFrom={1} style={{ left: LEFT, top: 670 }} />
      <Label at={s(3.8)} style={{ left: LEFT, top: 900 }}>{d.still}</Label>
      <div style={{ position: "absolute", right: LEFT, top: 893, display: "flex", alignItems: "center", gap: 14, opacity: check }}>
        <svg width={38} height={38} viewBox="0 0 44 44">
          <circle cx={22} cy={22} r={20} fill="none" stroke={color.ink} strokeWidth={2} strokeDasharray={126} strokeDashoffset={126 * (1 - check)} />
          <path d="M13 23 l6 6 l12 -13" fill="none" stroke={color.ink} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <span style={{ fontFamily: font.mono, fontSize: 24, color: color.ink }}>{d.proof}</span>
      </div>
    </AbsoluteFill>
  );
}
