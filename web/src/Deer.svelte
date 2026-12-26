<script lang="ts">
  import { app } from "./app.svelte";
  import { herder as h } from "./herder.svelte";
  import { nav } from "./nav.svelte";
  import { fmt } from "./util";
  const d = $derived(h.herd), km2 = $derived((app.W!.land.reduce((a, v) => a + (v ? 1 : 0), 0) * app.W!.cell_m ** 2) / 1e6);
</script>

<div id="deer">
  <small>Red deer, one by one, from wights. They live on {app.W!.settings.floor ? "weald's grass and heather" : "stand-in food"}, so how many there are is not a finding: herds here swing far more than real ones. {app.W!.settings.browsing ? "They eat young trees here." : "They leave the trees alone here."} <button class="link" onclick={() => nav.tell("deer")}>How they work</button></small>
  <div class="send"><b>Let go</b><input type="range" id="many" min="10" max={Math.min(d?.most ?? 1000, 3000)} step="10" aria-label="How many deer" bind:value={h.many}><output>{fmt(h.many)} deer</output><button class="b go" id="release" onclick={() => h.release()}>Release</button></div>
  {#if d?.all}
    <div class="send"><b>{fmt(d.all)} deer</b><span class="num">{fmt(d.hinds)} hinds, {fmt(d.stags)} stags, {fmt(d.calves)} calves  ·  {fmt(d.all / km2, 1)} a km²{d.births || d.deaths ? `  ·  ${fmt(d.births)} born, ${fmt(d.deaths)} died since the last picture` : ""}</span><button class="b" id="takeaway" onclick={() => h.take()}>Take away</button></div>
  {/if}
</div>
