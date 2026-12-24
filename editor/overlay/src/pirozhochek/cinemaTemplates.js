import { createBeatPanel } from "../lib/beatMontage.js";
import { createVisualSegment } from "../lib/timeline.js";
import { createEffectClip } from "../lib/timelineEffects.js";
import { createVisualOverlaySegment, getVisualOverlayContainBox } from "../lib/visualOverlayTimeline.js";
import { TITLE_EFFECT } from "./cinemaEffects.js";

const FPS = 30;
export const MONTH_RECAP_ID = "month-recap-beat";
export const CINEMATIC_STORY_ID = "cinematic-story";

// Номера кадров сняты с роликов-образцов. Место: [с какого кадра, по какой, вид].
const recapSlots = [
  [39, 77, "full"],
  [5, 39, "quad"], [13, 39, "quad"], [22, 39, "quad"], [31, 39, "quad"],
  [84, 115, "full"], [115, 129, "full"], [129, 201, "full"],
  [142, 201, "strip"], [156, 201, "strip"], [171, 201, "strip"],
  [201, 211, "full"], [211, 226, "full"], [226, 240, "full"], [240, 253, "full"], [253, 267, "full"],
  [267, 282, "full"], [282, 295, "full"], [295, 324, "full"], [309, 324, "card"], [324, 379, "full"],
  [379, 393, "full"], [393, 406, "full"], [406, 420, "full"], [420, 436, "full"], [436, 449, "full"],
  [449, 461, "full"], [461, 475, "full"], [475, 489, "full"], [489, 503, "full"], [503, 526, "full"],
];
const storySlots = [
  [61, 112, "full"], [112, 133, "full"], [133, 179, "full"], [179, 224, "full"], [224, 270, "full"],
  [270, 315, "full"], [315, 355, "full"], [355, 381, "full"], [381, 423, "full"], [423, 446, "full"],
  [446, 494, "full"], [494, 528, "full"], [528, 565, "full"],
];
// Быстрая нарезка в начале: по кадру-другому от каждого будущего плана.
const storyFlash = [0, 9, 14, 18, 22, 27, 32, 35, 40, 44, 48, 53, 57, 61];

const slotIds = (count) => ["main", ...Array.from({ length: count - 1 }, (_, index) => `shot${index + 2}`)];
const specs = [
  { id: MONTH_RECAP_ID, defaultBpm: 130, end: 526, slots: recapSlots, tracks: ["image", "overlay", "effects"], filterId: "pz-london", build: buildRecap,
    texts: [["top", "LIFE IN"], ["main", "MARCH"], ["note", "RECAP"], ["cover", "CINEMATIC"]] },
  { id: CINEMATIC_STORY_ID, defaultBpm: 80, end: 565, slots: storySlots, tracks: ["image", "effects"], filterId: "pz-cinema", build: buildStory,
    texts: [["main", "CINEMATIC"], ["note", "Story"]] },
];

export const CINEMA_TEMPLATES = specs.map((spec) => ({
  id: spec.id,
  cinema: true,
  slots: slotIds(spec.slots.length),
  slotInfo: spec.slots.map(([from, to, shape]) => ({ from, to, shape, seconds: (to - from) / FPS })),
  texts: spec.texts.map(([key, value]) => ({ key, value })),
  filterId: spec.filterId,
  defaultBpm: spec.defaultBpm,
  aspectRatio: "9:16",
  requiredTracks: spec.tracks,
  getDuration: (bpm) => spec.end / FPS * spec.defaultBpm / bpm,
  create: (options) => createCinemaTemplate(spec, options),
}));

// Отрезок видео берём вокруг лучшего момента, который нашёл анализ.
function takeShot(asset, duration, offset = 0) {
  if (asset.type !== "video") return { ...asset, sourceStart: 0, sourceDuration: 0, playbackRate: 1, speedCurve: undefined };
  const available = asset.sourceDuration ?? asset.duration;
  const sourceDuration = Math.min(available, duration);
  const center = asset.cinemaCenter ?? available / 2;
  const local = Math.max(0, Math.min(available - sourceDuration, center - sourceDuration / 2 + offset));
  return {
    ...asset,
    sourceStart: (asset.sourceStart || 0) + local,
    sourceDuration,
    playbackRate: Math.max(0.25, sourceDuration / duration),
    trackFrameDuration: asset.trackFrameDuration || asset.duration,
    speedCurve: undefined,
  };
}

