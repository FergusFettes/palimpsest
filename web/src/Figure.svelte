<script lang="ts" module>
  export type Box = { key: string; title: string; spot: string; side: string; real: string; ours: string; fault: string };
</script>

<script lang="ts">
  // One whole animal or tree as a pixel drawing. Pointing at a part, tapping it or tabbing to its mark lights it up and tells of it.
  import { tick } from "svelte";
  import type { Picture } from "./figure";
  let { pic, boxes, go, scale, label, note = "" }: { pic: Picture; boxes: Box[]; go: (key: string) => void; scale: [string, string]; label: string; note?: string } = $props();
  let fig: HTMLElement, canvas: HTMLCanvasElement, wide = $state(0), tall = $state(900), on = $state(""), touch = $state(false), place = $state<Record<string, { x: number; y: number; d: string }>>({});
  const dpr = typeof devicePixelRatio === "number" ? devicePixelRatio : 1, small = $derived(wide <= 800);
  const size = $derived(small ? Math.max(0.5, (wide - 16) / pic.w) : Math.max(1, Math.floor(Math.min((wide - 420) / pic.w, (tall - 190) / pic.h) * dpr) / dpr));
  const rgb = $derived(pic.px.map((c) => (c ? parseInt(c.slice(1), 16) : -1)));
  const grain = (i: number) => { let t = Math.imul(i ^ (i >>> 15), 0x2c1b3c6d); t = Math.imul(t ^ (t >>> 12), 0x297a2d39); return ((t ^ (t >>> 15)) >>> 0) / 2 ** 32; };
  /** Which box each cell answers to: of those on its part, the nearest. */
  const share = (rough: number) => pic.part.map((p, i) => {
    let best = -1, far = Infinity;
    if (p) boxes.forEach((b, n) => { const [x, y, q] = pic.at[b.spot], d = Math.hypot(x - (i % pic.w), y - Math.floor(i / pic.w)) + rough * grain(i * 13 + n); if (q === p && d < far) { far = d; best = n; } });
    return best;
  });
  const whose = $derived(share(0)), lights = $derived(share(16)); // lit with a frayed edge, not a ruled one
  $effect(() => {
    const g = canvas.getContext("2d")!, im = g.createImageData(pic.w, pic.h), lit = boxes.findIndex((b) => b.key === on);
    rgb.forEach((v, i) => {
      if (v < 0) return;
      const [to, by] = lit < 0 ? [0, 0] : lights[i] === lit ? [255, 0.08] : [246, 0.42];
      im.data.set([v >> 16, (v >> 8) & 255, v & 255].map((c) => c + (to - c) * by).concat(255), 4 * i);
    });
    g.putImageData(im, 0, 0);
  });
  /** Beside its part, wherever a box hides least of the drawing. */
  $effect(() => {
    void tall;
    if (!small && wide) { const k = size, w = whose; tick().then(() => lay(k, w)); }
  });
  function lay(size: number, whose: number[]) {
    if (!fig) return;
    const k = size, ox = (wide - pic.w * k) / 2, oy = 14, out: typeof place = {};
    boxes.forEach((b, n) => {
      const el = fig.querySelector<HTMLElement>(`#box-${b.key}`)!, bw = el.offsetWidth, bh = el.offsetHeight, [sx, sy] = pic.at[b.spot], mx = ox + (sx + 0.5) * k, my = oy + (sy + 0.5) * k;
      let l = 1e9, r = -1, u = 1e9, d = -1;
      whose.forEach((v, i) => { if (v !== n) return; const x = i % pic.w, y = Math.floor(i / pic.w); l = Math.min(l, x); r = Math.max(r, x); u = Math.min(u, y); d = Math.max(d, y); });
      const [L, R, U, D] = [ox + l * k - 16, ox + r * k + 16, oy + u * k - 14, oy + d * k + 14];
      let best = Infinity;
      for (const [x0, y0] of [[L - bw, my - bh / 2], [R, my - bh / 2], [mx - bw / 2, U - bh], [mx - bw / 2, D], [mx + 40, my - bh / 2], [mx - 40 - bw, my - bh / 2]]) {
        const x = Math.max(8, Math.min(wide - bw - 8, x0)), y = Math.max(8, Math.min(oy + pic.h * k - bh, y0));
        let hid = 0;
        for (let q = y; q < y + bh; q += 8) for (let p = x; p < x + bw; p += 8) { const i = Math.floor((p - ox) / k), j = Math.floor((q - oy) / k); if (i >= 0 && j >= 0 && i < pic.w && j < pic.h && rgb[j * pic.w + i] >= 0) hid += whose[j * pic.w + i] === n ? 5 : j > pic.ground ? 0.3 : 1; }
        const over = mx > x - 12 && mx < x + bw + 12 && my > y - 12 && my < y + bh + 12, cost = hid + (over ? 1e5 : 0) + Math.hypot(x + bw / 2 - mx, y + bh / 2 - my) / 8;
        if (cost < best) {
          best = cost;
          const ex = Math.max(x, Math.min(x + bw, mx)), ey = Math.max(y, Math.min(y + bh, my));
          out[b.key] = { x, y, d: `M${ex},${ey}L${mx},${my}` };
        }
      }
    });
    place = out;
  }
  function under(e: PointerEvent | MouseEvent) {
    const c = canvas.getBoundingClientRect(), i = Math.floor(((e.clientX - c.left) / c.width) * pic.w), j = Math.floor(((e.clientY - c.top) / c.height) * pic.h);
    let best = "", far = 4; // cells: a thin part need not be hit exactly
    for (let v = -3; v <= 3; v++) for (let u = -3; u <= 3; u++) { const x = i + u, y = j + v, n = x >= 0 && y >= 0 && x < pic.w && y < pic.h ? whose[y * pic.w + x] : -1, d = Math.hypot(u, v); if (n >= 0 && d < far) { far = d; best = boxes[n].key; } }
    return best;
  }
  function press(key: string) { if (touch) on = on === key ? "" : key; else if (key) go(key); }
