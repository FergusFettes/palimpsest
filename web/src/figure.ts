// Pixel drawings of what the profiles tell of: worked out here, cell by cell, the same every time. PER cells to a metre for trees.
export const PER = 8;
/** part: what each cell belongs to; at: the spots boxes hang on, each on a part. */
export type Picture = { w: number; h: number; px: (string | null)[]; part: string[]; at: Record<string, [number, number, string]>; ground: number };

/** What tells one kind of tree from another by its shape. Lengths in m. */
type Tree = {
  high: number; wide: number; bole: number; thick: number; // height, crown across, first fork, trunk at breast height
  limbs: number[]; bend: number; droop: number; // angles of the first limbs from straight up, how crooked, how much they fall away
  clump: number; gaps: number; leaf: string[]; bark: string[]; root: number; reach: number; // tuft of leaves, sky between them; roots down and out
  low?: number; shape?: [number, number][]; // where the crown begins; its half width at shares of its height, foot to top. Without them, a round crown
  way?: "forks" | "leader" | "bush"; hang?: number; high_bark?: string[]; fleck?: string; foot?: number; stems?: number[]; cones?: string; marsh?: boolean; // how it is built; twigs hanging (m); bark of the upper trunk; dark marks on it; sprouts round the foot; more trunks, by their lean; its cones; water beside it
};
const TREES: Record<string, Tree> = {
  oak: { high: 19, wide: 21, bole: 3.4, thick: 1.15, limbs: [-1.42, -1.0, -0.52, -0.1, 0.36, 0.82, 1.36], bend: 0.3, droop: 0.012, clump: 1.35, gaps: 0.2,
    leaf: ["#26381f", "#34501f", "#4a6a28", "#6d7d2a", "#8b9a3a", "#aebb58"], bark: ["#2e241c", "#46382b", "#64523f", "#857058", "#a49078"], root: 1.9, reach: 9 },
  hazel: { high: 5.6, wide: 6.4, bole: 0.3, thick: 0.2, limbs: [-0.62, -0.46, -0.33, -0.21, -0.1, 0.02, 0.13, 0.25, 0.38, 0.52, 0.66], bend: 0.12, droop: 0.01, clump: 0.55, gaps: 0.3, way: "bush", low: 1.1,
    shape: [[0, 0.45], [0.3, 0.86], [0.6, 1], [0.85, 0.72], [1, 0.25]], leaf: ["#2f4a22", "#42642a", "#5c8433", "#78a040", "#97ba55", "#b9d077"], bark: ["#3a2c22", "#59463a", "#7b6453", "#9c8471", "#bda792"], root: 1.3, reach: 3.2 },
  birch: { high: 18, wide: 9.5, bole: 4.5, thick: 0.34, limbs: [0.62], bend: 0.16, droop: 0.03, clump: 0.62, gaps: 0.34, way: "leader", hang: 2.3, low: 3.4,
    shape: [[0, 0.5], [0.2, 0.92], [0.42, 1], [0.7, 0.66], [0.9, 0.3], [1, 0.08]], leaf: ["#3d5a26", "#547730", "#70953c", "#8fb04c", "#afc964", "#cddc8a"], bark: ["#6e6a66", "#a9a6a0", "#d2cfc7", "#ebe8e0", "#fbf9f3"], fleck: "#2b2624", root: 1.2, reach: 5.5 },
  pine: { high: 21, wide: 11.5, bole: 11.5, thick: 0.66, limbs: [1.3], bend: 0.34, droop: -0.02, clump: 1.0, gaps: 0.36, way: "leader", low: 12,
    shape: [[0, 0.42], [0.18, 0.78], [0.4, 0.72], [0.62, 1], [0.85, 0.86], [1, 0.5]], leaf: ["#1d3a34", "#29514a", "#39685c", "#4f8070", "#6d9a84", "#93b79b"], bark: ["#35261f", "#543f34", "#75594a", "#967767", "#b39584"], high_bark: ["#7a3c1e", "#a4552b", "#c8703a", "#df8f55", "#efb27c"], root: 1.9, reach: 7 },
  elm: { high: 24, wide: 17, bole: 4.2, thick: 0.95, limbs: [-0.74, -0.46, -0.2, 0.06, 0.3, 0.56, 0.84], bend: 0.16, droop: 0.02, clump: 1.15, gaps: 0.26, way: "forks", low: 5.4,
    shape: [[0, 0.5], [0.22, 0.7], [0.42, 0.78], [0.66, 1], [0.84, 0.9], [1, 0.42]], leaf: ["#1f3a24", "#2d5230", "#40703b", "#5a8b48", "#7ba65c", "#a3c47c"], bark: ["#2b2724", "#443e39", "#625a52", "#81786e", "#a39a8e"], root: 1.6, reach: 8 },
  lime: { high: 26, wide: 12.5, bole: 3.6, thick: 0.85, limbs: [0.95], bend: 0.14, droop: 0.035, clump: 1.05, gaps: 0.1, way: "leader", low: 3, foot: 14,
    shape: [[0, 0.62], [0.14, 0.94], [0.34, 1], [0.6, 0.86], [0.82, 0.58], [1, 0.12]], leaf: ["#35501f", "#4c6d28", "#6a8c33", "#8ba843", "#adc35c", "#cfdc85"], bark: ["#2f2b28", "#4b4641", "#6a645d", "#89827a", "#aaa399"], root: 1.7, reach: 7 },
  beech: { high: 27, wide: 22, bole: 6.2, thick: 1.15, limbs: [-1.05, -0.66, -0.36, -0.1, 0.18, 0.46, 0.8, 1.12], bend: 0.09, droop: 0.015, clump: 1.2, gaps: 0.12, way: "forks", low: 6.6,
    shape: [[0, 0.72], [0.16, 0.96], [0.36, 1], [0.6, 0.9], [0.8, 0.68], [0.93, 0.4], [1, 0.14]], leaf: ["#27471f", "#3a6426", "#548433", "#74a545", "#9bc364", "#c5dd92"], bark: ["#565a58", "#727673", "#8e928e", "#a8aca6", "#c3c6be"], root: 1.0, reach: 8.5 },
  alder: { high: 14, wide: 6.6, bole: 1.8, thick: 0.36, limbs: [1.05], bend: 0.1, droop: 0, clump: 0.62, gaps: 0.22, way: "leader", low: 1.7, stems: [-0.13, 0.15], cones: "#2a1c14", marsh: true,
    shape: [[0, 0.6], [0.14, 0.96], [0.3, 1], [0.6, 0.66], [0.85, 0.32], [1, 0.07]], leaf: ["#17301f", "#234328", "#325a34", "#467341", "#619054", "#88ad72"], bark: ["#1f1a18", "#352d29", "#4e443e", "#695d55", "#877a70"], root: 1.0, reach: 4 },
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
  const x = Math.round((k.wide / 2 + 1.5) * PER), g = sky, top = g - k.high * PER, mid = g - ((k.high + (k.low ?? k.bole * 0.55)) / 2) * PER, up = mid - top, half = (k.wide / 2) * PER;
  /** Half the crown's width at a height, 1 at its widest. */
  const wide = (py: number) => {
    const f = (mid + up - py) / (2 * up), i = k.shape!.findIndex(([a]) => a >= f);
    if (f < 0 || i < 0) return 0;
    const [a, b] = k.shape![Math.max(0, i - 1)], [c, d] = k.shape![i];
    return c > a ? b + ((d - b) * (f - a)) / (c - a) : d;
  };
  const inside = (px: number, py: number, by = 1) => (k.shape ? Math.abs(px - x) < half * by * wide(mid + (py - mid) / by) : ((px - x) / (half * by)) ** 2 + ((py - mid) / (up * by)) ** 2 < 1);
  // ground
  for (let j = g; j < h; j++) for (let i = 0; i < w; i++) {
    const d = (j - g) / PER, wet = d > k.root + 1.2 + 0.06 * Math.sin(i / 9);
    s.now = wet ? "water" : "ground";
    const c = d < 0.35 ? 0 : d < 1 ? 1 : d < 2 ? 2 : 3;
    s.set(i, j, wet && (i + j) % 2 ? WATER : SOIL[Math.max(0, Math.min(4, c + (roll() < 0.12 ? 1 : 0) - (roll() < 0.08 ? 1 : 0)))]);
  }
  s.now = "ground";
  for (let i = 0; i < 26; i++) { const a = roll() * w, b = g + (0.7 + roll() * (k.root + 0.6)) * PER; for (const [u, v] of [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1]]) s.set(a + u, b + v, v ? "#8d8372" : "#bfb5a1"); }
  roots(s, x, g, k.fleck ? { ...k, bark: ["#3a302c", "#54463f", "#6e5e55", "#8d7d73", "#b3a79c"] } : k, roll);
  // far leaves, wood, near leaves
  s.now = "leaves";
  const spread = (n: number, by: number) => Array.from({ length: n }, () => {
    if (k.shape) { const b = mid + (2 * roll() - 1) * up * by; return [x + (2 * roll() - 1) * half * wide(b) * by, b] as [number, number]; }
    const a = roll() * 6.283, r = Math.sqrt(roll()) * by; return [x + Math.cos(a) * r * half, mid + Math.sin(a) * r * up] as [number, number];
  });
  const size = k.shape ? (k.wide * (k.high - (k.low ?? 0))) / (21 * 17) / k.clump ** 2 * 1.8 : 1, some = (n: number) => Math.round(n * size); // tufts by the size of the crown
  const under = (a: number, b: number) => (k.way === "forks" || !k.way) && Math.abs(a - x) < half * 0.62 && b > mid + up * 0.28; // where the big limbs show
  for (const [a, b] of spread(some(k.way === "bush" ? 90 : k.hang || k.high_bark ? 120 : 230), 0.86)) if (!under(a, b)) tuft(s, a, b, k.clump * PER * 0.75, k.leaf, -1.9, roll);
  s.now = "wood";
  const tips: [number, number, number][] = [], t = (k.thick / 2) * PER * 1.15;
  const tint = (y: number, lit: number, u: number) => {
    const set = k.high_bark && y > k.bole * PER * (0.36 + 0.12 * roll()) ? k.high_bark : k.bark;
    return k.fleck && (y < 5 ? roll() < 0.6 : Math.sin(y * 1.9 + Math.floor(y / 7)) > 0.86 && u < 1.5) ? k.fleck : set[Math.max(0, Math.min(4, Math.round(2 + 1.5 * lit)))];
  };
  for (const a of k.stems ?? []) limb(s, x + a * 12, g - 1, a, k.high * PER * 0.72, t * 0.7, 2, k, roll, tips, (p, q) => q > mid + up * 0.8 || inside(p, q, 0.95));
  if (k.way === "leader") {
    const end = k.high * PER * 0.93;
    let sway = 0, lean = 0;
    for (let y = 0; y < end; y++) {
      const n = Math.max(0.5, t * (1 - (0.85 * y) / end) + t * 0.9 * Math.exp(-y / 4));
      if (y > k.bole * PER * 0.5) { lean = lean * 0.95 + (roll() - 0.5) * k.bend * 0.3; sway += lean - sway * 0.01; }
      for (let u = -n; u <= n; u += 0.5) s.set(x + sway + u, g - y, tint(y, -u / n + (((Math.round(u) + 40) % 3 === 0 && !k.fleck ? -0.6 : 0.1) + (roll() - 0.5) * 0.5), u));
      if (y > k.bole * PER && y % Math.round((k.hang ? 0.42 : 0.7) * PER) === 0) {
        const f = y / end, side = roll() < 0.5 ? -1 : 1, bark = k.high_bark ?? (k.fleck ? k.bark.map((_, i) => ["#3a302c", "#54463f", "#6e5e55", "#8d7d73", "#b3a79c"][i]) : k.bark);
        limb(s, x + sway, g - y, side * (k.limbs[0] + 0.25 * (roll() - 0.5)) * (1 - 0.45 * f), half * Math.max(0.2, wide(g - y - 6)) * (0.8 + 0.25 * roll()), Math.max(0.6, n * 0.42), 1, { ...k, bark }, roll, tips, (p, q) => inside(p, q, 0.95));
      }
    }
  } else if (k.way === "bush") {
    for (const a of k.limbs) limb(s, x + a * 9 + (roll() - 0.5) * 3, g - 1, a, (k.high * PER * (0.78 + 0.2 * roll())) / Math.cos(a) ** 0.5, 1.1 + 0.6 * roll(), 2, k, roll, tips, (p, q) => q > g - 1.3 * PER || inside(p, q, 0.95));
  } else {
    for (let y = 0; y < k.bole * PER; y++) {
      const n = t * (1 + 0.9 * Math.exp(-y / 4) + 0.25 * Math.exp((y - k.bole * PER) / 5));
      for (let u = -Math.round(n); u <= n; u++) { const lit = -u / n + (((u + 40) % 3 === 0 ? -0.7 : 0.1) + (roll() - 0.5) * 0.5); s.set(x + u, g - y, k.bark[Math.max(0, Math.min(4, Math.round(2 + 1.5 * lit)))]); }
    }
    for (const a of k.limbs) limb(s, x + Math.sin(a) * t * 0.7, g - k.bole * PER + Math.abs(a) * 3, a, (Math.abs(a) > 1 ? 0.72 : 0.55) * half, t * (0.62 - 0.14 * Math.abs(a)), 0, k, roll, tips, (p, q) => (k.shape ? q > mid + up * 0.72 && Math.abs(p - x) < half * 0.6 : false) || (inside(p, q, 0.93) && q < g - 2.2 * PER));
  }
  const near = tips.filter(([, , d]) => d > (k.way === "forks" ? 0 : 1)).map(([a, b]) => [a, b] as [number, number]);
  if (k.shape) for (let i = 0; i < some(60); i++) { const b = mid + up * (0.96 - 1.9 * (i / some(60))); for (const side of [-1, 1]) if (roll() < 0.62) near.push([x + side * half * wide(b) * (0.7 + 0.27 * roll()), b]); }
  else for (let i = 0; i < 40; i++) { const a = -0.42 + (i / 39) * 3.98, r = 0.82 + 0.12 * roll(); near.push([x - Math.cos(a) * half * r, mid - Math.sin(a) * up * r]); }
  near.push(...spread(some(k.shape && !k.hang ? 95 : 46), k.shape ? 0.84 : 0.72));
  s.now = "leaves";
  near.sort((a, b) => a[1] - b[1]);
  for (const [a, b] of near) if (roll() > (under(a, b) ? 0.86 : k.gaps)) tuft(s, a, b, k.clump * PER * (0.5 + 0.35 * roll()), k.leaf, 0.75 * ((mid - b) / up) - 0.1, roll);
  if (k.cones) for (const [a, b] of near) if (roll() < 0.25) for (const [u, v] of [[0, 0], [1, 0], [0, 1], [4, 2], [4, 3]]) s.set(a + u, b + v, k.cones);
  if (k.hang) for (const [a, b] of near) if (roll() < 0.6) { const n = k.hang * PER * (0.35 + 0.65 * roll()); let u = a; for (let y = 0; y < n && b + y < g - 1.6 * PER; y++) { u += (roll() - 0.5) * 0.5; if (roll() < 0.8) s.set(u, b + y, k.leaf[Math.max(0, Math.min(5, Math.round(1.6 + 2.6 * roll() + 0.8 * ((mid - b) / up))))]); if (roll() < 0.3) s.set(u + 1, b + y, k.leaf[3]); } }
  for (let i = 0; i < (k.foot ?? 0); i++) { const off = (roll() + roll() - 1) * 1.9 * PER, u = x + off, n = (0.3 + 1.3 * roll()) * PER * (1 - Math.abs(off) / (2.6 * PER)); for (let y = 0; y < n; y++) s.set(u, g - 1 - y, k.bark[1]); tuft(s, u, g - 1 - n, 2.6, k.leaf, 0.2, roll); }
  // grass, a young one and what eats it
  s.now = "ground";
  for (let i = 0; i < w; i++) { s.set(i, g, GRASS[(i * 7) % 3]); if (roll() < 0.5) s.set(i, g - 1, GRASS[i % 2]); }
  if (k.marsh) for (const [from, to] of [[0, x - 1.6 * PER], [x + 1.7 * PER, x + 4.6 * PER]]) { // pools, and rushes in them
    s.now = "water";
    for (let i = Math.round(from); i < to; i++) { const deep = Math.min(5, (i - from + (from ? 0 : 40)) / 3, (to - i) / 3); for (let j = 0; j < deep; j++) s.set(i, g + j, (i + j * 5) % 11 < 3 && j < 2 ? "#8fb6c9" : WATER); s.px[(g - 1) * w + i] = null; s.part[(g - 1) * w + i] = ""; }
    s.now = "ground";
    for (let i = 0; i < 7; i++) { const u = from + roll() * (to - from), n = 4 + roll() * 6; for (let j = 0; j < n; j++) s.set(u + (j > n * 0.7 ? 1 : 0), g - j, GRASS[(i + j) % 2 ? 2 : 0]); }
  }
  const sx = w - 5 * PER;
  s.now = "young"; young(s, sx, g - 1, 1.7 * PER, k, roll); s.now = "deer"; hind(s, sx + 6, g - 1);
  /** The nearest cell of a part to a place. */
  const on = (px: number, py: number, part: string): [number, number, string] => {
    let best = Infinity, to: [number, number] = [px, py];
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) if (s.part[j * w + i] === part) { const d = (i - px) ** 2 + (j - py) ** 2; if (d < best) { best = d; to = [i, j]; } }
    return [...to, part];
  };
  const side = (f: number) => (k.shape ? half * wide(mid - f * up) : half);
  const bush = k.way === "bush", r = Math.min(k.reach, k.wide / 2 + 1);
  const at: Picture["at"] = { top: on(x + half * 0.1, top + up * 0.22, "leaves"), leaves: on(x - side(0.05) * 0.6, mid - up * 0.05, "leaves"), seed: on(x + side(-0.12) * 0.66, mid + up * 0.12, "leaves"),
    trunk: bush ? on(x + 1.1 * PER, g - 1.3 * PER, "wood") : on(x + t * 0.5, g - (k.bole + 0.9) * PER, "wood"), bark: bush ? on(x - 0.6 * PER, g - 0.6 * PER, "wood") : on(x, g - 1.3 * PER, "wood"),
    young: [sx, g - 1.4 * PER, "young"], deer: [sx + 14, g - 7, "deer"], roots: [x + r * PER * 0.42, g + k.root * PER * 0.6, "ground"], water: [x + 6, h - 4, "water"], soil: [x - r * PER * 0.6, g + 1.1 * PER, "ground"] };
  return { w, h, px: s.px, part: s.part, at, ground: g };
}
