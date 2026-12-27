// The tree painter: a mix of species and ages, how dense, on which ground, and a brush, an outline or the whole map.
import { app } from "./app.svelte";
import type { XY } from "./atlas.js";
import { herder } from "./herder.svelte";
import { values } from "./layers";
import { ask } from "./server";
import { fmt, sum } from "./util";

export type Unit = "cover" | "stems";
export type Row = { what: string; share: number; a: number; b: number };
type Mix = { unit: Unit; amount: number; rows: [string, number, number, number][] };
type Growth = { every: number; taxa: { name: string; h_max: number; tall: number[]; vigour: number[]; dies: number; why: string; oldest: number }[] };
type Limits = { height?: XY; slope?: XY; habitats?: string[] };
type Did = Record<string, unknown> & { ha: number; cover: number; planted?: Record<string, number> };
type How = { mode: string; amount?: Record<string, number>; mix?: { what: string; share: number; ages: XY }[] };

/** Examples to start from; nobody measured them. */
export const EXAMPLES: Record<string, Mix> = {
  "Old pinewood": { unit: "cover", amount: 45, rows: [["pine", 70, 80, 250], ["birch", 20, 20, 80], ["juniper", 5, 20, 80], ["rowan", 5, 10, 60]] },
  "Young birch and rowan": { unit: "cover", amount: 60, rows: [["birch", 70, 5, 30], ["rowan", 20, 5, 30], ["aspen", 10, 5, 30]] },
  "Upland oakwood": { unit: "cover", amount: 85, rows: [["oak", 60, 60, 200], ["birch", 20, 20, 60], ["hazel", 15, 10, 50], ["holly", 5, 20, 80]] },
  "Lowland mixed wood": { unit: "cover", amount: 90, rows: [["oak", 30, 40, 200], ["lime", 25, 40, 200], ["ash", 15, 20, 100], ["elm", 15, 30, 150], ["hazel", 15, 10, 60]] },
  "Wet wood": { unit: "cover", amount: 70, rows: [["alder", 60, 15, 80], ["willow", 25, 10, 50], ["birch", 15, 10, 50]] },
  "Pine plantation, one age": { unit: "stems", amount: 2000, rows: [["pine", 100, 40, 40]] },
};
export const TOP: Record<Unit, [number, number, number]> = { cover: [5, 100, 5], stems: [50, 5000, 50] }; // least, most, step
const none = () => ({ h0: null, h1: null, s0: null, s1: null }) as Record<"h0" | "h1" | "s0" | "s1", number | null>;
const saved = (): Record<string, Mix> => { try { return JSON.parse(localStorage.mixes || "{}"); } catch { return {}; } };
const big = (n: number) => (n >= 1e6 ? `${fmt(n / 1e6, 1)} million` : fmt(n));

class Painter {
  rows = $state<Row[]>([]);
  mode = $state<"replace" | "fill" | "clear">("replace");
  shape = $state<"brush" | "outline" | "all">("brush");
  unit = $state<Unit>("cover");
  amount = $state(40);
  preset = $state(""); // "E" and an example's name, "S" and a saved one's, or your own
  saved = $state.raw(saved());
  between = $state(none());
  habitats = $state<string[] | null>(null); // null is all of them
  growth = $state.raw<Growth | null>(null);
  undo = $state(0);
  stroke = $state.raw<XY[] | null>(null);
  #seen: string | null = null;

  total = $derived(sum(this.rows.map((r) => r.share)));
  ready = $derived(this.mode === "clear" || this.total > 0);
  form = $derived(app.tool === "fence" ? "outline" : app.tool === "paint" ? this.shape : "brush"); // clearing and planting only have the brush

  limits = $derived.by(() => {
    const pair = (a: number | null, b: number | null, lo: number, hi: number): XY | null => (a === null && b === null ? null : [Math.max(lo, a ?? lo), Math.min(hi, b ?? hi)]);
    const { h0, h1, s0, s1 } = this.between, height = pair(h0, h1, -500, 5000), slope = pair(s0, s1, 0, 90), o: Limits = {};
    if (height) o.height = height;
    if (slope) o.slope = slope;
    if (this.habitats) o.habitats = $state.snapshot(this.habitats);
    return o;
  });

