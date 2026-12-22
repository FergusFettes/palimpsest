<script lang="ts">
  import { app } from "./app.svelte";
  import type { Show } from "./atlas.js";
  import { GROUPS, swatch } from "./layers";
  import { cap, fmt, MONTH } from "./util";
  const OVER: [keyof Show, string][] = [["rivers", "Rivers"], ["names", "Names"], ["contours", "Contours"], ["relief", "Relief"], ["cells", "Show cells"]];
  const over = $derived(OVER.filter(([k]) => app.backdrop || (k !== "rivers" && k !== "names")));
</script>

<section id="layers" class="p" aria-label="Map layers">
  <div id="groups">
    {#each GROUPS as g (g)}
      {const layers = $derived(app.G!.layers.filter((l) => l.group === g))}
      {#if layers.length}
        <details open><summary>{g}</summary>
          {#each layers as l (l.key)}<button class="lay" title={l.text} data-k={l.key} aria-pressed={l.key === app.view} onclick={() => app.setView(l.key)}><i style:background={swatch(l, app.W!)}></i>{l.label}<span class="st {l.status}">{["assumed", "invented"].includes(l.status) ? cap(l.status) : ""}</span></button>{/each}
        </details>
      {/if}
    {/each}
  </div>
  <div id="over">{#each over as [k, name] (k)}<label><input type="checkbox" checked={app.show[k]} onchange={(e) => app.overlay(k, e.currentTarget.checked)}>{name}</label>{/each}</div>
  {#if app.W!.life}
    {const m = $derived(Math.max(0, app.month))}
    <div id="herd">{#if app.herd}<label><input type="checkbox" bind:checked={app.deer}>Deer</label>{:else}<span>{app.month < 0 ? "Whole year" : MONTH[m]}</span>{/if}<button class="tab" id="turn" aria-pressed={app.turning} title="Let the months go by" onclick={() => app.turn12(!app.turning)}>{app.turning ? "Stop" : "Play"} months</button>
      {#if app.herd && app.deer}<small>{MONTH[m]}: {fmt(app.herd.months[m].length / 5)} deer</small><span class="deer"><i class="hind"></i>Hind<i class="stag"></i>Stag<i class="calf"></i>Calf</span>{/if}
      {#if app.herd?.made_up}<b class="madeup">Plants and deer are made-up samples, not results</b>{/if}</div>
  {/if}
</section>
