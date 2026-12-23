// One storm sent by hand: how hard it blows, and what the last one did.
import { app } from "./app.svelte";
import { fmt } from "./util";

type Toll = { "stems felled": number; "basal area felled %": number; "by height": { above: number; stood: number; fell: number }[] };

class Blower {
  gust = $state(40); // m/s
  last = $state.raw<{ world: unknown; gust: number; year: number; did: Toll } | null>(null);

  blow() {
    const gust = this.gust, world = app.W;
    app.serial(async () => {
      const r = await app.send<{ did: Toll }>("blow", { how: { gust } });
      if (!r) return;
      this.last = { world, gust, year: r.year, did: r.did };
      app.setView("blown");
      app.say(`Year ${fmt(r.year)}: the storm felled ${fmt(r.did["stems felled"])} trees.`);
    });
  }
}

export const blower = new Blower();
