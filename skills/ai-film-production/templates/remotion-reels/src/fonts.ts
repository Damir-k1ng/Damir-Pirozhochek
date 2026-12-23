// Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek · MIT
import React from 'react';
import {cancelRender, continueRender, delayRender, staticFile} from 'remotion';

// Шрифты лежат в assets/fonts скилла, `npm run fonts` копирует их в public/fonts.
export const CAPS = 'ReelsCaps, sans-serif';
export const SCRIPT = 'ReelsScript, cursive';

const files: [string, string][] = [
  ['ReelsCaps', 'fonts/MontserratExtraBold.ttf'],
  ['ReelsScript', 'fonts/Pacifico.ttf'],
];
let loading: Promise<unknown> | null = null;

export const useReelsFonts = () => {
  const [handle] = React.useState(() => delayRender('reels-fonts'));
  React.useEffect(() => {
    loading ??= Promise.all(
      files.map(([family, file]) =>
        new FontFace(family, `url(${staticFile(file)})`).load().then((f) => document.fonts.add(f)),
      ),
    );
    loading
      .then(() => continueRender(handle))
      .catch(() => cancelRender(new Error('Нет шрифтов в public/fonts. Запустите: npm run fonts')));
  }, [handle]);
};
