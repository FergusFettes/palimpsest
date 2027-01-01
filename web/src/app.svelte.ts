// What is open, what is shown, and how time runs. Panels read this and redraw themselves; the map is drawn by hand.
import type { Beside } from "./compare";
import type { Around, Atlas, River, Show, XY } from "./atlas.js";
import { paint } from "./layers";
import { blower } from "./blower.svelte";
import { herder } from "./herder.svelte";
import { painter } from "./painter.svelte";
import { seeder } from "./seeder.svelte";
import { ask, bin } from "./server";
import type { Drift, End, Felt, Frame, Ground, Head, Knob, Layer, Note, Opened, PacketHead, Pick, Reply, World } from "./types";
import { area, cap, rgb, words } from "./util";

type GroundHead = { layers: Layer[]; around?: Around; rivers?: River[]; names?: unknown[]; origin?: XY; opened?: Opened; void?: XY[] };

export type Past = { y: number; fate?: Record<string, number>; mean: number[]; live: Record<string, number> };

const LARGEST = 10000, SMALLEST = 10; // brush radius, metres
const LATELY = 100, KEPT = 5000; // years of weather in the graph, and kept

class App {
  id = $state<string | null>(null);
  W = $state.raw<World | null>(null);
  G = $state.raw<Ground | null>(null);
  F = $state.raw<Frame | null>(null);
  E = $state.raw<End | null>(null);
  hist = $state.raw<Past[]>([]);
  all = $state.raw<{ y: number; cover: number; felt?: Felt }[]>([]); // the years seen, one by one
  /** The last LATELY of them, or those around the year on show when it is further back. */
  years = $derived.by(() => {
    const n = this.all.length, k = this.all.findLastIndex((m) => m.y <= this.year), from = k < 0 || k >= n - LATELY ? n - LATELY : k - LATELY / 2;
    return this.all.slice(Math.max(0, from), Math.max(0, from) + LATELY);
  });
  ends = $state.raw<number[]>([]); // the year each packet ends with, as far as is known
  latest = $derived(this.ends.at(-1) ?? 0);
  packet = $state(0); // the next one to ask for
  behind = $derived(this.packet < this.ends.length); // looking back at years already worked out
  left = $state(true); // are the panels at the sides open
  right = $state(true);
  table = $state(false); // is what grows here open beside two maps
  me = $state<string | null>(null);

  // Parts of a world that change while it is open.
  knobs = $state.raw<Knob[]>([]);
  packs = $state(0); // how many packs of wolves the land has room for
  notes = $state.raw<Note[]>([]);
  drift = $state.raw<Drift | null>(null);
  painted = $state(0);

  playing = $state(false);
  speed = $state(15);
  rate = $state(0);
  doing = $state(""); // what the page waits for, said in a corner
  message = $state("");
  waiting = $state.raw<{ title: string; text: string; over?: boolean } | null>({ title: "Opening the world", text: "" });

  tool = $state("look");
  brush = $state({ look: 0, act: 300 });
  planting = $state("oak");
  pick = $state.raw<Pick | null>(null);
  hover = $state.raw<{ x: number; y: number } | null>(null);
  dragging = $state(false);
  view = $state("forest");
  beside = $state.raw<Beside | null>(null); // this world and the same one without deer
  split = $state(false); // two maps of this world side by side
  other = $state("height"); // the layer of the second
  month = $state(-1);
  kind = $state(0); // of the ground plants; 0 is all of them
  most: Record<string, number> = {}; // the most yet seen in each layer of ground plants
  solo = $state<number | null>(null);
  lit = $state<string | null>(null); // the one tree picked out on the map, by its name in small letters; in finished runs too
  show = $state<Show>({ rivers: true, names: true, contours: true, relief: true, cells: false, deer: true });
  crown = $state(+(localStorage.trees ?? 4)); // how a tree is drawn
  backdrop = $state(false);
  opened = $state.raw<Opened | null>(null); // the history this world was opened from
  void = $state.raw<Set<number>>(new Set()); // its cells whose trees are not to be believed
  climate = $state(false); // is its panel open
  worlds = $state(false);

