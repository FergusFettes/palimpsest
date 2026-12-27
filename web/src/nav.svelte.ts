// Between the map of Britain and the places opened from it. Both stay on the page; the map lies over the place and is taken off.
import { app } from "./app.svelte";
import { ask } from "./server";
import type { Wanted } from "./start";
import { words } from "./util";

export type View = { x: number; y: number; s: number }; // the British grid, km, at the middle, and pixels a km
export type Spot = { key: number; name: string; date: string; box: number[] | null; id: string; began: number; took: number; seen: boolean; error: string; then?: "play" | "paint" };
type Listed = { id: string; name?: string; box?: number[]; opened?: { bp: number } };

const pause = (ms: number) => new Promise((f) => setTimeout(f, ms));
const still = () => document.hidden || matchMedia("(prefers-reduced-motion:reduce)").matches;
let last = 0;

class Nav {
  home = $state(true);
  moving = $state(false);
  who = $state(""); // the animal or tree whose profile lies over all
  run = $state(""); // the run whose page lies over all
  isle = $state(false); // the island runs lie over all
  arms = $state(""); // the run whose ways lie side by side over all
  #inside = false; // it was opened from here, so Back shuts it
  view = $state<View>({ x: 0, y: 0, s: 0 }); // s of 0: fit the country
  wish = $state(""); // what the map is asked to show, as its address has it
  spots = $state.raw<Spot[]>([]); // places being opened or open
  clock = $state(0);
  pin = $state.raw<{ e: number; n: number } | null>(null); // the place kept on the map
  whole: View = { x: 0, y: 0, s: 0 }; // the view that holds Great Britain
  #before: View | null = null;
  #ticking = 0;

  readonly waiting = $derived(this.spots.filter((s) => !s.id && !s.error));
  readonly fresh = $derived(this.spots.filter((s) => !s.seen));

  #change(key: number, what: Partial<Spot>) { this.spots = this.spots.map((s) => (s.key === key ? { ...s, ...what } : s)); }
  drop(key: number) { this.spots = this.spots.filter((s) => s.key !== key); }

  /** Worlds the server already has open. */
  known(worlds: Listed[]) {
    const mine = new Set(this.spots.map((s) => s.id));
    this.spots = [...this.spots.filter((s) => !s.id || worlds.some((w) => w.id === s.id)), ...worlds.filter((w) => w.box && !mine.has(w.id)).map((w) => ({ key: ++last, name: w.name ?? "Place", date: w.opened ? words(w.opened.bp) : "", box: w.box!, id: w.id, began: 0, took: 0, seen: true, error: "" }))];
  }

