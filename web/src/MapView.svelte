<script lang="ts">
  // The two canvases, the pointer, what lies under it, and the scale.
  import { onMount } from "svelte";
  import { app } from "./app.svelte";
  import { Atlas } from "./atlas.js";
  import { cellRef } from "./cells";
  import { painter } from "./painter.svelte";
  import { seeder } from "./seeder.svelte";
  import Tip from "./Tip.svelte";

  let gl: HTMLCanvasElement, top: HTMLCanvasElement;
  let drag: { x: number; y: number; cx: number; cy: number } | null = null;
  let scale = $state({ px: 0, text: "" });

  onMount(() => {
    try { app.map = new Atlas(gl, top); } catch (e) { app.waiting = { title: "The map cannot be drawn", text: (e as Error).message }; return; }
    app.map.marks = marks;
    const wheel = (e: WheelEvent) => { e.preventDefault(); if (app.W) app.map.zoom(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0018)), e.clientX, e.clientY); };
    top.addEventListener("wheel", wheel, { passive: false });
  });

  $effect(() => { // everything `marks` draws, apart from the camera
    void [app.tool, app.radius, app.pick, app.E, app.drift, app.dragging, app.climate, app.deer && app.herd && app.month, painter.stroke, painter.mask, painter.mode, painter.shape, seeder.edges, seeder.amount];
    if (app.tool !== "look" || app.radius) void app.hover;
    app.map?.draw();
  });

  function ring(x: CanvasRenderingContext2D, a: number, b: number, r: number, c: string) {
    x.beginPath(); x.arc(a, b, Math.max(3, r), 0, 7);
    x.lineWidth = 3.5; x.strokeStyle = "#f7f6f0"; x.stroke();
    x.lineWidth = 1.75; x.strokeStyle = c; x.stroke();
  }

  const DEER = ["#c2410c", "#1d3f8f", "#f7f6f0"];
  function deer(x: CanvasRenderingContext2D) {
    const b = app.herd!.months[Math.max(0, app.month)], map = app.map, r = Math.max(1.8, Math.min(5, 14 * map.cam.s));
    x.lineWidth = 1; x.strokeStyle = "#1c2733";
    for (let o = 0; o < b.length; o += 5) {
      const [p, q] = map.toPx(((b[o] | (b[o + 1] << 8)) / 65535) * map.W, ((b[o + 2] | (b[o + 3] << 8)) / 65535) * map.H), k = b[o + 4] & 3;
      x.beginPath(); x.arc(p, q, k === 2 ? 0.75 * r : r, 0, 7); x.fillStyle = DEER[k]; x.fill(); x.stroke();
    }
  }

  function marks(x: CanvasRenderingContext2D) {
    const { W, E, map, pick, hover, tool } = app;
    if (!W || !E) return;
    const s = map.cam.s;
    if (tool === "paint") painter.dim(x);
    if (app.deer) deer(x);
    if (pick?.r) ring(x, ...map.toPx(pick.mx, pick.my), pick.r * s, "#b0134f");
    else if (pick) {
      const [a, b] = map.toPx(pick.x * W.cell_m, pick.y * W.cell_m), k = W.cell_m * s;
      x.lineWidth = 4; x.strokeStyle = "#f7f6f0"; x.strokeRect(a, b, k, k);
      x.lineWidth = 2; x.strokeStyle = "#b0134f"; x.strokeRect(a, b, k, k);
    }
    for (const a of E.h.actors) if (a.policy) {
      const [q, r] = map.toPx(...a.place);
      x.beginPath(); x.moveTo(q, r); x.lineTo(q - 6, r - 11); x.arc(q, r - 14, 7, Math.PI * 0.85, Math.PI * 0.15); x.closePath();
      x.fillStyle = "#b0134f"; x.strokeStyle = "#f7f6f0"; x.lineWidth = 2; x.stroke(); x.fill();
      x.font = "600 12px 'Avenir Next',sans-serif"; x.lineWidth = 3; x.strokeText(a.name, q + 11, r - 10); x.fillStyle = "#1c2733"; x.fillText(a.name, q + 11, r - 10);
    }
    if (tool === "seed") seeder.marks(x);
    else if (tool !== "look") painter.marks(x);
    else if (hover && app.radius && !app.dragging) ring(x, hover.x, hover.y, app.radius * s, "#1c2733");
    const k = [50, 100, 200, 500, 1000, 2000, 5000, 10000].findLast((k) => k * s < 130) ?? 50;
    if (scale.px !== k * s) scale = { px: k * s, text: k < 1000 ? `${k} m` : `${k / 1000} km` };
  }

  function down(e: PointerEvent) {
    top.focus({ preventScroll: true });
    if (!app.W || !app.E) return;
    if (app.tool !== "look" && app.tool !== "seed" && e.button === 0 && !e.shiftKey) painter.down(app.map.toMap(e.clientX, e.clientY));
    else drag = { x: e.clientX, y: e.clientY, cx: app.map.cam.x, cy: app.map.cam.y };
    if (drag || painter.stroke) try { top.setPointerCapture(e.pointerId); } catch { /* the pointer is already gone */ }
  }

  function move(e: PointerEvent) {
    if (!app.W) return;
    app.hover = { x: e.clientX, y: e.clientY };
    if (painter.stroke) painter.move(app.map.toMap(e.clientX, e.clientY));
    else if (drag) {
      const map = app.map, dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.hypot(dx, dy) > 5) app.dragging = true;
      if (app.dragging) { map.cam.x = drag.cx - dx / map.cam.s; map.cam.y = drag.cy - dy / map.cam.s; map.clamp(); map.draw(); }
    }
  }

  function up(e: PointerEvent) {
    if (painter.stroke) return painter.up();
    const clicked = drag && !app.dragging;
    drag = null; app.dragging = false; app.climate = false;
    if (clicked && app.E) app.choose(e.clientX, e.clientY);
  }

  const cell = $derived(app.hover && app.W && app.F && app.E && app.map.cellAt(app.hover.x, app.hover.y));
</script>

<svelte:window onresize={() => app.map?.draw()} />

<canvas id="gl" bind:this={gl}></canvas>
<canvas id="top" class={{ drag: app.dragging }} aria-label="Map" tabindex="0" bind:this={top} oncontextmenu={(e) => e.preventDefault()}
  onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={() => (app.hover = null)}
  onpointercancel={() => { drag = null; app.dragging = false; painter.stroke = null; }}></canvas>
<div id="scale" class="p"><span class="num" id="where">{cell ? cellRef(cell) : ""}</span><div><small>{scale.text}</small><i style:width="{scale.px}px"></i></div></div>
{#if cell && app.hover && !app.dragging}<Tip {cell} at={app.hover} />{/if}
