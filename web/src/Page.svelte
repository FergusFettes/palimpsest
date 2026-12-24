<script lang="ts">
  import { app } from "./app.svelte";
  import { ask } from "./server";
  import { fresh, openAsked } from "./start";
  import { dice } from "./util";
  import About from "./About.svelte";
  import Climate from "./Climate.svelte";
  import Dialog from "./Dialog.svelte";
  import Dock from "./Dock.svelte";
  import Key from "./Key.svelte";
  import Layers from "./Layers.svelte";
  import MapView from "./MapView.svelte";
  import NameForm from "./NameForm.svelte";
  import Paint from "./Paint.svelte";
  import Seed from "./Seed.svelte";
  import Split from "./Split.svelte";
  import Stand from "./Stand.svelte";
  import Time from "./Time.svelte";
  import Worlds from "./Worlds.svelte";
  import { onMount } from "svelte";

  let shut: string | null = $state(""); // the world whose notice has been read
  $effect(() => { const id = app.id; if (!app.opened || !app.F) return; const t = setTimeout(() => (shut = id), 12000); return () => clearTimeout(t); });
  let about = $state(false), saving = $state(false), keeping = $state(false);
  $effect(() => { document.body.classList.toggle("split", app.split); });
  $effect(() => { void [app.E, app.solo]; if ([app.view, app.split ? app.other : ""].includes("stops") && app.solo !== null) app.stops(); });
  const side = $derived(app.tool === "paint" || app.tool === "seed");

  onMount(() => {
    if (!app.map) return;
    requestAnimationFrame(app.tick);
    if (location.hash.startsWith("#open=")) openAsked(location.hash.slice(6));
    else if (location.hash.length > 1) app.open(location.hash.slice(1));
    else fresh({ world: "lakes_fine", size: 100, model: "light", precision: "float32", seed: dice() }, "play");
  });

  function keys(e: KeyboardEvent) {
    const t = e.target as HTMLInputElement;
    if ((/INPUT|SELECT|TEXTAREA/.test(t.tagName) && !["range", "checkbox"].includes(t.type)) || document.querySelector("dialog[open]") || e.metaKey || e.ctrlKey || !app.W) return;
    const zoom = (f: number) => app.map.zoom(f, app.map.el.clientWidth / 2, app.map.el.clientHeight / 2);
    if (e.key === " " && t.tagName !== "BUTTON") { e.preventDefault(); app.togglePlay(); }
    else if (e.key >= "1" && e.key <= "9") { const k = app.tools[+e.key - 1]; if (k) app.setTool(k); }
    else if (e.key === "[" || e.key === "]") app.resize((app.radius || app.W.cell_m * 0.5) * (e.key === "]" ? 1.25 : 0.8));
    else if (e.key === "z" && app.tool === "paint") document.getElementById("pundo")!.click();
    else if (e.key === "+" || e.key === "=") zoom(1.3);
    else if (e.key === "-") zoom(1 / 1.3);
    else if (e.key === "c") app.setSplit(!app.split);
    else if (e.key === "," || e.key === ".") app.goto(app.year + (e.key === "." ? 1 : -1));
    else if (e.key === "h") { const on = !(app.left || app.right); app.left = app.right = on; }
    else if (e.key === "0") app.map.fit();
    else if (e.key === "Escape") { if (app.tool !== "look") app.setTool("look"); else app.pick = null; }
  }

  /** After a mouse click the keys go back to the map, so space plays rather than pressing the last button again. */
  function release(e: MouseEvent) {
    const b = (e.target as Element).closest?.("button");
    if (b && e.detail && !b.closest("dialog")) b.blur();
  }

  function save(name: string) {
    saving = false;
    app.serial(async () => { await ask(app.at("save"), { name }); app.say(`Saved as ${name}.`); });
  }
  function keep(name: string) {
    keeping = false;
    app.serial(async () => { await ask(app.at("keep-start"), { name }); app.say(`Kept as ${name}. Start new runs from it in the list of worlds.`); });
  }
</script>

<svelte:window onkeydown={keys} onclick={release} onhashchange={() => { const k = location.hash.slice(1); if (k && k !== app.id && !k.startsWith("open=")) app.open(k); }} />

<MapView />
{#if app.W && app.G && app.E}
  {#if app.tool === "paint"}<Paint keep={() => (keeping = true)} />{:else if app.tool === "seed"}<Seed />{:else if app.split ? app.table || app.pick : app.left}<Stand />{:else if !app.split}<button class="p fold l" title="Show what grows here (h)" onclick={() => (app.left = true)}>What grows here</button>{/if}
  {#if app.split}<Split />{:else if app.right}<Layers />{:else}<button class="p fold r" title="Show the map layers (h)" onclick={() => (app.right = true)}>Layers</button>{/if}
  {#if app.climate}<Climate />{/if}
  {#if !app.split && (side ? app.right : app.left)}<Key l={app.layer!} aside={side} />{/if}
  <Dock {side} />
{/if}
<Time about={() => (about = true)} save={() => (saving = true)} />
{#if app.opened && !app.split && !side && shut !== app.id}<div id="told" class="p"><b>{app.opened.title}, {app.tell(0)}.</b> Sizes and places inside each {app.opened.coarse / 1000} km square are the model's own.{#if app.opened.void}{" "}Hatched: bog in the national run, which wrongly grows only alder there, so do not trust those trees ({app.opened.void} of {app.opened.of} squares).{/if}<button aria-label="Close" title="Close. It stays under What this rests on" onclick={() => (shut = app.id)}>×</button></div>{/if}
{#if app.message}<div id="say" class="p" role="status">{app.message}</div>{/if}
{#if app.doing}<div id="doing" class="p" role="status"><i></i>{app.doing}…</div>{/if}
{#if app.waiting}<div id="wait"><div><b>{app.waiting.title}</b><br><small>{app.waiting.text}</small>{#if !app.waiting.over}<i></i>{/if}</div></div>{/if}

<Worlds />
<Dialog id="dabout" title="What this world rests on" bind:open={about}><About /></Dialog>
<Dialog id="dsave" title="Save this run" bind:open={saving}>{#if saving}<NameForm button="Save" placeholder="oak-wood-1" done={save} />{/if}</Dialog>
<Dialog id="dstart" title="Keep this starting forest" bind:open={keeping}>
  {#if keeping}<NameForm button="Keep" placeholder="affric-pinewood" done={keep} />{/if}
  <p class="after">Keeps this place and what you painted at year 0. You can start new runs from it in the list of worlds.</p>
</Dialog>
