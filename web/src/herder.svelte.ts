// The deer: letting them go, taking them away, and where each one is between two seasons.
import { app } from "./app.svelte";
import { ask } from "./server";
import type { Day, Frame, Herd, Told } from "./types";
import { fmt, MONTH } from "./util";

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
  up = $state(true); // the fence tool puts up, or takes down
  howl = $state(6); // wolves to let go
  keep = $state(5); // deer a km2
  herd = $derived(app.E?.h.deer ?? null);
  chosen = $state.raw<{ who: number; kind: number } | null>(null); // the deer asked about
  shot = $state(0); // the season it is asked about, in the year on show
  told = $state.raw<Told | null>(null);
  at = $state(0); // day of the month told
  asking = $state(false);
  here = $state(false); // is it alive in that season
  day: Day | null = $derived(this.told?.days?.[this.at] ?? null);
  #asked = 0;
  #of: Frame | null = null; // the year it was last asked about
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
  clear() { this.drop(); this.#from = null; this.#trod = null; this.#last = new Map(); this.#shots = []; this.#walk.clear(); }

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

  // ---- one of them

  /** A letter for each place weighed on the day on show, the one it woke at first. */
  letters = $derived.by(() => {
    const m = new Map<number, string>();
    for (const r of [...(this.day?.first_choice ?? []), ...(this.day?.second_choice ?? [])]) if (r.why !== "off the map" && !m.has(r.cell)) m.set(r.cell, String.fromCharCode(65 + m.size));
    return m;
  });
  /** The month that ends with a season of the year on show. */
  #month = (i: number) => app.F!.t - 3 * (this.#shots.length - 1 - i) - 1;
  seasons() { void app.F; return this.#shots.map((_, i) => MONTH[((this.#month(i) % 12) + 12) % 12].slice(0, 3)); }

  /** Take up the deer drawn under the pointer. False if there is none. */
  choose(px: number, py: number): boolean {
    const n = this.#shots.length;
    if (!n || !app.W || !app.show.deer) return false;
    const { w, e, size, k, t } = this.#now(app.part), map = app.map;
    let best = -1, near = Math.max(8, size * 0.45);
    for (let i = 0; i < w.n; i++) {
      const [a, b] = map.toPx(w.from[2 * i] + e * (w.to[2 * i] - w.from[2 * i]), w.from[2 * i + 1] + e * (w.to[2 * i + 1] - w.from[2 * i + 1])), d = Math.hypot(a - px, b - py);
      if (d < near) { near = d; best = i; }
    }
    if (best < 0) return false;
    const s = t < 0.5 && k > 0 ? k - 1 : k;
    if (app.playing) app.setPlay(false);
    app.pick = null;
    this.chosen = { who: w.who[best], kind: w.kind[best] };
    this.season(s);
    return true;
  }
  /** Ask again where the year or the season on show is no longer the one asked about. */
  again() { if (this.chosen && (this.#of !== app.F || app.part !== (this.shot + 1) / this.#shots.length)) this.season(this.#shots.length - 1); }
  drop() { this.chosen = null; this.told = null; this.#asked++; }

  /** Show the herd as one season left it, and ask how the month before went for the chosen one. */
  async season(i: number) {
    const c = this.chosen, n = this.#shots.length;
    if (!c || !n) return;
    this.shot = i; this.#of = app.F;
    this.#slow = true;
    app.part = (i + 1) / n;
    const mark = ++this.#asked, last = this.told?.days && this.at < this.told.days.length - 1 ? this.at : 99, seen = [0, 1, 2].find((k) => this.#shots[i].has(c.who * 4 + k));
    this.here = seen !== undefined;
    if (seen !== undefined && seen !== c.kind) this.chosen = { who: c.who, kind: seen };
    this.told = null; this.asking = true;
    app.map.draw();
    try {
      const told = await ask<Told>(app.at("why"), { who: c.who, month: this.#month(i) });
      if (mark !== this.#asked) return;
      this.at = Math.min(last, (told.days?.length ?? 1) - 1);
      this.told = told;
    } catch (e) { if (mark === this.#asked) app.say((e as Error).message); } finally { if (mark === this.#asked) this.asking = false; }
  }

  /** Its days so far that month, its home, and the places it weighed on the day on show. */
  #trail(x: CanvasRenderingContext2D) {
    const { told, day } = this, W = app.W!, map = app.map, k = W.cell_m * map.cam.s;
    const mid = (c: number) => map.toPx(((c % W.nx) + 0.5) * W.cell_m, (Math.floor(c / W.nx) + 0.5) * W.cell_m);
    if (!told?.days || app.playing) return;
    const line = (p: [number, number][], c: string, w: number) => { x.beginPath(); p.forEach(([a, b], i) => (i ? x.lineTo(a, b) : x.moveTo(a, b))); x.strokeStyle = "#f7f6f0"; x.lineWidth = w + 2.5; x.stroke(); x.strokeStyle = c; x.lineWidth = w; x.stroke(); };
    x.lineJoin = x.lineCap = "round";
    const went = told.days.slice(0, this.at + 1).filter((d) => d) as Day[];
    if (went.length > 1) line(went.map((d) => mid(d.first)), "#1c273399", 1.2);
    if (told.home) {
      const [a, b] = map.toPx(...told.home);
      x.setLineDash([4, 4]); x.beginPath(); x.arc(a, b, 11, 0, 7); x.strokeStyle = "#f7f6f0"; x.lineWidth = 4; x.stroke(); x.strokeStyle = "#1c2733"; x.lineWidth = 1.5; x.stroke(); x.setLineDash([]);
    }
    if (!day) return;
    line([day.start, day.first, ...(day.how === "topped up at a second" ? [day.second] : [])].map(mid), "#b0134f", 2.5);
    x.font = "600 11px 'Avenir Next',sans-serif"; x.textAlign = "center"; x.textBaseline = "middle";
    const done = new Set<number>();
    [...day.first_choice, ...day.second_choice].forEach((r) => {
      if (!this.letters.has(r.cell) || done.has(r.cell)) return;
      done.add(r.cell);
      const [a, b] = mid(r.cell), on = r.cell === day.first || (r.cell === day.second && day.how === "topped up at a second");
      if (k > 6) { x.strokeStyle = on ? "#b0134f" : "#1c2733"; x.lineWidth = 1.5; x.strokeRect(a - k / 2, b - k / 2, k, k); }
      x.beginPath(); x.arc(a, b, 8.5, 0, 7); x.fillStyle = on ? "#b0134f" : r.score === null ? "#8d948f" : "#1c2733"; x.fill(); x.strokeStyle = "#f7f6f0"; x.lineWidth = 1.5; x.stroke();
      x.fillStyle = "#fffbf0"; x.fillText(this.letters.get(r.cell)!, a, b + 0.5);
    });
    x.textAlign = "start"; x.textBaseline = "alphabetic";
  }

  #now(part: number) {
    const n = this.#shots.length, slow = this.#slow, at = part * n, k = Math.min(n - 1, Math.floor(at + 1e-6));
    const w = slow ? this.#between(k - 1, k) : this.#between(-1, n - 1), t = slow ? Math.max(0, Math.min(1, at - k)) : part;
    return { w, t, k: slow ? k : n - 1, e: t * t * (3 - 2 * t), size: Math.max(7, Math.min(44, 6 + 60 * app.map.cam.s)) };
  }

  /** Draw them, `part` of the way through the year on show. */
  marks(x: CanvasRenderingContext2D, part: number) {
    const n = this.#shots.length;
    if (!app.W) return;
    if (!n) return this.#packs(x, part);
    const map = app.map, { w, e, size } = this.#now(part), W = map.el.clientWidth, H = map.el.clientHeight;
    for (let i = 0; i < w.n; i++) {
      const dx = w.to[2 * i] - w.from[2 * i], [a, b] = map.toPx(w.from[2 * i] + e * dx, w.from[2 * i + 1] + e * (w.to[2 * i + 1] - w.from[2 * i + 1]));
      if (a < -20 || b < -20 || a > W + 20 || b > H + 20) continue;
      x.globalAlpha = w.seen[i] === 3 ? 1 : w.seen[i] === 1 ? e : 1 - e;
      const pic = picture(w.kind[i], dx ? dx > 0 : (w.who[i] & 1) === 1), z = size * (w.kind[i] === 2 ? 0.7 : 1);
      x.drawImage(pic, a - z / 2, b - z / 2, z, z);
      if (w.who[i] === this.chosen?.who && x.globalAlpha > 0.5) { x.beginPath(); x.arc(a, b, z / 2 + 5, 0, 7); x.lineWidth = 4; x.strokeStyle = "#f7f6f0"; x.stroke(); x.lineWidth = 2; x.strokeStyle = "#b0134f"; x.stroke(); }
    }
    x.globalAlpha = 1;
    this.#packs(x, part);
    if (this.chosen) this.#trail(x);
  }

  #trod: { f: Frame; packs: string; stops: [number, number][][] } | null = null;
  /** Where each pack is at the end of each season, last year's end first: at its last kill, or where it was if it made none. Metres. */
  #stops(f: Frame): [number, number][][] {
    const g = this.herd?.grounds ?? [], packs = g.map((p) => `${p[0]},${p[1]}`).join(" "), old = this.#trod;
    if (old?.f === f && old.packs === packs) return old.stops;
    const before = new Map(old && old.f.t < f.t ? old.packs.split(" ").map((p, i) => [p, old.stops[i]?.at(-1)]) : []);
    const nearest = (a: number, b: number) => g.reduce((k, p, i) => (Math.hypot(p[0] - a, p[1] - b) < Math.hypot(g[k][0] - a, g[k][1] - b) ? i : k), 0);
    const stops = g.map((p): [number, number][] => [before.get(`${p[0]},${p[1]}`) ?? [p[0], p[1]]]), last: Map<number, [number, number]>[] = g.map(() => new Map());
    if (g.length) for (const [s, c] of f.kills ?? []) { const q = spot(c, c); last[nearest(...q)].set(s, q); }
    stops.forEach((way, k) => { for (let s = 0; s < 4; s++) way.push(last[k].get(s) ?? way[s]); });
    this.#trod = { f, packs, stops };
    return stops;
  }

  /** Each pack, going from kill to kill with its number over it, and a mark where each deer of the season fell. The model knows the kills and the
      pack's ground, but no wolf's own place: how they spread and the way they take are made up. */
  #packs(x: CanvasRenderingContext2D, part: number) {
    const f = app.F, map = app.map, g = this.herd?.grounds ?? [];
    if (!f || !g.length && !f.kills?.length) return;
    const slow = this.#slow, at = slow ? part * 4 : 0, k = Math.min(3, Math.floor(at + 1e-6)), t = slow ? Math.min(1, at - k) : part, e = t * t * (3 - 2 * t), size = Math.max(24, Math.min(48, 20 + 60 * map.cam.s)), stops = this.#stops(f);
    x.lineCap = "round";
    for (const [s, c] of f.kills ?? []) {
      if (slow && s !== k) continue;
      const [a, b] = map.toPx(...spot(c, c)), r = Math.max(2.5, size / 8);
      x.globalAlpha = 0.9 * (slow ? Math.min(1, 4 * (1 - t) + (part >= 1 ? 1 : 0)) : 0.7);
      for (const [ink, w] of [["#fffbf0", 4], ["#b0134f", 2]] as const) { x.beginPath(); x.moveTo(a - r, b - r); x.lineTo(a + r, b + r); x.moveTo(a + r, b - r); x.lineTo(a - r, b + r); x.strokeStyle = ink; x.lineWidth = w; x.stroke(); }
    }
    x.globalAlpha = 1;
    x.font = "600 12.5px 'Avenir Next',sans-serif"; x.textAlign = "center"; x.textBaseline = "middle";
    g.forEach(([, , grown, pups], i) => {
      const from = slow ? stops[i][k] : stops[i][0], to = slow ? stops[i][k + 1] : stops[i][4], far = Math.hypot(to[0] - from[0], to[1] - from[1]) * map.cam.s, n = grown + pups;
      const [a, b] = map.toPx(from[0] + e * (to[0] - from[0]), from[1] + e * (to[1] - from[1])), right = to[0] >= from[0], moving = far > 4 && t > 0.02 && t < 0.98;
      let top = b;
      for (let j = n - 1; j >= 0; j--) {
        const z = size * (j >= grown ? 0.62 : 1), q = 0.62 * size * Math.sqrt(j), turn = j * 2.4 + i, stride = moving ? Math.floor((e * far) / (0.22 * size) + j * 0.7) & 1 : 0;
        const u = a + q * Math.cos(turn), v = b + 0.6 * q * Math.sin(turn);
        top = Math.min(top, v - z / 2);
        x.drawImage(wolf(right, moving ? 1 + stride : 0), u - z / 2, v - z / 2 - stride * z * 0.05, z, z);
      }
      const text = `${grown} ${grown === 1 ? "wolf" : "wolves"}${pups ? `, ${pups} ${pups === 1 ? "pup" : "pups"}` : ""}`, w = x.measureText(text).width + 16;
      x.fillStyle = "#f7f6f0"; x.fillRect(a - w / 2 - 1.5, top - 26.5, w + 3, 23);
      x.fillStyle = "#1c2733"; x.fillRect(a - w / 2, top - 25, w, 20);
      x.fillStyle = "#fffbf0"; x.fillText(text, a, top - 14.5);
    });
    x.textAlign = "start"; x.textBaseline = "alphabetic";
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
  fence(area: object | null, up: boolean) {
    app.during(up ? "Putting up the fence" : "Taking down the fence", async () => {
      const r = await app.send<{ did: Record<string, number> }>("fence", { area: area ?? { shape: "all" }, up });
      if (r) { this.up = true; app.say(r.did["fenced ha"] ? `${app.tell(r.year)}: ${fmt(r.did["fenced ha"])} ha now fenced.` : `${app.tell(r.year)}: no fences left.`); }
    });
  }
  /** Bring the herd to so many a km2, and cull to it each autumn; 0 leaves it alone from now on. */
  hold(km2: number) {
    const n = Math.round(this.keep * km2), now = this.herd?.all ?? 0, off = !!this.herd?.held && this.herd.held === this.keep;
    app.during(off ? "Letting the herd be" : "Setting the herd", async () => {
      if (!off && now < n) await app.send("experiment", { part: "deer", knob: "release", value: Math.min(n - now, this.herd?.most ?? 1000) });
      const r = await app.send("experiment", { part: "deer", knob: "hold", value: off ? 0 : this.keep });
      if (r) app.say(off ? `${app.tell(r.year)}: the herd is left to itself.` : `${app.tell(r.year)}: about ${fmt(n)} deer, brought back to ${fmt(this.keep, 1)} a km² each autumn.`);
      if (!now && app.speed > 5) app.speed = 5;
    });
  }
  /** Edges of fenced ground. */
  fences(x: CanvasRenderingContext2D) {
    const f = this.herd?.fenced, W = app.W!, map = app.map, c = W.cell_m;
    if (!f?.length) return;
    const on = new Set(f);
    x.beginPath();
    for (const i of f) {
      const a = i % W.nx, b = (i / W.nx) | 0, side = (q: boolean, x0: number, y0: number, x1: number, y1: number) => { if (!q) { x.moveTo(...map.toPx(x0 * c, y0 * c)); x.lineTo(...map.toPx(x1 * c, y1 * c)); } };
      side(b > 0 && on.has(i - W.nx), a, b, a + 1, b); side(b < W.ny - 1 && on.has(i + W.nx), a, b + 1, a + 1, b + 1);
      side(a > 0 && on.has(i - 1), a, b, a, b + 1); side(a < W.nx - 1 && on.has(i + 1), a + 1, b, a + 1, b + 1);
    }
    x.lineCap = "round"; x.strokeStyle = "#f7f6f0"; x.lineWidth = 5; x.stroke(); x.strokeStyle = "#1c2733"; x.lineWidth = 2; x.stroke();
  }
  /** A pack on ground that has none. */
  wolves() {
    app.during("Letting the wolves go", async () => {
      const r = await app.send<{ wolves: number }>("experiment", { part: "deer", knob: "wolf", value: this.howl });
      if (!r) return;
      app.say(r.wolves > 0 ? `${app.tell(r.year)}: ${r.wolves} wolves let go.` : "No wolves were let go.");
      if (app.speed > 1) app.speed = 1;
    });
  }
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

const WOLF = "M4.500 13L2 16.500L1.500 19L3.200 18.500L5.800 15.200C6.500 14.800 9 14.600 13.500 14.800L17 14L19 12.300L22.800 12L23 10.800L20.300 9.600L19.800 7.600L18.300 9L15.500 10.300C12 11 8 10.800 5.500 11.500Z";
const LEGS = ["M6.500 14L5.500 17L6.300 21M8 14.500L7.800 17.500L8.500 21M14.500 14L14.300 21M16.300 13.500L16.500 21", "M6.500 14L4.500 17L2.800 20M8 14.500L9 17.500L10.500 20.500M14.500 14L12.500 17.500L11.500 20.500M16.300 13.500L18.500 17L20.500 19.500", "M6.500 14L7.500 17L9 20.500M8 14.500L6 17L5.500 20.500M14.500 14L15.800 17.500L17 20.500M16.300 13.500L15 17L13.500 20"]; // standing, and two strides
/** A wolf, standing or in one of two strides. */
function wolf(right: boolean, pose: number) {
  const key = 100 + pose * 2 + +right;
  let c = made.get(key);
  if (!c) {
    c = document.createElement("canvas"); c.width = c.height = 64;
    const x = c.getContext("2d")!, b = new Path2D(WOLF), l = new Path2D(LEGS[pose]); x.scale(64 / 24, 64 / 24); x.lineJoin = x.lineCap = "round";
    if (!right) { x.translate(24, 0); x.scale(-1, 1); }
    x.strokeStyle = "#fffbf0"; x.lineWidth = 2.6; x.stroke(b); x.lineWidth = 3.8; x.stroke(l);
    x.strokeStyle = x.fillStyle = "#3d454d"; x.lineWidth = 1.7; x.stroke(l); x.fill(b);
    made.set(key, c);
  }
  return c;
}

export const herder = new Herder();
export type { Herd };
