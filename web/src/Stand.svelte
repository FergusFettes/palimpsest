<script lang="ts">
  // What grows on the whole map, or in the place that is picked.
  import { app } from "./app.svelte";
  import { cellRef, inside, mean, species } from "./cells";
  import FindPlace from "./FindPlace.svelte";
  import History from "./History.svelte";
  import Inside from "./Inside.svelte";
  import Icon from "./Icon.svelte";
  import People from "./People.svelte";
  import Spark from "./Spark.svelte";
  import Weather from "./Weather.svelte";
  import { cap, fmt, sum } from "./util";

  let tab = $state("trees");
  const W = $derived(app.W!), E = $derived(app.E!), pick = $derived(app.pick), cells = $derived(pick ? inside(pick, pick.r) : []);
  const has = $derived(pick ? species(cells) : E.h.mean), total = $derived(sum(has));
  const ranked = $derived(has.map((x, i) => ({ x, i })).filter((a) => a.x >= 0.05 || W.detail.labels[a.i] === app.lit).sort((a, b) => b.x - a.x)), rows = $derived(ranked.filter((a, k) => k < 8 || W.detail.labels[a.i] === app.lit));
  const single = $derived(app.view === "basal" || app.view === "stops"), on = (i: number) => (single ? app.solo === i : app.lit === W.detail.labels[i]);
  const asks = $derived(single ? app.solo : app.lit ? W.detail.labels.indexOf(app.lit) : null);
  const trees = $derived(W.detail.labels.map((n, i) => ({ name: n, colour: W.detail.colours[i], also: W.names?.[n] ?? [], note: E.h.mean[i] >= 0.05 ? `${fmt(E.h.mean[i], 1)} m²/ha` : E.h.mean[i] > 0 ? "a few" : "none now" })));

  const title = $derived(!pick ? (W.settings.world === "island" ? "Invented island" : W.settings.name || W.size)
    : pick.r ? `${fmt(cells.length)} cell${cells.length === 1 ? "" : "s"} around ${cellRef(pick)}` : (W.land[cells[0]] ? "Cell " : "Sea, ") + cellRef(pick));

  const facts = $derived.by((): [string, string][] => {
    const basal: [string, string] = [fmt(total, 1), "m²/ha"];
    if (pick) return [[fmt(mean(cells, (i) => app.G!.elev[i])), "m high"], [fmt(mean(cells, (i) => E.frame.height[i] / 5)), pick.r ? "m, tall trees" : "m, tallest"], [fmt(mean(cells, (i) => E.frame.cover[i] / 2.55)) + "%", "cover"], basal];
    const stats = E.h.stats.map((s): [string, string] => { const m = /^([\d.]+)(%?) (.*)$/.exec(s); return m ? [fmt(+m[1]) + m[2], m[3]] : [s, ""]; });
    return [...stats, basal, [app.rate ? fmt(app.rate, app.rate < 10 ? 1 : 0) : "–", "years/s"]];
  });
</script>

<section id="stand" class="p" aria-label="What grows here">
  <header>
    <h3 id="who">{title}</h3>
    {#if pick}<button class="tab" id="unpick" title="Back to the whole map (Esc)" onclick={() => (app.pick = null)}>Whole map</button>{/if}
    {#each [["trees", "Trees", "tree"], ["sizes", "Sizes and deaths", "sizes"], ["folk", "People", "folk"]] as [k, name, icon] (k)}<button class="tab" aria-pressed={tab === k} title={name} onclick={() => (tab = k)}><Icon name={icon} /></button>{/each}
    <button class="tab" title={app.split ? "Close" : "Fold these panels away (h: both sides)"} aria-label="Fold away" onclick={() => { if (app.split) { app.table = false; app.pick = null; } else app.left = false; }}>‹</button>
  </header>
  {#if tab === "folk"}<People />{:else if tab === "sizes"}<Inside what="sizes" />{:else}
    {#if !pick}<small class="sizeline">{W.cell_m < 1000 ? `${W.cell_m} m` : `${W.cell_m / 1000} km`} cells, {W.preset ? "every tree by itself" : "trees kept by size class"}</small>{#if W.preset}<small class="sizeline" id="preset" title="Weald's own settings for boxes, by name. Building: a picture, not a proof">{W.preset}, building</small>{/if}{/if}
    <div id="facts">{#each facts as [value, what], i (i)}<div><b>{value}</b><small>{what}</small></div>{/each}</div>
    <FindPlace {trees} places={false} first={false} />
    <table><thead><tr><th>Species</th><th class="trend" title="Over the whole map, whatever is picked">{pick ? "Trend, whole map" : "Trend"}</th><th>m²/ha</th><th>Share</th></tr></thead>
      <tbody id="rows">
        {#each rows as { x, i } (i)}
          {const name = $derived(W.detail.labels[i])}
          <tr class={{ on: on(i) }} title={on(i) ? "Back to all of them" : `Pick out ${name} on the map`} tabindex="0" onclick={() => app.alone(i)} onkeydown={(e) => { if (e.key === "Enter") app.alone(i); }}>
            <td><i style:background={W.detail.colours[i]}></i>{cap(name)}</td><td class="trend"><Spark values={app.hist.slice(-60).map((m) => m.mean[i])} /></td><td class="n">{fmt(x, 1)}</td><td class="n">{fmt((100 * x) / (total || 1))}%</td>
          </tr>
        {/each}
      </tbody></table>
    {#if !rows.length}<div class="none">No trees yet.</div>{/if}
    {#if pick && W.land[cells[0]]}<Inside what="ground" />{/if}
    {#if pick}<small class="whole">Below: the whole map, not the place picked</small>{/if}
    {#if asks !== null && asks >= 0 && app.view !== "stops" && W.stops && !app.recorded}<button class="b sm stops" onclick={() => app.why(asks!)}>What stops {W.detail.labels[asks]} elsewhere?</button>{/if}
    <History />
    <Weather />
  {/if}
</section>
