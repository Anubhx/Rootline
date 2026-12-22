import { AbsoluteFill, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { type Box, type Scene, scenes } from "./scenes";
import { font, theme } from "./theme";

export const FPS = 30;
const OVERLAP = 9;
const INTRO = 2.3;
const OUTRO = 3.2;
const frames = (s: number) => Math.round(s * FPS);
export const totalFrames = frames(INTRO) + scenes.reduce((n, s) => n + frames(s.seconds), 0) + frames(OUTRO);

// The browser window inside the 1920x1080 frame; screenshots are 1280x800.
const WIN = { w: 1440, h: 900, left: 240, top: 36 };
const K = WIN.w / 1280;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

const useSpring = (delay: number, config: Parameters<typeof spring>[0]["config"] = theme.spring.snappy, durationInFrames?: number) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config, durationInFrames });
};

const Words = ({ text, delay, size, color = theme.colors.text, weight = 600 }: { text: string; delay: number; size: number; color?: string; weight?: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <div style={{ display: "flex", justifyContent: "center", gap: size * 0.27, fontSize: size, fontWeight: weight, color, letterSpacing: "-0.02em", whiteSpace: "nowrap" }}>
      {text.split(" ").map((word, i) => {
        const p = spring({ frame: frame - delay - i * 2, fps, config: theme.spring.snappy });
        return (
          <span key={i} style={{ display: "inline-block", opacity: p, transform: `translateY(${interpolate(p, [0, 1], [size * 0.5, 0])}px)` }}>
            {word}
          </span>
        );
      })}
    </div>
  );
};

const Cursor = ({ x, y, press }: { x: number; y: number; press: number }) => (
  <svg width="34" height="40" viewBox="0 0 17 20" style={{ position: "absolute", left: x - 4, top: y - 2, transform: `scale(${1 - press * 0.16})`, filter: "drop-shadow(0 3px 5px rgba(15,23,42,0.35))" }}>
    <path d="M2 1 L2 16 L6 12.5 L8.6 18.5 L11.4 17.3 L8.8 11.5 L14 11.2 Z" fill="#0F172A" stroke="#FFFFFF" strokeWidth="1.3" strokeLinejoin="round" />
  </svg>
);

const Shot = ({ scene, gif, duration }: { scene: Scene; gif: boolean; duration: number }) => {
  const frame = useCurrentFrame();
  const move = useSpring(8, theme.spring.camera, Math.round(FPS * (gif ? 0.6 : 1.3)));
  const inP = interpolate(frame, [0, OVERLAP], [0, 1], { ...clamp, easing: theme.ease.out });
  const drift = gif ? 0 : interpolate(frame, [0, duration], [0, 0.018], clamp);

  const { from, to } = scene;
  const z = from.z + (to.z - from.z) * move + drift;
  const mix = (a: number, b: number) => a + (b - a) * move;
  const tx = Math.min(0, Math.max(WIN.w - WIN.w * z, WIN.w / 2 - mix(from.x, to.x) * K * z));
  const ty = Math.min(0, Math.max(WIN.h - WIN.h * z, WIN.h / 2 - mix(from.y, to.y) * K * z));
  const place = (b: Box) => ({ left: tx + b.x * K * z, top: ty + b.y * K * z, width: b.w * K * z, height: b.h * K * z });

  const spot = useSpring(frames(1.15));
  const click = scene.click ? place(scene.click) : null;
  const clickAt = duration - frames(0.55);
  const travel = interpolate(frame, [clickAt - frames(1.1), clickAt - 3], [0, 1], { ...clamp, easing: theme.ease.inOut });
  const press = interpolate(frame, [clickAt - 3, clickAt, clickAt + 6], [0, 1, 0], clamp);
  const ripple = interpolate(frame, [clickAt, clickAt + 14], [0, 1], { ...clamp, easing: theme.ease.out });

  return (
    <AbsoluteFill style={{ opacity: inP, transform: `scale(${interpolate(inP, [0, 1], [0.985, 1])})` }}>
      <Img src={staticFile(`shots/${scene.shot}.png`)} style={{ position: "absolute", left: 0, top: 0, width: WIN.w, height: WIN.h, transformOrigin: "0 0", transform: `translate(${tx}px, ${ty}px) scale(${z})` }} />
      {scene.spot && spot > 0.01 && (
        <div style={{ position: "absolute", ...place(scene.spot), borderRadius: 8 * z, opacity: spot, outline: `3px solid ${theme.colors.primary}`, outlineOffset: interpolate(spot, [0, 1], [18, 4]), boxShadow: `0 0 0 3000px ${theme.colors.scrim}` }} />
      )}
      {click && (
        <>
          {ripple > 0 && ripple < 1 && (
            <div style={{ position: "absolute", left: click.left + click.width / 2 - 50, top: click.top + click.height / 2 - 50, width: 100, height: 100, borderRadius: 100, border: `4px solid ${theme.colors.primary}`, opacity: 1 - ripple, transform: `scale(${0.2 + ripple})` }} />
          )}
          {travel > 0 && <Cursor x={interpolate(travel, [0, 1], [WIN.w * 0.62, click.left + click.width / 2])} y={interpolate(travel, [0, 1], [WIN.h * 0.82, click.top + click.height / 2])} press={press} />}
        </>
      )}
    </AbsoluteFill>
  );
};

