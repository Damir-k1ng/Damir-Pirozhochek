// Быстрый локальный разбор материалов: резкость, свет, цвет, движение и лучший момент видео.
const EDGE = 64;

function measure(data, width, height, previous) {
  const luma = new Float32Array(width * height);
  let light = 0, color = 0;
  for (let i = 0; i < luma.length; i += 1) {
    const r = data[i * 4], g = data[i * 4 + 1], b = data[i * 4 + 2];
    luma[i] = 0.299 * r + 0.587 * g + 0.114 * b;
    light += luma[i];
    color += Math.max(r, g, b) - Math.min(r, g, b);
  }
  light /= luma.length;
  color /= luma.length;
  let edges = 0, motion = 0;
  for (let y = 1; y < height - 1; y += 1) {
    for (let x = 1; x < width - 1; x += 1) {
      const i = y * width + x;
      edges += Math.abs(4 * luma[i] - luma[i - 1] - luma[i + 1] - luma[i - width] - luma[i + width]);
      if (previous) motion += Math.abs(luma[i] - previous[i]);
    }
  }
  const area = (width - 2) * (height - 2);
  return { luma, light, color, sharp: edges / area, motion: motion / area };
}

// Слишком тёмные и выбитые кадры теряют баллы, резкие и цветные получают.
export function scoreFrame({ light, color, sharp, motion = 0 }) {
  const exposure = Math.max(0, 1 - Math.abs(light - 118) / 118);
  return exposure * 0.45 + Math.min(1, sharp / 32) * 0.35 + Math.min(1, color / 70) * 0.2 + Math.min(1, motion / 18) * 0.08;
}

function sampler(width, height) {
  const ratio = width / height;
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(8, Math.round(ratio >= 1 ? EDGE : EDGE * ratio));
  canvas.height = Math.max(8, Math.round(ratio >= 1 ? EDGE / ratio : EDGE));
  const context = canvas.getContext("2d", { willReadFrequently: true });
  return (source, previous) => {
    context.drawImage(source, 0, 0, canvas.width, canvas.height);
    return measure(context.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height, previous);
  };
}

function once(target, event, signal) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(reject, new Error("timeout")), 6000);
    const finish = (settle, value) => {
      clearTimeout(timer);
      target.removeEventListener(event, ok);
      target.removeEventListener("error", bad);
      signal?.removeEventListener("abort", stop);
      settle(value);
    };
    const ok = () => finish(resolve);
    const bad = () => finish(reject, new Error("media"));
    const stop = () => finish(reject, signal.reason);
    target.addEventListener(event, ok);
    target.addEventListener("error", bad);
    signal?.addEventListener("abort", stop);
  });
}

async function analyzeVideo(asset, signal) {
  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.preload = "auto";
  try {
    const loaded = once(video, "loadeddata", signal);
    video.src = asset.src;
    await loaded;
    const sample = sampler(video.videoWidth || asset.width, video.videoHeight || asset.height);
    const count = Math.min(8, Math.max(3, Math.ceil(asset.duration / 1.5)));
    const moments = [];
    let previous;
    for (let index = 0; index < count; index += 1) {
      const time = asset.duration * (index + 0.5) / count;
      const seeked = once(video, "seeked", signal);
      video.currentTime = time;
      await seeked;
      const frame = sample(video, previous);
      previous = frame.luma;
      moments.push({ time, score: scoreFrame(frame) });
    }
    moments.sort((a, b) => b.score - a.score);
    return { score: moments[0].score, moments };
  } finally {
    video.removeAttribute("src");
    video.load();
  }
}

async function analyzeImage(asset) {
  const image = new Image();
  image.src = asset.src;
  await image.decode();
  return { score: scoreFrame(sampler(image.naturalWidth, image.naturalHeight)(image)), moments: [] };
}

const cache = new Map();
export async function analyzeAsset(asset, signal) {
  if (cache.has(asset.src)) return cache.get(asset.src);
  let result;
  try {
    result = await (asset.type === "video" ? analyzeVideo(asset, signal) : analyzeImage(asset));
  } catch (error) {
    if (signal?.aborted) throw error;
    // Материал остаётся в монтаже, просто без оценки.
    return { score: 0.4, moments: [] };
  }
  cache.set(asset.src, result);
  return result;
}

/**
 * Раскладывает материалы по местам. fixed: выбор пользователя, его не трогаем.
 * Порядок загрузки сохраняется, поэтому история не перемешивается; анализ решает,
 * какой кадр откроет ролик, какие горизонтальные снимки уйдут в полосы и что повторить.
 */
export function arrangeShots(slotInfo, items, fixed = {}, { smart = true } = {}) {
  const result = Array(slotInfo.length).fill(null);
  const used = new Map();
  const put = (slot, item) => {
    result[slot] = item;
    used.set(item.asset.id, (used.get(item.asset.id) || 0) + 1);
  };
  slotInfo.forEach((_, slot) => { if (fixed[slot]) put(slot, fixed[slot]); });
  if (!items.length) return result;
  const free = () => items.filter((item) => !used.has(item.asset.id));
  const wide = (item) => item.asset.width / Math.max(1, item.asset.height) > 1.1;
  const best = (list) => list.reduce((top, item) => (!top || item.score > top.score ? item : top), null);
  if (smart) {
    if (!result[0] && free().length) {
      const upright = free().filter((item) => !wide(item));
      put(0, best(upright.length ? upright : free()));
    }
    slotInfo.forEach(({ shape }, slot) => {
      const candidate = shape === "strip" && !result[slot] && best(free().filter(wide));
      if (candidate) put(slot, candidate);
    });
  }
  slotInfo.forEach((_, slot) => {
    if (result[slot]) return;
    const next = free()[0];
    if (next) { put(slot, next); return; }
    // Материалов меньше, чем мест: берём реже всего показанный и не соседний.
    const near = new Set([slot - 2, slot - 1, slot + 1, slot + 2].map((index) => result[index]?.asset.id));
    const pool = items.filter((item) => !near.has(item.asset.id));
    const choice = (pool.length ? pool : items).reduce((a, b) => {
      const difference = (used.get(a.asset.id) || 0) - (used.get(b.asset.id) || 0);
      return difference < 0 || (difference === 0 && a.score >= b.score) ? a : b;
    });
    put(slot, choice);
  });
  return result;
}

/** Повторам одного видео достаются разные моменты, от лучшего к худшему. */
export function assignMoments(arranged) {
  const turns = new Map();
  return arranged.map((item) => {
    if (!item) return null;
    const turn = turns.get(item.asset.id) || 0;
    turns.set(item.asset.id, turn + 1);
    const moments = item.moments || [];
    return moments.length ? { ...item.asset, cinemaCenter: moments[turn % moments.length].time } : item.asset;
  });
}
