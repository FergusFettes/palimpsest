<script lang="ts">
  // This wood beside the same one had there never been deer: a page to read or print.
  import { app } from "./app.svelte";
  import { unpack } from "./compare";
  import { fmt } from "./util";
  const c = $derived(app.beside!), s = $derived(app.W!.settings);
  const ROWS: [string, string, number][] = [["wooded", "Wooded, % of the land", 0], ["cover", "Crown cover, %", 0], ["stems", "Trees a hectare", 0], ["basal", "Basal area, m²/ha", 1], ["top", "Top height where wooded, m", 1], ["volume", "Timber, m³/ha, roughly", 0]];
  const heads = $derived(["With deer", "No deer", ...(c.rows.length > 2 ? ["Inside the fence", "Same ground, no deer"] : [])]);
  function draw(el: HTMLCanvasElement, data: string) {
    const g = el.getContext("2d")!, m = g.createImageData(c.nx, c.ny);
    unpack(data).forEach((v, i) => { const t = Math.min(1, v / 200); m.data.set(v === 255 ? [200, 214, 222, 255] : [236 - 205 * t, 230 - 130 * t, 205 - 140 * t, 255], 4 * i); });
    g.putImageData(m, 0, 0);
  }
</script>

<div id="beside">
  <p><b>{s.name || app.W!.size}</b>, {app.tell(c.year).toLowerCase()}. {fmt(c.land_km2)} km² of land, {fmt(c.deer)} deer, {fmt(c.deer / c.land_km2, 1)} a km²{c.held ? `, brought down to ${fmt(c.held, 1)} each autumn` : ""}{c.fenced_ha ? `, ${fmt(c.fenced_ha)} ha fenced` : ""}. The same trees, weather and luck in both.</p>
  <div class="pair">{#each c.maps as m, i (i)}<figure><canvas width={c.nx} height={c.ny} {@attach (el) => draw(el, m)} aria-label="Crown cover, {heads[i].toLowerCase()}"></canvas><figcaption>{heads[i]}</figcaption></figure>{/each}</div>
  <small>Crown cover, from none (pale) to closed (dark green).</small>
  <table><thead><tr><th></th>{#each heads as h (h)}<th>{h}</th>{/each}</tr></thead>
    <tbody>{#each ROWS as [k, t, d] (k)}<tr><td>{t}</td>{#each c.rows as r, i (i)}<td class="num">{r[k] === undefined ? "" : fmt(r[k], d)}</td>{/each}</tr>{/each}</tbody></table>
  <p class="warn"><b>Read with care.</b> One run, with one draw of luck. Closed woods come out too dense in this model, so timber is too high. Timber is basal area × top height × 0.45, an assumed figure. How much deer eat, and how herds grow, is not yet to be trusted. {s.browsing ? "" : "Deer leave the trees alone in this world, so nothing should differ: choose deer that eat young trees when you make one."}</p>
  <button class="b go noprint" onclick={() => print()}>Print, or save as PDF</button>
</div>
