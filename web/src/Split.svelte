<script lang="ts">
  // Under and over two maps of one world: what each shows, its key, and its course over time.
  import { app } from "./app.svelte";
  import type { Show } from "./atlas.js";
  import History from "./History.svelte";
  import Key from "./Key.svelte";
  import { GROUPS } from "./layers";
  import type { Layer } from "./types";
  import { fmt } from "./util";

  const OVER: [keyof Show, string][] = [["rivers", "Rivers"], ["names", "Names"], ["contours", "Contours"], ["relief", "Relief"], ["cells", "Cells"]];
  const W = $derived(app.W!), forest = (l: Layer) => l.key === "forest" || l.key === "basal";
  const line = (l: Layer) => {
    const v = app.hist.map((m) => m.live[l.key]).filter((x) => x !== undefined), top = Math.max(1e-9, ...v);
    return { v, d: v.map((x, i) => `${i ? "L" : "M"}${((300 * i) / Math.max(1, v.length - 1)).toFixed(1)} ${(58 - (55 * x) / top).toFixed(1)}`).join("") };
  };
</script>

{#snippet choose(l: Layer, set: (k: string) => void, name: string)}
  <select aria-label={name} value={l.key} onchange={(e) => { set(e.currentTarget.value); e.currentTarget.blur(); }}>
    {#each GROUPS as g (g)}{const ls = $derived(app.G!.layers.filter((x) => x.group === g))}{#if ls.length}<optgroup label={g}>{#each ls as x (x.key)}<option value={x.key}>{x.label}</option>{/each}</optgroup>{/if}{/each}
  </select>
{/snippet}

{#snippet low(l: Layer)}
  <Key {l} />
  {#if forest(l)}<History />
  {:else if l.live}
    {const q = $derived(line(l))}
    <figure>
      <svg viewBox="0 0 300 60" preserveAspectRatio="none" role="img" aria-label="{l.label}, mean over the land through time">{#if q.v.length > 1}<path d={q.d} />{/if}</svg>
      <figcaption><small>Mean over the land, from {app.tell(app.hist[0]?.y ?? 0).toLowerCase()}</small><small>{q.v.length ? `${fmt(q.v.at(-1)!, 1)} ${l.unit}` : ""}</small></figcaption>
    </figure>
  {/if}
{/snippet}

<div id="two">
  <header><b>{W.settings.name || W.size}</b><button class="b sm" aria-pressed={app.table} onclick={() => { app.table = !app.table; if (!app.table) app.pick = null; }}>What grows here</button>{@render choose(app.layer!, (k) => app.setView(k), "Layer of the first map")}</header>
  <header class="right">{@render choose(app.second!, (k) => app.setOther(k), "Layer of the second map")}
    <span class="over">{#each OVER.filter(([k]) => app.backdrop || (k !== "rivers" && k !== "names")) as [k, name] (k)}<label><input type="checkbox" checked={app.show[k]} onchange={(e) => app.overlay(k, e.currentTarget.checked)}>{name}</label>{/each}</span></header>
  <div class="low">{@render low(app.layer!)}</div>
  <div class="low right">{@render low(app.second!)}</div>
  <div class="foot"></div>
</div>
