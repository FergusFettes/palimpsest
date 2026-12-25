<script lang="ts" module>
  export type Knob = { key: string; name: string; unit: string; min: number; max: number; step: number; value: number };
  export type Chart = { rule: string; over: string; unit: string; title: string; digits: number; x: number[]; lines: { name: string; y: number[]; now: number }[] };
</script>

<script lang="ts">
  // One rule as lines over the thing that matters most to it. Drag along it to set that thing for every chart.
  import { date, fmt, MONTH } from "./util";
  let { c, knob, at, set }: { c: Chart; knob: Knob; at: number; set: (v: number) => void } = $props();

  const COLOURS = ["#2a78b5", "#b0134f", "#b87408", "#1f8a5c"], W = 480, H = 176, L = 34, R = 8, T = 10, B = 20;
  const lo = $derived(c.x[0]), hi = $derived(c.x.at(-1)!);
  const dash = (name: string) => (name === "Upkeep" && c.lines.length > 1 ? "5 3" : undefined); // what the others are held against
  const steps = (most: number) => { const p = 10 ** Math.floor(Math.log10(most / 4)); return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => most / k <= 5)!; };
  const most = $derived(Math.max(0.01, ...c.lines.flatMap((l) => l.y))), step = $derived(steps(most)), top = $derived(Math.ceil(most / step - 1e-6) * step);
  const px = (v: number) => L + ((v - lo) / (hi - lo)) * (W - L - R), py = (v: number) => H - B - (v / top) * (H - T - B);
  const ups = $derived(Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step));
  const along = $derived.by((): [number, string][] => {
    if (c.over === "day") return [0, 2, 4, 6, 8, 10].map((m) => [[0, 59, 120, 181, 243, 304][m / 2], MONTH[m].slice(0, 3)]);
    const s = steps(hi - lo), out: [number, string][] = [];
    for (let v = Math.ceil(lo / s) * s; v <= hi; v += s) out.push([v, fmt(v)]);
    return out;
  });
  const said = $derived(c.over === "day" ? date(at) : `${fmt(at, knob.step < 1 ? 1 : 0)} ${knob.unit}`);
  function drag(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    if (e.type === "pointerdown") e.currentTarget.setPointerCapture(e.pointerId);
    else if (!(e.buttons & 1)) return;
    const b = e.currentTarget.getBoundingClientRect(), v = lo + ((((e.clientX - b.left) / b.width) * W - L) / (W - L - R)) * (hi - lo);
    move(v);
  }
  const move = (v: number) => set(Math.max(knob.min, Math.min(knob.max, +(Math.round(v / knob.step) * knob.step).toFixed(3))));
  function key(e: KeyboardEvent) {
    const d = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
    if (d) { e.preventDefault(); move(at + d * knob.step * (e.shiftKey ? 10 : 1)); }
  }
</script>

<div class="curve">
  <b>{c.title}</b>
  <svg viewBox="0 0 {W} {H}" role="slider" tabindex="0" aria-label="{c.title}: {knob.name}" aria-valuemin={knob.min} aria-valuemax={knob.max} aria-valuenow={at} aria-valuetext={said} onpointerdown={drag} onpointermove={drag} onkeydown={key}>
    {#each ups as v (v)}<line x1={L} x2={W - R} y1={py(v)} y2={py(v)} stroke="var(--rule)" /><text x={L - 5} y={py(v) + 4} text-anchor="end">{+v.toPrecision(3)}</text>{/each}
    {#each along as [v, t] (v)}<text x={px(v)} y={H - 5} text-anchor="middle">{t}</text>{/each}
    {#each c.lines as l, i (l.name)}<polyline points={c.x.map((v, j) => `${px(v).toFixed(1)},${py(l.y[j]).toFixed(1)}`).join(" ")} fill="none" stroke={COLOURS[i]} stroke-width="2" stroke-linejoin="round" stroke-dasharray={dash(l.name)} />{/each}
    <line x1={px(at)} x2={px(at)} y1={T - 6} y2={H - B} stroke="var(--ink)" />
    {#each c.lines as l, i (l.name)}<circle cx={px(at)} cy={py(l.now)} r="4.5" fill={COLOURS[i]} stroke="var(--sheet)" stroke-width="2" />{/each}
  </svg>
  <div class="key"><span>{said}</span>{#each c.lines as l, i (l.name)}<span><svg class="tag" viewBox="0 0 16 4" aria-hidden="true"><line x1="0" x2="16" y1="2" y2="2" stroke={COLOURS[i]} stroke-width="3" stroke-dasharray={dash(l.name)} /></svg>{l.name} <b>{fmt(l.now, c.digits)}</b> {c.unit}</span>{/each}</div>
</div>