  /** Have a world made while the map stays in use. go: go there as soon as it is ready. */
  async start(name: string, box: number[] | null, date: string, make: () => Promise<{ id: string }>, go = false, then?: "play" | "paint") {
    const key = ++last, began = performance.now();
    this.spots = [...this.spots, { key, name, date, box, id: "", began, took: 0, seen: false, error: "", then }];
    clearInterval(this.#ticking);
    this.clock = began;
    this.#ticking = window.setInterval(() => { this.clock = performance.now(); if (!this.waiting.length) clearInterval(this.#ticking); }, 500);
    try {
      const { id } = await make();
      this.#change(key, { id, took: (performance.now() - began) / 1000 });
      if (go && this.home && !this.moving) await this.enter(id);
    } catch (e) { this.#change(key, { error: (e as Error).message }); }
  }
  open(o: Wanted, go = false, then?: "play" | "paint") { return this.start(o.name ?? "New world", o.box ?? null, o.opened ? words(o.opened.bp) : "", () => ask<{ id: string }>("/new", o), go, then); }

  /** Move the map: straight towards one point of the screen, at an even rate of zoom. */
  fly(to: View, ms = 1500) {
    const a = { ...this.view };
    const same = Math.abs(to.s / a.s - 1) < 1e-3 && Math.hypot(to.x - a.x, to.y - a.y) * a.s < 1;
    if (!a.s || !to.s || same || still()) { this.view = to; return Promise.resolve(); }
    return new Promise<void>((done) => {
      const t0 = performance.now(), end = () => { clearTimeout(late); this.view = to; done(); }, late = setTimeout(end, ms + 1500);
      const step = (now: number) => {
        const u = Math.min(1, Math.max(0, (now - t0) / ms)), t = u < 0.5 ? 4 * u ** 3 : 1 - (2 - 2 * u) ** 3 / 2, s = a.s * (to.s / a.s) ** t;
        const k = Math.abs(to.s / a.s - 1) < 0.02 ? t : (1 / s - 1 / a.s) / (1 / to.s - 1 / a.s);
        if (u >= 1) return end();
        this.view = { x: a.x + (to.x - a.x) * k, y: a.y + (to.y - a.y) * k, s };
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }

  /** From the map down into an open world. */
  async enter(id: string) {
    if (this.moving) return;
    this.moving = true;
    const spot = this.spots.find((s) => s.id === id), b = spot?.box, back = { ...this.view }, { clientWidth: w, clientHeight: h } = document.documentElement;
    app.open(id, spot?.then);
    const [ok] = await Promise.all([app.serial(() => {}).then(() => app.id === id && !!app.F), b ? this.fly({ x: (b[0] + b[2]) / 2000, y: (b[1] + b[3]) / 2000, s: Math.min(w / (b[2] - b[0]), h / (b[3] - b[1])) * 940 }) : null]);
    if (ok) {
      if (spot) this.#change(spot.key, { seen: true, then: undefined });
      this.#before = back;
      this.home = false;
      if (!still()) await pause(450);
    } else {
      if (spot) this.drop(spot.key);
      history.replaceState(null, "", this.address);
      await this.fly(back);
    }
    this.moving = false;
  }

  tell(who: string) { this.#inside = true; location.hash = "who=" + who; }
  /** The page of a run. */
  about(run: string) { this.#inside = true; location.hash = "run=" + run; }
  /** The ways of one run, side by side. */
  side(run: string) { this.#inside = true; location.hash = "side=" + run; }
  land() { this.#inside = true; location.hash = "arran"; }
  /** Something lies over the map and the world. */
  get covered() { return !!this.who || !!this.run || !!this.arms || this.isle; }
  shut() {
    if (this.#inside) return history.back();
    history.replaceState(null, "", this.home ? this.address : "#" + app.id);
    this.who = this.run = this.arms = "";
    this.isle = false;
  }

  get address() { return localStorage["past"] || "#past="; }

  /** Up again to where the map was left. */
  async leave(told = true) {
    if (this.moving || this.home) return;
    this.moving = true;
    app.setPlay(false);
    const m = app.map, o = m?.origin, to = this.#before ?? this.whole;
    if (o && this.whole.s) this.view = { x: (o[0] + m.cam.x) / 1000, y: (o[1] - m.cam.y) / 1000, s: m.cam.s * 1000 };
    this.home = true;
    if (told) history.pushState(null, "", this.address);
    ask<{ worlds: Listed[] }>("/menu").then((r) => this.known(r.worlds)).catch(() => {});
    if (!still()) await pause(400);
    await this.fly(to.s ? to : this.whole);
    this.moving = false;
  }

  /** Follow the address, at first and when the browser's Back or a link changes it. */
  route(first = false) {
    const k = location.hash.slice(1);
    this.who = k.startsWith("who=") ? k.slice(4) : "";
    this.run = k.startsWith("run=") ? decodeURIComponent(k.slice(4)) : "";
    this.arms = k.startsWith("side=") ? decodeURIComponent(k.slice(5)) : "";
    this.isle = k === "arran";
    if (this.covered) return;
    this.#inside = false;
    if (k.startsWith("open=")) {
      history.replaceState(null, "", this.address);
      try { this.open(JSON.parse(decodeURIComponent(k.slice(5)))); } catch { app.say("That address could not be read."); }
    } else if (!k || k.startsWith("past")) {
      if (k) this.wish = "#" + k;
      this.leave(false);
    } else if (first) { this.home = false; app.open(k); }
    else if (this.home) this.enter(k);
    else if (k !== app.id) app.open(k);
  }
}
export const nav = new Nav();
