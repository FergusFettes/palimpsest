// A finished run of the whole country, played back: two maps on one clock.
import { ask, bin } from "./server";
import { KINDS, LAYERS, RAMPS } from "./ramps";
import { rgb, strong } from "./util";

export type About = { key: string; label: string; type: "u1" | "u2" | "i2"; group?: string; text?: string; none?: number; labels?: string[]; colours?: string[]; lo: number; step: number; unit: string; max: number; ramp: string; digits?: number; least?: number; still?: boolean /* one frame, of today, on the national grid */ };
export type Head = { nx: number; ny: number; west: number; north: number; cell_m: number; title: string; credit: string; faults: string; layers: About[]; years_bp: number[]; cells: number; elevation: boolean; events: Event[]; told?: { what: string; how: string; when: string[]; by: Record<string, [number, number, number][]> } /* counted by the run's maker: mean, least and most of each layer at some dates */ };
export type Event = { bp: number; east: number; north: number; kind: string; text: string; path?: [number, number][]; km2?: number };
export type Entry = { name: string; title: string; frames: number; box: number[]; cell_m: number; begins: number; ends: number; arms?: boolean /* told several ways, which have a page side by side */ };
/** Runs of one small piece of ground, under one pin. opens: a run with no date of its own, which has its own page and clock. */
export type Spot = { name: string; at: [number, number]; runs: (Entry & { opens?: () => void; note?: string })[] };
/** Pollen counted at a site against what a run would shed there: shares of trees, by the older end of each span of years. */
export type Pollen = { trees: string[]; step: number; credit: string; sites: { site: string; east: number; north: number; times: { bp: number; seen: number[]; made: number[]; miss: number }[] }[] };
export type Raw = Uint8Array | Uint16Array | Int16Array;
export type Run = { name: string; h: Head; cell: Int32Array; land: Uint8Array; at: Int32Array; shade: Float32Array; data: Map<string, Promise<Raw>>; means: Record<string, (number | null)[]>; over: string; pollen: Pollen | null };

const KEPT = 6; // layers of one run held at once; one is up to 55 MB
const runs = new Map<string, Promise<Run>>();
let relief: Promise<{ nx: number; ny: number; x0: number; y1: number; z: Uint16Array; land: Uint8Array }> | null = null;

type Nation = { nx: number; ny: number; west: number; north: number; cell_m: number; layers: About[]; rivers: { km: number; lake: boolean; p: number[] }[] };
let today: Promise<Nation> | null = null;
const stills = new Map<string, Promise<Uint16Array>>();
/** Today's ground, water and climate over all of Britain. The first asking takes the server some ten seconds. */
export const nation = () => (today ??= ask<Nation>("/nation").catch((e) => { today = null; throw e; }));
export function still(key: string): Promise<Uint16Array> {
  if (!stills.has(key)) stills.set(key, Promise.all([nation(), bin("/nation-layer", { key })]).then(([h, r]) => r!.take16(h.nx * h.ny)));
  stills.get(key)!.catch(() => stills.delete(key));
  return stills.get(key)!;
}
/** A finished run with today's layers after its own. */
export const withToday = (r: Run, h: Nation): Run => (r.h.layers.some((l) => l.still) ? r : { ...r, h: { ...r.h, layers: [...r.h.layers, ...h.layers] } });

/** The coast of today and the larger rivers, as paths in km on the British grid, y to the north. */
export async function outlines() {
  const g = await ground(), h = await nation(), coast = new Path2D(), on = (x: number, y: number) => x >= 0 && y >= 0 && x < g.nx && y < g.ny && g.land[y * g.nx + x] >= 128, X = g.x0 / 1000, Y = g.y1 / 1000;
  const run = (n: number, m: number, edge: (i: number, j: number) => boolean, put: (a: number, b: number, j: number) => void) => {
    for (let j = 0; j <= m; j++) for (let i = 0, from = -1; i <= n; i++) { const e = i < n && edge(i, j); if (e && from < 0) from = i; if (!e && from >= 0) { put(from, i, j); from = -1; } }
  };
  run(g.nx, g.ny, (x, y) => on(x, y) !== on(x, y - 1), (a, b, y) => { coast.moveTo(X + a, Y - y); coast.lineTo(X + b, Y - y); });
  run(g.ny, g.nx, (y, x) => on(x, y) !== on(x - 1, y), (a, b, x) => { coast.moveTo(X + x, Y - a); coast.lineTo(X + x, Y - b); });
  const rivers = [500, 100, 0].map((least, k) => {
    const path = new Path2D(), most = [Infinity, 500, 100][k];
    for (const r of h.rivers) if (r.km >= least && r.km < most) for (let i = 0; i < r.p.length; i += 2) { const x = (h.west + r.p[i]) / 1000, y = (h.north - r.p[i + 1]) / 1000; if (i) path.lineTo(x, y); else path.moveTo(x, y); }
    return { path, wide: [2.2, 1.3, 0.7][k] };
  });
  return { coast, rivers };
}
/** Height today, m, between the middles of the 1 km cells; 0 at sea. */
export async function heights() {
  const g = await ground(), at = (x: number, y: number) => (x < 0 || y < 0 || x >= g.nx || y >= g.ny ? 0 : g.z[y * g.nx + x] - 100);
  return (e: number, n: number) => { const x = e - g.x0 / 1000 - 0.5, y = g.y1 / 1000 - n - 0.5, i = Math.floor(x), j = Math.floor(y), p = x - i, q = y - j; return (1 - q) * ((1 - p) * at(i, j) + p * at(i + 1, j)) + q * ((1 - p) * at(i, j + 1) + p * at(i + 1, j + 1)); };
}