  /** A shade over the cells that height or slope leaves out. */
  mask = $derived.by(() => {
    const { W, G } = app, { height, slope } = this.limits;
    if (!W || !G || (!height && !slope)) return null;
    const c = Object.assign(document.createElement("canvas"), { width: W.nx, height: W.ny }), g = c.getContext("2d")!, m = g.createImageData(W.nx, W.ny);
    const steep = G.layers.find((l) => l.key === "slope"), S = steep && values(steep), out = (v: number, q?: XY) => q && (v < q[0] || v > q[1]);
    for (let i = 0; i < W.c; i++) if (W.land[i] && (out(G.elev[i], height) || (S && out(S[i], slope)))) m.data.set([28, 39, 51, 120], 4 * i);
    g.putImageData(m, 0, 0);
    return c;
  });

  /** Another world is open, or its climate has changed. */
  world() {
    this.growth = null;
    if (this.#seen !== app.id) { this.#seen = app.id; this.undo = 0; this.habitats = null; this.between = none(); }
    if (!this.rows.length && app.W!.can_paint) this.use("EOld pinewood");
    if (app.tool === "paint") this.open();
  }

  open() {
    app.setPlay(false);
    if (app.view !== "forest") app.setView("forest");
    if (this.growth) return;
    const id = app.id;
    ask<Growth>(app.at("growth")).then((g) => { if (id === app.id) this.growth = g; }).catch(() => {});
  }

  // ---- the mix ---------------------------------------------------------------------------------------------

  use(preset: string) {
    this.preset = preset;
    const m = preset && (preset[0] === "E" ? EXAMPLES : this.saved)[preset.slice(1)];
    if (!m) return;
    this.rows = m.rows.filter((r) => app.W!.detail.labels.includes(r[0])).map(([what, share, a, b]) => ({ what, share, a, b }));
    this.unit = m.unit;
    this.amount = m.amount;
  }

  has = (what: string) => this.rows.some((r) => r.what === what);
  add(what: string) { const left = 100 - this.total; this.rows.push({ what, share: left > 0 ? left : 10, a: 20, b: 60 }); this.preset = ""; }
  toggle(what: string) { if (this.has(what)) { this.rows = this.rows.filter((r) => r.what !== what); this.preset = ""; } else this.add(what); }

  keep() {
    const S = { ...this.saved };
    if (this.preset[0] === "S") { delete S[this.preset.slice(1)]; this.preset = ""; }
    else {
      const n = this.rows.length ? (prompt("Name this mix") || "").trim().slice(0, 40) : "";
      if (!n) return;
      S[n] = { unit: this.unit, amount: this.amount, rows: this.rows.map((r) => [r.what, r.share, r.a, r.b]) };
      this.preset = "S" + n;
    }
    localStorage.mixes = JSON.stringify(S);
    this.saved = S;
  }

  taxon = (what: string) => this.growth?.taxa.find((t) => t.name === what);

  /** What this ground does to that species at those ages, and whether that is a warning. */
  note(r: Row): [string, boolean] {
    const g = this.taxon(r.what);
    if (!g) return ["", false];
    const v = g.vigour[1], no = Math.round(100 * g.dies);
    if (no > 97) return [`Too ${g.why} for it here, by weald's rules.`, true];
    const typical = v >= 0.1, k = (typical ? v : g.vigour[2]) / this.growth!.every, tall = (age: number) => { const x = Math.min(k * age, g.tall.length - 1.001), i = Math.floor(x); return fmt(g.tall[i] + (x - i) * (g.tall[i + 1] - g.tall[i])); }, a = tall(r.a), b = tall(r.b);
    return [`About ${a === b ? b : `${a} to ${b}`} m tall on ${typical ? "typical" : "the best"} ground here.${no >= 1 ? ` Too ${g.why} for it on ${no}% of it.` : ""}${r.b > g.oldest ? ` Fewer than 1 in 100 reach ${fmt(g.oldest)} years.` : ""}`, no > 50 || r.b > g.oldest];
  }

  // ---- painting --------------------------------------------------------------------------------------------

  apply(area: object) {
    const how: How = { mode: this.mode }, where = this.limits;
    if (this.mode !== "clear") Object.assign(how, { amount: { [this.unit]: this.amount }, mix: this.rows.filter((r) => r.share > 0).map((r) => ({ what: r.what, share: r.share, ages: [Math.min(r.a, r.b), Math.max(r.a, r.b)] })) });
    app.serial(async () => {
      const r = await app.send<{ undo: number; painted: number; did: Did }>("paint", { area, where, how });
      if (r) { this.#told(r); app.say(this.#report(r.did, how)); }
    });
  }

  back() {
    if (this.undo) app.serial(async () => { const r = await app.send<{ undo: number; painted: number }>("undo"); if (r) { this.#told(r); app.say("Took back the last painting."); } });
  }

  #told(r: { undo?: number; painted?: number }) { this.undo = r.undo ?? this.undo; app.painted = r.painted ?? app.painted; }

  #report(d: Did, how: How) {
    const planted = Object.entries(d.planted ?? {}), no = Object.entries((d["cannot live on %"] ?? {}) as Record<string, number>), want = how.amount?.cover, ha = fmt(d.ha, d.ha < 10 ? 1 : 0), t: string[] = [];
    if (how.mode === "clear") t.push(`Cleared ${big(d["stems felled"] as number)} trees from ${ha} ha.`);
    else if (planted.length) t.push(`Planted ${planted.map(([k, v]) => `${big(v)} ${k}`).join(", ")} on ${ha} ha. Cover there is now ${fmt(d.cover)}%.`);
    else t.push(how.mode === "fill" && !no.length ? "Nothing planted: it is already that dense." : "Nothing planted.");
    if (no.length) t.push(`Left out where weald says they cannot live: ${no.map(([k, v]) => `${k} on ${v}% of it`).join(", ")}.`);
    else if (want && d.cover < 0.7 * want) t.push("Cover is lower than asked, because young trees have small crowns and planting stops at 10,000 a hectare.");
    return t.join(" ");
  }

  // ---- the stroke ------------------------------------------------------------------------------------------

  down(p: XY) {
    if (this.form === "all") return;
    if (app.tool === "paint" && !this.ready) return app.say("Add a species to the mix first.");
    this.stroke = [p];
  }

  move(p: XY) {
    const s = this.stroke!, q = s.at(-1)!, least = Math.max(3 / app.map.cam.s, this.form === "brush" ? app.radius / 4 : 0);
    if (Math.hypot(p[0] - q[0], p[1] - q[1]) < least) return;
    const next = [...s, p];
    this.stroke = next.length > 590 ? next.filter((_, i) => i % 2 === 0) : next;
  }

  up() {
    const points = this.stroke!.map(([x, y]): XY => [Math.round(x * 10) / 10, Math.round(y * 10) / 10]);
    this.stroke = null;
    if (app.tool === "fence") { if (points.length > 2) herder.fence({ shape: "outline", points }, herder.up); else app.say("Drag a line round the ground you want."); }
    else if (app.tool !== "paint") app.work(points);
    else if (this.shape === "brush") this.apply({ shape: "brush", points, radius: app.radius });
    else if (points.length > 2) this.apply({ shape: "outline", points });
    else app.say("Drag a line around the ground you want.");
  }

  dim(x: CanvasRenderingContext2D) {
    if (!this.mask) return;
    const map = app.map, [a, b] = map.toPx(0, 0);
    x.imageSmoothingEnabled = false;
    x.drawImage(this.mask, a, b, map.W * map.cam.s, map.H * map.cam.s);
  }

  marks(x: CanvasRenderingContext2D) {
    const clearing = (app.tool === "paint" ? this.mode : app.tool) === "clear", [line, fill] = clearing ? ["#b0134f", "#b0134f4d"] : ["#1f6a45", "#1f6a4559"];
    const map = app.map, r = app.radius * map.cam.s, s = this.stroke, h = app.hover, path = new Path2D();
    const edge = (p?: Path2D) => { for (const [c, w] of [["#f7f6f0", 3.5], [line, 1.75]] as const) { x.strokeStyle = c; x.lineWidth = w; if (p) x.stroke(p); else x.stroke(); } };
    s?.forEach((p, i) => { const [a, b] = map.toPx(...p); if (i) path.lineTo(a, b); else path.moveTo(a, b); });
    x.lineJoin = x.lineCap = "round";
    if (s && this.form === "brush") {
      if (s.length < 2) { const [a, b] = map.toPx(...s[0]); path.lineTo(a + 0.01, b); }
      x.strokeStyle = fill; x.lineWidth = 2 * r; x.stroke(path);
    }
    if (s && this.form === "outline") { path.closePath(); x.fillStyle = fill; x.fill(path); edge(path); }
    if (h && this.form === "brush") { x.beginPath(); x.arc(h.x, h.y, Math.max(3, r), 0, 7); if (!s) { x.fillStyle = fill; x.fill(); } edge(); }
  }
}

export const painter = new Painter();
