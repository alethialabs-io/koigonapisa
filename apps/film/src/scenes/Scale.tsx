// Beat 6: the scale, from index.json at render time: the site's headline count of dead references,
// and every act checked, one cell each, filled where it has any.
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { COPY, FILM } from "../film";
import { color, font, progress, s } from "../theme";
import { Count, Label, LEFT } from "../ui";

const COLS = 5;
const CELL_W = 136;
const CELL_H = 64;
const GAP = 10;

export function Scale() {
  const frame = useCurrentFrame();
  const c = COPY.scale;
  const head = progress(frame, s(0.3), s(0.9));
  const sub = progress(frame, s(1.8), s(2.4));
  const gridLeft = 1920 - LEFT - COLS * CELL_W - (COLS - 1) * GAP;
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      <div style={{ position: "absolute", left: LEFT, top: 230, opacity: head }}>
        <div style={{ fontFamily: font.text, fontWeight: 600, fontSize: 260, lineHeight: 1, letterSpacing: "-0.05em", color: color.ink }}>
          <Count to={FILM.numbers.dead} from={s(0.3)} until={s(2.0)} />
        </div>
        <div style={{ fontFamily: font.text, fontWeight: 600, fontSize: 72, letterSpacing: "-0.03em", color: color.ink, marginTop: 10 }}>{c.figureLabel}</div>
        <div style={{ fontFamily: font.text, fontWeight: 600, fontSize: 72, letterSpacing: "-0.03em", color: color.ink3, opacity: sub }}>{c.acts}</div>
      </div>
      {FILM.acts.map((a, i) => {
        const at = s(1.0) + i * 2;
        const p = progress(frame, at, at + s(0.4));
        const lit = progress(frame, s(2.6) + i, s(2.9) + i);
        const dead = a.dead > 0;
        return (
          <div
            key={a.short}
            style={{
              position: "absolute",
              left: gridLeft + (i % COLS) * (CELL_W + GAP),
              top: 200 + Math.floor(i / COLS) * (CELL_H + GAP),
              width: CELL_W,
              height: CELL_H,
              boxSizing: "border-box",
              border: `1px solid ${dead && lit > 0.5 ? color.ink : color.line}`,
              background: dead ? `rgba(250,250,250,${lit})` : "transparent",
              color: dead && lit > 0.5 ? color.bg : color.ink3,
              fontFamily: font.mono,
              fontSize: 19,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              opacity: p,
            }}
          >
            {a.short}
          </div>
        );
      })}
      <Label at={s(3.4)} style={{ left: LEFT, top: 900 }}>{c.checked}</Label>
    </AbsoluteFill>
  );
}
