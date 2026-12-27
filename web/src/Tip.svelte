<script lang="ts">
  import { app } from "./app.svelte";
  import { herder } from "./herder.svelte";
  import { inside, mean, species } from "./cells";
  import { values } from "./layers";
  import type { Cell, Layer } from "./types";
  import { cap, fmt, sum } from "./util";

  let { cell, at, l }: { cell: Cell; l: Layer; at: { x: number; y: number } } = $props();
  let width = $state(0);

  const cells = $derived(inside(cell, app.tool === "look" ? app.radius : 0)), many = $derived(cells.length > 1), first = $derived(cells[0]);

  /** What a layer has here: the main thing, and what goes with it. */
  function tell(l: Layer): [string, string] {
    const W = app.W!, F = app.F!, names = W.detail.labels, cover = fmt(mean(cells, (i) => F.cover[i] / 2.55)), tall = fmt(mean(cells, (i) => F.height[i] / 5));
    if (!many && !W.land[first]) return ["Sea", ""];
    if (l.key === "forest" && many) {
      const v = species(cells), all = sum(v), top = v.map((b, k): [number, number] => [b, k]).sort((a, b) => b[0] - a[0]).slice(0, 3).filter((a) => a[0] > 0.02 * all && all > 0.05);
      return [top.map(([b, k]) => `${cap(names[k])} ${fmt((100 * b) / all)}%`).join(", ") || "Open ground", `  ·  ${cover}% cover, tall trees ${tall} m`];
    }
    if (l.key === "forest") return F.taxon[first] === 255 ? ["Open ground", ""] : [cap(names[F.taxon[first]]), `, ${cover}% cover, ${tall} m tall`];
    const V = values(l);
    if (l.colours) {
      const n = new Map<number, number>();
      for (const i of cells) if (Number.isFinite(V[i])) n.set(V[i], (n.get(V[i]) ?? 0) + 1);
      return [[...n].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k, c]) => cap(l.labels![k]) + (many ? ` ${fmt((100 * c) / cells.length)}%` : "")).join(", ") || "No data", ""];
    }
    const v = mean(cells, (i) => V[i]);
    if (l.kinds && Number.isFinite(v)) {
      const each = l.kinds.map((k, j): [string, number] => { const U = values(l, j); return [k, mean(cells, (i) => U[i])]; }).slice(1).filter((a) => a[1] > 0).sort((a, b) => b[1] - a[1]);
      return [`${fmt(v, l.digits || 0)} ${l.unit}`, "  ·  " + each.map(([k, u]) => `${k} ${fmt(u, l.digits || 0)}`).join(", ")];
    }
    return Number.isFinite(v) ? [`${fmt(v, l.digits || 0)} ${l.unit === "0 to 1" ? "" : l.unit}`, many ? " on average" : ""] : ["No data", ""];
  }
  const said = $derived((app.split ? [app.layer!, app.second!] : [l]).map((x) => ({ l: x, text: tell(x) })));
  const more = $derived((app.W!.land[first] ? `  ·  ${fmt(mean(cells, (i) => app.G!.elev[i]))} m up` : "") + (many ? `  ·  ${fmt(cells.length)} cells` : ""));
  const river = $derived(app.show.rivers && app.tool === "look" && !app.radius ? app.map.riverAt(at.x, at.y) : null);
  const deer = $derived(app.F && app.show.deer && herder.herd?.all ? herder.count(cells) : 0);
  const water = $derived(!river ? "" : `${river.n || "Stream"}${river.w ? `, ${fmt(river.w, river.w < 10 ? 1 : 0)} m wide, ${fmt(river.q!, river.q! < 10 ? 1 : 0)} m³/s` : ""}  ·  `);
  const off = $derived(Math.max(14, Math.min(120, app.radius * app.map.cam.s) + 10));
</script>

<div id="tip" class="p" bind:offsetWidth={width} style:left="{Math.min(app.map.el.clientWidth - width - 8, at.x + off)}px" style:top="{Math.max(6, at.y - 34)}px">{#if water}<b>{water}</b>{/if}{#each said as s, k (k)}{#if k}<i class="or"></i>{/if}{#if app.split && s.l.key !== "forest"}{s.l.label}{" "}{/if}<b>{s.text[0]}</b>{s.text[1]}{/each}{more}{deer ? `  ·  ${fmt(deer)} deer` : ""}{cells.some((i) => app.void.has(i)) ? "  ·  bog in the national run: do not trust its trees" : ""}</div>
