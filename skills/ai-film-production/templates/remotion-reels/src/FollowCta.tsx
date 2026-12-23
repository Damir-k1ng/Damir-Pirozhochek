// Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek · MIT
import React from 'react';
import {
  AbsoluteFill,
  Img,
  continueRender,
  delayRender,
  interpolate,
  interpolateColors,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

// ---------- Плашка «Подписаться» -> «Вы подписаны» с никнеймом пользователя ----------
// Ширина плашки подстраивается под длину никнейма, кегль уменьшается для длинных ников.
// Логотип соцсети не рисуем (это товарный знак): вместо него аватар в градиентном кольце.

export type FollowCtaProps = {
  username: string; // без @ или с @, например "damir.k1ng"
  name?: string; // вторая строка, например "Damir Kabdulla" или "Instagram"
  avatar?: string; // картинка в public/, иначе круг с первой буквой
  followText?: string;
  followingText?: string;
  accent?: string; // цвет кнопки до клика
  seconds?: number; // сколько живёт плашка
  clickAt?: number; // секунда клика
  scale?: number; // общий масштаб (1 = ширина до ~1000 px)
  font?: string; // файл шрифта в public/, по умолчанию fonts/MontserratExtraBold.ttf
};

export const followCtaDefaults: Required<Omit<FollowCtaProps, 'avatar' | 'name'>> & {name: string} = {
  username: 'your.nickname',
  name: 'Instagram',
  followText: 'Подписаться',
  followingText: 'Вы подписаны',
  accent: '#0095F6',
  seconds: 5,
  clickAt: 1.8,
  scale: 1,
  font: 'fonts/MontserratExtraBold.ttf',
};

const FAMILY = 'CtaFont';
let fontPromise: Promise<void> | null = null;
const useCtaFont = (file: string) => {
  const [handle] = React.useState(() => delayRender('cta-font'));
  React.useEffect(() => {
    if (!fontPromise) {
      const ff = new FontFace(FAMILY, `url(${staticFile(file)})`);
      fontPromise = ff
        .load()
        .then((f) => {
          document.fonts.add(f);
        })
        .catch(() => undefined); // нет файла: останется системный шрифт
    }
    fontPromise.then(() => continueRender(handle));
  }, [file, handle]);
};

const Cursor: React.FC<{size: number}> = ({size}) => (
  <svg width={size} height={size * 1.25} viewBox="0 0 24 30">
    <path
      d="M3 2 L3 23 L8.5 18 L12.5 27 L16 25.5 L12 16.8 L19.5 16.8 Z"
      fill="white"
      stroke="#111"
      strokeWidth="1.6"
      strokeLinejoin="round"
    />
  </svg>
);

export const FollowCta: React.FC<FollowCtaProps> = (props) => {
  const p = {...followCtaDefaults, ...props};
  useCtaFont(p.font);
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const user = '@' + p.username.replace(/^@+/, '').trim();
  const click = Math.round(p.clickAt * fps);
  const end = Math.round(p.seconds * fps);

  // кегль ника: 64 px до 14 символов, дальше плавно меньше, но не меньше 36
  const nickSize = Math.max(36, Math.min(64, Math.round(900 / Math.max(user.length, 14))));
  const s = p.scale;

  // появление и уход
  const pop = spring({frame, fps, config: {damping: 13, stiffness: 160}});
  const out = interpolate(frame, [end - 10, end], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const plateScale = (0.6 + 0.4 * pop) * (1 - 0.15 * out);
  const opacity = Math.min(1, pop * 1.5) * (1 - out);

  // курсор: прилетает к кнопке, жмёт, уезжает
  const fly = spring({frame: frame - (click - 22), fps, config: {damping: 16, stiffness: 90}});
  const press = interpolate(frame, [click - 3, click, click + 4], [1, 0.82, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const leave = interpolate(frame, [click + 12, click + 26], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const cx = interpolate(fly, [0, 1], [380, 0]) + leave * 260;
  const cy = interpolate(fly, [0, 1], [260, 0]) + leave * 200;
  const cursorOpacity = interpolate(frame, [click - 22, click - 14], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  }) * (1 - leave);

  // кнопка: цвет и текст меняются в момент клика
  const done = frame >= click;
  const t = interpolate(frame, [click, click + 6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const btnBg = interpolateColors(t, [0, 1], [p.accent, '#E4E6EB']);
  const btnFg = interpolateColors(t, [0, 1], ['#FFFFFF', '#1C1E21']);
  const bump = done ? 1 + 0.08 * Math.sin(Math.min(1, (frame - click) / 8) * Math.PI) : 1;

  const ring = 'conic-gradient(from 200deg, #FEDA75, #FA7E1E, #D62976, #962FBF, #4F5BD5, #FEDA75)';

  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', fontFamily: `${FAMILY}, sans-serif`}}>
      <div
        style={{
          transform: `scale(${plateScale * s})`,
          opacity,
          display: 'flex',
          alignItems: 'center',
          gap: 32,
          padding: '28px 36px 28px 28px',
          background: 'rgba(255,255,255,0.97)',
          borderRadius: 40,
          boxShadow: '0 18px 50px rgba(0,0,0,0.28)',
          maxWidth: 1000,
          whiteSpace: 'nowrap',
        }}
      >
        <div style={{width: 132, height: 132, borderRadius: '50%', background: ring, padding: 7, flexShrink: 0}}>
          <div
            style={{
              width: '100%',
              height: '100%',
              borderRadius: '50%',
              border: '6px solid white',
              overflow: 'hidden',
              background: '#DDE1E7',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: 58,
              color: '#5B6270',
            }}
          >
            {p.avatar ? (
              <Img src={staticFile(p.avatar)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
            ) : (
              user.charAt(1).toUpperCase()
            )}
          </div>
        </div>

        <div style={{display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0}}>
          <div style={{fontSize: nickSize, color: '#111', lineHeight: 1.05}}>{user}</div>
          <div style={{display: 'flex', alignItems: 'center', gap: 20}}>
            <div style={{position: 'relative'}}>
              <div
                style={{
                  background: btnBg,
                  color: btnFg,
                  fontSize: 38,
                  padding: '14px 34px',
                  borderRadius: 18,
                  transform: `scale(${press * bump})`,
                }}
              >
                {done ? p.followingText : p.followText}
              </div>
              <div
                style={{
                  position: 'absolute',
                  left: '62%',
                  top: '55%',
                  opacity: cursorOpacity,
                  transform: `translate(${cx}px, ${cy}px) scale(${press})`,
                  transformOrigin: 'top left',
                }}
              >
                <Cursor size={70} />
              </div>
            </div>
            {p.name ? <div style={{fontSize: 30, color: '#8A8D91'}}>{p.name}</div> : null}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