function createCinemaTemplate(spec, { assets, bpm, start, frameRatio, firstLayer, texts = {}, filterId = spec.filterId }) {
  const factor = spec.defaultBpm / bpm / FPS;
  const span = (frames) => frames * factor;
  const at = (frame) => start + span(frame);
  const ids = slotIds(spec.slots.length);
  const visualSegments = [], overlays = [], effects = [], titles = [], ticks = new Map();
  const words = { ...Object.fromEntries(spec.texts), ...texts };
  const tools = {
    span, words,
    mark: (frame, color = "violet") => ticks.set(frame, color),
    main(index, from, to, extra = {}) {
      const duration = span(to - from);
      const asset = assets[ids[index]];
      const zoomIn = index % 2 === 0;
      visualSegments.push({
        ...createVisualSegment(duration, takeShot(asset, duration)),
        fitMode: "cover",
        filterId,
        sourceAudioDisabled: true,
        // Фотографиям нужно собственное движение, у видео оно уже есть.
        ...(asset.type === "image" && to - from > 5 ? {
          keyframes: [{ time: 0, scale: zoomIn ? 1 : 1.07 }, { time: duration, scale: zoomIn ? 1.07 : 1 }],
        } : {}),
        ...extra,
      });
    },
    effect(kind, from, to, properties) {
      effects.push({ ...createEffectClip(kind, at(from), span(to - from)), ...properties });
    },
    title(from, to, properties) {
      titles.push({ ...createEffectClip(TITLE_EFFECT, at(from), span(to - from)), titleTop: "", titleNote: "", ...properties });
    },
    // Панель со своим кадрированием: прямоугольник задан в долях кадра.
    panel(index, from, to, order, { x, y, w, h, frames = [] }) {
      const duration = span(to - from);
      const shot = takeShot(assets[ids[index]], duration);
      const overlay = createBeatPanel(shot, {
        start: at(from), duration, frameRatio, layer: firstLayer + order, rate: shot.playbackRate,
        width: w, height: h, x: (x + w / 2 - 0.5) * 100, y: (y + h / 2 - 0.5) * 100, frames,
      });
      overlays.push({ ...overlay, lane: firstLayer - 1 + order, filterId, mask: { ...overlay.mask, type: "rectangle", cornerRadius: 0 } });
    },
    // Кусок полного кадра следующего плана: четверти складываются в целую картинку.
    window(index, from, to, order, { x, y, w, h }, shotDuration) {
      const duration = span(to - from);
      const shot = takeShot(assets[ids[index]], span(shotDuration));
      const box = getVisualOverlayContainBox(shot, frameRatio);
      const scale = Math.max(100 / box.widthPercent, 100 / box.heightPercent);
      const width = box.widthPercent * scale, height = box.heightPercent * scale;
      overlays.push(createVisualOverlaySegment(shot, at(from), {
        duration, layer: firstLayer + order, lane: firstLayer - 1 + order, muted: true, playbackRate: shot.playbackRate, filterId: "pz-bleach",
        baseTransform: { x: 0, y: 0, scale, rotation: 0, opacity: 1 },
        mask: {
          type: "rectangle", cornerRadius: 0,
          centerX: 50 + (x + w / 2 - 0.5) * 10000 / width, centerY: 50 + (y + h / 2 - 0.5) * 10000 / height,
          width: w * 10000 / width, height: h * 10000 / height,
        },
      }));
    },
  };
  const previewFrame = spec.build(tools);
  const markers = [...ticks].sort(([a], [b]) => a - b).map(([frame, color], index) => ({
    id: crypto.randomUUID(), type: "marker", time: at(frame), title: String(index + 1), color,
  }));
  // Титры идут последними, чтобы вспышки и наезды оставались под ними.
  return { visualSegments, overlays, effects: [...effects, ...titles], markers, duration: span(spec.end), previewTime: at(previewFrame) };
}

const QUARTERS = {
  topLeft: { x: 0, y: 0, w: 0.5, h: 0.5 }, topRight: { x: 0.5, y: 0, w: 0.5, h: 0.5 },
  bottomLeft: { x: 0, y: 0.5, w: 0.5, h: 0.5 }, bottomRight: { x: 0.5, y: 0.5, w: 0.5, h: 0.5 },
};
const third = (row) => ({ x: 0, y: row / 3, w: 1, h: 1 / 3 });

