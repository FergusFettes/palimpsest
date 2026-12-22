// A fire lit by hand: the weather it burns in, and where it starts.
import { app } from "./app.svelte";
import type { XY } from "./atlas.js";
import { fmt } from "./util";

class Lighter {
  month = $state(4);
  dry_days = $state(10);
  wind = $state(5); // m/s
  source = $state(225); // the bearing it blows from
  hours = $state(3);

  light(place: XY) {
    const { month, dry_days, wind, source, hours } = this;
    app.serial(async () => {
      const r = await app.send<{ did: Record<string, number> }>("light", { place, how: { month, dry_days, wind, source, hours } });
      if (r) app.say(`Year ${fmt(r.year)}: it burned ${r.did.ha < 0.1 ? "under 0.1" : fmt(r.did.ha, r.did.ha < 100 ? 1 : 0)} ha and killed ${fmt(r.did["stems killed"])} trees.`);
    });
  }

  /** Where it starts, and which way the wind takes it. */
  marks(x: CanvasRenderingContext2D) {
    const h = app.hover;
    if (!h) return;
    const a = ((this.source + 90) * Math.PI) / 180, l = 14 + 3 * this.wind, X = h.x + l * Math.cos(a), Y = h.y + l * Math.sin(a);
    for (const [c, n] of [["#f7f6f0", 5], ["#b0134f", 2]] as const) {
      x.strokeStyle = c; x.lineWidth = n; x.beginPath(); x.arc(h.x, h.y, 5, 0, 7);
      if (this.wind) {
        x.moveTo(h.x + 5 * Math.cos(a), h.y + 5 * Math.sin(a)); x.lineTo(X, Y);
        for (const d of [2.6, -2.6]) { x.moveTo(X, Y); x.lineTo(X + 8 * Math.cos(a + d), Y + 8 * Math.sin(a + d)); }
      }
      x.stroke();
    }
  }
}

export const lighter = new Lighter();
