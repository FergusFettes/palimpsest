<script lang="ts">
  import { onMount } from "svelte";
  import { app } from "./app.svelte";
  import { nav } from "./nav.svelte";
  import Page from "./Page.svelte";
  import Past from "./Past.svelte";
  import Worlds from "./Worlds.svelte";

  onMount(() => nav.route(true));
  $effect(() => {
    const ready = nav.fresh.filter((s) => s.id);
    document.title = ready.length ? `${ready[0].name} is ready` : !nav.home && app.W ? `${app.W.settings.name ?? "palimpsest"}, ${app.tell(app.year)}` : "palimpsest";
  });
  /** After a mouse click the keys go back to the map, so space plays rather than pressing the last button again. */
  function release(e: MouseEvent) {
    const b = (e.target as Element).closest?.("button");
    if (b && e.detail && !b.closest("dialog")) b.blur();
  }
</script>

<svelte:window onclick={release} onhashchange={() => nav.route()} />
<div id="live" inert={nav.home}><Page /></div>
<Past />
{#if app.message}<div id="say" class="p" role="status">{app.message}</div>{/if}
<Worlds />
