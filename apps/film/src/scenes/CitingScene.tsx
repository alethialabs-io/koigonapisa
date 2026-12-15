// Beat 2: the citing text, word by word; then the reference inside it is picked out.
import { AbsoluteFill } from "remotion";
import { CitingText } from "../Citing";
import { COPY } from "../film";
import { color, s } from "../theme";
import { Label, LEFT } from "../ui";

export function CitingScene() {
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      <Label at={s(0.2)} style={{ left: LEFT, top: 250 }}>{COPY.citing.label}</Label>
      <div style={{ position: "absolute", left: LEFT, top: 320 }}>
        <CitingText size={76} at={s(0.6)} markAt={s(4.2)} width={1560} />
      </div>
      <Label at={s(2.8)} style={{ left: LEFT, top: 760, color: color.ink3 }}>{COPY.citing.since}</Label>
    </AbsoluteFill>
  );
}
