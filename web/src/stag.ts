// A stag, a hind and her calf in heather, drawn from rounded limbs and lit from the upper left. PER cells to a metre, finer than for trees.
import { dice, Sheet } from "./figure";
import type { Picture } from "./figure";

export const FINE = 56;
export type Dot = [number, number, number]; // x, y up from the ground, half thickness; metres, facing left, forefeet at 0
const COAT = ["#3d2417", "#5c3620", "#7d4a2b", "#9a6039", "#b57a4b", "#cc9966"], NECK = ["#2c1b13", "#442a1c", "#5d3b27", "#765037", "#8d6748", "#a37d5b"], FAR = ["#24160f", "#331f15", "#452a1b", "#573623", "#69442d", "#7a5237"],
  BELLY = ["#7a5434", "#8d6642", "#a07a52", "#b08b62", "#bd9a70", "#c8a77e"], PALE = ["#8d7455", "#a88d69", "#c4aa83", "#d8c19b", "#e8d6b5", "#f3e7cd"], HORN = ["#4a3b2c", "#6a563f", "#8b7354", "#a98f6b", "#c8b08a", "#e6d6b4"], HOOF = ["#17110d", "#221912", "#2e231a", "#3a2d22", "#48392c", "#574737"];

/** A limb through its dots, thick as they say, each cell shaded by how it faces the light. */
export function flesh(s: Sheet, ox: number, foot: number, k: number, dots: Dot[], ink: string[], roll: () => number, flip = 1, shift = 0) {
  const near = new Map<number, [number, number, number]>(); // cell: how far out of the limb (0 to 1), and which way
  for (let i = 0; i + 1 < dots.length; i++) {
    const [ax, ay, ar] = dots[i], [bx, by, br] = dots[i + 1], steps = Math.max(2, Math.ceil(Math.hypot(bx - ax, by - ay) * k * 2));
    for (let j = 0; j <= steps; j++) {
      const t = j / steps, r = Math.max(0.55, (ar + (br - ar) * t) * k), x = ox + flip * (ax + (bx - ax) * t) * k, y = foot - (ay + (by - ay) * t) * k;
      for (let v = -Math.ceil(r); v <= r; v++) for (let u = -Math.ceil(r); u <= r; u++) {
        const d = Math.hypot(u, v) / r; if (d > 1) continue;
        const c = Math.round(y + v) * s.w + Math.round(x + u), had = near.get(c); if (!had || d < had[0]) near.set(c, [d, u / r, v / r]);
      }
    }
  }
  for (const [c, [, u, v]] of near) {
    const lit = 2.6 - 1.9 * v - 0.75 * u + shift + (roll() - 0.5) * 0.75;
    s.set(c % s.w, Math.floor(c / s.w), ink[Math.max(0, Math.min(5, Math.round(lit)))]);
  }
}

