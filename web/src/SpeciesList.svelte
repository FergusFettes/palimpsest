<script lang="ts">
  // Every species weald knows, by any of its names, with what stops it here. A click puts it in the mix or takes it out.
  import { app } from "./app.svelte";
  import { colour, matching } from "./cells";
  import { painter } from "./painter.svelte";
  import { cap, fmt } from "./util";

  let text = $state(""), list: HTMLDivElement;
  const hits = $derived(matching(text));

  function limit(t: string): [string, boolean] {
    const g = painter.taxon(t), no = g ? Math.round(100 * g.dies) : 0;
    return [!g ? "" : no > 97 ? `too ${g.why} here` : no >= 1 ? `too ${g.why} on ${no}%` : `up to ${fmt(g.h_max)} m`, no > 50];
  }
  function enter(e: KeyboardEvent) {
    if (e.key !== "Enter" || !hits.length || !text.trim()) return;
    e.preventDefault();
    if (!painter.has(hits[0])) painter.add(hits[0]);
    text = "";
  }
</script>

<div id="species" class="find">
  <input class="txt" id="spq" type="search" autocomplete="off" spellcheck="false" aria-label="Search species" aria-controls="splist" placeholder="Search {app.W!.detail.labels.length} species" bind:value={text} oninput={() => (list.scrollTop = 0)} onkeydown={enter}>
  <div id="splist" bind:this={list}>
    {#each hits as t (t)}
      {const on = $derived(painter.has(t))}
      {const [why, bad] = $derived(limit(t))}
      <button data-t={t} aria-pressed={on} title="{on ? 'Take out of' : 'Add to'} the mix" onclick={() => painter.toggle(t)}><i style:background={colour(t)}></i>{cap(t)}<em>{app.W!.names?.[t]?.[0] ?? ""}</em><small class={{ bad }}>{why}</small><u>{on ? "✓" : ""}</u></button>
    {:else}<p>No species by that name.</p>{/each}
  </div>
</div>
