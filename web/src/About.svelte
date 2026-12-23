<script lang="ts">
  import { app } from "./app.svelte";
  import { cap } from "./util";
  const s = $derived(app.W?.settings);
</script>

<div id="about">
  {#each app.notes as n (n.what)}{const status = $derived(n.status.replace("prior", "assumed"))}<div><h3>{n.what} <span class="st {status}">{cap(status)}</span></h3><p>{n.text}</p></div>{/each}
  {#if app.backdrop}<div><h3>Backdrop</h3><p>Rivers and names are today's, from Ordnance Survey open data, without channels people dug. River width is drawn from the length of river upstream. The faded land outside the frame is 1 km terrain and is not simulated. The model reads none of these.</p></div>{/if}
  {#if s}<div><h3>Made with</h3><p>weald {s.versions.weald.slice(0, 7)}, wold {s.versions.wold.slice(0, 7)}, seed {s.seed}{s.precision === "float32" ? ", 32-bit numbers, for trying things" : ""}.</p></div>{/if}
</div>
