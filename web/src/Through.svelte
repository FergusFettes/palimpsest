<script lang="ts" module>
  /** A tree through the pictures of a run: its part of the ground, %; null where there is no land. */
  export type Kind = { name: string; colour: string; key: string; of: (number | null)[] };
</script>

<script lang="ts">
  // Trees, or one amount, through all the years of a run. Point for a year, press or drag to go there.
  import { fmt, sum, words } from "./util";
  let { years, frame, seek, kinds = [], one = null, high = 96, lit = null, light }: { years: number[]; frame: number; seek: (bp: number) => void; kinds?: Kind[]; one?: { of: (number | null)[]; label: string; unit: string; digits?: number } | null; high?: number; lit?: string | null /* the tree picked out */; light?: (name: string) => void } = $props();
  let w = $state(300), at = $state<number | null>(null);
  const k = $derived(Math.min(at ?? frame, years.length - 1)), first = $derived(years[0]), last = $derived(years.at(-1)!);
  const X = (bp: number) => (w * (first - bp)) / Math.max(1, first - last);
  const cover = $derived(years.map((_, i) => (kinds.length && kinds[0].of[i] === null ? null : sum(kinds.map((q) => q.of[i] ?? 0)))));
  const top = $derived(one ? Math.max(1e-9, ...one.of.map((v) => v ?? 0)) : 100);
  const Y = (v: number) => high - ((high - 2) * v) / top;
  const bands = $derived.by(() => {
    const low = years.map(() => 0);
    return kinds.map((q) => {
      const from = low.slice();
      q.of.forEach((v, i) => (low[i] += v ?? 0));
      return { c: q.colour, name: q.name, d: "M" + from.map((v, i) => `${X(years[i]).toFixed(1)} ${Y(v).toFixed(1)}`).join("L") + "L" + low.map((v, i) => `${X(years[i]).toFixed(1)} ${Y(v).toFixed(1)}`).reverse().join("L") + "Z" };
    });
  });
  const known = $derived(kinds.some((q) => q.name.toLowerCase() === lit));
  const path = $derived(one ? one.of.map((v, i) => (v === null ? "" : `${i && one.of[i - 1] !== null ? "L" : "M"}${X(years[i]).toFixed(1)} ${Y(v).toFixed(1)}`)).join("") : "");
  const sea = $derived.by(() => { const v = one ? one.of : cover, out: [number, number][] = []; v.forEach((x, i) => { if (x !== null) return; if (out.at(-1)?.[1] === i - 1) out.at(-1)![1] = i; else out.push([i, i]); }); return out; });
  const ticks = $derived([8000, 6000, 4000, 2000].map((y) => ({ bp: 1949 + y, t: `${y} BC` })).concat({ bp: 1949, t: "AD 1" }).filter((q) => X(q.bp) > 18 && X(q.bp) < w - 18));
  const said = $derived.by(() => {
    if (one) { const v = one.of[k]; return v === null ? "no value" : `${fmt(v, one.digits ?? (top < 10 ? 1 : 0))} ${one.unit}`; }
    const c = cover[k];
    if (c === null) return "sea or ice";
    const own = kinds.find((q) => q.name.toLowerCase() === lit);
    if (own) { const v = own.of[k] ?? 0; return `${own.name.toLowerCase()} on ${v > 0 && v < 0.5 ? "<1" : fmt(v)}% of the ground`; }
    const most = kinds.map((q) => ({ n: q.name, v: q.of[k] ?? 0 })).sort((p, q) => q.v - p.v).slice(0, 2).filter((q) => q.v >= 0.01 * c && c >= 0.5);
    return c < 0.5 ? "no trees" : `${fmt(c)}% wooded${most.map((q) => `, ${q.n.toLowerCase()}`).join("")}`;
  });
  function point(e: PointerEvent) {
    const b = (e.currentTarget as Element).getBoundingClientRect(), bp = first - ((first - last) * (e.clientX - b.left)) / b.width;
    at = years.reduce((q, y, i) => (Math.abs(y - bp) < Math.abs(years[q] - bp) ? i : q), 0);
    if (e.buttons && (!on || (moved ||= Math.abs(e.clientX - from) > 3))) seek(years[at]);
  }
  let on = "", from = 0, moved = false; // the tree pressed, and whether the pointer has gone on from there
  function press(e: PointerEvent) {
    on = (light && (e.target as Element).getAttribute("data-tree")) || ""; from = e.clientX; moved = false;
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
    point(e);
  }
  function let_go() { if (on && !moved) light!(on); on = ""; }
</script>

<div class="thru">
  <div class="row"><b>{one ? one.label : "Through time"}</b><small>{words(years[k])}: {said}</small></div>
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="plate" bind:clientWidth={w} style:height="{high}px" title={light && kinds.length ? "Click a tree to pick it out on the map. Drag for a year" : undefined} onpointerdown={press} onpointerup={let_go} onpointercancel={() => (on = "")} onpointermove={point} onpointerleave={() => (at = null)}>
    <svg width={w} height={high} aria-hidden="true">
      {#each sea as [a, b] (a)}<rect class="sea" x={X(years[a])} width={Math.max(2, X(years[b]) - X(years[a]))} height={high} />{/each}
      {#if !one}<path class="grid" d="M0 {Y(50)}H{w}" />{/if}
      {#each bands as b (b.name)}<path d={b.d} data-tree={b.name.toLowerCase()} style:fill={b.c} opacity={known && b.name.toLowerCase() !== lit ? 0.2 : 1} />{/each}
      {#if path}<path class="ln" d={path} />{/if}
      {#if at !== null && at !== frame}<path class="look" d="M{X(years[at])} 0V{high}" />{/if}
      <path class="now" d="M{X(years[Math.min(frame, years.length - 1)])} 0V{high}" />
    </svg>
    <span class="full">{one ? `${fmt(top, top < 10 ? 1 : 0)} ${one.unit}` : "all wooded"}</span>
  </div>
  <div class="axis">{#each ticks as t (t.t)}<small style:left="{X(t.bp)}px">{t.t}</small>{/each}</div>
</div>
