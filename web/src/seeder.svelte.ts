// Seed that blows in from outside the map: from which side, how much, and of which species.
import { app } from "./app.svelte";
import type { Drift, Edge, Note } from "./types";
import { sum } from "./util";

export const EDGES: Edge[] = ["north", "east", "south", "west"];
type Unit = "cover" | "seeds";

class Seeder {
  native = $state(false); // only species native to the place
  edges = $state<Edge[]>([]);
  amounts = $state<Record<Unit, number>>({ seeds: 0.3, cover: 60 }); // the last used each way
  mix = $state<Record<string, number>>({}); // the largest share is 100, so a slider can be moved against the rest

  unit = $derived<Unit>(this.edges.length ? "cover" : "seeds");
  amount = $derived(this.amounts[this.unit]);
  /** Share of the land where a species' seed can come in, 0 to 1. */
  let = (t: string) => (this.native ? (app.W!.native?.[t] ?? 1) : 1);
  total = $derived(sum(Object.entries(this.mix).map(([t, v]) => v * this.let(t))));

  #take(d: Drift) {
    const most = Math.max(...Object.values(d.mix), 0) || 1;
    this.native = d.native === "today";
    this.edges = [...d.edges];
    this.amounts[this.unit] = d.amount[this.unit];
    this.mix = Object.fromEntries(Object.entries(d.mix).map(([k, v]) => [k, (v * 100) / most]));
  }

  world() { if (app.drift) this.#take(app.drift); }

  send(how: Drift = { native: this.native ? "today" : "", edges: $state.snapshot(this.edges), amount: { [this.unit]: this.amount }, mix: $state.snapshot(this.mix) }) {
    if (!sum(Object.values(how.mix))) return;
    app.serial(async () => {
      const r = await app.send<{ notes: Note[] }>("drift", { how });
      if (r) { app.drift = how; app.notes = r.notes; }
    });
  }

  from(e: Edge | null) {
    this.edges = e ? EDGES.filter((k) => (k === e) !== this.edges.includes(k)) : [];
    this.send();
  }

  // The seeds slider runs from 0.01 to 100, evenly by tens, with none at its left end.
  slider = $derived(this.unit === "cover" || !this.amount ? this.amount : Math.max(1, 25 * Math.log10(this.amount / 0.01)));
  slide(v: number) { this.amounts[this.unit] = this.unit === "cover" ? v : v && +(0.01 * 10 ** (v / 25)).toPrecision(2); }

  setMix(f: (t: string, i: number) => number) {
    this.#take({ native: this.native ? "today" : "", edges: this.edges, amount: { [this.unit]: this.amount }, mix: Object.fromEntries(app.W!.detail.labels.map((t, i) => [t, f(t, i)])) });
    this.send();
  }

  usual() {
    const d = app.W!.usual_drift!;
    this.#take(d);
    this.send(d);
  }

  /** Arrows across the sides it comes over. */
  marks(x: CanvasRenderingContext2D) {
    if (!this.amount) return;
    const map = app.map, [l, t] = map.toPx(0, 0), w = map.W * map.cam.s, h = map.H * map.cam.s;
    x.lineCap = x.lineJoin = "round";
    for (const e of this.edges) {
      const flat = e === "north" || e === "south", first = e === "north" || e === "west", s = first ? 1 : -1, n = Math.max(3, Math.round((flat ? w : h) / 90));
      for (const [c, k] of [["#f7f6f0", 5], ["#1f6a45", 2.2]] as const) {
        x.strokeStyle = c; x.lineWidth = k; x.beginPath();
        for (let i = 0; i < n; i++) {
          const p = (i + 0.5) / n, a = flat ? l + p * w : l + (first ? 0 : w), b = flat ? t + (first ? 0 : h) : t + p * h;
          const q = (m: number, o: number): [number, number] => (flat ? [a + o, b + s * m] : [a + s * m, b + o]);
          x.moveTo(...q(-13, 0)); x.lineTo(...q(17, 0)); x.moveTo(...q(10, -6)); x.lineTo(...q(17, 0)); x.lineTo(...q(10, 6));
        }
        x.stroke();
      }
    }
  }
}

export const seeder = new Seeder();
