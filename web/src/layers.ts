// Turning numbers into the pictures on the map.
import { app } from "./app.svelte";
import type { Atlas } from "./atlas.js";
import { herder } from "./herder.svelte";
import { RAMPS } from "./ramps";
import type { Layer, World } from "./types";
import { MONTH, rgb, strong } from "./util";

export { RAMPS };
export const GROUPS = ["Forest", "Ground plants", "Deer", "Storms", "Fire", "Water", "Climate", "Ground"];
export const NONE = 65535;

const lively = new WeakMap<Layer, { of: unknown; solo: number | null; v: Float32Array }>();
/** One number a cell, NaN where there is none. */
export function values(l: Layer, kind = app.kind): Float32Array {
  if (!l.live) return still(l, l.kinds ? kind : 0);
  const of = l.live === "basal" ? app.E : app.F, solo = l.live === "basal" ? app.solo : null, had = lively.get(l);
  if (had && had.of === of && had.solo === solo) return had.v;
  const v = living(l);
  lively.set(l, { of, solo, v });
  return v;
}

function living(l: Layer): Float32Array {
  if (l.live === "herd") return herder.density(app.F!);
  const W = app.W!, { land } = W;
  if (l.live === "basal") {
    const T = W.detail.labels.length, { E, solo } = app;
    return Float32Array.from(E!.total, (v, i) => (!land[i] ? NaN : v * l.step * (solo === null ? 1 : E!.share[i * T + solo] / 255)));
  }
  return Float32Array.from((app.F as unknown as Record<string, Uint8Array>)[l.live!], (v, i) => (land[i] && v !== l.none ? v * l.step : NaN));
}

function still(l: Layer, kind: number): Float32Array {
  const c = app.W!.c, month = l.months ? app.month : 0, at = 13 * kind + month, skip = 12 * kind * c, data = l.data!, memo = (l.memo ??= {});
  if (memo[at]) return memo[at];
  const out = new Float32Array(c), get = (m: number, i: number) => { const v = data[skip + m * c + i]; return v === NONE ? NaN : l.lo + v * l.step; };
  for (let i = 0; i < c; i++)
    if (month >= 0) out[i] = get(month, i);
    else { let s = 0; for (let m = 0; m < 12; m++) s += get(m, i); out[i] = l.agg === "mean" ? s / 12 : s; }
  return (memo[at] = out);
}

/** Lowest and highest value of the colours, so that every month is drawn on one scale. */
export function range(l: Layer): [number, number] {
  if (l.live === "blown" || l.live === "fallen" || l.live === "herd") { // fitted, so a mild storm shows
    const most = values(l).reduce((m, v) => (v > m ? v : m), 0);
    return [0, [2, 5, 10, 20, 50, 100, 200].find((v) => v >= most) ?? l.max!];
  }
  if (l.live) return [0, l.live === "basal" && app.solo !== null ? Math.max(5, l.max! / 2) : l.max!];
  if (l.kinds) return [0, (app.most[l.key] = Math.max(app.most[l.key] ?? 0, l.lo + (NONE - 1) * l.step))]; // one scale for every kind, month and year seen
  const k = l.months && app.month >= 0 ? "month" : "year", spans = (l.spans ??= {});
  if (spans[k]) return spans[k];
  const v = k === "month" ? Float32Array.from(l.data!).filter((x) => x !== NONE).map((x) => l.lo + x * l.step) : values(l).filter(Number.isFinite);
  v.sort();
  let a = v[(v.length * 0.01) | 0] ?? 0, b = v[Math.min(v.length - 1, (v.length * 0.99) | 0)] ?? 1;
  const least = (l.span || 0) * (l.agg === "sum" && k === "year" ? 4 : 1);
  if (l.ramp === "balance") { b = Math.max(Math.abs(a), Math.abs(b), least); a = -b; }
  else if (b - a < least) { const lo = (a + b - least) / 2; a = l.lo >= 0 ? Math.max(0, lo) : lo; b = a + least; }
  return (spans[k] = [a, b]);
}

/** The mean of each month over the land. */
export const monthly = (l: Layer, { c, land }: World) =>
  ((l.means ??= {})[l.kinds ? app.kind : 0] ??= MONTH.map((_, m) => {
    let s = 0, n = 0;
    for (let i = 0; i < c; i++) { const v = l.data![((l.kinds ? 12 * app.kind : 0) + m) * c + i]; if (v !== NONE && land[i]) { s += v; n++; } }
    return l.lo + (s / Math.max(1, n)) * l.step;
  }));

const LUT: Record<string, Uint8Array> = {};
const lut = (n: string) =>
  (LUT[n] ??= (() => {
    const c = RAMPS[n].map(rgb), t = new Uint8Array(768);
    for (let i = 0; i < 256; i++) { const q = (i / 255) * (c.length - 1), a = Math.min(c.length - 2, q | 0); for (let k = 0; k < 3; k++) t[3 * i + k] = c[a][k] + (c[a + 1][k] - c[a][k]) * (q - a); }
    return t;
  })());

