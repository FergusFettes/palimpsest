<script lang="ts">
  // All that Fergus typed to the sessions that build this. The words are read from runs/said, never kept with the code.
  import Icon from "./Icon.svelte";
  import { nav } from "./nav.svelte";
  import { ask } from "./server";
  import { fmt, sum } from "./util";

  type Raw = { at: string; to: string; text: string; pasted: string[]; pictures: string[] };
  type Msg = Raw & { id: string; day: string; hour: number; time: string; n: number };
  const OFTEN = ["btw", "viewer", "paper", "deer", "please", ":)", "britain", "storm", "great stuff", "landsim", "thanks", "lol", "gm", "haha", "carrifran", "dude"];
  let all = $state.raw<Msg[]>([]), trouble = $state(""), fresh = $state(false), find = $state(""), who = $state(""), shown = $state(false), at = $state(""), page: HTMLElement;

  const count = (t: string) => t.split(/\s+/).filter(Boolean).length;
  const many = (n: number, w: string) => `${fmt(n)} ${w}${n === 1 ? "" : "s"}`;
  const named = (day: string, o: Intl.DateTimeFormatOptions) => new Date(day + "T12:00").toLocaleDateString("en-GB", o);
  const seek = (w: string) => new RegExp((/^\w/.test(w) ? "\\b" : "") + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
  const take = (rows: Raw[]) => (all = rows.map((r) => { const d = new Date(r.at); return { ...r, id: r.at + r.to, day: d.toLocaleDateString("sv"), hour: d.getHours(), time: d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }), n: count(r.text) }; }));
  $effect(() => {
    page.focus({ preventScroll: true });
    ask<Raw[]>("/said").then(take).catch((e) => (trouble = e.message)).then(() => ask<Raw[]>("/said", { again: true })).then(take).catch((e) => (trouble = e.message)).finally(() => (fresh = true));
  });

  const days = $derived([...new Set(all.map((m) => m.day))]);
  const folk = $derived([...all.reduce((a, m) => a.set(m.to, (a.get(m.to) ?? 0) + 1), new Map<string, number>())].sort((a, b) => b[1] - a[1]));
  const hours = $derived(all.reduce((a, m) => { const k = m.day + m.hour; a.set(k, [...(a.get(k) ?? []), m]); return a; }, new Map<string, Msg[]>()));
  const most = $derived(Math.max(1, ...[...hours.values()].map((h) => h.length)));
  const often = $derived(OFTEN.map((w) => [w, sum(all.map((m) => m.text.match(seek(w))?.length ?? 0))] as const).filter((x) => x[1]).sort((a, b) => b[1] - a[1]));
  const q = $derived(find.trim());
  const got = $derived(all.filter((m) => (!who || m.to === who) && (!shown || m.pictures.length) && (!q || m.text.search(seek(q)) >= 0)));
  const listed = $derived(days.map((day) => ({ day, rows: got.filter((m) => m.day === day) })).filter((d) => d.rows.length));

  type Bit = { t: string; hit: boolean };
  function bits(t: string): Bit[] {
    if (!q) return [{ t, hit: false }];
    const out: Bit[] = []; let i = 0;
    for (const m of t.matchAll(seek(q))) { out.push({ t: t.slice(i, m.index), hit: false }, { t: m[0], hit: true }); i = m.index + m[0].length; }
    return [...out, { t: t.slice(i), hit: false }];
  }
  /** Lines that begin with > are what Fergus was answering. */
  const pieces = (t: string) => t.split(/((?:^|\n)>[^\n]*(?:\n>[^\n]*)*)/).filter((x) => x.trim()).map((x) => ({ quoted: /^\n?>/.test(x), bits: bits(x.trim().replace(/^> ?/gm, (m) => (/^\n?>/.test(x) ? "" : m))) }));
  function go(m: Msg) {
    who = find = ""; shown = false; at = m.id;
    requestAnimationFrame(() => document.getElementById("s-" + m.id)?.scrollIntoView({ block: "center" }));
  }
</script>

