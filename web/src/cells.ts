// Reading cells: which are under a brush, what grows there and what they are called.
import { app } from "./app.svelte";
import type { Cell } from "./types";
import { fmt, toRef } from "./util";

/** Land cells whose centres are in the circle, or the one cell under it. */
export function inside(q: Cell, r: number): number[] {
  const { nx, ny, cell_m: c, land } = app.W!, out: number[] = [];
  const lo = (v: number) => Math.max(0, ((v - r) / c) | 0), hi = (v: number, n: number) => Math.min(n - 1, ((v + r) / c) | 0);
  if (r) for (let y = lo(q.my); y <= hi(q.my, ny); y++) for (let x = lo(q.mx); x <= hi(q.mx, nx); x++)
    if (((x + 0.5) * c - q.mx) ** 2 + ((y + 0.5) * c - q.my) ** 2 <= r * r && land[y * nx + x]) out.push(y * nx + x);
  return out.length ? out : [q.y * nx + q.x];
}

export function mean(cells: number[], f: (i: number) => number) {
  let s = 0, n = 0;
  for (const i of cells) { const v = f(i); if (Number.isFinite(v)) { s += v; n++; } }
  return n ? s / n : NaN;
}

/** Basal area of each species, m² a hectare. */
export function species(cells: number[]): number[] {
  const { detail } = app.W!, E = app.E!, T = detail.labels.length, v = new Array<number>(T).fill(0);
  for (const i of cells) { const b = (E.total[i] * detail.per) / 255 / cells.length; if (b) for (let t = 0; t < T; t++) v[t] += E.share[i * T + t] * b; }
  return v;
}

export function cellRef(q: Cell) {
  const m = app.W!.cell_m, o = app.map.origin;
  if (!o) return `${fmt(q.x * m)} m east, ${fmt(q.y * m)} m south`;
  const e = o[0] + (q.x + 0.5) * m, n = o[1] - (q.y + 0.5) * m, r = toRef((e / 1e4) | 0, (n / 1e4) | 0), [d, k] = m < 1000 ? [100, 3] : [1000, 2];
  const part = (v: number) => String(((v % 1e5) / d) | 0).padStart(k, "0");
  return `${r.slice(0, 2)} ${part(e)} ${part(n)}`;
}

export const colour = (name: string) => { const d = app.W!.detail; return d.colours[d.labels.indexOf(name)] || "#888"; };

/** Species with that common or Latin name. */
export function matching(text: string) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean), W = app.W!;
  return [...W.detail.labels].sort().filter((t) => { const s = [t, ...(W.names?.[t] ?? [])].join(" ").toLowerCase(); return words.every((w) => s.includes(w)); });
}
