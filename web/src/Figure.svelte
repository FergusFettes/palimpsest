<script lang="ts" module>
  export type Box = { key: string; title: string; spot: string; side: string; real: string; ours: string; fault: string; set?: boolean };
</script>

<script lang="ts">
  // One whole animal or tree as a pixel drawing, with a box for each part tied to it by a line.
  import type { Picture } from "./figure";
  let { pic, boxes, go, scale, label }: { pic: Picture; boxes: Box[]; go: (key: string) => void; scale: [string, string]; label: string } = $props();
  let fig: HTMLElement, canvas: HTMLCanvasElement, wide = $state(0), lines = $state<{ key: string; d: string; x: number; y: number }[]>([]), on = $state("");
  const dpr = typeof devicePixelRatio === "number" ? devicePixelRatio : 1;
  const zoom = $derived(Math.max(1, Math.floor((Math.min(wide - (wide > 600 ? 40 : 16), 1460) - (wide > 1000 ? 600 : 0)) / pic.w * dpr)) / dpr), size = $derived(wide && wide <= 600 ? (wide - 16) / pic.w : Math.min(zoom, 3));
  const order = (side: string) => boxes.filter((b) => b.side === side).sort((a, b) => pic.at[a.spot][1] - pic.at[b.spot][1]);
  $effect(() => {
    const g = canvas.getContext("2d")!, im = g.createImageData(pic.w, pic.h);
    pic.px.forEach((c, i) => { if (!c) return; const v = parseInt(c.slice(1), 16); im.data.set([v >> 16, (v >> 8) & 255, v & 255, 255], 4 * i); });
    g.putImageData(im, 0, 0);
  });
  $effect(() => {
    void size; void boxes;
    const lay = () => {
      const f = fig.getBoundingClientRect(), c = canvas.getBoundingClientRect(), k = c.width / pic.w;
      lines = boxes.map((b) => {
        const r = fig.querySelector(`[data-box=${b.key}]`)!.getBoundingClientRect(), left = b.side === "left", [px, py] = pic.at[b.spot];
        const x0 = (left ? r.right : r.left) - f.left, y0 = r.top + r.height / 2 - f.top, x = c.left - f.left + (px + 0.5) * k, y = c.top - f.top + (py + 0.5) * k, bend = x0 + (left ? 18 : -18);
        return { key: b.key, d: `M${x0},${y0}H${bend}L${x},${y}`, x, y };
      });
    };
    const watch = new ResizeObserver(lay); watch.observe(fig); lay();
    return () => watch.disconnect();
  });
</script>

{#snippet box(b: Box)}
  <button class="box" data-box={b.key} onclick={() => go(b.key)} onpointerenter={() => (on = b.key)} onpointerleave={() => (on = "")} onfocus={() => (on = b.key)} onblur={() => (on = "")}>
    <b>{b.title}</b>{#if b.real}<span><em>Real{b.set ? "*" : ""}</em>{b.real}</span>{/if}<span>{#if b.real}<em>Ours</em>{/if}{b.ours}</span>{#if b.fault}<span class="bad">{b.fault}</span>{/if}
  </button>
{/snippet}

<div class="fig" bind:this={fig} bind:clientWidth={wide}>
  <div class="col">{#each order("left") as b (b.key)}{@render box(b)}{/each}</div>
  <div class="mid" role="img" aria-label={label}><canvas bind:this={canvas} width={pic.w} height={pic.h} style:width="{pic.w * size}px" style:height="{pic.h * size}px"></canvas><div class="scale"><span>{scale[0]}</span><span>{scale[1]}</span></div>{#if boxes.some((b) => b.set)}<p>* Ours was set from some of this, so a match there proves nothing.</p>{/if}</div>
  <div class="col">{#each order("right") as b (b.key)}{@render box(b)}{/each}</div>
  <svg aria-hidden="true">{#each [...lines].sort((a, b) => +(a.key === on) - +(b.key === on)) as l (l.key)}<g class={{ on: l.key === on }}><path d={l.d} /><rect x={l.x - 3.5} y={l.y - 3.5} width="7" height="7" /></g>{/each}</svg>
</div>
