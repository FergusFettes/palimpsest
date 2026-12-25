// Pixel drawings of what the profiles tell of: worked out here, cell by cell, the same every time. PER cells to a metre for trees.
export const PER = 8;
/** part: what each cell belongs to; at: the spots boxes hang on, each on a part. */
export type Picture = { w: number; h: number; px: (string | null)[]; part: string[]; at: Record<string, [number, number, string]>; ground: number };

/** What tells one kind of tree from another by its shape. Lengths in m. */
type Tree = {
  high: number; wide: number; bole: number; thick: number; // height, crown across, first fork, trunk at breast height
  limbs: number[]; bend: number; droop: number; // angles of the first limbs from straight up, how crooked, how much they fall away
  clump: number; gaps: number; leaf: string[]; bark: string[]; root: number; reach: number; // tuft of leaves, sky between them; roots down and out
};
const TREES: Record<string, Tree> = {
  oak: { high: 19, wide: 21, bole: 3.4, thick: 1.15, limbs: [-1.42, -1.0, -0.52, -0.1, 0.36, 0.82, 1.36], bend: 0.3, droop: 0.012, clump: 1.35, gaps: 0.2,
    leaf: ["#26381f", "#34501f", "#4a6a28", "#6d7d2a", "#8b9a3a", "#aebb58"], bark: ["#2e241c", "#46382b", "#64523f", "#857058", "#a49078"], root: 1.9, reach: 9 },
};
const SOIL = ["#4d3a2a", "#6b5139", "#86694a", "#9a7f5e", "#b0977a"], GRASS = ["#5f7d35", "#7c9644", "#476329"], WATER = "#5c8fae";

