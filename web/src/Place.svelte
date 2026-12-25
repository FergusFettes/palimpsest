<script lang="ts">
  // One kept place beside another map: what the run has there in this picture, and the ground and climate it has today.
  import Ground from "./Ground.svelte";
  import { line, type About, type Run } from "./playback";
  import { cap, fmt, sum, toRef, words } from "./util";

  let { run: given, cell, spot, frame, colour, close }: { run: Run; cell: number; spot: { e: number; n: number }; frame: number; colour: (name: string) => string; close: () => void } = $props();
  const run = $derived(given); // the same run stays the same when another layer is chosen
  const H = $derived(run.h), own = $derived(H.layers.filter((l) => !l.still)), sort = $derived(own.some((l) => l.key.startsWith("share_")) ? "share_" : "crown_"), kinds = $derived(own.filter((l) => l.key.startsWith(sort)));
  let ran = $state.raw<Awaited<ReturnType<typeof line>> | null>(null), water = $state<number | null>(null), failed = $state("");

  $effect(() => {
    const c = cell, r = run;
    let live = true;
    ran = null; failed = "";
    if (c >= 0) line(r, own.map((l) => l.key), [c]).then((x) => live && (ran = x)).catch((e: Error) => live && (failed = e.message));
    return () => (live = false);
  });
  const val = (l: About) => { const v = ran?.got[l.key]?.[frame]; return v === undefined || v === l.none ? null : l.labels ? v : l.lo + l.step * v; };
  const dry = $derived(!!ran?.land[frame]);
  const trees = $derived.by(() => {
    if (!ran || !dry || !kinds.length) return null;
    const all = kinds.map((l) => ({ n: l.label, v: val(l) ?? 0 })), t = sum(all.map((k) => k.v)), c = own.find((l) => l.key === "cover"), rule = (H as unknown as { void?: { crown: string; from: number } }).void;
    const mix = t ? all.map((k) => ({ n: k.n, v: k.v / t })).sort((p, q) => q.v - p.v) : [];
    return { cover: c ? val(c) : null, mix: mix.filter((k) => k.v >= 0.02).slice(0, 6), bad: !!rule && mix.some((k) => k.n.toLowerCase() === rule.crown && k.v >= rule.from) };
  });
  const rest = $derived(own.filter((l) => l.key !== "lead" && l.key !== "cover" && !l.key.startsWith(sort)));
  const tell = (l: About) => { const v = val(l); return v === null ? "none" : l.labels ? cap(l.labels[v]) : `${fmt(v, l.digits ?? (v && Math.abs(v) < 10 ? 1 : 0))} ${(l.unit ?? "").replace("km2", "km²")}`; };
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="kept p" onpointerdown={(e) => e.stopPropagation()} onpointermove={(e) => e.stopPropagation()} onwheel={(e) => e.stopPropagation()}>
  <div class="row"><b>{spot.e >= 0 && spot.n >= 0 && spot.e < 700 && spot.n < 1300 ? toRef((spot.e / 10) | 0, (spot.n / 10) | 0) : "Here"}, {words(H.years_bp[frame])}</b><button aria-label="Let go of this place" title="Let go (Esc)" onclick={close}>×</button></div>
  {#if failed}<p>{failed}</p>{/if}
  {#if cell < 0}<p>Sea all through this run.</p>
  {:else if !ran}<p>Reading this place…</p>
  {:else if !dry}<p>Sea or ice in this picture.</p>
  {:else}
    {#if trees}
      <h4>Trees{trees.cover !== null ? `, ${fmt(trees.cover)}% cover` : ""}</h4>
      {#each trees.mix as t (t.n)}<div class="mix"><span>{t.n}</span><i><u style:width="{100 * t.v}%" style:background={colour(t.n)}></u></i><span>{fmt(100 * t.v)}%</span></div>{:else}<p>No trees.</p>{/each}
      {#if trees.bad && (water ?? 0) >= 50}<p class="bad">Do not trust these trees: this is a lake, and the run's older map had land here.</p>
      {:else if trees.bad}<p class="bad">Do not trust these trees: this was bog, where the run wrongly grows almost only alder.</p>{/if}
    {/if}
    {#if rest.length}<dl>{#each rest as l (l.key)}<dt>{l.label}</dt><dd>{tell(l)}</dd>{/each}</dl>{/if}
  {/if}
  <Ground {spot} bind:water />
</div>