const ground = () => (relief ??= bin<{ nx: number; ny: number; x0: number; y1: number }>("/britain").then((r) => ({ ...r!.h, z: r!.take16(r!.h.nx * r!.h.ny), land: r!.take(r!.h.nx * r!.h.ny) })));

const LOCAL = 300e3; // m; a run narrower and shorter than this is laid on a map, not a map of its own
export const small = (h: Head) => Math.max(h.nx, h.ny) * h.cell_m < LOCAL;
export const local = (r: { box: number[] }) => Math.max(r.box[2] - r.box[0], r.box[3] - r.box[1]) < LOCAL;
/** The runs of small pieces of ground, those that share ground under one pin on the smallest of them. */
export function spots(list: Spot["runs"]): Spot[] {
  const wide = (b: number[]) => (b[2] - b[0]) * (b[3] - b[1]), out: Spot[] = [];
  for (const r of list.filter(local).sort((p, q) => wide(p.box) - wide(q.box))) {
    const b = r.box, had = out.find((s) => { const c = s.runs[0].box, e = (c[0] + c[2]) / 2, n = (c[1] + c[3]) / 2; return e > b[0] && e < b[2] && n > b[1] && n < b[3]; });
    if (had) had.runs.push(r); else out.push({ name: r.title.split(/[,:]| at /)[0], at: [(b[0] + b[2]) / 2, b[3]], runs: [r] });
  }
  return out;
}
/** The picture a run has for a year, and whether the year lies before its first or after its last. */
export function frameAt(h: Head, year: number) { const k = h.years_bp.findIndex((y) => y <= year); return { frame: k < 0 ? h.years_bp.length - 1 : k, out: year > h.years_bp[0] ? "begins" : year < h.years_bp.at(-1)! ? "ended" : "" }; }

/** How light each cell is, with the sun in the north-west. Small cells are steeper than large ones, so they need less height between them for the same shade, though not in full proportion, or every hillside would be at the darkest. */
function lit(cell: Int32Array, nx: number, cell_m: number, z: (x: number, y: number) => number) {
  const full = 1100 * Math.sqrt(Math.min(1, cell_m / 1000));
  return Float32Array.from(cell, (v) => {
    const x = v % nx, y = (v / nx) | 0, m = z(x, y), or = (k: number) => (Number.isNaN(k) ? m : k), d = or(z(x + 1, y)) - or(z(x - 1, y)) + or(z(x, y + 1)) - or(z(x, y - 1));
    return 1 - Math.max(-0.16, Math.min(0.26, d / full));
  });
}

export function open(name: string): Promise<Run> {
  if (!runs.has(name)) runs.set(name, (async () => {
    const [r, g, high, pollen] = await Promise.all([bin<Head>("/history", { name }), ground(), heights(), ask<Pollen | null>("/history-pollen", { name }).catch(() => null)]), h = r!.h, n = h.cells;
    for (const a of h.layers) { a.ramp = LAYERS[a.key] ?? a.ramp; a.colours = a.labels?.map((l, i) => KINDS[l] ?? a.colours![i]); }
    const bytes = r!.take(4 * n), cell = new Int32Array(bytes.slice().buffer), land = r!.take(n * h.years_bp.length), own = h.elevation ? new Int16Array(r!.take16(n).buffer) : null;
    const at = new Int32Array(h.nx * h.ny).fill(-1);
    cell.forEach((v, i) => (at[v] = i));
    const z = (x: number, y: number) => {
      if (own) { const i = x < 0 || y < 0 || x >= h.nx || y >= h.ny ? -1 : at[y * h.nx + x]; return i < 0 ? NaN : own[i]; }
      if (h.cell_m < 1000) return high((h.west + (x + 0.5) * h.cell_m) / 1000, (h.north - (y + 0.5) * h.cell_m) / 1000);
      const c = Math.floor((h.west + (x + 0.5) * h.cell_m - g.x0) / 1000), k = Math.floor((g.y1 - h.north + (y + 0.5) * h.cell_m) / 1000);
      return c < 0 || k < 0 || c >= g.nx || k >= g.ny ? 100 : g.z[k * g.nx + c];
    };
    return { name, h, cell, land, at, shade: lit(cell, h.nx, h.cell_m, z), data: new Map(), means: {}, over: "", pollen };
  })());
  runs.get(name)!.catch(() => runs.delete(name));
  return runs.get(name)!;
}

