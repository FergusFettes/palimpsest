<script lang="ts">
  // A cut through the land along a line: today's heights, rock and loose cover, and the run's own peat and trees above them.
  import { heights, line, still, nation, type About, type Run } from "./playback";
  import { cap, fmt, toRef } from "./util";
  import { SEA } from "./ramps";

  type Spot = { e: number; n: number };
  let { run, cut, frame, at, hover, colour, close }: { run: Run; cut: { a: Spot; b: Spot }; frame: number; at: Spot | null; hover: (p: Spot | null) => void; colour: (name: string) => string; close: () => void } = $props();
  let canvas: HTMLCanvasElement, w = $state(0), failed = $state(""), told = $state("");
  const HIGH = 230, L = 44, R = 10, TOP = 44, FOOT = 22;
  type Got = { of: string; N: number; km: number; cell: number[]; z: number[]; rock: number[]; drift: number[]; lake: boolean[]; kinds: { rock: About; drift: About }; run: Awaited<ReturnType<typeof line>> };
  let got = $state.raw<Got | null>(null);
  const H = $derived(run.h);
  const sort = $derived(H.layers.some((l) => l.key.startsWith("crown_")) ? "crown_" : "share_"), kinds = $derived(H.layers.filter((l) => l.key.startsWith(sort)));
  const id = $derived(`${run.name} ${cut.a.e.toFixed(1)} ${cut.a.n.toFixed(1)} ${cut.b.e.toFixed(1)} ${cut.b.n.toFixed(1)}`);

  let wait = 0;
  $effect(() => {
    const of = id, r = run, { a, b } = cut, keys = [...kinds.map((l) => l.key), ...["cover", "peat_depth"].filter((k) => H.layers.some((l) => l.key === k))];
    clearTimeout(wait);
    wait = setTimeout(async () => {
      failed = "";
      try {
        const [g, up, rock, drift, lake] = await Promise.all([nation(), heights(), still("now_bedrock"), still("now_superficial"), still("now_water")]);
        const km = Math.hypot(b.e - a.e, b.n - a.n), N = Math.max(2, Math.min(500, Math.round(km * 3)));
        const q = Array.from({ length: N }, (_, i) => ({ e: a.e + ((b.e - a.e) * i) / (N - 1), n: a.n + ((b.n - a.n) * i) / (N - 1) }));
        const cell = q.map((p) => { const x = Math.floor((p.e * 1000 - r.h.west) / r.h.cell_m), y = Math.floor((r.h.north - p.n * 1000) / r.h.cell_m); return x < 0 || y < 0 || x >= r.h.nx || y >= r.h.ny ? -1 : r.at[y * r.h.nx + x]; });
        const here = q.map((p) => { const x = Math.floor((p.e * 1000 - g.west) / g.cell_m), y = Math.floor((g.north - p.n * 1000) / g.cell_m); return x < 0 || y < 0 || x >= g.nx || y >= g.ny ? -1 : y * g.nx + x; });
        const read = (d: Uint16Array | null, i: number) => (!d || i < 0 || d[i] === 65535 ? -1 : d[i]), about = (k: string) => g.layers.find((l) => l.key === k)!, on = cell.filter((c) => c >= 0);
        if (!on.length) throw new Error("No land of this run lies under the line.");
        const ran = await line(r, keys, on);
        if (of !== id) return;
        const s = about("now_water");
        got = { of, N, km, cell, z: q.map((p) => up(p.e, p.n)), rock: here.map((i) => read(rock, i)), drift: here.map((i) => read(drift, i)),
          lake: here.map((i) => { const v = read(lake, i); return v >= 0 && s.lo + v * s.step >= 50; }), kinds: { rock: about("now_bedrock"), drift: about("now_superficial") }, run: ran };
      } catch (e) { if (of === id) { failed = (e as Error).message; got = null; } }
    }, 150);
    return () => clearTimeout(wait);
  });

  /** What the run has at sample i in this frame. */
  function here(g: Got, i: number) {
    const c = g.cell[i], k = c < 0 ? -1 : frame * g.run.n + g.run.at.get(c)!;
    if (k < 0 || !g.run.land[k]) return null;
    const val = (key: string) => { const a = H.layers.find((l) => l.key === key)!, v = g.run.got[key]?.[k]; return v === undefined || v === a.none ? 0 : a.lo + v * a.step; };
    const mix = kinds.map((l) => val(l.key)), all = mix.reduce((x, y) => x + y, 0), cover = "cover" in g.run.got ? val("cover") / 100 : 0;
    const bare = kinds.length ? undefined : null; // a run without trees says nothing of them
    return { mix, all, cover: bare === null ? 0 : Math.min(1, cover), peat: "peat_depth" in g.run.got ? val("peat_depth") * (H.layers.find((l) => l.key === "peat_depth")!.unit === "cm" ? 0.01 : 1) : 0 };
  }
  const fix = (v: number) => { const s = Math.sin(v * 127.1) * 43758.5453; return s - Math.floor(s); };

  const scale = $derived.by(() => {
    if (!got) return null;
    const lo = Math.min(0, ...got.z), hi = Math.max(lo + 60, ...got.z), t = 10 ** Math.floor(Math.log10((hi - lo) / 4)), step = t * [1, 2, 5, 10].find((k) => k * t >= (hi - lo) / 4)!;
    const px = (HIGH - TOP - FOOT - 34) / (hi - lo);
    let most = 0.5;
    const p = H.layers.find((l) => l.key === "peat_depth");
    if (p && got.run.got.peat_depth) { let m = 0; for (const v of got.run.got.peat_depth) if (v !== p.none) m = Math.max(m, p.lo + v * p.step); most += p.unit === "cm" ? m / 100 : m; }
    const raw = 22 / (most * px), m = 10 ** Math.floor(Math.log10(Math.max(1, raw))), times = raw <= 1 ? 1 : [5, 2, 1].find((k) => k * m <= raw)! * m;
    return { lo, hi, step, px, times, y: (z: number) => TOP + (hi - z) * px, tall: Math.round((px * 1000 * got.km) / Math.max(1, w - L - R)) };
  });

  $effect(() => {
    if (!canvas || !w) return;
    const d = devicePixelRatio, g = canvas.getContext("2d")!;
    if (canvas.width !== Math.round(w * d)) canvas.width = Math.round(w * d);
    if (canvas.height !== HIGH * d) canvas.height = HIGH * d;
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, HIGH);
    if (!got || !scale) return;
    const s = scale, q = got, wide = w - L - R, X = (i: number) => L + (wide * i) / (q.N - 1), what = q.cell.map((_, i) => here(q, i)), foot = HIGH - FOOT, half = wide / (q.N - 1) / 2 + 0.4;
    const top = q.z.map((z) => s.y(z)), peat = what.map((v) => (v ? v.peat * s.times * s.px : 0)), loose = q.drift.map((k) => (k > 0 ? 12 : 0));
    const strip = (i: number, a: number[], b: (i: number) => number) => { // one sample wide, sloping with the land on either side
      const l = i ? (a[i] + a[i - 1]) / 2 : a[i], r = i < q.N - 1 ? (a[i] + a[i + 1]) / 2 : a[i], x = Math.max(L, X(i) - half), z = Math.min(w - R, X(i) + half);
      g.beginPath(); g.moveTo(x, l); g.lineTo(X(i), a[i]); g.lineTo(z, r); g.lineTo(z, b(i)); g.lineTo(x, b(i)); g.fill();
    };
    const under = top.map((y, i) => y + peat[i]), rock = under.map((y, i) => y + loose[i]), sea = s.y(0);
    for (let i = 0; i < q.N; i++) {
      const v = what[i], bed = q.rock[i], cover = q.drift[i];
      if (!v) { g.fillStyle = SEA; g.fillRect(X(i) - half, Math.min(sea, top[i]), 2 * half, foot - Math.min(sea, top[i])); continue; }
      g.fillStyle = bed < 0 ? "#cfcbc0" : q.kinds.rock.colours![bed]; strip(i, top, () => foot);
      if (loose[i] > 0.4) { g.fillStyle = cover > 0 ? q.kinds.drift.colours![cover] : "#d9d0bb"; strip(i, under, (k) => rock[k]); }
      if (peat[i] > 0.4) { g.fillStyle = "#4a3226"; strip(i, top, (k) => under[k]); }
    }
    g.strokeStyle = "#1c2733"; g.lineWidth = 1.2; g.beginPath();
    for (let i = 0, on = false; i < q.N; i++) { if (!what[i]) { on = false; continue; } if (on) g.lineTo(X(i), top[i]); else g.moveTo(X(i), top[i]); on = true; }
    g.stroke();
    g.fillStyle = "#5b9fc4";
    for (let i = 0; i < q.N; i++) if (what[i] && q.lake[i]) g.fillRect(X(i) - half, top[i] - 1, 2 * half, 4);
    // trees: how many stand is the cover, and their colours are the mix. A place keeps its luck, so what changes is the run.
    for (let x = L + 4, k = 0; x < w - R - 3; x += 6.5, k++) {
      const i = Math.round(((x - L) / wide) * (q.N - 1)), v = what[i];
      if (!v || q.lake[i] || !v.all || fix(k + 1) >= v.cover) continue;
      let u = fix(k + 501) * v.all, j = 0;
      while (j < v.mix.length - 1 && (u -= v.mix[j]) > 0) j++;
      const y = top[i], r = 4 + 1.4 * fix(k + 901);
      g.strokeStyle = "#5a4632"; g.lineWidth = 1.2; g.beginPath(); g.moveTo(x, y); g.lineTo(x, y - 6); g.stroke();
      g.fillStyle = colour(kinds[j].label); g.beginPath(); g.ellipse(x, y - 6 - r, r * 0.85, r * 1.15, 0, 0, 7); g.fill(); g.strokeStyle = "#1c273355"; g.lineWidth = 0.7; g.stroke();
    }
    g.font = "11px " + getComputedStyle(canvas).fontFamily; g.fillStyle = "#4a5560"; g.textAlign = "right"; g.textBaseline = "middle"; g.strokeStyle = "#1c273322"; g.lineWidth = 1;
    for (let z = Math.ceil(s.lo / s.step) * s.step; z <= s.hi; z += s.step) { z ||= 0; const y = s.y(z); g.fillText(`${fmt(z)}`, L - 7, y); g.beginPath(); g.moveTo(L - 4, y); g.lineTo(L, y); g.stroke(); }
    g.fillText("m", L - 7, TOP - 16);
    const t = 10 ** Math.floor(Math.log10(q.km / 5)), step = t * [1, 2, 5, 10].find((k) => k * t >= q.km / 5)!;
    g.textBaseline = "alphabetic";
    for (let k = 0; k <= q.km + 1e-6; k += step) { const x = L + (wide * k) / q.km; g.textAlign = k ? (x > w - 40 ? "right" : "center") : "left"; g.fillText(`${+k.toFixed(1)}${k + step > q.km ? " km" : ""}`, x, HIGH - 6); }
    if (at) { // where the pointer or the pin is, if it lies near the line
      const { a, b } = cut, u = ((at.e - a.e) * (b.e - a.e) + (at.n - a.n) * (b.n - a.n)) / q.km ** 2, off = Math.hypot(a.e + u * (b.e - a.e) - at.e, a.n + u * (b.n - a.n) - at.n);
      if (u >= 0 && u <= 1 && off < Math.max(1.5, q.km / 60)) {
        const x = L + wide * u, i = Math.round(u * (q.N - 1)), v = what[i], name = (l: About, k: number) => (k < 0 ? "" : cap(l.labels![k]));
        g.strokeStyle = "#c2185b"; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, 6); g.lineTo(x, foot); g.stroke();
        const lead = v && v.all && v.cover >= 0.01 ? v.mix.map((m, j) => ({ m, n: kinds[j].label })).sort((p, r) => r.m - p.m).slice(0, 3).filter((p) => p.m / v.all >= 0.05).map((p) => `${p.n.toLowerCase()} ${Math.round((100 * p.m) / v.all)}%`).join(", ") : "";
        told = !v ? "Sea in this year" : [`${fmt(q.z[i])} m up`, q.lake[i] ? "lake today" : "", v.peat >= 0.05 ? `peat ${v.peat.toFixed(1)} m` : "", q.drift[i] > 0 ? `${name(q.kinds.drift, q.drift[i])}` : "", name(q.kinds.rock, q.rock[i]), kinds.length ? `${Math.round(100 * v.cover)}% tree cover${lead ? `: ${lead}` : ""}` : ""].filter(Boolean).join(" · ");
        return;
      }
    }
    told = "";
  });
  const used = $derived.by(() => {
    if (!got) return [];
    const of = (a: About, v: number[], least: number) => [...new Set(v.filter((k) => k >= least))].map((k) => ({ n: cap(a.labels![k]), c: a.colours![k] }));
    return [...("peat_depth" in got.run.got ? [{ n: "Peat of the run", c: "#4a3226" }] : []), ...of(got.kinds.drift, got.drift, 1), ...of(got.kinds.rock, got.rock, 0)];
  });
  const ref = (p: Spot) => (p.e >= 0 && p.n >= 0 && p.e < 700 && p.n < 1300 ? toRef((p.e / 10) | 0, (p.n / 10) | 0) : "");
  function over(e: PointerEvent) { const b = canvas.getBoundingClientRect(), u = Math.max(0, Math.min(1, (e.clientX - b.left - L) / (w - L - R))); hover({ e: cut.a.e + u * (cut.b.e - cut.a.e), n: cut.a.n + u * (cut.b.n - cut.a.n) }); }
</script>

<div class="cut" bind:clientWidth={w}>
  <div class="row"><b>From {ref(cut.a)} to {ref(cut.b)}{got ? `, ${fmt(got.km, got.km < 20 ? 1 : 0)} km` : ""}</b><small>{told}</small><button class="b sm" aria-label="Close the cross-section" onclick={close}>×</button></div>
  <canvas bind:this={canvas} style:height="{HIGH}px" onpointermove={over} onpointerleave={() => hover(null)}></canvas>
  {#if failed}<p>{failed}</p>{:else if !got || got.of !== id}<p>Cutting through the land…</p>{/if}
  {#if got && scale}<div class="kinds">{#each used as u (u.n)}<span><i style:background={u.c}></i>{u.n}</span>{/each}</div>
    <small>Heights drawn {scale.tall < 2 ? "true" : `${fmt(scale.tall)} times too steep`}{"peat_depth" in got.run.got && scale.times > 1 ? `, peat ${fmt(scale.times)} times thicker than that` : ""}. Heights, rock and loose cover are today's; how thick the loose cover is, is not known here, so it is drawn as one band. {kinds.length ? "Trees: how many is the cover, colours are the mix; the run has no heights, so all are one size." : "This run has no trees."}</small>{/if}
</div>
