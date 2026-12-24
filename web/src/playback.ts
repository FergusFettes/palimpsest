// A finished run of the whole country, played back: two maps on one clock.
import { ask, bin } from "./server";
import { KINDS, LAYERS, RAMPS } from "./ramps";
import { rgb } from "./util";

export type About = { key: string; label: string; type: "u1" | "u2" | "i2"; group?: string; text?: string; none?: number; labels?: string[]; colours?: string[]; lo: number; step: number; unit: string; max: number; ramp: string; digits?: number };
export type Head = { nx: number; ny: number; west: number; north: number; cell_m: number; title: string; credit: string; faults: string; layers: About[]; years_bp: number[]; cells: number; elevation: boolean; events: Event[] };
export type Event = { bp: number; east: number; north: number; kind: string; text: string; path?: [number, number][]; km2?: number };
export type Entry = { name: string; title: string; frames: number };
/** Pollen counted at a site against what a run would shed there: shares of trees, by the older end of each span of years. */
export type Pollen = { trees: string[]; step: number; credit: string; sites: { site: string; east: number; north: number; times: { bp: number; seen: number[]; made: number[]; miss: number }[] }[] };
type Raw = Uint8Array | Uint16Array | Int16Array;
export type Run = { name: string; h: Head; cell: Int32Array; land: Uint8Array; at: Int32Array; shade: Float32Array; data: Map<string, Promise<Raw>>; means: Record<string, (number | null)[]>; over: string; pollen: Pollen | null };

const KEPT = 6; // layers of one run held at once; one is up to 55 MB
const runs = new Map<string, Promise<Run>>();
let relief: Promise<{ nx: number; ny: number; x0: number; y1: number; z: Uint16Array }> | null = null;

const ground = () => (relief ??= bin<{ nx: number; ny: number; x0: number; y1: number }>("/britain").then((r) => ({ ...r!.h, z: r!.take16(r!.h.nx * r!.h.ny) })));

export function open(name: string): Promise<Run> {
  if (!runs.has(name)) runs.set(name, (async () => {
    const [r, g, pollen] = await Promise.all([bin<Head>("/history", { name }), ground(), ask<Pollen | null>("/history-pollen", { name }).catch(() => null)]), h = r!.h, n = h.cells;
    for (const a of h.layers) { a.ramp = LAYERS[a.key] ?? a.ramp; a.colours = a.labels?.map((l, i) => KINDS[l] ?? a.colours![i]); }
    const bytes = r!.take(4 * n), cell = new Int32Array(bytes.slice().buffer), land = r!.take(n * h.years_bp.length), own = h.elevation ? new Int16Array(r!.take16(n).buffer) : null;
    const at = new Int32Array(h.nx * h.ny).fill(-1), shade = new Float32Array(n);
    cell.forEach((v, i) => (at[v] = i));
    const z = (x: number, y: number) => {
      if (own) { const i = x < 0 || y < 0 || x >= h.nx || y >= h.ny ? -1 : at[y * h.nx + x]; return i < 0 ? NaN : own[i]; }
      const c = Math.floor((h.west + (x + 0.5) * h.cell_m - g.x0) / 1000), k = Math.floor((g.y1 - h.north + (y + 0.5) * h.cell_m) / 1000);
      return c < 0 || k < 0 || c >= g.nx || k >= g.ny ? 100 : g.z[k * g.nx + c];
    };
    cell.forEach((v, i) => {
      const x = v % h.nx, y = (v / h.nx) | 0, m = z(x, y), or = (k: number) => (Number.isNaN(k) ? m : k), d = or(z(x + 1, y)) - or(z(x - 1, y)) + or(z(x, y + 1)) - or(z(x, y - 1)); // light from the north-west
      shade[i] = 1 - Math.max(-0.16, Math.min(0.26, d / 1100));
    });
    return { name, h, cell, land, at, shade, data: new Map(), means: {}, over: "", pollen };
  })());
  runs.get(name)!.catch(() => runs.delete(name));
  return runs.get(name)!;
}

export function layer(run: Run, a: About): Promise<Raw> {
  const had = run.data.get(a.key);
  run.data.delete(a.key);
  const got = had ?? bin("/history-layer", { name: run.name, key: a.key }).then((r) => {
    const n = run.h.cells * run.h.years_bp.length;
    if (a.type === "u1") return r!.take(n);
    const v = r!.take16(n);
    return a.type === "i2" ? new Int16Array(v.buffer) : v;
  });
  run.data.set(a.key, got);
  got.catch(() => run.data.delete(a.key));
  if (run.data.size > KEPT) run.data.delete(run.data.keys().next().value!);
  return got;
}

export async function means(run: Run, keys: string[]) {
  const want = keys.filter((k) => !run.means[k]);
  if (want.length) { const r = await ask<{ over: string; means: Run["means"] }>("/history-means", { name: run.name, keys: want }); Object.assign(run.means, r.means); run.over = r.over; }
  return keys.map((k) => run.means[k]);
}

