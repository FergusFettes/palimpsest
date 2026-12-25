<script lang="ts">
  // The ground and climate a place has today.
  import { nation, still, type About } from "./playback";
  import { cap, fmt } from "./util";

  let { spot, water = $bindable(null) }: { spot: { e: number; n: number }; water?: number | null /* % of the square under it; null while not known */ } = $props();
  const GROUND = ["elevation", "slope", "habitat", "bedrock", "superficial", "base", "water", "runoff", "tas", "t_cold", "pr", "pet"].map((k) => "now_" + k);
  let now = $state.raw<Record<string, { a: About; v: number }> | null>(null), river = $state<number | null>(null), failed = $state("");
  $effect(() => {
    const { e, n } = spot;
    let live = true;
    now = null; river = null; water = null; failed = "";
    Promise.all([nation(), ...GROUND.map(still)]).then(([g, ...all]) => {
      if (!live) return;
      const X = e * 1000 - g.west, Y = g.north - n * 1000, x = Math.floor(X / g.cell_m), y = Math.floor(Y / g.cell_m), i = x < 0 || y < 0 || x >= g.nx || y >= g.ny ? -1 : y * g.nx + x, out: typeof now = {};
      GROUND.forEach((k, j) => { const a = g.layers.find((l) => l.key === k)!, v = i < 0 ? a.none! : all[j][i]; if (v !== a.none) out[k.slice(4)] = { a, v: a.labels ? v : a.lo + a.step * v }; });
      let best = Infinity;
      for (const { p } of g.rivers) for (let k = 2; k < p.length; k += 2) {
        const ax = p[k - 2], ay = p[k - 1], dx = p[k] - ax, dy = p[k + 1] - ay, u = Math.max(0, Math.min(1, ((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy || 1)));
        best = Math.min(best, (ax + u * dx - X) ** 2 + (ay + u * dy - Y) ** 2);
      }
      now = out; water = out.water?.v ?? 0; river = Math.sqrt(best) / 1000;
    }).catch((e: Error) => live && (failed = e.message));
    return () => (live = false);
  });

  const steep = (v: number) => (v < 2 ? "flat" : v < 5 ? "gentle slopes" : v < 12 ? "hilly" : v < 25 ? "steep" : "very steep");
  const lime = (v: number) => (v < 0.2 ? "Acid" : v < 0.45 ? "Slightly acid" : v < 0.7 ? "Fairly rich" : "Limy");
  const is = (k: string, d = 0) => fmt(now![k].v, d), called = (k: string) => { const x = now?.[k]; return x ? cap(x.a.labels![x.v].replaceAll("_", " ")) : ""; };
</script>

<h4>The ground today</h4>
{#if !now}<p>{failed ? "" : "Reading today's ground…"}</p>
{:else if !now.elevation}<p>Sea.</p>
{:else}
  <dl>
    <dt>Height</dt><dd>{is("elevation")} m{now.slope ? `, ${steep(now.slope.v)}` : ""}</dd>
    {#if now.habitat}<dt>Lies on</dt><dd>{called("habitat")}</dd>{/if}
    {#if now.bedrock}<dt>Rock</dt><dd>{called("bedrock")}</dd>{/if}
    {#if now.superficial}<dt>On the rock</dt><dd>{called("superficial")}</dd>{/if}
    {#if now.base}<dt>Soil</dt><dd>{lime(now.base.v)} <small>assumed</small></dd>{/if}
    <dt>Water</dt><dd>{now.water && now.water.v >= 5 ? `${is("water")}% lake or river` : ""}{#if river !== null}{now.water && now.water.v >= 5 ? ", " : ""}{river < 1 ? "larger river here" : `larger river ${fmt(river)} km away`}{/if}</dd>
  </dl>
  {#if now.tas && now.pr}<h4>The climate, 1981 to 2010</h4>
    <dl><dt>Warmth</dt><dd>{is("tas", 1)} °C{now.t_cold ? `, ${is("t_cold", 1)} in the coldest month` : ""}</dd><dt>Rain</dt><dd>{is("pr")} mm a year{now.runoff ? `, ${is("runoff")} runs off` : ""}</dd></dl>{/if}
{/if}
