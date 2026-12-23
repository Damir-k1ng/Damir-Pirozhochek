// Рисованные пейзажи для примера: свои, без чужих фотографий и авторских прав.
const PALETTES = [
  ["#20304f", "#c4687a", "#ffc27a", "#141826"], ["#0f3b4c", "#4aa39a", "#f3d9a4", "#0b1f24"],
  ["#3a2a5a", "#d76b6b", "#ffd08a", "#1c1230"], ["#5b84a8", "#c9d7dc", "#fff1d6", "#23384a"],
  ["#7a2f2a", "#e2793f", "#ffd98c", "#2a1212"], ["#0b1836", "#28527a", "#8cc0d0", "#060d1d"],
];
const KINDS = ["lake", "ridge", "city", "road", "forest", "sea"];

function random(seed) {
  let state = seed * 7919 + 17;
  return () => { state = (Math.imul(state, 1664525) + 1013904223) >>> 0; return state / 4294967296; };
}

function drawScene(ctx, w, h, index) {
  const rnd = random(index + 1);
  const [sky, glow, light, dark] = PALETTES[(index * 5 + Math.floor(index / 6)) % PALETTES.length];
  const kind = KINDS[index % KINDS.length];
  const horizon = h * (kind === "road" ? 0.5 : 0.56 + rnd() * 0.08);
  const gradient = ctx.createLinearGradient(0, 0, 0, horizon);
  gradient.addColorStop(0, sky);
  gradient.addColorStop(0.68, glow);
  gradient.addColorStop(1, light);
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, w, h);
  const dim = Math.min(w, h);
  const sunX = w * (0.24 + rnd() * 0.52), sunY = horizon - dim * (0.1 + rnd() * 0.16), sunR = dim * 0.07;
  const halo = ctx.createRadialGradient(sunX, sunY, 0, sunX, sunY, dim * 0.6);
  halo.addColorStop(0, "rgba(255,240,205,.85)");
  halo.addColorStop(0.2, "rgba(255,220,170,.3)");
  halo.addColorStop(1, "rgba(255,220,170,0)");
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, w, h);
  ctx.fillStyle = "#fff6e0";
  ctx.beginPath(); ctx.arc(sunX, sunY, sunR, 0, Math.PI * 2); ctx.fill();
  ctx.filter = `blur(${dim * 0.012}px)`;
  for (let i = 0; i < 9; i += 1) {
    ctx.fillStyle = `rgba(255,236,220,${0.06 + rnd() * 0.12})`;
    ctx.beginPath();
    ctx.ellipse(rnd() * w, horizon * (0.1 + rnd() * 0.65), w * (0.12 + rnd() * 0.3), h * (0.005 + rnd() * 0.012), 0, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.filter = "none";
  const ridge = (base, height, color, detail) => {
    const phases = Array.from({ length: 5 }, () => rnd() * 9);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(0, h);
    for (let x = 0; x <= w; x += 3) {
      const u = x / dim * detail;
      const y = phases.reduce((sum, phase, k) => sum + Math.abs(Math.sin(u * (k + 1) * 1.1 + phase)) / (k + 1.4), 0) / 2.4;
      ctx.lineTo(x, base - height * y);
    }
    ctx.lineTo(w, h);
    ctx.fill();
  };
  const tree = (x, base, size) => {
    ctx.beginPath();
    ctx.moveTo(x, base - size);
    for (let i = 1; i <= 6; i += 1) {
      const y = base - size + size * i / 6;
      ctx.lineTo(x + size * 0.045 * i, y); ctx.lineTo(x + size * 0.022 * i, y);
    }
    for (let i = 6; i >= 1; i -= 1) {
      const y = base - size + size * i / 6;
      ctx.lineTo(x - size * 0.022 * i, y); ctx.lineTo(x - size * 0.045 * i, y);
    }
    ctx.fill();
  };
  ctx.globalAlpha = 0.42; ridge(horizon, h * 0.16, sky, 2.2);
  ctx.globalAlpha = 0.72; ridge(horizon + h * 0.01, h * 0.09, sky, 3.6);
  ctx.globalAlpha = 1;
  if (kind === "city") {
    for (let row = 0; row < 3; row += 1) {
      let x = -w * 0.02;
      while (x < w) {
        const bw = dim * (0.06 + rnd() * 0.1), bh = h * (0.1 + rnd() * 0.24) * (1 - row * 0.2);
        const base = h * (0.7 + row * 0.12);
        ctx.fillStyle = row === 2 ? dark : row ? sky : glow;
        ctx.globalAlpha = row ? 1 : 0.6;
        ctx.fillRect(x, base - bh, bw, h);
        ctx.globalAlpha = 1;
        ctx.fillStyle = light;
        if (row) for (let wy = base - bh + dim * 0.02; wy < base + h * 0.1; wy += dim * 0.028) {
          for (let wx = x + bw * 0.14; wx < x + bw * 0.82; wx += dim * 0.022) if (rnd() > 0.62) ctx.fillRect(wx, wy, dim * 0.009, dim * 0.013);
        }
        x += bw * 1.06;
      }
    }
  } else if (kind === "road") {
    ctx.fillStyle = dark; ctx.fillRect(0, horizon, w, h);
    const field = ctx.createLinearGradient(0, horizon, 0, h);
    field.addColorStop(0, glow); field.addColorStop(1, dark);
    ctx.globalAlpha = 0.5; ctx.fillStyle = field; ctx.fillRect(0, horizon, w, h); ctx.globalAlpha = 1;
    ctx.fillStyle = "#22232b";
    ctx.beginPath(); ctx.moveTo(w * 0.49, horizon); ctx.lineTo(w * 0.51, horizon); ctx.lineTo(w * 1.05, h); ctx.lineTo(-w * 0.05, h); ctx.fill();
    ctx.fillStyle = light;
    for (let i = 0; i < 9; i += 1) {
      const a = (i / 9) ** 2.2, b = ((i + 0.5) / 9) ** 2.2;
      const y = horizon + (h - horizon) * a, y2 = horizon + (h - horizon) * b;
      ctx.beginPath(); ctx.moveTo(w / 2 - w * 0.012 * a, y); ctx.lineTo(w / 2 + w * 0.012 * a, y); ctx.lineTo(w / 2 + w * 0.012 * b, y2); ctx.lineTo(w / 2 - w * 0.012 * b, y2); ctx.fill();
    }
    ctx.fillStyle = dark;
    for (let i = 8; i > 0; i -= 1) for (const side of [-1, 1]) {
      const near = 1 / i;
      tree(w / 2 + side * w * (0.06 + 0.72 * near), horizon + (h - horizon) * near * 0.72, h * (0.05 + 0.42 * near));
    }
  } else {
    const water = ctx.createLinearGradient(0, horizon, 0, h);
    water.addColorStop(0, light); water.addColorStop(0.2, glow); water.addColorStop(1, dark);
    ctx.fillStyle = water; ctx.fillRect(0, horizon, w, h);
    for (let i = 0; i < 260; i += 1) {
      const t = rnd() ** 1.6, y = horizon + (h - horizon) * t;
      const close = rnd() < 0.42;
      const x = close ? sunX + (rnd() - 0.5) * dim * (0.12 + t * 0.4) : rnd() * w;
      ctx.fillStyle = close ? "#fff0cc" : rnd() > 0.5 ? light : dark;
      ctx.globalAlpha = close ? 0.5 : 0.12;
      ctx.fillRect(x, y, dim * (0.02 + rnd() * 0.1) * (0.4 + t), Math.max(1, dim * 0.004 * (0.4 + t)));
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = dark;
    if (kind === "ridge" || kind === "forest") {
      ridge(h * (kind === "forest" ? 0.94 : 0.9), h * 0.13, dark, 2.6);
      const count = kind === "forest" ? 26 : 9;
      for (let i = 0; i < count; i += 1) tree(rnd() * w, h * (0.86 + rnd() * 0.12), h * (0.16 + rnd() * (kind === "forest" ? 0.42 : 0.16)));
    } else {
      const x = w * (0.32 + rnd() * 0.36), y = horizon + (h - horizon) * 0.32, size = dim * 0.17;
      ctx.beginPath(); ctx.moveTo(x - size, y); ctx.quadraticCurveTo(x, y + size * 0.5, x + size, y); ctx.lineTo(x + size * 0.7, y + size * 0.3); ctx.lineTo(x - size * 0.7, y + size * 0.3); ctx.fill();
      if (kind === "sea") {
        ctx.beginPath(); ctx.moveTo(x, y - size * 1.7); ctx.lineTo(x + size * 0.75, y - size * 0.1); ctx.lineTo(x, y - size * 0.1); ctx.fill();
        ctx.beginPath(); ctx.moveTo(x - size * 0.08, y - size * 1.4); ctx.lineTo(x - size * 0.6, y - size * 0.1); ctx.lineTo(x - size * 0.08, y - size * 0.1); ctx.fill();
      } else for (const shift of [-0.35, 0.25]) {
        ctx.beginPath(); ctx.arc(x + size * shift, y - size * 0.34, size * 0.1, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.ellipse(x + size * shift, y - size * 0.02, size * 0.13, size * 0.26, 0, 0, Math.PI * 2); ctx.fill();
      }
      for (let i = 0; i < 7; i += 1) {
        const bx = rnd() * w, by = horizon * (0.3 + rnd() * 0.45), size2 = dim * (0.012 + rnd() * 0.02);
        ctx.strokeStyle = dark; ctx.lineWidth = Math.max(1, size2 * 0.18);
        ctx.beginPath(); ctx.moveTo(bx - size2, by - size2 * 0.4); ctx.quadraticCurveTo(bx - size2 * 0.4, by - size2 * 0.5, bx, by); ctx.quadraticCurveTo(bx + size2 * 0.4, by - size2 * 0.5, bx + size2, by - size2 * 0.4); ctx.stroke();
      }
    }
  }
  const grain = ctx.createRadialGradient(w / 2, h / 2, dim * 0.4, w / 2, h / 2, Math.hypot(w, h) * 0.55);
  grain.addColorStop(0, "transparent"); grain.addColorStop(1, "rgba(0,0,0,.36)");
  ctx.fillStyle = grain; ctx.fillRect(0, 0, w, h);
}

const scenes = new Map();
export async function createDemoAsset(index, wide, label) {
  const key = `${index}-${wide ? "w" : "v"}`;
  if (!scenes.has(key)) scenes.set(key, (async () => {
    const canvas = document.createElement("canvas");
    canvas.width = wide ? 1080 : 720;
    canvas.height = wide ? 640 : 1280;
    drawScene(canvas.getContext("2d"), canvas.width, canvas.height, index);
    const blob = await new Promise((resolve) => { canvas.toBlob(resolve, "image/jpeg", 0.9); });
    const src = URL.createObjectURL(blob);
    return { id: `template-demo-pz-${key}`, src, thumbnail: src, type: "image", width: canvas.width, height: canvas.height, blob, generatedBy: "template-demo" };
  })());
  return { ...await scenes.get(key), name: `${label} ${String(index + 1).padStart(2, "0")}` };
}
