// Starting a new world.
import { app } from "./app.svelte";
import { ask } from "./server";
import { nav } from "./nav.svelte";

export type Wanted = { opened?: { history: string; bp: number }; world?: string; size?: number; model?: string; precision?: string; disturbance?: string; plants?: boolean; water?: string; weather?: string; browsing?: string; floor?: string; wolves?: string; begins?: number; seed: number; box?: number[]; name?: string; wood?: string; from?: string };

/** This world again from year 0. The old one stays open, one step back in the browser. */
export function again() {
  app.setPlay(false);
  app.during("Going back to year 0", async () => {
    const { id } = await ask<{ id: string }>(app.at("again"));
    app.open(id);
    app.serial(() => app.say(`${app.tell(0)} again. Browser Back: the old world.`));
  });
}

export function fresh(o: Wanted, then: "play" | "paint") {
  if (nav.home) return void nav.open(o, true, then);
  const cut = o.world === "place" && o.size! < 1000;
  app.waiting = cut
    ? { title: `Cutting the ground of ${o.name}`, text: "Terrain, rivers, rock and climate, from files on this machine. 10 to 40 seconds the first time, quick after that." }
    : { title: "Building the world", text: "The first years take a few seconds." };
  app.setPlay(false);
  app.serial(async () => app.open((await ask<{ id: string }>("/new", o)).id, then));
}
