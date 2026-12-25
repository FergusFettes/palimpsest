<script lang="ts" module>
  export type Seed = { rows: { name: string; colour: string; dates: (number | null)[]; cores: string[]; cover: (number | null)[]; far: number | null }[]; start: number; shores: number[]; source: string };
</script>

<script lang="ts">
  // The shores that take seed from outside, when each tree is let in there, and how much ground its crowns then cover in the run.
  import { KINDS } from "./ramps";
  import { cap, words } from "./util";
  let { s, years, nx, ny, cell }: { s: Seed; years: number[]; nx: number; ny: number; cell: number[] } = $props();
  const SHORE = ["#cfcfc2", "#b0134f", "#1d5fa8", "#7a3a86"], NAMES = ["", "South shore", "East shore", "Both"], H = 34;
  let canvas: HTMLCanvasElement, w = $state(600), frame = $state(-1);
  const zoom = $derived(Math.max(1, Math.round(250 / nx)));
  $effect(() => {
    const g = canvas.getContext("2d")!;
    g.clearRect(0, 0, nx, ny);
    cell.forEach((c, i) => { g.fillStyle = SHORE[s.shores[i]]; g.fillRect(c % nx, Math.floor(c / nx), 1, 1); });
  });
  const tint = (r: Seed["rows"][number]) => KINDS[cap(r.name)] ?? r.colour; // as on the map
  const X = (bp: number) => ((s.start - Math.min(s.start, bp)) / s.start) * (w - 2) + 1;
  const top = $derived(Math.max(1, ...s.rows.flatMap((r) => r.cover.map((v) => v ?? 0))));
  const area = (cover: (number | null)[]) => `M${X(years[0])} ${H}` + cover.map((v, i) => `L${X(years[i]).toFixed(1)} ${(H - ((H - 5) * (v ?? 0)) / top).toFixed(1)}`).join("") + `L${X(years[cover.length - 1])} ${H}Z`;
  /** Where it stands at all, as runs of pictures. */
  const stands = (cover: (number | null)[]) => cover.reduce<[number, number][]>((out, v, i) => { if ((v ?? 0) >= 0.01) { if (out.at(-1)?.[1] === i - 1) out.at(-1)![1] = i; else out.push([i, i]); } return out; }, []);
  const share = (v: number) => (v < 0.01 ? "none" : v < 1 ? "under 1%" : `${Math.round(v)}%`);
  function most(cover: (number | null)[]) { let k = 0; cover.forEach((v, i) => { if ((v ?? 0) > (cover[k] ?? 0)) k = i; }); return k; }
  const when = (d: number | null) => (d === null ? "never" : d >= s.start ? "from the start" : words(d));
  function point(e: PointerEvent) { const x = e.clientX - (e.currentTarget as Element).getBoundingClientRect().left, bp = s.start * (1 - x / w); frame = years.reduce((b, y, i) => (Math.abs(y - bp) < Math.abs(years[b] - bp) ? i : b), 0); }
</script>

<div class="let">
  <figure class="shore">
    <canvas bind:this={canvas} width={nx} height={ny} style:width="{nx * zoom}px"></canvas>
    <figcaption>{#each [1, 2, 3] as k (k)}<span><i style:background={SHORE[k]}></i>{NAMES[k]}</span>{/each}<p>Seed from outside falls only on the coloured squares.</p></figcaption>
  </figure>
  <div class="in">
    <div class="cap"><b>When each tree is let in, and how it then does</b><small>{frame < 0 ? "Point at the chart for a year" : words(years[frame])}</small></div>
    <div class="rows" role="group" aria-label="Trees through time">
      {#each s.rows as r (r.name)}{let k = $derived(frame < 0 ? most(r.cover) : frame)}
        <b>{cap(r.name)}</b>
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="line" bind:clientWidth={w} onpointermove={point} onpointerdown={point} onpointerleave={() => (frame = -1)}>
          <svg width={w} height={H} aria-hidden="true">
            <path d={area(r.cover)} style:fill={tint(r)} style:stroke="none" />
            {#each stands(r.cover) as [a, b] (a)}<rect x={X(years[a])} y={H - 2} width={Math.max(2, X(years[b]) - X(years[a]))} height="2" style:fill={tint(r)} />{/each}
            {#each r.dates as d, c (c)}{#if d !== null}<path d="M{X(d)} 0V{H}" style:stroke={SHORE[c + 1]} style:stroke-width="2" stroke-dasharray={c ? "3 3" : ""} />{/if}{/each}
            {#if frame >= 0}<path d="M{X(years[frame])} 0V{H}" style:stroke="#1c2733" style:stroke-width="1" />{/if}
          </svg>
        </div>
        <small>{#if frame < 0 && (r.cover[k] ?? 0) < 0.01}never seen{:else}{frame < 0 ? "most " : ""}{share(r.cover[k] ?? 0)}{/if}</small>
      {/each}
      <span></span><div class="axis"><small>{words(s.start)}</small><small>{words(s.start / 2)}</small><small>AD 1950</small></div><span></span>
    </div>
    <p class="key"><span><i style:background={SHORE[1]}></i>let in on the south shore</span><span><i class="dash"></i>let in on the east shore</span><span>Height: crowns as a share of the whole ground. Crowns overlap, so it can pass 100%.</span></p>
  </div>
</div>
<p>{s.source}</p>
<details>
  <summary>The dates, tree by tree</summary>
  <table><thead><tr><th>Tree</th><th>South shore</th><th>East shore</th>{#if s.rows.some((r) => r.far !== null)}<th>Seeds that go past 12 km</th>{/if}</tr></thead><tbody>
    {#each s.rows as r (r.name)}<tr><td><b>{cap(r.name)}</b></td>{#each r.dates as d, c (c)}<td>{when(d)}{#if r.cores[c] && d !== null}<small>{r.cores[c]}</small>{/if}</td>{/each}{#if s.rows.some((q) => q.far !== null)}<td>{r.far === null ? "none" : `${r.far} in 100,000`}</td>{/if}</tr>{/each}
  </tbody></table>
</details>