/** Bytes to fill and hand to the graphics card, which copies them. */
const rooms: Record<string, Uint8Array> = {};
const room = (k: string, n: number) => (rooms[k]?.length === n ? rooms[k] : (rooms[k] = new Uint8Array(n)));

/** Send the current layer to the map. `fading` when time is running and the last year should fade into this one. */
export function paint(fading = false) {
  if (!app.map) return;
  if (app.map.twin) { app.map.twin.keep(); one(app.map.twin, app.second, fading); }
  one(app.map, app.layer, fading);
}

function one(map: Atlas, l: Layer | null | undefined, fading: boolean) {
  const { W, F, E } = app;
  if (!W || !F || !E || !l) return;
  const { nx, ny, c } = W, smooth = !map.show.cells;
  if (l.key === "forest") {
    const cover = room("cover", 4 * c); // cover, height, burned
    for (let i = 0; i < c; i++) { cover[4 * i] = W.land[i] ? F.cover[i] : 0; cover[4 * i + 1] = F.height[i]; cover[4 * i + 2] = F.burned ? F.burned[i] : 0; }
    const lit = app.lit === null ? -1 : W.detail.labels.indexOf(app.lit);
    if (map.drew !== E || map.lit !== lit) { map.drew = E; map.lit = lit; map.next("uTree", 4 * nx, 4 * ny, "c", dots(W, E.share, lit), false); }
    map.next("uCover", nx, ny, "c", cover, smooth);
    if (!fading) map.fade.uCover = map.fade.uTree = 1;
    map.mode = 0;
  } else {
    const v = values(l), out = room("flat", 4 * c).fill(0), put = (i: number, r: number, g: number, b: number) => { const o = 4 * i; out[o] = r; out[o + 1] = g; out[o + 2] = b; out[o + 3] = 255; };
    if (l.colours) {
      const C = l.colours.map(rgb);
      for (let i = 0; i < c; i++) if (Number.isFinite(v[i])) { const q = C[v[i]] ?? [160, 160, 160]; put(i, q[0], q[1], q[2]); }
    } else {
      const [a, b] = range(l), t = lut(l.ramp!);
      for (let i = 0; i < c; i++) if (Number.isFinite(v[i])) { const q = 3 * Math.max(0, Math.min(255, (((v[i] - a) / (b - a)) * 255) | 0)); put(i, t[q], t[q + 1], t[q + 2]); }
    }
    map.put("uCol", nx, ny, "c", out, !l.colours && smooth);
    map.mode = 1;
  }
  map.draw();
}

const DEAL = [0, 9, 3, 12, 6, 15, 1, 10, 4, 13, 7, 2, 11, 5, 14, 8];
/** The shape of each kind up close: 1 pointed, 2 low and many-stemmed, 3 thin; the rest are broad. */
const SHAPE: Record<string, number> = { pine: 1, juniper: 1, hazel: 2, willow: 2, holly: 2, birch: 3, aspen: 3, rowan: 3 };
const GREY = [196, 197, 188];
/** Sixteen dots a cell, dealt out by each species' share of basal area. With one species `lit` the others are grey, and it has a dot wherever it stands. */
function dots({ nx, ny, c, rgb: C, detail }: World, share: Uint8Array, lit = -1) {
  const own = lit < 0 ? GREY : strong(C[lit]);
  const T = C.length, out = room("dots", 64 * c);
  for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) {
    const i = y * nx + x, turn = (x * 7 + y * 11) % 16, m = [0, 0, 0];
    let t = 0, s = share[i * T], all = 0;
    for (let k = 0; k < T; k++) { const v = share[i * T + k]; all += v; for (let j = 0; j < 3; j++) m[j] += v * C[k][j]; }
    for (let k = 0; k < 16; k++) {
      const want = ((k + 0.5) / 16) * all;
      while (t < T - 1 && s < want) s += share[i * T + ++t];
      const here = lit >= 0 && (t === lit || (!k && share[i * T + lit] > 0));
      const d = (DEAL[k] + turn) % 16, o = 4 * ((y * 4 + (d >> 2)) * 4 * nx + x * 4 + (d & 3)), q = C[t];
      for (let j = 0; j < 3; j++) out[o + j] = lit >= 0 ? (all && here ? own[j] : GREY[j]) : all ? 0.5 * q[j] + (0.5 * m[j]) / all : [150, 160, 95][j];
      out[o + 3] = all ? 85 * (SHAPE[detail.labels[here ? lit : t]] ?? 0) : 0;
    }
  }
  return out;
}

const bands = (c: string[]) => `linear-gradient(90deg,${c.map((v, i) => `${v} ${20 * i}% ${20 * i + 20}%`)})`;
export const swatch = (l: Layer, W: World) =>
  l.colours ? bands(l.colours.slice(1, 6)) : l.ramp ? `linear-gradient(90deg,${RAMPS[l.ramp]})` : bands(["birch", "oak", "elm", "lime", "pine"].map((t) => W.detail.colours[W.detail.labels.indexOf(t)] || "#7fa650"));
