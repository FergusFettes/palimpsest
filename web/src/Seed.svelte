<script lang="ts">
  import { app } from "./app.svelte";
  import { colour, matching } from "./cells";
  import MixBar from "./MixBar.svelte";
  import { seeder as s } from "./seeder.svelte";
  import type { Edge } from "./types";
  import { cap, fmt } from "./util";

  const ROSE: [Edge | null, string][] = [["north", "North"], ["west", "West"], [null, "Everywhere"], ["east", "East"], ["south", "South"]];
  let text = $state("");
  const labels = $derived(app.W!.detail.labels), hits = $derived(matching(text)), edges = $derived(s.edges.length > 0);
  const amount = $derived(!s.amount ? "None" : edges ? `${fmt(s.amount)}% cover` : `${s.amount < 1 ? s.amount.toPrecision(1) : fmt(s.amount, s.amount < 10 ? 1 : 0)} a m²`);
  const share = (v: number) => (v ? `${fmt((100 * v) / s.total, (100 * v) / s.total < 1 ? 1 : 0)}%` : "–");
  function asMap() { const m = app.E!.h.mean; if (m.some((v) => v > 0.01)) s.setMix((_, i) => (m[i] > 0.01 ? m[i] : 0)); else app.say("No trees on the map yet."); }
</script>

<section id="seed" class="p" aria-label="Seed from outside the map">
  <header><h3>Seed from outside</h3><small>Free, and not part of the game</small><button class="tab" title="Close (Esc)" onclick={() => app.setTool("look")}>Close</button></header>
  <div class="body">
    {#if app.drift?.around}<p class="around">Now it comes from the trees in the history's squares around this box. Changing anything here replaces that; “Back to the usual seed” brings it back.</p>{/if}
    <div class="ph"><b>Where from</b></div>
    <div id="rose" role="group" aria-label="Where the seed comes from">{#each ROSE as [e, name] (name)}<button data-e={e ?? ""} aria-pressed={e ? s.edges.includes(e) : !edges} onclick={() => s.from(e)}>{name}</button>{/each}</div>
    <div class="ph"><b id="sdhow">{edges ? "How dense the wood beyond is" : "How much falls, a year"}</b></div>
    <div class="sl"><input type="range" id="sdr" min="0" max="100" step="1" aria-labelledby="sdhow" value={s.slider} oninput={(e) => s.slide(+e.currentTarget.value)} onchange={() => s.send()}><output id="sdo">{amount}</output></div>
    <small id="sdtext">{edges ? `As if a wood of this mix stood along the ${s.edges.join(" and ")} edge${s.edges.length > 1 ? "s" : ""}. Each species sheds and spreads its own way: birch in clouds, oak in handfuls. Most lands within a few hundred metres.` : "The same on every hectare, wherever the trees are. The mix is counted in seeds."}</small>
    {#if app.W!.native}<label id="sdnative" class="ck" title="Native range today, from the Plant Atlas 2020, by broad region"><input type="checkbox" checked={s.native} onchange={(e) => { s.native = e.currentTarget.checked; s.send(); }}>Only species native here today</label>{/if}
    <div class="ph"><b>Mix</b><button class="b sm" id="sdsame" onclick={() => s.setMix(() => 1)}>All alike</button><button class="b sm" id="sdmap" title="Use the shares of the trees now on the map" onclick={asMap}>As on the map</button><button class="b sm" id="sdnone" onclick={() => (s.mix = {})}>None</button></div>
    <MixBar parts={labels.map((t) => [t, (s.mix[t] || 0) * s.let(t)])} />
    <div class="find"><input class="txt" id="sdq" type="search" autocomplete="off" spellcheck="false" aria-label="Search species" placeholder="Search {labels.length} species" bind:value={text}>
      <div id="sdlist">
        {#each hits as t (t)}
          {const v = $derived(s.mix[t] || 0)}
          <label data-t={t} class={{ off: !v || !s.let(t) }} title={(app.W!.names?.[t]?.[0] ?? "") + (s.let(t) ? "" : ", not native here")}><i style:background={colour(t)}></i>{cap(t)}<input type="range" min="0" max="100" step="1" aria-label="Share of {t}" value={v} oninput={(e) => (s.mix[t] = +e.currentTarget.value)} onchange={() => s.send()}><output>{s.let(t) ? share(v * s.let(t)) : "away"}</output></label>
        {:else}<p>No species by that name.</p>{/each}
      </div>
    </div>
    <small id="sdnote">{s.total ? "" : "Give at least one species that can come in a share."}</small>
  </div>
  <footer><button class="b sm" id="sdreset" onclick={() => s.usual()}>Back to the usual seed</button></footer>
</section>