export function layer(run: Run, a: About): Promise<Raw> {
  const had = run.data.get(a.key);
  run.data.delete(a.key);
  const got = had ?? (a.still ? Promise.all([nation(), still(a.key)]).then(([g, v]) => {
    const h = run.h, out = new Uint16Array(h.cells).fill(a.none!);
    run.cell.forEach((c, i) => {
      const x = Math.floor((h.west + ((c % h.nx) + 0.5) * h.cell_m - g.west) / g.cell_m), y = Math.floor((g.north - h.north + (((c / h.nx) | 0) + 0.5) * h.cell_m) / g.cell_m);
      if (x >= 0 && y >= 0 && x < g.nx && y < g.ny) out[i] = v[y * g.nx + x];
    });
    return out;
  }) : bin("/history-layer", { name: run.name, key: a.key }).then((r) => {
    const n = run.h.cells * run.h.years_bp.length;
    if (a.type === "u1") return r!.take(n);
    const v = r!.take16(n);
    return a.type === "i2" ? new Int16Array(v.buffer) : v;
  }));
  run.data.set(a.key, got);
  got.catch(() => run.data.delete(a.key));
  if (run.data.size > KEPT) run.data.delete(run.data.keys().next().value!);
  return got;
}

type Old = { h: Pick<Head, "nx" | "ny" | "west" | "north" | "cell_m" | "years_bp" | "cells">; cell: Int32Array; at: Int32Array; shade: Float32Array; bits: Uint8Array; wide: number; canvas: HTMLCanvasElement; drawn: string };
let old: Promise<Old | null> | null = null;
/** Land at every date all round Britain, Doggerland and Ireland with it, from the one run that holds it. Null where that run is not kept. */
export const oldLand = () => (old ??= bin<Old["h"]>("/old-land").then((r) => {
  if (!r) return null;
  const { h } = r, n = h.cells, wide = Math.ceil(h.years_bp.length / 8), cell = new Int32Array(r.take(4 * n).slice().buffer), z = new Int16Array(r.take16(n).buffer), bits = r.take(n * wide);
  const canvas = Object.assign(document.createElement("canvas"), { width: h.nx, height: h.ny }), at = new Int32Array(h.nx * h.ny).fill(-1);
  cell.forEach((v, i) => (at[v] = i));
  const shade = lit(cell, h.nx, h.cell_m, (x, y) => { const i = x < 0 || y < 0 || x >= h.nx || y >= h.ny ? -1 : at[y * h.nx + x]; return i < 0 ? NaN : z[i]; });
  return { h, cell, at, shade, bits, wide, canvas, drawn: "" };
}).catch((e) => { old = null; throw e; }));
const when = (o: Old, year: number) => { const k = o.h.years_bp.findIndex((y) => y <= year); return k < 0 ? o.h.years_bp.length - 1 : k; };
const FAINT = [214, 212, 196];
/** That land as it stood in a year, drawn anew only when the picture changes. */
export function oldPicture(o: Old, year: number, relief: boolean) {
  const f = when(o, year), id = f + "/" + relief;
  if (o.drawn !== id) {
    const g = o.canvas.getContext("2d")!, img = g.createImageData(o.h.nx, o.h.ny), px = img.data, by = f >> 3, bit = 128 >> (f & 7);
    for (let i = 0; i < o.h.cells; i++) {
      if (!(o.bits[i * o.wide + by] & bit)) continue;
      const p = 4 * o.cell[i], s = relief ? o.shade[i] : 1;
      px[p] = FAINT[0] * s; px[p + 1] = FAINT[1] * s; px[p + 2] = FAINT[2] * s;
      const x = o.cell[i] % o.h.nx, y = (o.cell[i] / o.h.nx) | 0;
      px[p + 3] = 175 * Math.min(1, (1 + Math.min(x, y, o.h.nx - 1 - x, o.h.ny - 1 - y)) / 70); // it thins out where the data stop
    }
    g.putImageData(img, 0, 0);
    o.drawn = id;
  }
  return o.canvas;
}
/** Whether it was land there in that year. */
export function oldAt(o: Old, year: number, e: number, n: number) {
  const x = Math.floor((e * 1000 - o.h.west) / o.h.cell_m), y = Math.floor((o.h.north - n * 1000) / o.h.cell_m), i = x < 0 || y < 0 || x >= o.h.nx || y >= o.h.ny ? -1 : o.at[y * o.h.nx + x], f = when(o, year);
  return i >= 0 && !!(o.bits[i * o.wide + (f >> 3)] & (128 >> (f & 7)));
}