<svelte:window onkeydown={(e) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) nav.shut(); }} />
<main id="beast" class="said" bind:this={page} tabindex="-1" aria-label="Everything Fergus said to the swarm">
  <header>
    <Icon name="said" /><h1>Everything Fergus said to the swarm</h1>
    <span role="status">{all.length && !fresh ? "Looking for new messages…" : ""}</span>
    <button class="b sm" onclick={() => nav.shut()}>Close <kbd>Esc</kbd></button>
  </header>
  {#if all.length}
    <div class="body">
      <div class="top2">
        <p class="lead">{many(all.length, "message")} and {fmt(sum(all.map((m) => m.n)))} words, typed to {folk.length} sessions from {named(days[0], { day: "numeric", month: "long" })} to {named(days.at(-1)!, { day: "numeric", month: "long", year: "numeric" })}.</p>
        <div class="both">
          <div>
            <h2>When</h2>
            <div class="hours">
              <span></span>{#each { length: 24 } as _, h (h)}<span class="num">{h % 3 ? "" : h}</span>{/each}<span></span>
              {#each days as d (d)}{let n = $derived(all.filter((m) => m.day === d))}
                <button class="day" onclick={() => go(n[0])}>{named(d, { weekday: "short", day: "numeric", month: "short" })}</button>
                {#each { length: 24 } as _, h (h)}{let a = $derived(hours.get(d + h))}{#if a}{let t = $derived(`${named(d, { weekday: "long" })} ${h}:00, ${many(a.length, "message")}`)}<button class="cell" title={t} aria-label={t} style:background="color-mix(in oklab, #1c4f70 {18 + 82 * Math.sqrt(a.length / most)}%, #ecebe2)" onclick={() => go(a[0])}></button>{:else}<i></i>{/if}{/each}
                <span class="num end">{n.length}</span>
              {/each}
            </div>
            <p class="sub">Each square is an hour, darker with more messages. Click one to go there.</p>
          </div>
          <div><h2>Said often</h2><div class="often">{#each often as [w, n] (w)}<button aria-pressed={q === w} onclick={() => (find = q === w ? "" : w)}>{w} <small class="num">{n}</small></button>{/each}</div></div>
        </div>
      </div>
      <div class="ask"><input class="txt" type="search" placeholder="Find a word" aria-label="Find a word" bind:value={find} /><label><input type="checkbox" bind:checked={shown} /> Only with pictures</label><small aria-live="polite">{got.length === all.length ? "" : `${many(got.length, "message")}, ${many(sum(got.map((m) => m.n)), "word")}`}</small></div>
      <nav aria-label="Said to">{#each folk as [k, n] (k)}<button class={{ neon: k === "neon" }} aria-current={who === k} onclick={() => (who = who === k ? "" : k)}>{k}<small class="num">{n}</small></button>{/each}</nav>
      <div class="list">
        {#each listed as d (d.day)}
          <section>
            <h2>{named(d.day, { weekday: "long", day: "numeric", month: "long" })} <small>{many(d.rows.length, "message")}, {many(sum(d.rows.map((m) => m.n)), "word")}</small></h2>
            {#each d.rows as m (m.id)}
              <div class={["msg", { on: at === m.id, neon: m.to === "neon" }]} id="s-{m.id}">
                <span class="num">{m.time}</span><button onclick={() => (who = who === m.to ? "" : m.to)}>{m.to}</button>
                <div>
                  {#each pieces(m.text) as x, k (k)}<p class={{ quoted: x.quoted }}>{#each x.bits as b, j (j)}{#if b.hit}<mark>{b.t}</mark>{:else}{b.t}{/if}{/each}</p>{/each}
                  {#if m.pictures.length}<div class="pics">{#each m.pictures as src, k (k)}<img {src} alt="Sent with this message" />{/each}</div>{/if}
                  {#each m.pasted as t, k (k)}<details><summary>Pasted, {many(count(t), "word")}</summary><pre>{t}</pre></details>{/each}
                </div>
              </div>
            {/each}
          </section>
        {:else}<p class="none">No message matches that.</p>{/each}
      </div>
    </div>
  {:else}<p class="none">{trouble || "Reading what was said…"}</p>{/if}
</main>
