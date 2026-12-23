// Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek · MIT
import React from 'react';
import {
  AbsoluteFill,
  Audio,
  interpolate,
  OffthreadVideo,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {FollowCta, FollowCtaProps} from './FollowCta';
import {CAPS, SCRIPT, useReelsFonts} from './fonts';

// ---------- Типы входных данных (reels.json) ----------
export type Shot = {
  src: string; // файл в public/
  from: number; // с какой секунды исходника брать
  duration: number; // сколько секунд на таймлайне
  kind: 'a' | 'b'; // a = говорящий план (голос), b = вставка
  punch?: number; // 1.2 = укрупнение на 20 %
  speed?: number; // 1.25 = быстрее
  muted?: boolean;
};
export type Caption = {
  text: string;
  start: number;
  end: number;
  style?: 'caps' | 'script'; // caps = основной, script = рукописный неон
  y?: number; // 0..1 от верха кадра
  byWord?: boolean; // пословное появление (по умолчанию да для caps)
  size?: number; // кегль, px
};
export type ReelsProps = {
  shots: Shot[];
  captions: Caption[];
  flashes: number[]; // секунды белых вспышек
  music?: {src: string; volume: number; duck: boolean};
  collage: {hookEnd: number; outroStart: number}; // где показывать стикеры
  accent: string; // цвет неона
  endCard: {brand: string; line: string; seconds: number};
  followCta?: FollowCtaProps & {start: number; y?: number}; // плашка подписки: секунда и высота центра 0..1
};

export const reelsSchemaDefaults: ReelsProps = {
  shots: [],
  captions: [],
  flashes: [],
  collage: {hookEnd: 3, outroStart: 18},
  accent: '#D7FF3A',
  endCard: {brand: 'brand', line: 'Download now for free', seconds: 3},
};

export const shotsSeconds = (p: ReelsProps) => p.shots.reduce((s, x) => s + x.duration, 0);
export const totalFrames = (p: ReelsProps) =>
  Math.max(1, Math.round((shotsSeconds(p) + p.endCard.seconds) * 30));

// ---------- Пословные титры ----------
const WordCaption: React.FC<{c: Caption; accent: string}> = ({c, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const words = c.text.split(' ');
  const dur = (c.end - c.start) * fps;
  const byWord = c.byWord ?? c.style !== 'script';
  const step = byWord ? (dur * 0.6) / words.length : 0;
  const script = c.style === 'script';
  return (
    <AbsoluteFill style={{top: `${(c.y ?? 0.68) * 100}%`, height: 'auto', alignItems: 'center'}}>
      <div
        style={{
          width: '88%',
          textAlign: 'center',
          fontFamily: script ? SCRIPT : CAPS,
          fontWeight: 400, // начертание уже в самом файле шрифта
          fontSize: c.size ?? (script ? 110 : 86),
          lineHeight: 1.05,
          textTransform: script ? 'none' : 'uppercase',
          color: script ? accent : 'white',
          textShadow: script
            ? `0 0 18px ${accent}, 0 0 4px ${accent}`
            : '0 0 14px rgba(255,255,255,0.55), 0 4px 0 rgba(0,0,0,0.6)',
          letterSpacing: script ? 0 : -1,
        }}
      >
        {words.map((w, i) => {
          const local = frame - i * step;
          const s = spring({frame: local, fps, config: {damping: 14, stiffness: 220}});
          if (local < 0) return null;
          return (
            <span key={i} style={{display: 'inline-block', marginRight: 18, transform: `scale(${0.6 + 0.4 * s})`, opacity: s}}>
              {w}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// ---------- Коллаж-стикеры (хук и финал) ----------
const Burst: React.FC<{color: string; size: number}> = ({color, size}) => (
  <svg width={size} height={size} viewBox="-50 -50 100 100">
    {Array.from({length: 12}).map((_, i) => (
      <rect key={i} x={-4} y={-48} width={8} height={30} fill={color} transform={`rotate(${i * 30})`} />
    ))}
  </svg>
);
const Grid: React.FC<{color: string; w: number; h: number}> = ({color, w, h}) => (
  <svg width={w} height={h}>
    <rect width={w} height={h} fill={color} />
    {Array.from({length: 8}).map((_, i) => (
      <line key={'v' + i} x1={(i * w) / 8} y1={0} x2={(i * w) / 8} y2={h} stroke="rgba(255,255,255,0.35)" strokeWidth={2} />
    ))}
    {Array.from({length: 10}).map((_, i) => (
      <line key={'h' + i} x1={0} y1={(i * h) / 10} x2={w} y2={(i * h) / 10} stroke="rgba(255,255,255,0.35)" strokeWidth={2} />
    ))}
  </svg>
);
const Collage: React.FC<{accent: string}> = ({accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = spring({frame, fps, config: {damping: 10}});
  const wiggle = Math.sin(frame / 4) * 4;
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div style={{position: 'absolute', right: -40, top: 60, transform: `scale(${pop})`, opacity: 0.9}}>
        <Grid color="#E2338A" w={420} h={520} />
      </div>
      <div style={{position: 'absolute', left: -30, top: 20, transform: `scale(${pop}) rotate(${wiggle}deg)`}}>
        <Burst color={accent} size={260} />
      </div>
      <div style={{position: 'absolute', left: 30, top: 820, transform: `scale(${pop}) rotate(${-wiggle * 2}deg)`}}>
        <Burst color="#FF6FB5" size={200} />
      </div>
    </AbsoluteFill>
  );
};

// ---------- Вспышка ----------
const Flash: React.FC = () => {
  const frame = useCurrentFrame();
  const o = interpolate(frame, [0, 2, 9], [0, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return <AbsoluteFill style={{backgroundColor: 'white', opacity: o}} />;
};

// ---------- Пэкшот с кольцом-логотипом ----------
const EndCard: React.FC<{brand: string; line: string; accent: string}> = ({brand, line, accent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const wipe = interpolate(frame, [0, 12], [0, 1], {extrapolateRight: 'clamp'});
  const ring = interpolate(frame, [6, 30], [565, 60], {extrapolateRight: 'clamp'});
  const txt = spring({frame: frame - 12, fps, config: {damping: 14}});
  return (
    <AbsoluteFill style={{backgroundColor: '#15111C', alignItems: 'center', justifyContent: 'center', clipPath: `circle(${wipe * 120}% at 50% 50%)`}}>
      <svg width={220} height={220} viewBox="0 0 200 200" style={{transform: `rotate(${frame * 3}deg)`}}>
        <circle cx={100} cy={100} r={90} fill="none" stroke="#C12BF5" strokeWidth={22} strokeLinecap="round" strokeDasharray={565} strokeDashoffset={ring} />
      </svg>
      <div style={{marginTop: 40, fontFamily: CAPS, fontSize: 96, color: 'white', opacity: txt, transform: `translateY(${(1 - txt) * 40}px)`}}>{brand}</div>
      <div style={{marginTop: 20, fontFamily: CAPS, fontSize: 44, color: accent, opacity: txt}}>{line}</div>
    </AbsoluteFill>
  );
};

// ---------- Основная композиция ----------
export const Reels: React.FC<ReelsProps> = (p) => {
  useReelsFonts();
  const {fps} = useVideoConfig();
  const f = (s: number) => Math.round(s * fps);

  // где на таймлайне идут говорящие планы — под ними глушим музыку
  let acc = 0;
  const placed = p.shots.map((s) => {
    const start = acc;
    acc += s.duration;
    return {...s, start};
  });
  const aRanges = placed.filter((s) => s.kind === 'a' && !s.muted).map((s) => [f(s.start), f(s.start + s.duration)]);
  const inA = (fr: number) => aRanges.some(([a, b]) => fr >= a && fr < b);
  const showEnd = shotsSeconds(p);

  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      {placed.map((s, i) => (
        <Sequence key={i} from={f(s.start)} durationInFrames={f(s.duration)}>
          <AbsoluteFill style={{transform: `scale(${s.punch ?? 1})`}}>
            <OffthreadVideo
              src={staticFile(s.src)}
              startFrom={f(s.from)}
              playbackRate={s.speed ?? 1}
              muted={s.muted || s.kind === 'b'}
              style={{width: '100%', height: '100%', objectFit: 'cover'}}
            />
          </AbsoluteFill>
        </Sequence>
      ))}

      <Sequence from={0} durationInFrames={f(p.collage.hookEnd)}>
        <Collage accent={p.accent} />
      </Sequence>
      <Sequence from={f(p.collage.outroStart)} durationInFrames={f(Math.max(showEnd - p.collage.outroStart, 0.1))}>
        <Collage accent={p.accent} />
      </Sequence>

      {p.captions.map((c, i) => (
        <Sequence key={i} from={f(c.start)} durationInFrames={Math.max(1, f(c.end - c.start))}>
          <WordCaption c={c} accent={p.accent} />
        </Sequence>
      ))}

      {p.flashes.map((t, i) => (
        <Sequence key={i} from={Math.max(0, f(t) - 2)} durationInFrames={10}>
          <Flash />
        </Sequence>
      ))}

      <Sequence from={f(showEnd)}>
        <EndCard brand={p.endCard.brand} line={p.endCard.line} accent={p.accent} />
      </Sequence>

      {p.followCta && (
        <Sequence from={f(p.followCta.start)} durationInFrames={f(p.followCta.seconds ?? 5)}>
          <AbsoluteFill style={{top: `${(p.followCta.y ?? 0.16) * 100 - 12.5}%`, height: '25%'}}>
            <FollowCta {...p.followCta} />
          </AbsoluteFill>
        </Sequence>
      )}

      {p.music && (
        <Audio
          src={staticFile(p.music.src)}
          volume={(fr) => (p.music!.duck && inA(fr) ? p.music!.volume * 0.35 : p.music!.volume)}
        />
      )}
    </AbsoluteFill>
  );
};
