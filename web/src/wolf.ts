// Two wolves, their pups and a hind for size, in heather. FINE cells to a metre.
import { dice, Sheet } from "./figure";
import type { Picture } from "./figure";
import { deer, flesh, plant } from "./stag";
import type { Dot } from "./stag";

const FINE = 100;
type Coat = { back: string[]; side: string[]; far: string[]; pale: string[]; dark: string[] };
const GREY: Coat = { back: ["#25221f", "#36312c", "#4a433b", "#61584d", "#786d5f", "#8f8373"], side: ["#4b4239", "#65594c", "#807160", "#9a8a75", "#b2a28b", "#c7b9a2"], far: ["#2f2a26", "#3f3832", "#51483f", "#63584d", "#75695b", "#867969"], pale: ["#8f8371", "#a89c89", "#c0b5a2", "#d5ccba", "#e6dfd0", "#f2ede1"], dark: ["#151311", "#1d1a18", "#272320", "#322d28", "#3e3832", "#4a433c"] };
const BROWN: Coat = { ...GREY, back: ["#2a211a", "#3f3126", "#574433", "#6f5842", "#876d53", "#9d8366"], side: ["#574434", "#735b45", "#8f7358", "#a88c6e", "#bea486", "#d0ba9e"], far: ["#33291f", "#45382b", "#584838", "#6b5945", "#7d6a54", "#8e7b64"] };
const PUP: Coat = { ...BROWN, side: ["#3f3127", "#564436", "#6d5746", "#846b57", "#9a806a", "#ae957e"], back: ["#241c17", "#352a22", "#483a2f", "#5b4b3d", "#6e5c4c", "#816e5c"] };
type Wolf = { size: number; coat: Coat; head: "ahead" | "howl" | "up"; name: string; pup?: boolean; stride?: number };

function wolf(s: Sheet, ox: number, foot: number, b: Wolf, roll: () => number, flip = 1) {
  const k = FINE * b.size, c = b.coat, leg = b.pup ? 1.25 : 1, st = b.stride ?? 0;
  const put = (dots: Dot[], ink: string[], shift = 0) => flesh(s, ox, foot, k, dots, ink, roll, flip, shift);
  const part = (n: string) => { s.now = `${b.name} ${n}`; };
  const fore = (x: number, step: number, ink: string[], paw: string[]) => { put([[x + 0.05, 0.5, 0.075], [x + 0.03 - step * 0.3, 0.36, 0.042 * leg], [x + 0.02 - step * 0.6, 0.22, 0.03 * leg], [x + 0.02 - step, 0.06, 0.025 * leg]], ink); put([[x + 0.015 - step, 0.03, 0.028 * leg], [x - 0.035 - step, 0.018, 0.022 * leg]], paw); };
  const hind = (x: number, step: number, ink: string[], paw: string[]) => { put([[x, 0.56, 0.115], [x - 0.03, 0.42, 0.085], [x + 0.03 + step * 0.4, 0.3, 0.05 * leg], [x + 0.1 + step * 0.8, 0.21, 0.031 * leg], [x + 0.05 + step, 0.06, 0.026 * leg]], ink); put([[x + 0.045 + step, 0.03, 0.028 * leg], [x - 0.005 + step, 0.018, 0.022 * leg]], paw); };
  const poll: Dot = b.head === "howl" ? [-0.13, 0.86, 0.078] : b.head === "up" ? [-0.17, 0.84, 0.08] : [-0.22, 0.74, 0.08];
  const nose: Dot = b.head === "howl" ? [-0.27, 1.09, 0.022] : b.head === "up" ? [-0.42, 0.79, 0.024] : [-0.47, 0.66, 0.024];
  const mix = (t: number, up = 0, r = 0.05): Dot => [poll[0] + (nose[0] - poll[0]) * t, poll[1] + (nose[1] - poll[1]) * t + up, r];
  part("legs"); fore(0.16, -st, c.far, c.far); hind(0.72, -st, c.far, c.far);
  part("coat"); put([[0.83, 0.62, 0.045], [0.91, 0.5, 0.062], [0.945, 0.36, 0.058], [0.95, 0.25, 0.035]], c.side, -0.7); put([[0.948, 0.27, 0.036], [0.95, 0.19, 0.014]], c.dark);
  part("body");
  put([[0.1, 0.55, 0.15], [0.26, 0.545, 0.158], [0.46, 0.565, 0.135], [0.62, 0.59, 0.118], [0.76, 0.6, 0.118]], c.side);
  put([[0.14, 0.42, 0.045], [0.34, 0.415, 0.035], [0.54, 0.475, 0.03]], c.pale, -0.6);
  put([[0.08, 0.66, 0.05], [0.28, 0.668, 0.045], [0.5, 0.67, 0.038], [0.74, 0.69, 0.034], [0.83, 0.65, 0.03]], c.back, 0.2);
  part("legs"); hind(0.78, st, c.side, c.pale); fore(0.06, st, c.pale, c.pale); put([[0.055, 0.4, 0.012], [0.03 - st * 0.7, 0.2, 0.008]], c.dark);
  part("head"); // ruff first, then the far ear, skull, muzzle, cheek and near ear
  put([[0.12, 0.6, 0.15], [0.0, 0.67, 0.14], [poll[0] * 0.6 + 0.0, (poll[1] + 0.67) / 2, 0.115], [poll[0], poll[1] - 0.01, 0.085]], c.side, -0.2);
  put([[0.05, 0.5, 0.075], [-0.06, 0.6, 0.07], [poll[0] * 0.8, poll[1] - 0.1, 0.05]], c.pale, -0.5);
  const back = b.head === "howl" ? 0.07 : 0.02, ear = (dx: number, ink: string[], r = 1) => put([[poll[0] + 0.02 + dx, poll[1] + 0.045, 0.036 * r], [poll[0] + 0.035 + dx + back * 0.5, poll[1] + 0.1, 0.026 * r], [poll[0] + 0.035 + dx + back, poll[1] + (b.pup ? 0.13 : 0.155), 0.007]], ink);
  ear(-0.045, c.far);
  put([poll, mix(0.25, 0.005, 0.072), mix(0.5, 0, 0.045)], c.side); put([mix(0.45, 0.004, 0.042), mix(0.75, 0.002, 0.033), nose], c.side, 0.3);
  put([mix(0.2, -0.045, 0.034), mix(0.5, -0.028, 0.026), mix(0.88, -0.016, 0.015)], c.pale, -0.3);
  put([mix(0.1, 0.055, 0.02), mix(0.42, 0.036, 0.014)], c.back, 0.4);
  put([nose, mix(1.03, 0.004, 0.018)], c.dark); ear(0.012, c.back);
  const at = (d: Dot): [number, number] => [ox + flip * d[0] * k, foot - d[1] * k], e = at(mix(0.42, 0.022));
  s.set(e[0], e[1], "#120d08"); s.set(e[0] + flip, e[1], "#c99a3c"); s.set(e[0] + 2 * flip, e[1], "#120d08"); s.set(e[0] + flip, e[1] - 1, "#120d08");
  if (!b.pup) { const m = at(mix(0.93, -0.012)), n = at(mix(0.5, -0.02)); for (let i = 0; i <= 14; i++) s.set(m[0] + ((n[0] - m[0]) * i) / 14, m[1] + ((n[1] - m[1]) * i) / 14, "#2a221c"); }
  // guard hairs along the back, the ruff and the thigh
  part("body"); for (let i = 0; i < 260 * b.size; i++) { const x = 0.0 + roll() * 0.84, y = 0.71 - roll() ** 2 * 0.2, n = 3 + roll() * 6; for (let j = 0; j < n; j++) s.set(ox + flip * (x * k + j), foot - y * k + j * 0.35, (y > 0.63 ? c.dark : c.back)[2 + Math.floor(roll() * 3)]); }
  part("coat"); for (let i = 0; i < 150 * b.size; i++) { const x = 0.16 - roll() * 0.2, y = 0.76 - roll() * 0.28, n = 4 + roll() * 6; for (let j = 0; j < n; j++) s.set(ox + flip * (x * k + j * 0.6), foot - y * k + j, (roll() < 0.3 ? c.pale : c.side)[1 + Math.floor(roll() * 4)]); }
}