</script>

<svelte:window bind:innerHeight={tall} />
<div class={{ fig: true, small }} bind:this={fig} bind:clientWidth={wide}>
  <!-- the marks below are the way in by keyboard -->
  <!-- svelte-ignore a11y_no_static_element_interactions, a11y_click_events_have_key_events -->
  <div class="pic" style:width="{pic.w * size}px" style:height="{pic.h * size}px" onpointerdown={(e) => (touch = e.pointerType === "touch")} onpointermove={(e) => { if (e.pointerType !== "touch") { touch = false; on = under(e); } }} onpointerleave={(e) => { if (e.pointerType !== "touch") on = ""; }} onclick={(e) => press(under(e))} style:cursor={on ? "pointer" : null}>
    <canvas bind:this={canvas} width={pic.w} height={pic.h} aria-label={label}></canvas>
    {#each boxes as b (b.key)}
      <button class={["mark", { bad: b.fault, on: on === b.key }]} style:left="{(pic.at[b.spot][0] + 0.5) * size}px" style:top="{(pic.at[b.spot][1] + 0.5) * size}px" aria-label={b.title} aria-describedby="box-{b.key}"
        onfocus={(e) => { if (e.currentTarget.matches(":focus-visible")) on = b.key; }} onblur={() => { if (!touch) on = ""; }} onclick={(e) => { e.stopPropagation(); if (!e.detail) go(b.key); else press(b.key); }}></button>
    {/each}
  </div>
  {#if !small && place[on]}<svg aria-hidden="true"><path d={place[on].d} /></svg>{/if}
  <div class="cards">
    {#each boxes as b (b.key)}
      <div class={["card", { on: on === b.key }]} id="box-{b.key}" style:left="{place[b.key]?.x ?? 0}px" style:top="{place[b.key]?.y ?? 0}px">
        <b>{b.title}</b>{#if b.real}<span><em>Real</em>{b.real}</span>{/if}<span>{#if b.real}<em>Ours</em>{/if}{b.ours}</span>{#if b.fault}<span class="bad">{b.fault}</span>{/if}
        {#if touch}<button class="more" onclick={() => go(b.key)}>Read more</button>{/if}
      </div>
    {/each}
    {#if small && !on}<p class="ask">Tap a part to read about it.</p>{/if}
  </div>
  <div class="below"><p>{#if !small}<b>Point at a part to read about it, click for more.</b>{/if} <i></i> A red mark is a known fault.</p><p>{scale[0]}. {scale[1]}.</p>{#if note}<p>{note}</p>{/if}</div>
</div>
