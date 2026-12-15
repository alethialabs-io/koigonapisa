// Beat 7: the call and the site's address.
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { COPY } from "../film";
import { color, font, progress, s } from "../theme";
import { Card } from "../ui";

export function Close() {
  const frame = useCurrentFrame();
  const url = progress(frame, s(1.4), s(2.3));
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg, alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 40 }}>
      <Card lines={[COPY.close.cta]} at={s(0.3)} size={64} style={{ position: "relative", textAlign: "center", color: color.ink2 }} />
      <div
        style={{
          fontFamily: font.latin,
          fontWeight: 600,
          fontSize: 140,
          letterSpacing: "-0.035em",
          color: color.ink,
          opacity: url,
          filter: `blur(${(1 - url) * 10}px)`,
          transform: `scale(${0.97 + 0.03 * url})`,
        }}
      >
        {COPY.close.address}
      </div>
      <div style={{ width: 760 * url, height: 1, background: color.ink3 }} />
    </AbsoluteFill>
  );
}