const Caption = ({ text, duration }: { text: string; duration: number }) => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [duration - 7, duration], [0, 1], { ...clamp, easing: theme.ease.in });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: WIN.top + WIN.h + 38, opacity: 1 - out, transform: `translateY(${-out * 18}px)` }}>
      <Words text={text} delay={4} size={42} />
    </div>
  );
};

const Tour = ({ gif }: { gif: boolean }) => {
  const frame = useCurrentFrame();
  const rise = useSpring(0, theme.spring.camera, 22);
  let start = 0;
  const timed = scenes.map((scene) => {
    const from = start;
    const duration = frames(scene.seconds);
    start += duration;
    return { scene, from, duration };
  });
  const out = interpolate(frame, [start - 10, start], [0, 1], { ...clamp, easing: theme.ease.in });
  return (
    <AbsoluteFill style={{ opacity: 1 - out }}>
      <div style={{ position: "absolute", left: WIN.left, top: WIN.top, width: WIN.w, height: WIN.h, overflow: "hidden", borderRadius: 14, background: theme.colors.window, border: `1px solid ${theme.colors.edge}`, boxShadow: "0 30px 60px -28px rgba(0,0,0,0.7)", opacity: rise, transform: `translateY(${(1 - rise) * 60}px) scale(${0.96 + rise * 0.04})` }}>
        {timed.map(({ scene, from, duration }) => (
          <Sequence key={scene.shot} from={from} durationInFrames={duration + OVERLAP} layout="none">
            <Shot scene={scene} gif={gif} duration={duration} />
          </Sequence>
        ))}
      </div>
      {timed.map(({ scene, from, duration }) => (
        <Sequence key={scene.shot} from={from} durationInFrames={duration} layout="none">
          <Caption text={scene.caption} duration={duration} />
        </Sequence>
      ))}
      <div style={{ position: "absolute", left: 0, bottom: 0, height: 5, width: `${(frame / start) * 100}%`, background: theme.colors.primary }} />
    </AbsoluteFill>
  );
};

/** The product mark: a root line that draws itself, then one branch. */
const Mark = ({ size }: { size: number }) => {
  const trunk = useSpring(2, theme.spring.camera, 18);
  const branch = useSpring(12, theme.spring.camera, 18);
  const dots = useSpring(22);
  const line = { stroke: theme.colors.primaryOnDark, strokeWidth: 1.75, strokeLinecap: "round" as const, pathLength: 1, strokeDasharray: 1 };
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" fill="none">
      <path d="M10 17.5v-15" {...line} strokeDashoffset={1 - trunk} />
      <path d="M10 11.5c0-3 2.5-4.5 6-4.5" {...line} strokeDashoffset={1 - branch} />
      <circle cx="10" cy="2.5" r={1.75 * dots} fill={theme.colors.primaryOnDark} />
      <circle cx="16.25" cy="7" r={1.75 * dots} fill={theme.colors.primaryOnDark} />
    </svg>
  );
};

const Card = ({ lines, duration }: { lines: { text: string; size: number; dim?: boolean }[]; duration: number }) => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [duration - 9, duration], [0, 1], { ...clamp, easing: theme.ease.in });
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 30, opacity: 1 - out, transform: `translateY(${-out * 40}px)` }}>
      <Mark size={170} />
      {lines.map((l, i) => (
        <Words key={l.text} text={l.text} delay={10 + i * 8} size={l.size} weight={l.dim ? 400 : 700} color={l.dim ? theme.colors.dim : theme.colors.text} />
      ))}
    </AbsoluteFill>
  );
};

const noise = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='2'/%3E%3C/filter%3E%3Crect width='240' height='240' filter='url(%23n)'/%3E%3C/svg%3E")`;

export const Demo = ({ gif }: { gif: boolean }) => {
  const tour = totalFrames - frames(INTRO) - frames(OUTRO);
  return (
    <AbsoluteFill style={{ background: theme.colors.stage, fontFamily: font }}>
      {!gif && <AbsoluteFill style={{ background: `radial-gradient(ellipse at 50% 35%, ${theme.colors.stageLift}, ${theme.colors.stage} 70%)` }} />}
      <Sequence durationInFrames={frames(INTRO)}>
        <Card duration={frames(INTRO)} lines={[{ text: "Rootline", size: 120 }, { text: "Incident investigation that shows its working", size: 44, dim: true }]} />
      </Sequence>
      <Sequence from={frames(INTRO)} durationInFrames={tour}>
        <Tour gif={gif} />
      </Sequence>
      <Sequence from={frames(INTRO) + tour}>
        <Card duration={frames(OUTRO) + 30} lines={[{ text: "Every conclusion traces to a record", size: 72 }, { text: "rootline-byanubhav.vercel.app", size: 44, dim: true }, { text: "Recorded runs on synthetic data", size: 30, dim: true }]} />
      </Sequence>
      {!gif && <AbsoluteFill style={{ backgroundImage: noise, opacity: 0.035, mixBlendMode: "overlay", pointerEvents: "none" }} />}
    </AbsoluteFill>
  );
};
