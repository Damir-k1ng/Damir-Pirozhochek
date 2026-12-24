// Эффекты, измеренные покадрово по двум роликам-образцам (30 кадров в секунду).
// Каждый эффект зависит только от времени внутри клипа: предпросмотр и экспорт совпадают.
export const TITLE_EFFECT = "pz-title";
export const CINEMA_EFFECT_IDS = Object.freeze([
  TITLE_EFFECT, "pz-zoom-punch", "pz-light-burst", "pz-strobe", "pz-lens", "pz-iris",
]);
export const TITLE_STYLES = Object.freeze(["cover", "flip", "type", "tag", "cinema"]);
export const TITLE_FIELDS = Object.freeze(["titleTop", "titleMain", "titleNote"]);
export const CINEMA_EFFECT_DEFAULTS = {
  [TITLE_EFFECT]: { color: "#daf5ec", intensity: 1, titleStyle: "cinema", titleTop: "", titleMain: "CINEMATIC", titleNote: "Story" },
  "pz-zoom-punch": { color: "#ffffff", intensity: 0.8 },
  "pz-light-burst": { color: "#daf5ec", intensity: 1 },
  "pz-strobe": { color: "#daf5ec", intensity: 0.9 },
  "pz-lens": { color: "#1c2322", intensity: 1 },
  "pz-iris": { color: "#17121d", intensity: 1 },
};
export const CINEMA_EFFECT_DURATIONS = {
  [TITLE_EFFECT]: 3, "pz-zoom-punch": 0.2, "pz-light-burst": 0.23, "pz-strobe": 0.2, "pz-lens": 0.6, "pz-iris": 0.6,
};

const clamp = (n) => Math.max(0, Math.min(1, n));
const ease = (n) => { const p = clamp(n); return p * p * (3 - 2 * p); };
const TAU = Math.PI * 2;

export function normalizeTitleFields(clip) {
  if (clip.effect !== TITLE_EFFECT) return {};
  return {
    titleStyle: TITLE_STYLES.includes(clip.titleStyle) ? clip.titleStyle : "cinema",
    ...Object.fromEntries(TITLE_FIELDS.map((key) => [key, String(clip[key] ?? "").slice(0, 120)])),
  };
}

function write(ctx, frame, text, { family, size, x = 0.5, y, color, alpha = 1, max = 0.84, skew = 0 }) {
  if (!text || alpha <= 0) return;
  const { width: w, height: h } = frame;
  // Кегль считаем от вертикального кадра, чтобы титр не распирал горизонтальный.
  const unit = Math.min(h, w * 16 / 9);
  ctx.save();
  ctx.textAlign = "center";
  ctx.textBaseline = "alphabetic";
  let px = unit * size;
  ctx.font = `${px}px "${family}", sans-serif`;
  const measured = ctx.measureText(text).width;
  if (measured > w * max) {
    px *= w * max / measured;
    ctx.font = `${px}px "${family}", sans-serif`;
  }
  ctx.translate(w * x, h / 2 + (y - 0.5) * unit);
  if (skew) ctx.transform(1, 0, skew, 1, 0, 0);
  ctx.globalAlpha = alpha;
  ctx.fillStyle = color;
  ctx.fillText(text, 0, 0);
  ctx.restore();
}

// Буквы появляются по одной, строка при этом не прыгает: место занято сразу.
function typeLine(ctx, frame, text, progress, options) {
  const letters = Array.from(text);
  if (!letters.length || progress <= 0) return;
  const { width: w, height: h } = frame;
  const unit = Math.min(h, w * 16 / 9);
  ctx.save();
  let px = unit * options.size;
  const setFont = () => { ctx.font = `${px}px "${options.family}", sans-serif`; };
  setFont();
  const natural = ctx.measureText(text).width;
  if (natural > w * 0.84) { px *= w * 0.84 / natural; setFont(); }
  const total = ctx.measureText(text).width;
  ctx.textAlign = "left";
  ctx.fillStyle = options.color;
  letters.forEach((letter, index) => {
    const alpha = clamp(progress * letters.length - index);
    if (!alpha) return;
    ctx.globalAlpha = alpha * (options.alpha ?? 1);
    const before = ctx.measureText(letters.slice(0, index).join("")).width;
    ctx.fillText(letter, (w - total) / 2 + before, h / 2 + (options.y - 0.5) * unit);
  });
  ctx.restore();
}