export function pack(): Picture {
  const w = 506, soil = 26, g = 156, h = g + soil, s = new Sheet(w, h), roll = dice(4418);
  const GREEN = ["#5f7d35", "#7c9644", "#476329", "#8ea653"], HEATH = ["#4b4a33", "#5d5238", "#3d4430"];
  for (let j = g; j < h; j++) for (let i = 0; i < w; i++) { const d = j - g, c = d < 4 ? 0 : d < 11 ? 1 : 2; s.set(i, j, ["#33271e", "#4d3a2a", "#6b5139", "#86694a"][Math.min(3, c + (roll() < 0.12 ? 1 : 0))]); }
  for (let i = 0; i < 46; i++) plant(s, 8 + roll() * 490, g, 8 + roll() * 9, roll() < 0.5 ? GREEN : HEATH, roll);
  deer(s, 358, g + 1, { high: 1.08, antlers: false, mane: 0, head: "up" }, roll, 1, FINE);
  wolf(s, 168, g + 1, { size: 1, coat: BROWN, head: "howl", name: "mate" }, roll);
  wolf(s, 50, g + 1, { size: 1.06, coat: GREY, head: "ahead", name: "wolf", stride: 0.07 }, roll);
  wolf(s, 282, g + 1, { size: 0.42, coat: PUP, head: "up", name: "pup", pup: true }, roll);
  wolf(s, 330, g + 1, { size: 0.4, coat: PUP, head: "ahead", name: "pup2", pup: true, stride: 0.09 }, roll, -1);
  s.now = "";
  for (let i = 0; i < w; i++) { s.set(i, g, GREEN[(i * 7) % 4]); if (roll() < 0.6) s.set(i, g - 1, GREEN[i % 3]); if (roll() < 0.3) s.set(i, g - 2, GREEN[(i + 1) % 3]); }
  for (let i = 0; i < 44; i++) { const x = 6 + roll() * 494; if (roll() < 0.55) plant(s, x, g + 1, 5 + roll() * 6, GREEN, roll); else plant(s, x, g + 1, 7 + roll() * 6, HEATH, roll, roll() < 0.7 ? "#9a5c86" : "#b77aa3"); }
  // whole animals answer as one, but the wolf in front by its parts
  for (let i = 0; i < s.part.length; i++) { const p = s.part[i]; if (p && !p.startsWith("wolf")) s.part[i] = p.split(" ")[0]; }
  const near = (x: number, y: number, p: string): [number, number, string] => {
    let best: [number, number, string] = [x, y, p], far = Infinity;
    s.part.forEach((q, i) => { const d = Math.hypot((i % w) - x, Math.floor(i / w) - y); if (q === p && d < far) { far = d; best = [i % w, Math.floor(i / w), p]; } });
    return best;
  };
  return { w, h, px: s.px, part: s.part, ground: g, at: { head: near(20, 82, "wolf head"), body: near(100, 92, "wolf body"), legs: near(58, 128, "wolf legs"), coat: near(150, 108, "wolf coat"), mate: near(205, 92, "mate"), pup: near(296, 128, "pup"), pup2: near(314, 130, "pup2"), hind: near(416, 70, "hind") } };
}
