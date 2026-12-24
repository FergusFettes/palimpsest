// The deer: letting them go, taking them away, and where each one is between two seasons.
import { app } from "./app.svelte";
import type { Frame, Herd } from "./types";
import { fmt } from "./util";

type Shot = Map<number, number>; // animal and kind -> cell
type Walk = { n: number; who: Uint32Array; kind: Uint8Array; from: Float32Array; to: Float32Array; seen: Uint8Array }; // seen: 1 comes, 2 goes, 3 both

const SLOW = 3; // years a second up to which seasons are shown; faster, a deer goes straight to where it is a year later

/** A place in its cell that is an animal's own, and changes a little by season. */
function spot(who: number, cell: number): [number, number] {
  const { nx, cell_m: c } = app.W!, h = (n: number) => { const v = Math.sin(who * 12.9898 + n * 78.233 + cell * 0.731) * 43758.5453; return v - Math.floor(v); };
  return [((cell % nx) + 0.08 + 0.84 * h(1)) * c, (((cell / nx) | 0) + 0.08 + 0.84 * h(2)) * c];
}

class Herder {
  many = $state(500);
  herd = $derived(app.E?.h.deer ?? null);
  #from: Frame | null = null;
  #slow = true; // settled once a year: changed half way through one, every deer would jump
  #last: Shot = new Map();
  #shots: Shot[] = [];
  #walk = new Map<number, Walk>();

  /** Cells of a season's deer as sent: numbers low and high, then cells. */
  static read(raw: Uint16Array): Shot {
    const n = raw.length / 3, m: Shot = new Map();
    for (let i = 0; i < n; i++) m.set(raw[i] + raw[n + i] * 65536, raw[2 * n + i]);
    return m;
  }

  /** A new year is on the map. */
  year(f: Frame) {
    if (f === this.#from) return;
    this.#last = this.#shots.at(-1) ?? new Map();
    if (!this.#from || f.t < this.#from.t) this.#last = new Map();
    this.#from = f;
    this.#slow = app.pace < SLOW || !app.playing;
    this.#shots = (f.deer ?? []).map(Herder.read);
    this.#walk.clear();
  }
  clear() { this.#from = null; this.#last = new Map(); this.#shots = []; this.#walk.clear(); }

  #between(a: number, b: number): Walk {
    const key = a * 16 + b, old = this.#walk.get(key);
    if (old) return old;
    const A = a < 0 ? this.#last : this.#shots[a], B = this.#shots[b], at = new Map<number, { w: number; a?: number; b?: number }>();
    for (const [k, c] of A) at.set(k >>> 2, { w: k, a: c });
    for (const [k, c] of B) { const o = at.get(k >>> 2); if (o) { o.w = k; o.b = c; } else at.set(k >>> 2, { w: k, b: c }); }
    const n = at.size, w: Walk = { n, who: new Uint32Array(n), kind: new Uint8Array(n), from: new Float32Array(2 * n), to: new Float32Array(2 * n), seen: new Uint8Array(n) };
    let i = 0;
    for (const [who, o] of at) {
      const p = o.a === undefined ? null : spot(who, o.a), q = o.b === undefined ? null : spot(who, o.b);
      w.who[i] = who; w.kind[i] = o.w & 3; w.seen[i] = p && q ? 3 : q ? 1 : 2;
      w.from.set(p ?? q!, 2 * i); w.to.set(q ?? p!, 2 * i); i++;
    }
    this.#walk.set(key, w);
    return w;
  }

  /** Deer a km² around each cell, the mean of a year's seasons: counts within half a kilometre each way, over the land there. */
  density(f: Frame): Float32Array {
    const { nx, ny, c, land, cell_m } = app.W!, r = Math.max(1, Math.round(500 / cell_m)), shots = f.deer ?? [], w = nx + 1;
    const herd = new Float64Array(w * (ny + 1)), dry = new Float64Array(w * (ny + 1)), n = new Float32Array(c), out = new Float32Array(c).fill(NaN);
    for (const s of shots) { const m = s.length / 3; for (let i = 0; i < m; i++) n[s[2 * m + i]]++; }
    for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) {
      const i = y * nx + x, k = (y + 1) * w + x + 1;
      herd[k] = n[i] + herd[k - 1] + herd[k - w] - herd[k - w - 1];
      dry[k] = land[i] + dry[k - 1] + dry[k - w] - dry[k - w - 1];
    }
    for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) if (land[y * nx + x]) {
      const a = Math.max(0, y - r) * w, b = Math.min(ny, y + r + 1) * w, p = Math.max(0, x - r), q = Math.min(nx, x + r + 1), sum = (t: Float64Array) => t[b + q] - t[a + q] - t[b + p] + t[a + p];
      out[y * nx + x] = sum(herd) / Math.max(1, shots.length) / ((sum(dry) * cell_m ** 2) / 1e6);
    }
    return out;
  }