function drawTitle(ctx, canvas, clip, localTime) {
  const frame = { width: canvas.width, height: canvas.height };
  const p = clamp(localTime / clip.duration);
  const { titleTop: top, titleMain: main, titleNote: note, color } = clip;
  const alpha = clip.intensity;
  const line = (text, options) => write(ctx, frame, text, { color, alpha, ...options });
  if (clip.titleStyle === "cover") {
    line(top.toUpperCase(), { family: "PZ Thin", size: 0.077, y: 0.442 });
    line(main.toLowerCase(), { family: "PZ Script", size: 0.15, y: 0.517 });
    line(note.toUpperCase(), { family: "PZ Sans", size: 0.034, y: 0.557 });
  } else if (clip.titleStyle === "flip") {
    // Смена шрифтов в образце: кадры 13, 15, 17 и 21 из 36.
    const frameIndex = p * 36;
    line(top.toUpperCase(), { family: "PZ Thin", size: 0.077, y: 0.442 });
    if (frameIndex < 13) line(main.toUpperCase(), { family: "PZ Heavy", size: 0.118, y: 0.541 });
    else if (frameIndex < 15) line(main.toUpperCase(), { family: "PZ Heavy", size: 0.118, y: 0.541, skew: -0.24 });
    else if (frameIndex < 17) line(main.toLowerCase(), { family: "PZ Round", size: 0.135, y: 0.538 });
    else if (frameIndex < 21) line(main.toLowerCase(), { family: "PZ Script", size: 0.15, y: 0.517 });
    else line(main.toUpperCase(), { family: "PZ Heavy", size: 0.099, y: 0.527 });
    line(note.toUpperCase(), { family: "PZ Sans", size: 0.034, y: 0.578 });
  } else if (clip.titleStyle === "type") {
    typeLine(ctx, frame, main.toUpperCase(), p / 0.56, { family: "PZ Sans", size: 0.1, y: 0.489, color, alpha });
    typeLine(ctx, frame, note.toUpperCase(), (p - 0.56) / 0.28, { family: "PZ Thin", size: 0.071, y: 0.558, color, alpha });
  } else if (clip.titleStyle === "tag") {
    line(main, { family: "PZ Serif", size: 0.0225, y: 0.495 });
    line(note && `-${note}-`, { family: "PZ Serif", size: 0.0225, y: 0.5175 });
  } else {
    // Последние 17% титр размывается по горизонтали и гаснет.
    const out = clamp((p - 0.83) / 0.17);
    const copies = out > 0 ? 9 : 1;
    for (let index = 0; index < copies; index += 1) {
      const shift = copies > 1 ? (index / (copies - 1) - 0.5) * 0.05 * ease(out * 2) : 0;
      const copyAlpha = alpha * (1 - ease(out)) * (copies > 1 ? 0.26 : 1);
      line(top.toUpperCase(), { family: "PZ Thin", size: 0.04, y: 0.455, x: 0.5 + shift, alpha: copyAlpha });
      line(main.toUpperCase(), { family: "PZ Wide", size: 0.0455, y: 0.512, x: 0.5 + shift, alpha: copyAlpha });
      line(note, { family: "PZ Caps", size: 0.0465, y: 0.549, x: 0.5 + shift, color: "#ffffff", alpha: copyAlpha });
    }
  }
}

// Резкий наезд с радиальным размытием: гаснет за 3-4 кадра.
function drawZoomPunch(ctx, canvas, source, clip, p, scrubbing) {
  const { width: w, height: h } = canvas;
  const strength = (1 - p) ** 1.7 * clip.intensity;
  if (strength < 0.01) return;
  const copies = scrubbing ? 7 : 18;
  const base = 1 + 0.4 * strength;
  for (let index = 0; index < copies; index += 1) {
    const scale = base * (1 + 0.55 * strength * index / copies);
    ctx.globalAlpha = 1 / (index + 1);
    ctx.drawImage(source, (w - w * scale) / 2, (h - h * scale) / 2, w * scale, h * scale);
  }
}

