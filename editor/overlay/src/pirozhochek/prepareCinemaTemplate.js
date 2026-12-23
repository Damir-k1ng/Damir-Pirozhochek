import { analyzeAsset, arrangeShots, assignMoments } from "./mediaAnalysis.js";
import { ensureCinemaFonts } from "./cinemaFonts.js";
import { createDemoAsset } from "./demoScenes.js";

/** selected: место → материал. Пустые места заполняют остальные материалы, а без них рисованные примеры. */
export async function prepareCinemaTemplate(template, selected, { label, signal }) {
  await ensureCinemaFonts();
  const chosen = [...new Map(Object.values(selected).filter(Boolean).map((asset) => [asset.id, asset])).values()];
  if (!chosen.length) {
    const demos = await Promise.all(template.slotInfo.map(({ shape }, index) => createDemoAsset(index, shape === "strip", label)));
    signal?.throwIfAborted();
    return { assets: Object.fromEntries(template.slots.map((slot, index) => [slot, demos[index]])) };
  }
  const items = new Map();
  for (const asset of chosen) items.set(asset.id, { asset, ...await analyzeAsset(asset, signal) });
  signal?.throwIfAborted();
  const fixed = Object.fromEntries(template.slots.flatMap((slot, index) => (selected[slot] ? [[index, items.get(selected[slot].id)]] : [])));
  const arranged = assignMoments(arrangeShots(template.slotInfo, [...items.values()], fixed, { smart: false }));
  return { assets: Object.fromEntries(template.slots.map((slot, index) => [slot, arranged[index]])) };
}