  /** Draw them, `part` of the way through the year on show. */
  marks(x: CanvasRenderingContext2D, part: number) {
    const n = this.#shots.length;
    if (!n || !app.W) return;
    const slow = this.#slow, at = part * n, k = Math.min(n - 1, Math.floor(at));
    const w = slow ? this.#between(k - 1, k) : this.#between(-1, n - 1), t = slow ? Math.min(1, at - k) : part, e = t * t * (3 - 2 * t);
    const map = app.map, s = map.cam.s, size = Math.max(7, Math.min(44, 6 + 60 * s)), W = map.el.clientWidth, H = map.el.clientHeight;
    for (let i = 0; i < w.n; i++) {
      const dx = w.to[2 * i] - w.from[2 * i], [a, b] = map.toPx(w.from[2 * i] + e * dx, w.from[2 * i + 1] + e * (w.to[2 * i + 1] - w.from[2 * i + 1]));
      if (a < -20 || b < -20 || a > W + 20 || b > H + 20) continue;
      x.globalAlpha = w.seen[i] === 3 ? 1 : w.seen[i] === 1 ? e : 1 - e;
      const pic = picture(w.kind[i], dx ? dx > 0 : (w.who[i] & 1) === 1), z = size * (w.kind[i] === 2 ? 0.7 : 1);
      x.drawImage(pic, a - z / 2, b - z / 2, z, z);
    }
    x.globalAlpha = 1;
  }

  /** How many stand in these cells at the end of the year on show. */
  count(cells: number[]) {
    const s = this.#shots.at(-1), inside = new Set(cells);
    let n = 0;
    if (s) for (const c of s.values()) if (inside.has(c)) n++;
    return n;
  }

  release() { this.#turn("release", this.many); }
  take() { this.#turn("take", 1); }
  #turn(knob: string, value: number) {
    const before = this.herd?.all ?? 0;
    app.during(knob === "take" ? "Taking the deer away" : "Letting the deer go", async () => {
      const first = knob === "release" && !before;
      const r = await app.send<{ deer: number }>("experiment", { part: "deer", knob, value });
      if (!r) return;
      app.say(knob === "take" ? `${app.tell(r.year)}: the deer are gone.` : !r.deer ? "The land is full: no more can be let go." : `${app.tell(r.year)}: ${fmt(r.deer)} deer let go.`);
      if (first && app.speed > 1) app.speed = 1;
    });
  }
}

const BODY = "M5 13.500C5 11 7.500 10.500 10 10.800C13 11.200 15 11 16.500 9.500L17.500 6.500L20 5.800L22.500 7.800L20.500 9L19.300 9.200C19 11.500 18.500 13 17.200 14L17 21H15.800L15 15.200H9L7.800 17L7.500 21H6.300L6 16.500C5.300 15.500 5 14.500 5 13.500Z";
const HORNS = "M18.300 6.300C17 4.500 17 2.800 17.800 1M17.300 3.800L15.200 2.300M19.200 6C19.200 4 20.300 2.500 22 1.500M19.700 3.700L18.900 1.800";
const COLOUR = ["#7a3b12", "#54250a", "#b06a2c"];
const made = new Map<number, HTMLCanvasElement>();
function picture(kind: number, right: boolean) {
  const key = kind * 2 + +right;
  let c = made.get(key);
  if (!c) {
    c = document.createElement("canvas"); c.width = c.height = 64;
    const x = c.getContext("2d")!; x.scale(64 / 24, 64 / 24); x.lineJoin = x.lineCap = "round";
    if (!right) { x.translate(24, 0); x.scale(-1, 1); }
    const b = new Path2D(BODY), h = new Path2D(HORNS);
    x.strokeStyle = "#fffbf0"; x.lineWidth = 2.6; x.stroke(b); if (kind === 1) { x.lineWidth = 3; x.stroke(h); }
    x.fillStyle = x.strokeStyle = COLOUR[kind]; x.fill(b); if (kind === 1) { x.lineWidth = 1.3; x.stroke(h); }
    made.set(key, c);
  }
  return c;
}

export const herder = new Herder();
export type { Herd };
