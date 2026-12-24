// One storm sent by hand: how hard it blows, and what the last one did.
import { app } from "./app.svelte";
import { fmt } from "./util";

type Toll = { "stems felled": number; "basal area felled %": number; "by height": { above: number; stood: number; fell: number }[] };

const FULL_S = 20, RED_S = 60; // seconds in full red, and until it is gone

class Blower {
  gust = $state(50); // m/s
  last = $state.raw<{ world: unknown; gust: number; year: number; did: Toll } | null>(null);

  #at = 0; // when the last storm's trees went red
  #drawn = 0;

  /** Trees felled by the storm stand red on the forest, and fade. */
  #redden() {
    const { W, F, before, map } = app;
    if (!W || !F?.blown) return;
    const z = new Uint8Array(2 * W.c), was = before?.cover ?? F.cover;
    for (let i = 0; i < W.c; i++) {
      const lost = Math.round((F.blown[i] * Math.max(was[i], F.cover[i])) / 255);
      z[2 * i] = Math.min(F.cover[i], 255 - lost); z[2 * i + 1] = F.blown[i] && Math.max(1, lost);
    }
    for (const m of map.twin ? [map, map.twin] : [map]) m.put("uFelled", W.nx, W.ny, "rg", z, false);
    map.fell = 1; this.#at = performance.now(); map.draw();
  }
  tick(now: number) {
    const map = app.map;
    if (!map?.fell) return;
    const age = (now - this.#at) / 1000;
    map.fell = Math.max(0, Math.min(1, (RED_S - age) / (RED_S - FULL_S)));
    if (now - this.#drawn > 100 || !map.fell) { this.#drawn = now; if (app.view === "forest" || (app.split && app.other === "forest")) map.draw(); }
  }
  clear() { if (app.map) app.map.fell = 0; }

  blow() {
    const gust = this.gust, world = app.W;
    app.during("The storm is blowing", async () => {
      const r = await app.send<{ did: Toll }>("blow", { how: { gust } });
      if (!r) return;
      this.last = { world, gust, year: r.year, did: r.did };
      this.#redden();
      app.say(`Year ${fmt(r.year)}: the storm felled ${fmt(r.did["stems felled"])} trees.`);
    });
  }
}

export const blower = new Blower();
