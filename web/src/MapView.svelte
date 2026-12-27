<script lang="ts">
  // The two canvases, the pointer, what lies under it, and the scale.
  import { onMount, untrack } from "svelte";
  import { app } from "./app.svelte";
  import { Atlas } from "./atlas.js";
  import { cellRef } from "./cells";
  import { herder } from "./herder.svelte";
  import { paint } from "./layers";
  import { lighter } from "./lighter.svelte";
  import { painter } from "./painter.svelte";
  import { seeder } from "./seeder.svelte";
  import Tip from "./Tip.svelte";

  let gl2: HTMLCanvasElement | undefined = $state(), top2: HTMLCanvasElement | undefined = $state(), over = $state(0); // which map the pointer is on
  let gl: HTMLCanvasElement, top: HTMLCanvasElement;
  let drag: { x: number; y: number; cx: number; cy: number } | null = null;
  let scale = $state({ px: 0, text: "" });

  onMount(() => {
    try { app.map = new Atlas(gl, top); } catch (e) { app.waiting = { title: "The map cannot be drawn", text: (e as Error).message }; return; }
    app.map.marks = marks; app.map.crown = app.crown;
    return scroll(top);
  });

  function scroll(on: HTMLElement) {
    const wheel = (e: WheelEvent) => { e.preventDefault(); if (app.W) app.map.zoom(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0018)), e.offsetX, e.offsetY); };
    on.addEventListener("wheel", wheel, { passive: false });
    return () => on.removeEventListener("wheel", wheel);
  }

  $effect(() => { // the second map
    if (!gl2 || !top2 || !app.map) return;
    const twin = new Atlas(gl2, top2), stop = scroll(top2);
    untrack(() => {
      if (app.map.made) twin.world(app.map.made);
      twin.follow(app.map);
      app.map.fit();
      paint();
    });
    return () => { stop(); twin.leave(); twin.free(); app.map.fit(); };
  });

  $effect(() => { // everything `marks` draws, apart from the camera
    void [herder.chosen, herder.told, herder.at, app.tool, app.radius, app.pick, app.E, app.drift, app.dragging, app.climate, app.void, painter.stroke, painter.mask, painter.mode, painter.shape, seeder.edges, seeder.amount, lighter.wind, lighter.source];
    if (app.tool !== "look" || app.radius) void app.hover;
    app.map?.draw();
  });

  function ring(x: CanvasRenderingContext2D, a: number, b: number, r: number, c: string) {
    x.beginPath(); x.arc(a, b, Math.max(3, r), 0, 7);
    x.lineWidth = 3.5; x.strokeStyle = "#f7f6f0"; x.stroke();
    x.lineWidth = 1.75; x.strokeStyle = c; x.stroke();
  }

  function marks(x: CanvasRenderingContext2D) {
    const { W, E, map, pick, hover, tool } = app;
    if (!W || !E) return;
    const s = map.cam.s;
    if (tool === "paint") painter.dim(x);
    if (app.void.size) {
      const k = W.cell_m * s, r = x.canvas.width / map.el.clientWidth;
      x.beginPath();
      for (const i of app.void) { const [a, b] = map.toPx((i % W.nx) * W.cell_m, ((i / W.nx) | 0) * W.cell_m); x.rect(a, b, k + 0.5, k + 0.5); }
      x.save(); x.clip(); x.fillStyle = "#f7f6f060"; x.fillRect(0, 0, x.canvas.width / r, x.canvas.height / r);
      x.strokeStyle = "#b0134f"; x.lineWidth = 1; x.beginPath();
      for (let a = -x.canvas.height / r; a < x.canvas.width / r; a += 9) { x.moveTo(a, x.canvas.height / r); x.lineTo(a + x.canvas.height / r, 0); }
      x.stroke(); x.restore();
    }
    herder.fences(x);
    if (app.show.deer) herder.marks(x, app.part);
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
    if (tool === "fire") lighter.marks(x);
    else if (tool === "seed") seeder.marks(x);
    else if (tool !== "look" && tool !== "storm" && tool !== "deer") painter.marks(x);
    else if (tool === "look" && hover && app.radius && !app.dragging) ring(x, hover.x, hover.y, app.radius * s, "#1c2733");
    const k = [50, 100, 200, 500, 1000, 2000, 5000, 10000].findLast((k) => k * s < 130) ?? 50;
    if (scale.px !== k * s) scale = { px: k * s, text: k < 1000 ? `${k} m` : `${k / 1000} km` };
  }

  function down(e: PointerEvent) {
    const top = e.currentTarget as HTMLCanvasElement;
    top.focus({ preventScroll: true });
    if (!app.W || !app.E) return;
    const act = e.button === 0 && !e.shiftKey, at = app.map.toMap(e.offsetX, e.offsetY);
    if (app.tool === "fire" && act) return lighter.light(at);
    if (app.tool !== "look" && app.tool !== "seed" && app.tool !== "storm" && app.tool !== "deer" && act) painter.down(at);
    else drag = { x: e.clientX, y: e.clientY, cx: app.map.cam.x, cy: app.map.cam.y };
    if (drag || painter.stroke) try { top.setPointerCapture(e.pointerId); } catch { /* the pointer is already gone */ }
  }

  function move(e: PointerEvent) {
    if (!app.W) return;
    app.hover = { x: e.offsetX, y: e.offsetY };
    over = e.currentTarget === top ? 0 : 1;
    if (painter.stroke) painter.move(app.map.toMap(e.offsetX, e.offsetY));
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
    if (clicked && e.button === 2) { app.pick = null; herder.drop(); }
    else if (clicked && app.E) {
      if ((app.tool === "look" && !app.radius || app.tool === "deer") && herder.choose(e.offsetX, e.offsetY)) return;
      herder.drop();
      app.choose(e.offsetX, e.offsetY);
    }
  }

  const cancel = () => { drag = null; app.dragging = false; painter.stroke = null; };
  const cell = $derived(app.hover && app.W && app.F && app.E && app.map.cellAt(app.hover.x, app.hover.y));
</script>

<svelte:window onresize={() => app.map?.draw()} />

{#snippet pointer(k: number)}
  {#if cell && app.hover && !app.dragging}
    {#if over === k}<Tip {cell} at={app.hover} l={k ? app.second! : app.layer!} />{:else}<i class="cross" style:left="{app.hover.x}px" style:top="{app.hover.y}px"></i>{/if}
  {/if}
{/snippet}

<div class="stage">
  <canvas class="gl" id="gl" bind:this={gl}></canvas>
  <canvas id="top" class={["top", { drag: app.dragging }]} aria-label="Map" tabindex="0" bind:this={top} oncontextmenu={(e) => e.preventDefault()}
    onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={() => (app.hover = null)} onpointercancel={cancel}></canvas>
  <div id="scale" class="p"><span class="num" id="where">{cell ? cellRef(cell) : ""}</span><div><small>{scale.text}</small><i style:width="{scale.px}px"></i></div></div>
  {@render pointer(0)}
</div>
{#if app.split}
  <div class="stage two">
    <canvas class="gl" bind:this={gl2}></canvas>
    <canvas class={["top", { drag: app.dragging }]} aria-label="Second map" tabindex="0" bind:this={top2} oncontextmenu={(e) => e.preventDefault()}
      onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={() => (app.hover = null)} onpointercancel={cancel}></canvas>
    {@render pointer(1)}
  </div>
{/if}
