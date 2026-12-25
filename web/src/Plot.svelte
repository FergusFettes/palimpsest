<script lang="ts" module>
  export type Plotted = { title: string; x: number[]; xs: string; ys: string; lines: { name: string; y: number[] }[]; points: { name: string; at: [number, number][] }[]; ticks?: string[] /* names for the places along, in place of numbers */ };
</script>

<script lang="ts">
  // What the model does as lines, and what was measured as dots.
  import { cap, fmt } from "./util";
  let { c, one }: { c: Plotted; one: string } = $props();
  const LINES = ["#b0134f", "#2a78b5", "#b87408"], DOTS = ["#1c2733", "#1f8a5c"], W = 480, H = 176, L = 34, R = 14, T = 10, B = 32;
  let at = $state<number | null>(null);
  const steps = (most: number) => { const p = 10 ** Math.floor(Math.log10(most / 4)); return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => most / k <= 5)!; };
  const hi = $derived(c.x.at(-1)!), most = $derived(Math.max(...c.lines.flatMap((l) => l.y), ...c.points.flatMap((p) => p.at.map((q) => q[1])))), step = $derived(steps(most)), top = $derived(Math.ceil(most / step - 1e-6) * step);
  const px = (v: number) => L + (v / hi) * (W - L - R), py = (v: number) => H - B - (v / top) * (H - T - B);
  const ups = $derived(Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step)), along = $derived.by(() => { const s = steps(hi); return Array.from({ length: Math.floor(hi / s + 1e-6) + 1 }, (_, i) => i * s); });
  const name = (n: string) => (n.startsWith("ours") ? cap(n) : n === one ? `Our ${n}` : cap(n));
  function over(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const b = e.currentTarget.getBoundingClientRect(), v = (((e.clientX - b.left) / b.width) * W - L) / (W - L - R);
    at = Math.round(Math.max(0, Math.min(1, v)) * (c.x.length - 1));
  }
</script>

<div class="plot">
  <b>{c.title}</b>
  <svg viewBox="0 0 {W} {H}" role="img" aria-label={c.title} onpointermove={over} onpointerleave={() => (at = null)}>
    {#each ups as v (v)}<line x1={L} x2={W - R} y1={py(v)} y2={py(v)} stroke="var(--rule)" /><text x={L - 5} y={py(v) + 4} text-anchor="end">{+v.toPrecision(3)}</text>{/each}
    {#if c.ticks}{#each c.ticks as t, i (i)}<text x={px(c.x[i])} y={H - B + 14} text-anchor="middle">{t}</text>{/each}{:else}{#each along as v (v)}<text x={px(v)} y={H - B + 14} text-anchor="middle">{fmt(v)}</text>{/each}{/if}<text x={W - R} y={H - 3} text-anchor="end">{c.xs}</text><text x={L} y={H - 3}>{c.ys} up</text>
    {#each c.lines as l, i (l.name)}<polyline points={c.x.map((v, j) => `${px(v).toFixed(1)},${py(l.y[j]).toFixed(1)}`).join(" ")} fill="none" stroke={LINES[i]} stroke-width={i ? 1.6 : 3} stroke-dasharray={i ? "5 4" : null} stroke-linejoin="round" />{/each}
    {#each c.points as p, i (p.name)}{#each p.at as [x, y], j (j)}<circle cx={px(x)} cy={py(y)} r="4.5" fill={DOTS[i]} stroke="var(--sheet)" stroke-width="2"><title>{p.name}: {x} {c.xs}, {y} {c.ys}</title></circle>{/each}{/each}
    {#if at !== null}<line x1={px(c.x[at])} x2={px(c.x[at])} y1={T} y2={H - B} stroke="var(--ink)" />{/if}
  </svg>
  <div class="key">{#if at !== null}<span>{c.ticks ? c.ticks[at] : `${fmt(c.x[at])} ${c.xs}`}</span>{/if}{#each c.lines as l, i (l.name)}<span><i style:background={LINES[i]}></i>{name(l.name)}{#if at !== null}{" "}<b>{fmt(l.y[at], l.y[at] < 10 ? 1 : 0)}</b>{/if}</span>{/each}{#each c.points as p, i (p.name)}<span><i class="dot" style:background={DOTS[i]}></i>{cap(p.name)}</span>{/each}</div>
</div>