function drawLightBurst(ctx, canvas, source, clip, p) {
  const { width: w, height: h } = canvas;
  const q = (1 - p) ** 1.25 * clip.intensity;
  if (q < 0.01) return;
  const blur = Math.max(w, h) * 0.013 * q;
  ctx.filter = `blur(${blur}px) brightness(${1 + 1.5 * q}) saturate(${1 + 0.5 * q * (1 - q)}) contrast(${1 + 0.35 * q})`;
  // Небольшой запас по краям, иначе размытие тянет внутрь тёмную кайму.
  ctx.drawImage(source, -blur * 2, -blur * 2, w + blur * 4, h + blur * 4);
  ctx.filter = "none";
  ctx.globalCompositeOperation = "screen";
  ctx.globalAlpha = clamp(q * 0.72);
  ctx.fillStyle = clip.color;
  ctx.fillRect(0, 0, w, h);
  ctx.globalCompositeOperation = "source-over";
}

// Два вертикально смазанных пересвеченных кадра с чистым кадром между ними.
function drawStrobe(ctx, canvas, source, clip, p, scrubbing) {
  if (Math.floor(Math.min(0.999, p) * 5 + 0.05) % 2) return;
  const { width: w, height: h } = canvas;
  const copies = scrubbing ? 5 : 13;
  const reach = h * 0.075 * clip.intensity;
  ctx.filter = `brightness(${1 + 0.75 * clip.intensity}) saturate(${1 + 0.3 * clip.intensity}) contrast(${1 + 0.25 * clip.intensity})`;
  for (let index = 0; index < copies; index += 1) {
    const shift = (index / (copies - 1) - 0.5) * reach;
    ctx.globalAlpha = 1 / (index + 1);
    ctx.drawImage(source, 0, -reach / 2 + shift, w, h + reach);
  }
  ctx.filter = "none";
  ctx.globalAlpha = 0.16 * clip.intensity;
  ctx.globalCompositeOperation = "screen";
  ctx.fillStyle = clip.color;
  ctx.fillRect(0, 0, w, h);
}

function ringText(ctx, text, radius, angle, size, flipped) {
  ctx.save();
  ctx.rotate(angle);
  ctx.font = `${size}px "PZ Sans", sans-serif`;
  const letters = Array.from(text);
  const step = size * 0.72 / radius;
  letters.forEach((letter, index) => {
    ctx.save();
    ctx.rotate((index - (letters.length - 1) / 2) * step * (flipped ? -1 : 1));
    ctx.translate(0, flipped ? radius : -radius);
    ctx.fillText(letter, 0, 0);
    ctx.restore();
  });
  ctx.restore();
}

