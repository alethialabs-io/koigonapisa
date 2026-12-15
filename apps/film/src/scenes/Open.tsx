// Beat 1: the site's question, alone on black.
import { AbsoluteFill } from "remotion";
import { COPY } from "../film";
import { color, s } from "../theme";
import { Card } from "../ui";

export function Open() {
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg, alignItems: "center", justifyContent: "center" }}>
      <Card lines={[COPY.open.title]} at={s(0.4)} size={124} style={{ position: "relative", textAlign: "center" }} />
    </AbsoluteFill>
  );
}