  year = $derived(this.F ? Math.floor(this.F.t / 12) : 0);
  /** A year as it is told: its date, where the world has dates. */
  dated = $derived((this.W?.settings.begins ?? 0) > 0 || this.W?.settings.past != null);
  tell = (y: number) => (this.W?.settings.past != null ? words(this.W.settings.past - y) : this.dated ? String(this.W!.settings.begins! + y) : `Year ${y.toLocaleString("en-GB")}`);
  recorded = $derived(this.W?.kind === "recorded");
  layer = $derived(this.G && (this.G.layers.find((l) => l.key === this.view) ?? this.G.layers[0]));
  second = $derived(this.G && (this.G.layers.find((l) => l.key === this.other) ?? this.G.layers[0]));
  actor = $derived(this.E?.h.actors.find((a) => a.name === this.me));
  tools = $derived(!this.W ? [] : ["look", ...(this.W.can_paint && (!this.actor || this.actor.free) ? [] : this.W.tools.map((t) => t.kind)), ...(this.W.can_paint ? ["paint"] : []), ...(this.W.can_drift ? ["seed"] : []), ...(this.W.can_light ? ["fire"] : []), ...(this.W.can_blow ? ["storm"] : []), ...(this.W.can_deer ? ["deer", "fence"] : [])]);
  radius = $derived(this.tool === "look" ? this.brush.look : this.brush.act); // metres; 0 when inspecting is one cell
  least = $derived(this.tool === "look" && this.W ? 0.6 * this.W.cell_m : SMALLEST); // the smallest brush the slider gives above none
  cost = $derived(area(this.radius) * (this.W?.tools.find((t) => t.kind === this.tool)?.per_ha ?? 0));

  map!: Atlas;
  #chain: Promise<unknown> = Promise.resolve();
  #hush = 0;
  #gen = 0;
  #queue: Frame[] = [];
  #ended = false;
  #busy = false;
  #waits = 0;
  #dry = 0; // since when play has had no year to show
  #since = 0;
  #flow = 0; // years a second that really reach this page
  #last = 0;
  before: Frame | null = null; // the one shown before F
  pace = 0; // years a second just now
  part = 1; // how far the year on show has run

