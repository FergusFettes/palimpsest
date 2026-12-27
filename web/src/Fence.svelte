<script lang="ts">
  import { app } from "./app.svelte";
  import { herder as h } from "./herder.svelte";
  import { fmt } from "./util";
  const n = $derived(h.herd?.fenced?.length ?? 0), ha = $derived((n * app.W!.cell_m ** 2) / 1e4);
</script>

<div id="fence">
  <small>Drag a line round the ground to keep deer out of. The fence follows whole cells of {fmt(app.W!.cell_m)} m, and never leaks, breaks or is jumped. Deer inside are driven out.</small>
  <div class="send"><b>Fence</b>
    <button class="b sm" aria-pressed={h.up} onclick={() => (h.up = true)}>Put up</button><button class="b sm" aria-pressed={!h.up} disabled={!n} onclick={() => (h.up = false)}>Take down</button>
    <span class="num">{n ? `${fmt(ha)} ha fenced` : "None yet"}</span>
    <button class="b" id="unfence" disabled={!n} onclick={() => h.fence(null, false)}>Take all down</button></div>
</div>
