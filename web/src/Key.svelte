<script lang="ts">
  // What the colours of the current layer mean.
  import { app } from "./app.svelte";
  import { inside, mean } from "./cells";
  import { monthly, NONE, RAMPS, range, values } from "./layers";
  import type { Layer } from "./types";
  import { cap, fmt, MONTH } from "./util";

  let { l, aside = false }: { l: Layer; aside?: boolean } = $props();
  const W = $derived(app.W!), month = $derived(app.month);
  const turn = (m: number) => app.setView(app.view, m);
  const name = $derived((l.key === "basal" && app.solo !== null ? `${cap(W.detail.labels[app.solo])} alone` : l.key === "stops" && app.solo !== null ? `What stops ${W.detail.labels[app.solo]}` : l.label) + (l.kinds ? `, ${l.kinds[app.kind]}` : "") + (l.months ? `, ${month < 0 ? "whole year" : MONTH[month]}` : ""));
  const ends = $derived(l.ramp ? range(l) : null), digits = $derived(!ends ? 0 : ends[1] - ends[0] < 3 ? 2 : ends[1] - ends[0] < 12 ? 1 : 0);

  const swatches = $derived.by((): [string, string][] => {
    if (!l.colours) return W.detail.labels.map((t, i) => [t, W.detail.colours[i]]);
    void app.asked;
    const here = new Set(l.data!);
    return l.labels!.map((t, i): [string, string, number] => [t, l.colours![i], i]).filter((q) => here.has(q[2])).map(([t, c]) => [t, c]);
  });
  const holes = $derived(app.asked >= 0 && !!l.colours && l.data!.some((v, i) => v === NONE && W.land[i]));

  const bars = $derived.by(() => {
    if (!l.months) return [];
    const m = monthly(l, W), lo = Math.min(0, ...m), hi = Math.max(...m, 1e-9);
    return m.map((v, i) => ({ high: 2 + (26 * (v - lo)) / (hi - lo), title: `${MONTH[i]}: ${fmt(v, l.digits || 0)} ${l.unit}` }));
  });

  /** Where the value under the pointer lies on the bar, in %. */
  const under = $derived.by(() => {
    const q = ends && app.hover && !app.dragging && app.F && app.map.cellAt(app.hover.x, app.hover.y);
    if (!q) return null;
    const V = values(l), v = mean(inside(q, app.tool === "look" ? app.radius : 0), (i) => V[i]);
    return Number.isFinite(v) ? 100 * Math.max(0, Math.min(1, (v - ends[0]) / (ends[1] - ends[0]))) : null;
  });
</script>

<section id="key" class={["p", { aside }]} aria-label="Key">
  <header><h3 id="kname">{name}</h3><span class="st {l.status}">{cap(l.status)}</span></header>
  {#if ends}
    <div id="bar" style:background="linear-gradient(90deg,{RAMPS[l.ramp!]})">{#if under !== null}<u style:left="calc({under}% - 1px)"></u>{/if}</div>
    <div id="ends"><small>{fmt(ends[0], digits)}</small><small>{l.agg === "sum" && month < 0 ? `${l.unit} a year` : l.unit}</small><small>{fmt(ends[1], digits)}</small></div>
  {:else}
    {#if l.key === "stops"}<select aria-label="Species" value={app.solo} onchange={(e) => { app.solo = +e.currentTarget.value; e.currentTarget.blur(); }}>{#each W.detail.labels as t, k (t)}<option value={k}>{cap(t)}</option>{/each}</select>{#if app.year < app.asked}<small>As in {app.tell(app.asked)}, not the year on show</small>{/if}{/if}
    <div id="swatches">{#each swatches as [t, c], i (i)}{#if l.key === "forest"}<button class={{ faint: app.lit && app.lit !== t }} aria-pressed={app.lit === t} title="Pick out on the map" onclick={() => app.light(t)}><i style:background={c}></i>{cap(t)}</button>{:else}<span><i style:background={c}></i>{cap(t)}</span>{/if}{/each}{#if holes}<span>{l.key === "stops" ? "Hatched: no ground for trees" : "Hatched: no data"}</span>{/if}</div>
  {/if}
  {#if l.kinds}<div id="kinds">{#each l.kinds as k, i (k)}<button class="tab" aria-pressed={app.kind === i} onclick={() => app.setKind(i)}>{cap(k)}</button>{/each}</div>{/if}
  {#if l.months}
    <div id="months">
      {#each bars as b, m (m)}<button title={b.title} aria-pressed={month === m} onclick={() => turn(m)}><b style:height="{b.high}px"></b>{MONTH[m][0]}</button>{/each}
      <button class="yr" title="The whole year" aria-pressed={month < 0} onclick={() => turn(-1)}>Year</button>
    </div>
  {/if}
  <p id="ktext">{l.key === "forest" && app.lit ? `${cap(app.lit)} has a mark wherever it stands, and more the larger its part. The other trees are grey.` : l.text}</p>
</section>
