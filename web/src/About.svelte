<script lang="ts">
  import { app } from "./app.svelte";
  import { cap } from "./util";
  const s = $derived(app.W?.settings);
</script>

<div id="about">
  {#each app.notes as n (n.what)}{const status = $derived(n.status.replace("prior", "assumed"))}<div><h3>{n.what} <span class="st {status}">{cap(status)}</span></h3><p>{n.text}</p></div>{/each}
  {#if app.backdrop}<div><h3>Backdrop</h3><p>Rivers and names are today's, from Ordnance Survey open data, without channels people dug. River width is wold's, from the mean flow. The faded land outside the frame is 1 km terrain and is not simulated. The model reads none of these.</p></div>{/if}
  {#if s?.world !== "island"}<div><h3>Whose data</h3><p>Contains OS data © Crown copyright and database right 2026. Contains Royal Mail data © Royal Mail copyright and database right 2026. Contains National Statistics data © Crown copyright and database right 2026. Contains British Geological Survey materials © UKRI 2026. HadUK-Grid climate data © Crown copyright, Met Office. All under the Open Government Licence v3.0. Lakes from HydroLAKES, CC BY 4.0; climate also from CHELSA, CC0. The map of Britain and the ground are wold's, CC BY 4.0. The file NOTICE has the full list.</p></div>{/if}
  {#if s}<div><h3>Made with</h3><p>weald {s.versions.weald.slice(0, 7)}, wold {s.versions.wold.slice(0, 7)}, seed {s.seed}{s.precision === "float32" ? ", 32-bit numbers, for trying things" : ""}.</p></div>{/if}
</div>