type Beast = { high: number; antlers: boolean; mane: number; head: "up" | "down"; calf?: boolean };
/** One deer; its spots are in metres of a grown stag, scaled by how high it stands. */
export function deer(s: Sheet, ox: number, foot: number, b: Beast, roll: () => number, flip = 1, fine = FINE) {
  const k = (fine * b.high) / 1.22, slim = b.antlers ? 1 : 0.86, leg = b.calf ? 1.12 : 1;
  const put = (dots: Dot[], ink = COAT, shift = 0) => flesh(s, ox, foot, k, dots.map(([x, y, r]) => [x, y, r * slim]), ink, roll, flip, shift);
  const fore = (x: number, ink: string[]) => { put([[x + 0.06, 0.78, 0.12], [x + 0.03, 0.55, 0.062 * leg], [x + 0.02, 0.4, 0.05 * leg], [x + 0.02, 0.36, 0.045 * leg], [x + 0.01, 0.12, 0.03 * leg], [x, 0.07, 0.036 * leg]], ink); put([[x, 0.05, 0.036], [x - 0.03, 0.015, 0.04]], HOOF); };
  const hind = (x: number, ink: string[]) => { put([[x - 0.02, 0.84, 0.18], [x - 0.05, 0.64, 0.12], [x + 0.08, 0.48, 0.062 * leg], [x + 0.11, 0.42, 0.05 * leg], [x + 0.05, 0.14, 0.034 * leg], [x + 0.03, 0.07, 0.038 * leg]], ink); put([[x + 0.03, 0.05, 0.036], [x, 0.015, 0.04]], HOOF); };
  const part = (n: string) => { s.now = b.calf ? "calf" : (b.antlers ? "stag " : "hind ") + n; };
  part("legs"); fore(0.2, FAR); hind(1.08, FAR); part("body");
  // rump patch and tail, then the body over it
  put([[1.27, 0.98, 0.1], [1.29, 0.86, 0.07]], PALE); put([[1.3, 1.02, 0.03], [1.36, 0.88, 0.028]], b.calf ? COAT : PALE, -1);
  put([[0.1, 0.92, 0.19], [0.3, 0.93, 0.235], [0.62, 0.92, 0.235], [0.9, 0.95, 0.215], [1.12, 0.96, 0.2]]);
  put([[0.3, 0.735, 0.035], [0.6, 0.71, 0.032], [0.86, 0.765, 0.03]], BELLY, -0.4);
  part("legs"); hind(1.14, COAT); fore(0.05, COAT); part("body");
  const up = b.head === "up", poll: Dot = up ? [-0.31, 1.44, 0.085] : [-0.52, 0.6, 0.085], nose: Dot = up ? [-0.6, 1.3, 0.034] : [-0.68, 0.33, 0.034];
  const throat = b.mane ? NECK : COAT;
  put(up ? [[0.12, 0.98, 0.2], [-0.04, 1.14, 0.15 + b.mane], [-0.2, 1.31, 0.105 + b.mane], poll] : [[0.08, 0.95, 0.18], [-0.12, 0.86, 0.13], [-0.34, 0.72, 0.095], poll], throat);
  if (b.mane) put([[0.3, 0.99, 0.15], [0.17, 0.86, 0.14], [0.1, 0.74, 0.1]]);
  if (b.mane) for (let i = 0; i < 70; i++) { const t = roll(), x = -0.24 + 0.34 * t + 0.02, y = 1.18 - 0.34 * t + 0.05 * roll(), n = 3 + 5 * roll(); for (let j = 0; j < n; j++) s.set(ox + flip * (x * k - j * 0.35), foot - y * k + j, NECK[1 + Math.floor(roll() * 2.4)]); }
  // far ear, skull, near ear
  part("head");
  const ear = (dx: number, ink: string[]) => put([[poll[0] + 0.03 + dx, poll[1] + 0.05, 0.03], [poll[0] + 0.12 + dx, poll[1] + 0.11, 0.045], [poll[0] + 0.2 + dx, poll[1] + 0.13, 0.014]], ink);
  ear(-0.04, FAR);
  const mid: Dot = [(poll[0] * 0.55 + nose[0] * 0.45), poll[1] * 0.55 + nose[1] * 0.45, 0.062];
  put([poll, mid, nose]); put([[nose[0] + 0.05, nose[1] - (up ? 0.025 : 0), 0.026], [nose[0] + 0.01, nose[1] - (up ? 0.02 : 0), 0.026]], PALE, -1); put([[nose[0] - 0.02, nose[1], 0.017], [nose[0] - 0.012, nose[1] + 0.012, 0.015]], HOOF);
  part("antlers");
  if (b.antlers) for (const [far, ink] of [[1, HORN.map((_, i) => HORN[Math.max(0, i - 2)])], [0, HORN]] as [number, string[]][]) {
    const dx = far * -0.13, base: [number, number] = [poll[0] + 0.015 + dx * 0.4, poll[1] + 0.07], at = (x: number, y: number, r: number): Dot => [base[0] + dx * y + x, base[1] + y, r];
    put([at(0, 0, 0.034), at(0.1, 0.14, 0.026), at(0.2, 0.34, 0.023), at(0.21, 0.56, 0.021), at(0.13, 0.76, 0.017)], ink);
    for (const [a, c, r] of [[at(0.01, 0.02, 0.022), at(-0.17, 0.05, 0.016), [0.24, 0.17]], [at(0.05, 0.09, 0.02), at(-0.09, 0.15, 0.014), [0.15, 0.27]], [at(0.2, 0.36, 0.02), at(0.06, 0.4, 0.014), [0.01, 0.53]]] as [Dot, Dot, [number, number]][]) put([a, c, [base[0] + dx * r[1] - (r[0] > 0.02 ? r[0] : -r[0]) , base[1] + r[1], 0.008]], ink);
    put([at(0.17, 0.68, 0.018), at(0.25, 0.84, 0.007)], ink); put([at(0.13, 0.76, 0.017), at(0.02, 0.9, 0.007)], ink); put([at(0.13, 0.76, 0.016), at(0.14, 0.95, 0.007)], ink);
  }
  part("head"); ear(0, throat);
  const e: [number, number] = [ox + flip * (poll[0] * 0.72 + nose[0] * 0.28) * k, foot - (poll[1] * 0.72 + nose[1] * 0.28 + (up ? 0.026 : 0.01)) * k - (up ? 0 : 1)];
  s.set(e[0], e[1], "#120c08"); s.set(e[0] + 1, e[1], "#120c08"); s.set(e[0], e[1] - 1, "#d9b88a"); if (!b.calf) { s.set(e[0], e[1] + 1, "#120c08"); s.set(e[0] + 1, e[1] + 1, "#2a1a10"); }
  if (b.calf) for (let i = 0; i < 34; i++) { const x = 0.12 + roll() * 1.05, y = 0.9 + roll() * 0.2; s.set(ox + flip * x * k, foot - y * k, PALE[4]); }
}

