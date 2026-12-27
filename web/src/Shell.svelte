<script lang="ts">
  import { onMount } from "svelte";
  import Arms from "./Arms.svelte";
  import { app } from "./app.svelte";
  import { nav } from "./nav.svelte";
  import Isle from "./Isle.svelte";
  import Page from "./Page.svelte";
  import Past from "./Past.svelte";
  import Profile from "./Profile.svelte";
  import Run from "./Run.svelte";
  import Tree from "./Tree.svelte";
  import { cap } from "./util";
  import Worlds from "./Worlds.svelte";

  onMount(() => { const bare = !location.hash; nav.route(true); if (bare) app.worlds = true; }); // with nowhere asked for, begin by choosing land
  $effect(() => {
    const ready = nav.fresh.filter((s) => s.id);
    document.title = nav.arms ? "Runs side by side" : nav.isle ? "Deer on Arran" : nav.run ? "About this run" : nav.who ? (nav.who === "deer" ? "Red deer" : cap(nav.who)) : ready.length ? `${ready[0].name} is ready` : !nav.home && app.W ? `${app.W.settings.name ?? "palimpsest"}, ${app.tell(app.year)}` : "palimpsest";
  });
  /** After a mouse click the keys go back to the map, so space plays rather than pressing the last button again. */
  function release(e: MouseEvent) {
    const b = (e.target as Element).closest?.("button");
    if (b && e.detail && !b.closest("dialog")) b.blur();
  }
</script>

<svelte:window onclick={release} onhashchange={() => nav.route()} />
<div id="live" inert={nav.home || nav.covered}><Page /></div>
<Past />
{#if app.message}<div id="say" class="p" role="status">{app.message}</div>{/if}
<Worlds />
{#if nav.arms}{#key nav.arms}<Arms name={nav.arms} />{/key}{:else if nav.isle}<Isle />{:else if nav.run}{#key nav.run}<Run name={nav.run} />{/key}{:else if nav.who === "deer"}<Profile who={nav.who} />{:else if nav.who}{#key nav.who}<Tree who={nav.who} />{/key}{/if}