// Объектив: лепестки закрываются к середине клипа и открываются на новом плане.
function drawLens(ctx, canvas, source, clip, p) {
  const { width: w, height: h } = canvas;
  const amount = clip.intensity;
  const dim = Math.min(w, h * 9 / 16);
  const hole = dim * 0.65;
  const open = p < 0.42 ? 1 - ease((p - 0.12) / 0.26) : ease((p - 0.6) / 0.26);
  ctx.globalAlpha = amount;
  const soft = p < 0.42 ? ease(p / 0.3) : 1 - ease((p - 0.6) / 0.3);
  if (soft > 0.05) {
    ctx.filter = `blur(${dim * 0.006 * soft}px)`;
    ctx.drawImage(source, 0, 0);
    ctx.filter = "none";
  }
  ctx.translate(w / 2, h / 2);
  if (open < 0.999) {
    const aperture = hole * open;
    ctx.save();
    ctx.beginPath();
    ctx.arc(0, 0, hole, 0, TAU);
    ctx.clip();
    for (let index = 0; index < 8; index += 1) {
      const from = index * TAU / 8 + open * 0.7, to = from + TAU / 8 + 0.012;
      const blade = ctx.createLinearGradient(Math.cos(from) * hole, Math.sin(from) * hole, Math.cos(to) * hole, Math.sin(to) * hole);
      blade.addColorStop(0, "#07080c");
      blade.addColorStop(1, index % 2 ? "#1a1720" : "#141a22");
      ctx.fillStyle = blade;
      ctx.beginPath();
      ctx.moveTo(Math.cos(from) * aperture, Math.sin(from) * aperture);
      ctx.lineTo(Math.cos(from) * hole * 1.5, Math.sin(from) * hole * 1.5);
      ctx.lineTo(Math.cos(to) * hole * 1.5, Math.sin(to) * hole * 1.5);
      ctx.lineTo(Math.cos(to) * aperture, Math.sin(to) * aperture);
      ctx.fill();
    }
    ctx.restore();
  }
  const reach = Math.hypot(w, h);
  const body = ctx.createRadialGradient(0, 0, hole, 0, 0, reach / 2);
  body.addColorStop(0, "#0b0f0f");
  body.addColorStop(0.09, clip.color);
  body.addColorStop(0.13, "#101514");
  body.addColorStop(0.2, clip.color);
  body.addColorStop(1, "#0c100f");
  ctx.fillStyle = body;
  ctx.beginPath();
  ctx.arc(0, 0, reach, 0, TAU);
  ctx.arc(0, 0, hole, 0, TAU, true);
  ctx.fill();
  ctx.fillStyle = "rgba(190,205,200,.34)";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ringText(ctx, "24-70 mm", hole * 1.17, -0.42, dim * 0.075, false);
  ringText(ctx, "1:2.8", hole * 1.17, 0.52, dim * 0.075, false);
  ringText(ctx, "ZOOM LENS", hole * 1.17, 0, dim * 0.075, true);
  ctx.strokeStyle = open > 0.5 ? "rgba(70,60,60,.4)" : "rgba(215,215,220,.55)";
  ctx.lineWidth = Math.max(1, dim * 0.004);
  const box = (x, y, bw, bh) => ctx.strokeRect((x - bw / 2) * dim, (y - bh / 2) * dim, bw * dim, bh * dim);
  for (const side of [-1, 1]) {
    box(side * 0.32, 0, 0.055, 0.1);
    box(0, side * 0.53, 0.1, 0.06);
    for (const row of [-1, 1]) box(side * 0.18, row * 0.27, 0.1, 0.06);
  }
  if (open < 0.5) {
    box(0, 0, 0.09, 0.09);
    ctx.beginPath();
    ctx.arc(0, 0, dim * 0.13, 0, TAU);
    ctx.stroke();
  }
}

function drawIris(ctx, canvas, source, clip, p) {
  const { width: w, height: h } = canvas;
  const dim = Math.min(w, h);
  const start = Math.hypot(w, h) * 0.56;
  const hold = dim * 0.42;
  const radius = p < 0.16 ? start + (hold - start) * ease(p / 0.16)
    : p < 0.9 ? hold * (1 - 0.03 * (p - 0.16)) : hold * (1 - 0.5 * ease((p - 0.9) / 0.1));
  const bleach = ease(p / 0.08) * clip.intensity;
  ctx.filter = `grayscale(${0.72 * bleach}) brightness(${1 + 0.42 * bleach})`;
  ctx.drawImage(source, 0, 0);
  ctx.filter = "none";
  const feather = dim * 0.022;
  const shade = ctx.createRadialGradient(w / 2, h / 2, Math.max(0, radius - feather), w / 2, h / 2, radius + feather);
  shade.addColorStop(0, `${clip.color}00`);
  shade.addColorStop(1, clip.color);
  ctx.globalAlpha = clip.intensity;
  ctx.fillStyle = shade;
  ctx.fillRect(0, 0, w, h);
}

export function drawCinemaEffect(ctx, canvas, clip, time, copyFrame, scrubbing) {
  if (!(clip.intensity > 0)) return;
  const localTime = Math.max(0, time - clip.start + (clip.sourceOffset || 0));
  if (clip.effect === TITLE_EFFECT) {
    drawTitle(ctx, canvas, clip, localTime);
    return;
  }
  const p = clamp(localTime / clip.duration);
  const source = copyFrame(canvas);
  if (clip.effect === "pz-zoom-punch") drawZoomPunch(ctx, canvas, source, clip, p, scrubbing);
  else if (clip.effect === "pz-light-burst") drawLightBurst(ctx, canvas, source, clip, p);
  else if (clip.effect === "pz-strobe") drawStrobe(ctx, canvas, source, clip, p, scrubbing);
  else if (clip.effect === "pz-lens") drawLens(ctx, canvas, source, clip, p);
  else if (clip.effect === "pz-iris") drawIris(ctx, canvas, source, clip, p);
}
