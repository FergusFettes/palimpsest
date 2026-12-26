<script lang="ts">
  // What only the running world can say of a place: each kind of ground in it, how thick the trunks are, and what the trees died of.
  import { app } from "./app.svelte";
  import { inside } from "./cells";
  import { ask } from "./server";
  import { cap, fmt, sum } from "./util";

  type Told = { year: number; habitats: { label: string; bare: boolean; share: number; basal: number; top: [string, number][]; drink: number | null; wet: number | null }[]; sizes: number[]; stems: number[][] };
  let { what }: { what: "ground" | "sizes" } = $props();
  let told = $state.raw<Told | null>(null), busy = false, again = false;
  const W = $derived(app.W!), D = $derived(W.detail), pct = (v: number | null) => (v === null ? "–" : `${fmt(100 * v)}%`);

  async function look() {
    if (busy) { again = true; return; }
    busy = true;
    const id = app.id, cells = app.pick ? inside(app.pick, app.pick.r) : null;
    try { const r = await ask<Told>(app.at("inside"), cells ? { cells } : {}); if (id === app.id) told = r; } catch { told = null; }
    busy = false;
    if (again) { again = false; look(); }
  }
  $effect(() => { void [app.pick, app.E]; if (!app.recorded && app.E) look(); });

  const bins = $derived.by(() => {
    if (!told) return [];
    const all = told.stems.map((s) => sum(s)), most = Math.max(1e-9, ...all.map(Math.sqrt)); // heights by the square root: seedlings outnumber old trees a thousandfold
    return told.stems.map((s, k) => {
      let y = 0;
      const high = (100 * Math.sqrt(all[k])) / most, to = told!.sizes[k + 1];
      return { all: all[k], name: to ? `${told!.sizes[k]} to ${to} cm` : `${told!.sizes[k]} cm or more`, parts: s.map((v, t) => { const h = all[k] ? (high * v) / all[k] : 0; y += h; return { t, h, y: 100 - y }; }).filter((p) => p.h > 0.3) };
    });
  });

  const CAUSES: [string, string, string][] = [["other", "Age, crowding, drought, wet, deer, random clearing", "#9aa3a3"], ["storm", "Storms", "#5b5f91"], ["fire", "Fire", "#b8432f"], ["cut", "Cut", "#1c2733"]];
  const ha = $derived((W.land.reduce((a, b) => a + b, 0) * W.cell_m ** 2) / 1e4);
  const deaths = $derived.by(() => {
    const H = app.hist.filter((m) => m.fate).slice(-61), out: { y: number; v: number[] }[] = [];
    for (let i = 1; i < H.length; i++) {
      const a = H[i - 1], b = H[i], n = (b.y - a.y) * ha, d = (k: string) => Math.max(0, (b.fate![k] ?? 0) - (a.fate![k] ?? 0)) / n;
      if (n > 0) out.push({ y: b.y, v: [Math.max(0, d("died") - d("thrown")), d("thrown"), d("burned"), d("felled")] });
    }
    return out;
  });
  const top = $derived(Math.max(1e-9, ...deaths.map((d) => sum(d.v)))), seen = $derived(CAUSES.map((_, k) => deaths.some((d) => d.v[k] > 0)));
</script>

{#if app.recorded}<p class="none">Only a live world can say this. Carry the saved run on to ask it.</p>
{:else if told}
  {#if app.year < told.year}<small class="whole">As it stands in {app.tell(told.year)}, not the year on show</small>{/if}
  {#if what === "ground"}
    <table class="ground"><thead><tr><th>Kind of ground</th><th>Of it</th><th title="Of the water the trees could have used while growing, what they got last year">Thirst met</th><th title="Share of the growing season with roots in water">Wet</th><th>m²/ha</th></tr></thead>
      <tbody>{#each told.habitats as h (h.label)}
        <tr><td>{cap(h.label)}<small>{h.top.map(([t]) => t).join(", ") || (h.bare ? "no trees can stand here" : "no trees")}</small></td><td class="n">{pct(h.share)}</td><td class="n">{h.bare ? "" : pct(h.drink)}</td><td class="n">{h.bare ? "" : pct(h.wet)}</td><td class="n">{h.bare ? "" : fmt(h.basal, 1)}</td></tr>
      {/each}</tbody></table>
    {#if told.habitats.some((h) => h.label === "floodplain" && h.drink !== null)}<small class="whole">Which trees stand on floodplains, and how much wood, rests on a ten-year mean depth to water with no source yet.</small>{/if}
  {:else}
    <div class="sizes">
      <b>Trunks by thickness</b><small>{app.pick ? "in the place picked" : "over the whole map"}, stems a hectare</small>
      <div class="bins">{#each bins as b, k (k)}<div title="{b.name}: {fmt(b.all, b.all < 10 ? 1 : 0)} stems a hectare"><small>{b.all >= 0.05 ? fmt(b.all, b.all < 10 ? 1 : 0) : ""}</small><svg viewBox="0 0 10 100" preserveAspectRatio="none">{#each b.parts as p (p.t)}<rect x="0" width="10" y={p.y} height={p.h} fill={D.colours[p.t]} />{/each}</svg><small>{told.sizes[k]}</small></div>{/each}</div>
      <small>From this many cm. Heights go by the square root, so that few old trees still show.</small>
      <b class="gap">What trees died of</b><small>over the whole map, stems a hectare a year, at most {fmt(top, top < 10 ? 1 : 0)}</small>
      {#if deaths.length}
        <svg class="deaths" viewBox="0 0 {deaths.length} 100" preserveAspectRatio="none" role="img" aria-label="Deaths by cause through time">{#each deaths as d, i (d.y)}{#each d.v as v, k (k)}<rect x={i + 0.06} width="0.88" y={100 - (100 * sum(d.v.slice(0, k + 1))) / top} height={(100 * v) / top} fill={CAUSES[k][2]}><title>{app.tell(d.y)}, {CAUSES[k][1].toLowerCase()}: {fmt(v, 1)}</title></rect>{/each}{/each}</svg>
        <div class="ends"><small>{app.tell(deaths[0].y)}</small><small>{app.tell(deaths.at(-1)!.y)}</small></div>
        <div class="kinds">{#each CAUSES as [k, name, c], i (k)}{#if seen[i]}<span><i style:background={c}></i>{name}</span>{/if}{/each}</div>
        <small>weald counts storm deaths by themselves; it does not yet split the rest.</small>
      {:else}<small>None yet: let some years pass.</small>{/if}
    </div>
  {/if}
{/if}