const floors = new WeakMap<About, number>();
/** The value at the left end of the colours: 0, or less where the layer goes below it. One in a hundred values may lie under it. */
export function floor(a: About, data: Raw): number {
  let v = floors.get(a);
  if (v === undefined) {
    v = Math.min(0, a.lo);
    if (a.type === "i2") {
      const some: number[] = [], every = Math.max(1, Math.floor(data.length / 20000));
      for (let i = 0; i < data.length; i += every) if (data[i] !== a.none) some.push(a.lo + data[i] * a.step);
      v = Math.min(v, some.sort((x, y) => x - y)[(some.length * 0.01) | 0] ?? 0);
    }
    floors.set(a, v = v && +v.toPrecision(2));
  }
  return v;
}

/** 65,536 colours at most, one for each number a layer can hold. */
const tables = new WeakMap<About, Uint8Array>();
function table(a: About, data: Raw) {
  let t = tables.get(a);
  if (t) return t;
  const wide = a.type === "u1" ? 256 : 65536, off = a.type === "i2" ? 32768 : 0;
  t = new Uint8Array(3 * wide);
  const c = (a.labels ? a.colours! : RAMPS[a.ramp]).map(rgb), least = floor(a, data);
  for (let i = 0; i < wide; i++) {
    const v = i - off;
    let k = [205, 203, 192];
    if (v !== a.none) {
      if (a.labels) k = c[v] ?? k;
      else { const q = Math.max(0, Math.min(1, (a.lo + v * a.step - least) / (a.max - least))) * (c.length - 1), j = Math.min(c.length - 2, q | 0); k = c[j].map((x, m) => x + (c[j + 1][m] - x) * (q - j)); }
    }
    t.set(k, 3 * i);
  }
  tables.set(a, t);
  return t;
}

/** One colour a cell, into a picture one pixel a cell. */
export function draw(run: Run, a: About, data: Raw, frame: number, img: ImageData, relief: boolean) {
  const n = run.h.cells, o = frame * n, off = a.type === "i2" ? 32768 : 0, t = table(a, data), px = img.data;
  for (let i = 0; i < n; i++) {
    const p = 4 * run.cell[i];
    if (!run.land[o + i]) { px[p + 3] = 0; continue; }
    const k = 3 * (data[o + i] + off), s = relief ? run.shade[i] : 1;
    px[p] = t[k] * s; px[p + 1] = t[k + 1] * s; px[p + 2] = t[k + 2] * s; px[p + 3] = 255;
  }
}

export type Side = { run: Run; a: About; data: Raw; frame: number };
/** What one run has more than another, by cell of the second, at the same place; NaN where either has none. */
export function less(one: Side, two: Side): Float32Array {
  const n = two.run.h.cells, out = new Float32Array(n).fill(NaN), H = two.run.h, G = one.run.h;
  for (let i = 0; i < n; i++) {
    const c = two.run.cell[i], v = two.data[two.frame * n + i];
    if (!two.run.land[two.frame * n + i] || v === two.a.none) continue;
    const x = Math.floor((H.west + ((c % H.nx) + 0.5) * H.cell_m - G.west) / G.cell_m), y = Math.floor((G.north - H.north + (((c / H.nx) | 0) + 0.5) * H.cell_m) / G.cell_m);
    const j = x < 0 || y < 0 || x >= G.nx || y >= G.ny ? -1 : one.run.at[y * G.nx + x], k = one.frame * G.cells + j;
    if (j < 0 || !one.run.land[k] || one.data[k] === one.a.none) continue;
    out[i] = one.a.lo + one.data[k] * one.a.step - (two.a.lo + v * two.a.step);
  }
  return out;
}

const PLUS = ["#2166ac", "#92c5de", "#f4f2ea", "#f4a582", "#b2182b"].map(rgb);
export const DIFF = `linear-gradient(90deg,${["#2166ac", "#92c5de", "#f4f2ea", "#f4a582", "#b2182b"]})`;
export function drawLess(run: Run, d: Float32Array, frame: number, most: number, img: ImageData, relief: boolean) {
  const n = run.h.cells, px = img.data;
  for (let i = 0; i < n; i++) {
    const p = 4 * run.cell[i];
    if (!run.land[frame * n + i]) { px[p + 3] = 0; continue; }
    const v = d[i], q = 2 + 2 * Math.max(-1, Math.min(1, v / most)), j = Math.min(3, q | 0), s = relief ? run.shade[i] : 1;
    for (let k = 0; k < 3; k++) px[p + k] = (Number.isNaN(v) ? 200 : PLUS[j][k] + (PLUS[j + 1][k] - PLUS[j][k]) * (q - j)) * s;
    px[p + 3] = 255;
  }
}

export function read(run: Run, a: About, data: Raw, frame: number, x: number, y: number): { text: string } | null {
  const { h } = run;
  if (x < 0 || y < 0 || x >= h.nx || y >= h.ny) return null;
  const i = run.at[(y | 0) * h.nx + (x | 0)];
  if (i < 0 || !run.land[frame * h.cells + i]) return null;
  const v = data[frame * h.cells + i];
  return { text: v === a.none ? "No value" : a.labels ? a.labels[v] : `${(a.lo + v * a.step).toFixed(a.digits ?? 0)} ${a.unit}` };
}
