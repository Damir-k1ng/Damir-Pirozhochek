// Шрифты титров лежат рядом с программой, поэтому работают без интернета.
const LATIN = "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD";
const CYRILLIC = "U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116";
const FILES = [
  ["PZ Thin", "montserrat", 200],
  ["PZ Sans", "montserrat", 600],
  ["PZ Heavy", "rubik", 900],
  ["PZ Round", "comfortaa", 700],
  ["PZ Script", "marck-script", 400],
  ["PZ Wide", "unbounded", 800],
  ["PZ Caps", "alegreya-sc", 400],
  ["PZ Serif", "playfair-display", 500],
];

let loading;
export function ensureCinemaFonts() {
  if (typeof document === "undefined" || !globalThis.FontFace) return Promise.resolve();
  loading ??= Promise.all(FILES.flatMap(([family, file, weight]) => (
    [["latin", LATIN], ["cyrillic", CYRILLIC]].map(async ([subset, unicodeRange]) => {
      const url = `/assets/pirozhochek/fonts/${file}-${subset}-${weight}-normal.woff2`;
      const face = new FontFace(family, `url("${url}")`, { unicodeRange });
      document.fonts.add(await face.load());
    })
  ))).catch((error) => {
    loading = undefined;
    console.warn("Шрифты титров не загрузились", error);
  });
  return loading;
}