/** Some layers through all time at a few cells, given by their place in the run's list: for each key the numbers, frame after frame. */
export async function line(run: Run, keys: string[], cells: number[]) {
  const want = [...new Set(cells)].sort((x, y) => x - y), r = (await bin<{ cells: number[] }>("/history-line", { name: run.name, keys, cells: want }))!, n = want.length * run.h.years_bp.length;
  const land = r.take(n), out: Record<string, Raw> = {};
  for (const k of keys) { const t = run.h.layers.find((l) => l.key === k)!.type; const v = t === "u1" ? r.take(n) : r.take16(n); out[k] = t === "i2" ? new Int16Array(v.slice().buffer) : v; }
  return { at: new Map(want.map((c, i) => [c, i])), n: want.length, land, got: out };
}

export async function means(run: Run, keys: string[]) {
  const want = keys.filter((k) => !run.means[k]);
  if (want.length) { const r = await ask<{ over: string; means: Run["means"] }>("/history-means", { name: run.name, keys: want }); Object.assign(run.means, r.means); run.over = r.over; }
  return keys.map((k) => run.means[k]);
}

const floors = new WeakMap<About, number>();
/** The value at the left end of the colours: 0, or less where the layer goes below it. One in a hundred values may lie under it. */
export function floor(a: About, data: Raw): number {
  if (a.least !== undefined) return a.least;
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
  const n = run.h.cells, o = frame * n, d = a.still ? 0 : o, off = a.type === "i2" ? 32768 : 0, t = table(a, data), px = img.data;
  for (let i = 0; i < n; i++) {
    const p = 4 * run.cell[i];
    if (!run.land[o + i]) { px[p + 3] = 0; continue; }
    const k = 3 * (data[d + i] + off), s = relief ? run.shade[i] : 1;
    px[p] = t[k] * s; px[p + 1] = t[k + 1] * s; px[p + 2] = t[k + 2] * s; px[p + 3] = 255;
  }
}

/** The same picture with one tree picked out: the rest gone pale, and its own colour stronger the more of the ground is under it. */
export function drawLit(run: Run, a: About, data: Raw, tree: About, much: Raw, colour: string, frame: number, img: ImageData, relief: boolean) {
  const n = run.h.cells, o = frame * n, t = table(a, data), px = img.data, c = strong(rgb(colour)), per = tree.key.startsWith("crown_") ? 10000 : 100;
  for (let i = 0; i < n; i++) {
    const p = 4 * run.cell[i];
    if (!run.land[o + i]) { px[p + 3] = 0; continue; }
    const k = 3 * data[o + i], s = relief ? run.shade[i] : 1, v = much[o + i], part = v === tree.none ? 0 : (tree.lo + v * tree.step) / per;
    const grey = 176 + 0.25 * (0.3 * t[k] + 0.6 * t[k + 1] + 0.1 * t[k + 2]), w = part < 0.005 ? 0 : 0.45 + 0.55 * Math.sqrt(Math.min(1, part));
    for (let j = 0; j < 3; j++) px[p + j] = (grey + (c[j] - grey) * w) * s;
    px[p + 3] = 255;
  }
}

export type Side = { run: Run; a: About; data: Raw; frame: number };
/** What one run has more than another, by cell of the second, at the same place; NaN where either has none. */
export function less(one: Side, two: Side): Float32Array {
  const n = two.run.h.cells, out = new Float32Array(n).fill(NaN), H = two.run.h, G = one.run.h;
  for (let i = 0; i < n; i++) {
    const c = two.run.cell[i], v = two.data[(two.a.still ? 0 : two.frame * n) + i];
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
  const v = data[(a.still ? 0 : frame * h.cells) + i];
  return { text: v === a.none ? "No value" : a.labels ? a.labels[v] : `${(a.lo + v * a.step).toFixed(a.digits ?? 0)} ${a.unit}` };
}