  say = (m: string) => {
    clearTimeout(this.#hush);
    this.message = m;
    if (m) this.#hush = setTimeout(() => (this.message = ""), 7000);
  };

  /** Run after everything asked for so far. */
  serial = (f: () => Promise<unknown> | void) =>
    (this.#chain = this.#chain.then(f).catch((e: Error) => {
      this.waiting = this.W ? null : { title: "That did not work", text: e.message };
      this.say(e.message === "Failed to fetch" ? "The server has stopped. Start it again, then reload." : e.message);
      this.setPlay(false);
    }));

  at = (what: string) => `/w/${this.id}/${what}`;

  // ---- opening ---------------------------------------------------------------------------------------------

  open(id: string, then?: "play" | "paint") {
    const g = ++this.#gen;
    Object.assign(this, { id, F: null, E: null, me: null, pick: null, solo: null, hist: [], all: [], ends: [], packet: 0, rate: 0, kind: 0, most: {} });
    this.#queue = []; herder.clear(); blower.clear(); this.#ended = false; this.#flow = this.pace = 0; this.part = 1;
    this.setPlay(false);
    location.hash = id;
    this.waiting = { title: "Opening the world", text: "Reading the ground, rivers and names." };
    this.serial(async () => {
      if (g !== this.#gen) return;
      const r = (await bin<Head>(this.at("head")))!, h = r.h, c = h.ny * h.nx;
      const W: World = { ...h, c, land: r.take(c), elev: r.take16(c), rgb: h.detail.colours.map(rgb) };
      Object.assign(this, { W, knobs: h.knobs.filter((k) => k.part !== "deer"), packs: h.knobs.find((k) => k.part === "deer" && k.key === "wolves")?.max ?? 0, notes: h.notes, drift: h.drift ?? null, painted: h.painted ?? 0 });
      await this.ground();
      const recorded = h.kind === "recorded";
      this.packet = recorded ? 0 : h.packets - 1;
      if (h.plants) await this.plants();
      this.ends = (await ask<{ ends: number[] }>(this.at("years"))).ends;
      if (!recorded) {
        this.me = sessionStorage["me" + id] ?? null;
        if (!this.me) {
          const j = await ask<{ name: string; packet: number }>(this.at("join"));
          this.me = sessionStorage["me" + id] = j.name;
          this.packet = j.packet;
        }
      }
      if (h.choices?.plant && !h.choices.plant.includes(this.planting)) this.planting = h.choices.plant[0];
      this.view = "forest"; this.month = -1;
      this.setTool("look");
      painter.world(); seeder.world();
      await this.pull();
      this.flush();
      this.say("");
      this.waiting = null;
      if (then === "paint" && h.can_paint) this.setTool("paint");
      else if (then === "play") this.setPlay(true);
    });
  }

  async ground(keep = false) {
    const W = this.W!, { c, nx, ny } = W, r = await bin<GroundHead>(this.at("ground")), layers: Layer[] = [];
    let land = Uint8Array.from(W.land, (v) => v * 255), elev = Float32Array.from(W.elev), more = {};
    if (r) {
      for (const l of r.h.layers) { l.data = r.take16(l.months ? 12 * c : c); layers.push(l); }
      const a = r.h.around;
      if (a) {
        const n = a.nx * a.ny, wet = r.take(c);
        land = land.map((v, i) => (v ? 255 - wet[i] : 0));
        a.elev = Float32Array.from(r.take16(n), (v) => v / 10 - 100);
        a.land = r.take(n);
        more = { around: a, rivers: r.h.rivers, names: r.h.names, origin: r.h.origin };
      }
      const e = layers.find((l) => l.key === "elevation");
      if (e) elev = Float32Array.from(e.data!, (v) => (v === 65535 ? 0 : e.lo + v * e.step));
    }
    this.opened = r?.h.opened ?? null;
    this.void = new Set(r?.h.void?.map(([x, y]) => y * nx + x));
    if (!keep) {
      const made = { nx, ny, cell: W.cell_m, elev, land, ...more };
      this.map.world(made);
      this.map.twin?.world(made);
      this.backdrop = !!this.map.around;
    }
    const named: Record<string, string> = { height: "Tree height", cover: "Canopy cover" }, live = { group: "Forest", status: "modelled", ramp: "green", lo: 0 };
    this.G = { elev, layers: [
      { ...live, ramp: undefined, key: "forest", label: "Forest", unit: "", step: 1, text: "Dots are a drawing, not single trees. How many shows the cover, and their colours, blended with the cell's average, follow each species' share." },
      ...W.layers.filter((l) => l.type === "ramp").map((l) => ({ ...live, group: l.group || "Forest", ramp: l.ramp || "green", key: l.key, label: named[l.key] ?? l.label, unit: l.unit, live: l.key, step: l.per, max: l.max, none: l.none, digits: 0,
        text: l.text || (l.key === "height" ? "Tallest tree in the cell." : "Share of the ground under crowns.") })),
      ...(W.can_deer ? [{ ...live, group: "Deer", ramp: "peat", key: "herd", label: "Deer density", unit: "a km²", live: "herd", step: 1, max: 40, digits: 0, text: "Mean of the four seasons, within half a kilometre. From wights; the herds live on stand-in food, so numbers are not a finding." }] : []),
      { ...live, key: "basal", label: "Basal area", unit: "m²/ha", live: "basal", step: W.detail.per, max: 60, digits: 1, text: "Trunk area at chest height. Click a species in the table to see it alone." },
      ...(W.stops && W.kind !== "recorded" ? [{ ...live, ramp: undefined, key: "stops", label: "What stops a species", unit: "", step: 1, labels: W.stops.map((s) => s.label), colours: W.stops.map((s) => s.colour), data: new Uint16Array(c).fill(65535),
        text: "For the kind of ground in the cell that suits it best. Too cold, dry or wet: it would grow at under a tenth of its pace. The rest is told from cover and seed, not tried." }] : []),
      ...layers] };
  }

  /** The ground plants as they stood at the end of the packet on show. */
  async plants() {
    const W = this.W!, r = await bin<{ layers: Layer[] }>(this.at("plants"), { i: this.E?.i ?? 0 });
    if (!r || W !== this.W) return;
    for (const l of r.h.layers) l.data = r.take16(12 * l.kinds!.length * W.c);
    this.G = { ...this.G!, layers: [...this.G!.layers.filter((l) => !l.kinds), ...r.h.layers] };
  }

  #fetching = false;
  /** Bring them up to the year on the map, if they are on show. */
  #regrow() {
    if (!this.W?.plants || this.#fetching || !(this.layer?.kinds || (this.split && this.second?.kinds))) return;
    this.#fetching = true;
    const of = this.E;
    void this.plants().then(() => paint()).catch(() => {}).finally(() => { this.#fetching = false; if (of !== this.E) this.#regrow(); });
  }

  setKind(k: number) { this.kind = k; paint(); }

  // ---- time ------------------------------------------------------------------------------------------------

  async pull() {
    this.#since = performance.now();
    const W = this.W!, r = await bin<PacketHead>(this.at("packet"), { i: this.packet });
    if (!r) { this.#ended = true; return; }
    const h = r.h, n = h.times.length;
    if (this.packet >= this.ends.length) this.ends = [...this.ends, (h.times[n - 1] / 12) | 0];
    this.packet++;
    if (!h.why) {
      const now = performance.now(), v = (n * 1000) / Math.max(1, now - this.#since);
      this.#flow = v < this.#flow || !this.#flow ? v : 0.7 * this.#flow + 0.3 * v; // slow down at once, or the years run out and the picture stops
    }
    if (h.why !== "paint" && h.why !== "undo") painter.undo = 0;
    const frames = h.times.map((t) => ({ t }) as Frame);
    for (const k of h.layers) for (const f of frames) (f as unknown as Record<string, Uint8Array>)[k] = r.take(W.c);
    if (h.felt) frames.forEach((f, i) => (f.felt = Object.fromEntries(Object.entries(h.felt!).map(([k, v]) => [k, v[i] ?? undefined])) as Felt));
    const last = frames[n - 1];
    last.end = { h, i: this.packet - 1, frame: last, total: r.take(W.c), share: r.take(W.c * W.detail.labels.length) };
    if (h.ms) this.rate = (n * 1000) / h.ms;
    h.deer?.kills?.forEach((k, i) => (frames[i].kills = k));
    h.deer?.shots.forEach((s, i) => (frames[i].deer = s.map((n) => r.take16(3 * n))));
    this.#queue.push(...frames);
  }

  #pump() {
    if (!this.playing || this.#busy || this.#ended || this.#queue.length > 9) return;
    this.#busy = true;
    const g = this.#gen;
    this.serial(async () => {
      try { if (g === this.#gen) await this.pull(); } finally { this.#busy = false; }
      this.#pump();
    });
  }

  #see(f: Frame) {
    this.before = this.F;
    this.F = f;
    herder.year(f);
    this.#live(f);
    if (!f.end) return;
    this.E = f.end;
    this.#regrow();
    const y = (f.t / 12) | 0, last = this.hist.at(-1)?.y ?? -1, old = last === y ? this.hist.slice(0, -1) : this.hist;
    if (y < last) return; // looking back
    this.hist = [...old, { y, fate: f.end.h.fate, mean: f.end.h.mean, live: this.#means(f) }];
  }

  /** The mean over the land of every layer that changes with time. */
  #means(f: Frame) {
    const W = this.W!, out: Record<string, number> = {};
    for (const l of this.G!.layers) {
      const v = l.live && l.live !== "basal" ? (f as unknown as Record<string, Uint8Array>)[l.live] : null;
      if (!v) continue;
      let s = 0, n = 0;
      for (let i = 0; i < W.c; i++) if (W.land[i] && v[i] !== l.none) { s += v[i]; n++; }
      if (n) out[l.key] = (s / n) * l.step;
    }
    return out;
  }

  #live(f: Frame) {
    const W = this.W!, y = (f.t / 12) | 0, last = this.all.at(-1);
    if (last && y < last.y) return; // looking back
    let s = 0, n = 0;
    for (let i = 0; i < W.c; i++) if (W.land[i]) { s += f.cover[i]; n++; }
    const old = last?.y === y ? last : undefined;
    this.all = [...this.all.slice(1 - KEPT, old ? -1 : undefined), { y, cover: s / 2.55 / Math.max(1, n), felt: f.felt ?? old?.felt }];
  }

  flush() {
    for (const f of this.#queue) this.#see(f);
    this.#queue = [];
    paint();
  }

  setPlay(on: boolean) {
    this.playing = on;
    if (!on && !this.#waits) this.doing = "";
    this.#dry = performance.now();
    if (this.map) this.map.moving = on;
    if (on) return this.#pump();
    this.map.fade.uCover = this.map.fade.uTree = 1;
    this.part = 1;
    this.map.draw();
  }

  togglePlay() {
    if (this.#ended && !this.playing) { this.packet = 0; this.#ended = false; this.#queue = []; }
    this.setPlay(!this.playing);
  }

  #want: number | null = null;
  #going = false;
  /** Show a year: one already worked out, or the next. Asked again before it is there, only the last asked for counts. */
  goto(year: number) {
    this.#want = Math.max(this.ends[0] ?? 0, Math.min(this.latest + (this.recorded ? 0 : 1), year));
    if (this.#going || !this.W) return;
    this.#going = true;
    this.setPlay(false);
    this.serial(async () => {
      try { while (this.#want !== null) { const y = this.#want; this.#want = null; await this.#go(y); } } finally { this.#going = false; }
    });
  }

  async #go(year: number) {
    const y = (f: Frame) => (f.t / 12) | 0;
    if (!(year === this.year + 1 && this.#queue.length)) {
      let i = this.ends.findIndex((e) => e >= year);
      if (i < 0) i = this.ends.length;
      while (this.ends[i] === year && this.ends[i + 1] === year) i++; // after all that was done in it
      this.#queue = []; this.#ended = false;
      if (i && this.ends[i] !== year) { this.packet = i - 1; await this.pull(); this.#see(this.#queue.at(-1)!); this.#queue = []; } // what every species had before it
      this.packet = i;
      await this.pull();
    }
    while (this.#queue.length) { this.#see(this.#queue.shift()!); if (y(this.F!) >= year) break; }
    this.part = 1;
    paint();
  }

  /** Time runs evenly at the chosen speed, or at the speed the model keeps up with, and each year fades into the next. */
  tick = (now: number) => {
    const dt = Math.min(0.1, (now - this.#last) / 1000), map = this.map;
    this.#last = now;
    blower.tick(now);
    if (this.playing && this.W && this.F) {
      const want = Math.min(this.speed, (this.#flow || this.speed) * (0.55 + 0.08 * this.#queue.length));
      this.pace += (want - this.pace) * Math.min(1, 2 * dt);
      this.part += this.pace * dt;
      map.fade.uTree = Math.min(1, map.fade.uTree + (this.pace * dt) / 5);
      let ends = false, moved = false;
      while (this.part >= 1 && this.#queue.length) {
        const f = this.#queue.shift()!;
        this.#see(f);
        this.part -= 1; moved = true; ends ||= !!f.end;
      }
      this.part = Math.min(this.part, 1);
      const on = [this.layer!, ...(this.split ? [this.second!] : [])], forest = on.some((l) => l.key === "forest");
      if (moved) {
        if (forest || on.some((l) => l.live && (ends || l.key !== "basal"))) paint(true);
        this.#pump();
      }
      map.fade.uCover = this.part;
      if (this.part < 1 || this.#queue.length || this.#ended) this.#dry = now;
      if (!this.#waits) { const text = now - this.#dry > 600 ? "Working out the next years" : ""; if (this.doing !== text) this.doing = text; }
      if (forest || herder.herd?.all || herder.herd?.wolves) map.draw();
      if (this.#ended && !this.#queue.length && this.part >= 1) { this.setPlay(false); this.say("End of the recorded run."); }
    }
    requestAnimationFrame(this.tick);
  };

  /** Run `f` in its turn, and say what is going on while it takes long. The model stops at the end of its year for it. */
  during(text: string, f: () => Promise<unknown>) {
    this.#waits++;
    const slow = setTimeout(() => (this.doing = text), 200);
    if (this.#busy) ask(this.at("hurry")).catch(() => {});
    return this.serial(async () => { try { await f(); } finally { clearTimeout(slow); this.#waits--; if (!this.#waits) this.doing = ""; } });
  }

  // ---- acting ----------------------------------------------------------------------------------------------

  /** Do something to the world and show it. Null when it was refused. */
  async send<T = object>(what: string, body?: unknown): Promise<(T & Reply) | null> {
    const r = await ask<T & Reply>(this.at(what), body);
    if (r.ok === false) { this.say(`Refused: ${r.reason}.`); return null; }
    if (this.behind) { this.#queue = []; this.packet = r.packet; } // it was done to the land as it stands now
    this.flush();
    while (this.packet <= r.packet) await this.pull();
    this.flush();
    this.#pump();
    return r;
  }

  turn(k: Knob, value: number) {
    this.serial(async () => {
      const r = await this.send<{ notes: Note[] }>("experiment", { part: k.part, knob: k.key, value });
      if (!r) { this.knobs = [...this.knobs]; return; }
      this.notes = r.notes;
      this.knobs = this.knobs.map((q) => (q.part === k.part && q.key === k.key ? { ...q, value } : q));
      await this.ground(true);
      if (this.W!.plants) await this.plants();
      painter.world();
      paint();
      this.say(`From ${this.tell(r.year).toLowerCase()}: ${k.label.toLowerCase()} ${value} ${k.unit}.`);
    });
  }

  /** Clear or plant along a stroke, as the player. */
  work(path: XY[]) {
    const kind = this.tool, what = kind === "plant" ? this.planting : "", place = path.find((p) => p[0] >= 0 && p[1] >= 0 && p[0] < this.map.W && p[1] < this.map.H);
    if (!place) return;
    this.serial(async () => {
      const r = await this.send<{ area_ha: number; cost: number; did: Record<string, number> }>("command", { actor: this.me, kind, place, size: this.radius, what, path: path.length > 1 ? path : [] });
      if (!r) return;
      const n = (v: number, d = 0) => v.toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });
      this.say(`${this.tell(r.year)}: ${kind === "clear" ? "cleared" : `planted ${what} on`} ${n(r.area_ha, 1)} ha${this.actor?.free ? "" : ` for ${n(r.cost)} work`}. ${Object.entries(r.did).map(([k, v]) => `${v.toLocaleString("en-GB")} ${k}`).join(", ")}.`);
    });
  }

  addClearer() {
    this.serial(async () => {
      const r = await this.send<{ name: string }>("policy");
      if (r) this.say(`${cap(r.name)} starts in the middle of the map. It obeys the same rules as you.`);
    });
  }

  // ---- looking ---------------------------------------------------------------------------------------------

  setTool(k: string) {
    this.tool = k;
    painter.stroke = null;
    if (k === "paint") painter.open();
    if (k === "seed" && this.view !== "forest") this.setView("forest");
  }

  setView(k: string, month = this.month) {
    this.view = k;
    this.month = month;
    if (k !== "basal" && k !== "stops") this.solo = null;
    if (k === "stops") this.solo ??= this.E!.h.mean.indexOf(Math.max(...this.E!.h.mean));
    paint();
    this.#regrow();
  }

  /** Show what keeps a species out of each cell. */
  why(species: number) { this.solo = species; this.setView("stops"); }

  #asking = false;
  asked = $state(0); // the year the layer of stops is of
  /** Ask the running world for that layer again: another species, or time has passed. */
  async stops() {
    const l = this.G?.layers.find((x) => x.key === "stops"), name = this.solo === null ? undefined : this.W?.detail.labels[this.solo], id = this.id;
    if (!l || !name || this.#asking) return;
    this.#asking = true;
    try {
      const r = await ask<{ cells: string; year: number }>(this.at("stops"), { species: name });
      if (id !== this.id) return;
      const b = atob(r.cells), d = l.data!;
      for (let i = 0; i < d.length; i++) { const v = b.charCodeAt(i); d[i] = v === 255 ? 65535 : v; }
      l.memo = {}; this.asked = r.year;
      paint();
    } catch (e) { this.say((e as Error).message); } finally {
      this.#asking = false;
      if (this.solo !== null && this.W?.detail.labels[this.solo] !== name) this.stops();
    }
  }

  setOther(k: string) { this.other = k; paint(); }

  /** Grow this world again without deer, and set the two side by side. */
  compare() {
    this.setPlay(false);
    this.during("Growing the same wood without deer", async () => { this.beside = await ask<Beside>(this.at("without")); });
  }
  setSplit(on: boolean) {
    this.split = on;
    if (on && this.tool === "paint") this.setTool("look");
    if (on && this.other === this.view) this.other = this.view === "forest" ? "height" : "forest";
  }

  /** A click on a species: in the views of one species it chooses which, elsewhere it picks the tree out on the map. */
  alone(species: number) {
    if (this.view === "stops") this.solo = species;
    else if (this.view === "basal") { this.solo = this.solo === species ? null : species; paint(); }
    else this.light(this.W!.detail.labels[species]);
  }
  /** Pick one tree out in its own colour, the others grey; the same one again lets go. */
  light(name: string | null) {
    this.lit = name === this.lit ? null : name;
    if (!this.W || !this.E) return;
    if (this.lit && this.view !== "forest" && !(this.split && this.other === "forest")) this.setView("forest"); else paint();
  }

  overlay(k: keyof Show, on: boolean) {
    this.show[k] = this.map.show[k] = on;
    paint();
  }

  setCrown(k: number) {
    localStorage.trees = k;
    this.crown = this.map.crown = k;
    this.map.draw();
  }

  resize(r: number) {
    const look = this.tool === "look";
    r = Math.min(LARGEST, r);
    r = look && r <= this.W!.cell_m * 0.55 ? 0 : Math.max(SMALLEST, r);
    this.brush[look ? "look" : "act"] = r && +r.toPrecision(2);
    if (look && this.pick) this.pick = { ...this.pick, r: this.brush.look };
  }

  /** The brush slider runs evenly by ratio, from the least brush to the largest. */
  slider = $derived(this.radius ? Math.max(this.tool === "look" ? 0.5 : 0, (100 * Math.log(this.radius / this.least)) / Math.log(LARGEST / this.least)) : 0);
  slide(v: number) { this.resize(v || this.tool !== "look" ? this.least * (LARGEST / this.least) ** (v / 100) : 0); }

  choose(px: number, py: number) {
    const q = this.map.cellAt(px, py), p = this.pick, r = this.radius;
    if (!q || this.tool !== "look") return;
    const same = p && p.r === r && (r ? Math.hypot(p.mx - q.mx, p.my - q.my) < r / 3 : p.x === q.x && p.y === q.y);
    this.pick = same ? null : { ...q, r };
  }
}

export const app = new App();