function buildRecap({ main, panel, window, effect, title, mark, words, span }) {
  // Обложка на три кадра, затем пауза, в которую по долям встают четыре четверти.
  main(0, 0, 3);
  main(0, 3, 39, { baseTransform: { x: 0, y: 0, scale: 1, rotation: 0, opacity: 0 }, keyframes: [] });
  title(0, 3, { titleStyle: "cover", titleTop: words.top, titleMain: words.main, titleNote: words.cover });
  panel(1, 5, 39, 0, QUARTERS.topLeft);
  panel(2, 13, 39, 1, QUARTERS.topRight);
  panel(3, 22, 39, 2, QUARTERS.bottomRight);
  panel(4, 31, 39, 3, QUARTERS.bottomLeft);
  [5, 13, 22, 31].forEach((frame) => mark(frame, "cyan"));

  main(0, 39, 84);
  title(39, 75, { titleStyle: "flip", titleTop: words.top, titleMain: words.main });
  mark(39);
  [52, 54, 56, 60].forEach((frame) => mark(frame, "amber"));

  const quarterFlash = (index, from, cut, frames, length) => {
    [["bottomLeft", 0], ["topRight", 1], ["topLeft", 2], ["bottomRight", 3]].forEach(([corner, order], step) => {
      window(index, from + frames[step], Math.max(cut, from + frames[step] + 3), 3 + order, QUARTERS[corner], length);
    });
    effect("pz-light-burst", cut, cut + 6);
    mark(cut);
  };
  main(5, 84, 115);
  quarterFlash(5, 77, 84, [0, 2, 5, 6], 31);
  title(97, 114, { titleStyle: "type", titleMain: words.main, titleNote: words.note });
  effect("pz-lens", 111, 118);
  main(6, 115, 129);
  mark(115);

  const strips = (indexes, starts, end, frames = []) => indexes.forEach((index, row) => {
    panel(index, starts[row], end, row, { ...third(row), frames: frames[row]?.(starts[row]) || [] });
    mark(starts[row], "cyan");
  });
  main(7, 129, 201);
  mark(129);
  strips([8, 9, 10], [142, 156, 171], 201);
  main(11, 201, 211);
  quarterFlash(11, 194, 201, [0, 2, 5, 6], 10);

  main(12, 211, 226); main(13, 226, 240); main(14, 240, 253); main(15, 253, 267); main(16, 267, 282); main(17, 282, 295);
  [211, 226, 240, 253, 267, 282].forEach((frame) => mark(frame));
  effect("pz-strobe", 279, 284);
  main(18, 295, 324);
  mark(295);
  panel(19, 309, 324, 0, { x: 0.18, y: 0.18, w: 0.64, h: 0.64 });
  mark(309, "cyan");

  // Три полосы встают во второй раз и разъезжаются в стороны.
  main(20, 324, 379);
  mark(324);
  const leave = (x, factor) => (from) => [
    { time: span(373 - from), y: undefined, factor: 1 }, { time: span(379 - from), x, factor },
  ];
  strips([8, 9, 10], [337, 351, 366], 379, [leave(78, 1), leave(-2, 0.52), leave(-78, 1)]);

  [[21, 379, 393], [22, 393, 406], [23, 406, 420], [24, 420, 436], [25, 436, 449], [26, 449, 461],
    [27, 461, 475], [28, 475, 489], [29, 489, 503], [30, 503, 526]].forEach(([index, from, to]) => {
    main(index, from, to);
    mark(from);
  });
  effect("pz-strobe", 433, 438);
  effect("pz-iris", 512, 526);
  mark(512, "rose");
  title(116, 516, { titleStyle: "tag", titleMain: words.top.toLowerCase(), titleNote: words.main.toLowerCase(), color: "#e6df45" });
  return 45;
}

function buildStory({ main, effect, title, mark, words, span }) {
  storyFlash.slice(0, -1).forEach((from, index) => {
    const to = storyFlash[index + 1];
    main(index, from, to, { keyframes: [] });
    if (index) effect("pz-zoom-punch", from, Math.min(to, from + 4), index % 4 === 2 ? { intensity: 0.55 } : {});
    mark(from, index ? "cyan" : "violet");
  });
  title(0, 65, { titleStyle: "cinema", titleTop: "", titleMain: words.main, titleNote: words.note, color: "#f2cf1d" });
  // Из черноты первый план проступает за секунду.
  main(0, 61, 112, { keyframes: [
    { time: 0, opacity: 0 }, { time: span(19), opacity: 0 }, { time: span(47), opacity: 1 },
  ], baseTransform: { x: 0, y: 0, scale: 1, rotation: 0, opacity: 0 } });
  mark(80, "rose");
  storySlots.slice(1, -1).forEach(([from, to], index) => {
    main(index + 1, from, to);
    mark(from);
  });
  main(12, 528, 565, { keyframes: [
    { time: 0, opacity: 1 }, { time: span(22), opacity: 1 }, { time: span(35), opacity: 0 },
  ] });
  mark(528);
  return 4;
}