/** A tussock of grass or a sprig of heather. */
export function plant(s: Sheet, x: number, g: number, high: number, ink: string[], roll: () => number, tip = "") {
  for (let i = 0; i < 9; i++) { const lean = (roll() - 0.5) * 0.9, n = high * (0.5 + 0.5 * roll()), c = ink[Math.floor(roll() * ink.length)]; for (let j = 0; j < n; j++) s.set(x + (i - 4) * 0.8 + lean * j, g - j, tip && j > n * 0.55 ? tip : c); }
}

export function herd(): Picture {
  const w = 400, high = 2.62, soil = 26, g = Math.round(high * FINE), h = g + soil, s = new Sheet(w, h), roll = dice(1207);
  const GREEN = ["#5f7d35", "#7c9644", "#476329", "#8ea653"], HEATH = ["#4b4a33", "#5d5238", "#3d4430"];
  for (let j = g; j < h; j++) for (let i = 0; i < w; i++) { const d = j - g, c = d < 4 ? 0 : d < 11 ? 1 : 2; s.set(i, j, ["#33271e", "#4d3a2a", "#6b5139", "#86694a"][Math.min(3, c + (roll() < 0.12 ? 1 : 0))]); }
  // a stream at the right that the ground dips to, and a young birch bitten to the reach
  const water = 378;
  for (let j = 0; j < 11; j++) for (let i = water - 6 + Math.round(j * 1.3); i < w; i++) s.px[(g + j) * w + i] = j < 3 ? null : j === 3 ? "#a9c9d8" : ["#5c8fae", "#4f82a3", "#6a9bb8"][(i + j * 2) % 3 === 0 ? 0 : (i >> 2) % 3];
  for (let j = 3; j < 11; j++) for (let i = water; i < w; i++) s.part[(g + j) * w + i] = "water";
  s.now = "tree";
  const tree = 13, stem = ["#cfcabd", "#e6e2d6", "#a9a294"], leaf = ["#4a6a28", "#6d8a35", "#8fae4a"];
  for (let y = 0; y < 2.5 * FINE; y++) { const x = tree + Math.sin(y / 23) * 1.6; s.set(x, g - y, stem[y % 9 === 0 ? 2 : 1]); s.set(x + 1, g - y, y % 7 === 0 ? "#3f3a33" : stem[0]); }
  for (let i = 0; i < 170; i++) { const y = (0.35 + roll() * 2.2) * FINE, low = y < 1.75 * FINE; if (low && roll() < 0.93) { if (i % 3) continue; const side = roll() < 0.5 ? -1 : 1; for (let j = 0; j < 3; j++) s.set(tree + side * (j + 1), g - y - j * 0.6, "#7b6f5e"); continue; }
    const cx = tree + (roll() - 0.5) * (low ? 8 : 21) * (low ? 1 : 1.2 - 0.35 * (y / (2.5 * FINE))); for (let v = -2; v <= 2; v++) for (let u = -3; u <= 3; u++) if (Math.hypot(u / 1.4, v) < 1.9 + roll() * 0.6) s.set(cx + u, g - y + v, leaf[v < 0 ? (roll() < 0.6 ? 2 : 1) : roll() < 0.6 ? 0 : 1]); }
  s.now = "";
  for (let i = 0; i < 38; i++) plant(s, 30 + roll() * 335, g, 5 + roll() * 6, roll() < 0.5 ? GREEN : HEATH, roll, "");
  deer(s, 212, g + 1, { high: 1.08, antlers: false, mane: 0, head: "down" }, roll, 1);
  deer(s, 74, g + 1, { high: 1.22, antlers: true, mane: 0.035, head: "up" }, roll, 1);
  deer(s, 322, g + 1, { high: 0.68, antlers: false, mane: 0, head: "up", calf: true }, roll, 1);
  s.now = "";
  for (let i = 0; i < water - 4; i++) { s.set(i, g, GREEN[(i * 7) % 4]); if (roll() < 0.6) s.set(i, g - 1, GREEN[i % 3]); if (roll() < 0.3) s.set(i, g - 2, GREEN[(i + 1) % 3]); }
  for (let i = 0; i < 36; i++) { const x = 24 + roll() * 345; if (roll() < 0.55) plant(s, x, g + 1, 4 + roll() * 5, GREEN, roll); else plant(s, x, g + 1, 6 + roll() * 5, HEATH, roll, roll() < 0.7 ? "#9a5c86" : "#b77aa3"); }
  const at: Picture["at"] = { antlers: [69, g - 118, "stag antlers"], mouth: [52, g - 78, "stag head"], body: [100, g - 48, "stag body"], coat: [126, g - 60, "stag body"], legs: [77, g - 27, "stag legs"], tree: [tree + 1, g - 84, "tree"], grazing: [185, g - 26, "hind head"], belly: [246, g - 42, "hind body"], calf: [342, g - 28, "calf"], stream: [390, g + 6, "water"] };
  return { w, h, px: s.px, part: s.part, at, ground: g };
}