export function dice(seed: number) {
  let s = seed >>> 0;
  return () => { s = (s + 0x6d2b79f5) >>> 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export class Sheet {
  px: (string | null)[]; part: string[]; w: number; h: number; now = "";
  constructor(w: number, h: number) { this.w = w; this.h = h; this.px = new Array(w * h).fill(null); this.part = new Array(w * h).fill(""); }
  set(x: number, y: number, c: string) { x = Math.round(x); y = Math.round(y); if (x >= 0 && y >= 0 && x < this.w && y < this.h) { this.px[y * this.w + x] = c; this.part[y * this.w + x] = this.now; } }
  get(x: number, y: number) { return this.px[Math.round(y) * this.w + Math.round(x)] ?? null; }
}

function limb(s: Sheet, x: number, y: number, a: number, len: number, r: number, depth: number, k: Tree, roll: () => number, tips: [number, number, number][], inside: (x: number, y: number) => boolean) {
  let turn = 0;
  const r0 = r, fork = depth < 3 ? len * (0.45 + 0.2 * roll()) : Infinity;
  let forked = false;
  for (let i = 0; i < len; i++) {
    turn = turn * 0.82 + (roll() - 0.5) * k.bend; a += turn * 0.5 + (Math.abs(a) > 0.6 ? Math.sign(a) * k.droop * (depth ? 1 : 0) : 0);
    x += Math.sin(a); y -= Math.cos(a); r = r0 * (1 - (0.55 * i) / len);
    if (!inside(x, y)) break;
    const n = Math.max(0.5, r);
    for (let u = -n; u <= n; u += 0.5) {
      const lit = (-u / n) * Math.cos(a) * 0.8 - Math.sin(a) * 0.5 * (u / n) + (roll() - 0.5) * 0.5;
      s.set(x + u * Math.cos(a), y + u * Math.sin(a), k.bark[Math.max(0, Math.min(4, Math.round(2 + 1.8 * lit)))]);
    }
    if (!forked && i > fork) { forked = true; const side = roll() < 0.5 ? -1 : 1; limb(s, x, y, a + side * (0.55 + 0.4 * roll()), len * 0.62, r * 0.7, depth + 1, k, roll, tips, inside); }
  }
  if (depth < 3) for (const side of [-1, 1]) limb(s, x, y, a + side * (0.3 + 0.35 * roll()), len * (0.5 + 0.15 * roll()), r * 0.75, depth + 1, k, roll, tips, inside);
  tips.push([x, y, depth]);
}

/** One tuft of leaves, lit from the upper left. */
function tuft(s: Sheet, cx: number, cy: number, r: number, leaf: string[], shift: number, roll: () => number) {
  const bumps = Array.from({ length: 7 }, () => 0.8 + 0.35 * roll());
  for (let y = -r; y <= r; y++) for (let x = -r * 1.25; x <= r * 1.25; x++) {
    const a = ((Math.atan2(y, x) / Math.PI + 1) / 2) * 7, i = Math.floor(a) % 7, edge = bumps[i] + (bumps[(i + 1) % 7] - bumps[i]) * (a % 1);
    const d = Math.hypot(x / 1.25, y) / (r * edge);
    if (d > 1 || (d > 0.8 && roll() < 0.35)) continue;
    const lit = (-x * 0.45 - y) / r + (roll() - 0.5) * 0.9;
    s.set(cx + x, cy + y, leaf[Math.max(0, Math.min(leaf.length - 1, Math.round(2.2 + 1.7 * lit + shift)))]);
  }
}

function roots(s: Sheet, x: number, g: number, k: Tree, roll: () => number) {
  for (let i = 0; i < 18; i++) {
    const side = i % 2 ? 1 : -1, out = k.reach * PER * (0.35 + 0.65 * roll()), down = k.root * PER * (0.25 + 0.75 * roll());
    let r = k.thick * PER * 0.28;
    for (let t = 0; t < 1; t += 0.6 / out) {
      const n = r * (1 - t) ** 1.3, px = x + side * (k.thick * PER * 0.3 + t * out), py = g + 1 + down * Math.sin(Math.min(1, t * 1.6) * 1.57) + Math.sin(t * 13 + i) * 1.2;
      for (let u = -n; u <= n; u++) s.set(px, py + u, k.bark[u < 0 ? 4 : 2]);
      if (n < 0.5) s.set(px, py, k.bark[4]);
    }
  }
}

const HIND = ["..a.a.........", "..aaa.........", ".abaa.........", "aaaaa.........", "...aaa........", "...aaaaaaaaaa.", "....aaaaaaaabw", "....bbaaaaaab.", "....bbbbbbbbb.", "....b.b...b.b.", "....b.b...b.b.", "....b.b...b.b.", "....c.c...c.c."];
function hind(s: Sheet, x: number, foot: number, flip = false) {
  const ink: Record<string, string> = { a: "#a0643a", b: "#7a4727", c: "#3a251a", w: "#ead9bd" };
  HIND.forEach((row, j) => [...row].forEach((c, i) => ink[c] && s.set(x + (flip ? 13 - i : i), foot - HIND.length + 1 + j, ink[c])));
}

function young(s: Sheet, x: number, foot: number, high: number, k: Tree, roll: () => number) {
  for (let y = 0; y < high; y++) s.set(x + (y > high * 0.5 ? 1 : 0), foot - y, k.bark[2]);
  for (let i = 0; i < 5; i++) tuft(s, x + (i % 2 ? 2.5 : -2) + roll(), foot - high * (0.45 + 0.16 * i), 2.2, k.leaf, 0.6, roll);
}

export function tree(name: string): Picture {
  const k = TREES[name], w = Math.round((k.wide + 11) * PER), sky = Math.round((k.high + 1) * PER), h = sky + Math.round((k.root + 1.9) * PER), s = new Sheet(w, h), roll = dice(name.length * 7919 + 5);
  const x = Math.round((k.wide / 2 + 1.5) * PER), g = sky, top = g - k.high * PER, mid = g - ((k.high + k.bole * 0.55) / 2) * PER, up = mid - top, half = (k.wide / 2) * PER;
  const inside = (px: number, py: number, by = 1) => ((px - x) / (half * by)) ** 2 + ((py - mid) / (up * by)) ** 2 < 1;
  // ground
  for (let j = g; j < h; j++) for (let i = 0; i < w; i++) {
    const d = (j - g) / PER, wet = d > k.root + 1.2 + 0.06 * Math.sin(i / 9);
    s.now = wet ? "water" : "ground";
    const c = d < 0.35 ? 0 : d < 1 ? 1 : d < 2 ? 2 : 3;
    s.set(i, j, wet && (i + j) % 2 ? WATER : SOIL[Math.max(0, Math.min(4, c + (roll() < 0.12 ? 1 : 0) - (roll() < 0.08 ? 1 : 0)))]);
  }
  s.now = "ground";
  for (let i = 0; i < 26; i++) { const a = roll() * w, b = g + (0.7 + roll() * (k.root + 0.6)) * PER; for (const [u, v] of [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1]]) s.set(a + u, b + v, v ? "#8d8372" : "#bfb5a1"); }
  roots(s, x, g, k, roll);
  // far leaves, wood, near leaves
  s.now = "leaves";
  const spread = (n: number, by: number) => Array.from({ length: n }, () => { const a = roll() * 6.283, r = Math.sqrt(roll()) * by; return [x + Math.cos(a) * r * half, mid + Math.sin(a) * r * up] as [number, number]; });
  const under = (a: number, b: number) => Math.abs(a - x) < half * 0.62 && b > mid + up * 0.28; // where the big limbs show
  for (const [a, b] of spread(230, 0.86)) if (!under(a, b)) tuft(s, a, b, k.clump * PER * 0.75, k.leaf, -1.9, roll);
  s.now = "wood";
  const tips: [number, number, number][] = [], t = (k.thick / 2) * PER * 1.15;
  for (let y = 0; y < k.bole * PER; y++) {
    const n = t * (1 + 0.9 * Math.exp(-y / 4) + 0.25 * Math.exp((y - k.bole * PER) / 5));
    for (let u = -Math.round(n); u <= n; u++) { const lit = -u / n + (((u + 40) % 3 === 0 ? -0.7 : 0.1) + (roll() - 0.5) * 0.5); s.set(x + u, g - y, k.bark[Math.max(0, Math.min(4, Math.round(2 + 1.5 * lit)))]); }
  }
  for (const a of k.limbs) limb(s, x + Math.sin(a) * t * 0.7, g - k.bole * PER + Math.abs(a) * 3, a, (Math.abs(a) > 1 ? 0.72 : 0.55) * half, t * (0.62 - 0.14 * Math.abs(a)), 0, k, roll, tips, (p, q) => inside(p, q, 0.93) && q < g - 2.2 * PER);
  const near = tips.filter(([, , d]) => d > 1).map(([a, b]) => [a, b] as [number, number]);
  for (let i = 0; i < 40; i++) { const a = -0.42 + (i / 39) * 3.98, r = 0.82 + 0.12 * roll(); near.push([x - Math.cos(a) * half * r, mid - Math.sin(a) * up * r]); }
  near.push(...spread(46, 0.72));
  s.now = "leaves";
  near.sort((a, b) => a[1] - b[1]);
  for (const [a, b] of near) if (roll() > (under(a, b) ? 0.86 : k.gaps)) tuft(s, a, b, k.clump * PER * (0.5 + 0.35 * roll()), k.leaf, 0.75 * ((mid - b) / up) - 0.1, roll);
  // grass, a young one and what eats it
  s.now = "ground";
  for (let i = 0; i < w; i++) { s.set(i, g, GRASS[(i * 7) % 3]); if (roll() < 0.5) s.set(i, g - 1, GRASS[i % 2]); }
  const sx = w - 5 * PER;
  s.now = "young"; young(s, sx, g - 1, 1.7 * PER, k, roll); s.now = "deer"; hind(s, sx + 6, g - 1);
  const at: Picture["at"] = { top: [x + half * 0.1, top + up * 0.22, "leaves"], leaves: [x - half * 0.6, mid - up * 0.05, "leaves"], seed: [x + half * 0.66, mid + up * 0.12, "leaves"], trunk: [x + t * 0.5, g - (k.bole + 0.9) * PER, "wood"], bark: [x, g - 1.3 * PER, "wood"],
    young: [sx, g - 1.4 * PER, "young"], deer: [sx + 14, g - 7, "deer"], roots: [x + k.reach * PER * 0.42, g + k.root * PER * 0.6, "ground"], water: [x + 6, h - 4, "water"], soil: [x - k.reach * PER * 0.6, g + 1.1 * PER, "ground"] };
  return { w, h, px: s.px, part: s.part, at, ground: g };
}
