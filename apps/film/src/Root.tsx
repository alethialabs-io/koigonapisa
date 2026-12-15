// Compositions: `Film` is the home-page film; `Poster` is its poster frame (the dead end, settled).
// Beat lengths live in timeline.json, which scripts/facts.mjs also reads to time the captions.
import type { ComponentType, ReactNode } from "react";
import { AbsoluteFill, Composition, Sequence, useCurrentFrame } from "remotion";
import { CitingScene } from "./scenes/CitingScene";
import { Close } from "./scenes/Close";
import { DeadEnd } from "./scenes/DeadEnd";
import { Follow } from "./scenes/Follow";
import { Gazette } from "./scenes/Gazette";
import { Open } from "./scenes/Open";
import { Scale } from "./scenes/Scale";
import { color, FPS, HEIGHT, progress, s, WIDTH } from "./theme";
import timeline from "./timeline.json";

const SCENES: Record<string, ComponentType> = {
  open: Open,
  citing: CitingScene,
  follow: Follow,
  gazette: Gazette,
  deadEnd: DeadEnd,
  scale: Scale,
  close: Close,
};

const BEATS = timeline.beats.map((b) => ({ ...b, frames: s(b.seconds), scene: SCENES[b.id] }));
const FRAMES = BEATS.reduce((sum, b) => sum + b.frames, 0);
/** The poster: the dead-end beat once everything in it has landed. */
const POSTER_FRAME = s(6.5);

/** Fades a beat in and out (the last one holds), with a slow 1.5% push-in so nothing sits still. */
function Fade({ length, children, last }: { length: number; children: ReactNode; last: boolean }) {
  const frame = useCurrentFrame();
  const inn = progress(frame, 0, s(0.4));
  const out = last ? 0 : progress(frame, length - s(0.45), length);
  const push = 1 + 0.015 * (frame / length);
  return <AbsoluteFill style={{ opacity: inn * (1 - out), transform: `scale(${push})` }}>{children}</AbsoluteFill>;
}

/** The beats end to end, each in its own fading sequence. Silent: no voice, no music. */
function Film() {
  let from = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      {BEATS.map((b, i) => {
        const Scene = b.scene;
        const el = (
          <Sequence key={b.id} from={from} durationInFrames={b.frames} name={b.id}>
            <Fade length={b.frames} last={i === BEATS.length - 1}>
              <Scene />
            </Fade>
          </Sequence>
        );
        from += b.frames;
        return el;
      })}
    </AbsoluteFill>
  );
}

function Poster() {
  return (
    <AbsoluteFill style={{ backgroundColor: color.bg }}>
      <Sequence from={-POSTER_FRAME}>
        <DeadEnd />
      </Sequence>
    </AbsoluteFill>
  );
}

export function Root() {
  return (
    <>
      <Composition id="Film" component={Film} durationInFrames={FRAMES} fps={FPS} width={WIDTH} height={HEIGHT} />
      <Composition id="Poster" component={Poster} durationInFrames={1} fps={FPS} width={WIDTH} height={HEIGHT} />
    </>
  );
}
