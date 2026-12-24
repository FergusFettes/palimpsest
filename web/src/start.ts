// Starting a new world.
import { app } from "./app.svelte";
import { ask } from "./server";
import { words } from "./util";

export type Wanted = { opened?: { history: string; bp: number }; world?: string; size?: number; model?: string; precision?: string; disturbance?: string; water?: string; weather?: string; begins?: number; seed: number; box?: number[]; name?: string; wood?: string; from?: string };

/** A 10 km square of a national run, asked for by the address of a new tab: #open=<what to build>. */
export function openAsked(asked: string) {
  let o: Wanted;
  try { o = JSON.parse(decodeURIComponent(asked)); } catch { return void (location.hash = ""); }
  app.waiting = { title: `Opening ${o.name}, ${words(o.opened!.bp)}`, text: "Cutting the ground, then growing sizes and places for 150 years. Half a minute to two minutes." };
  document.title = `Opening ${o.name}…`;
  app.serial(async () => {
    try { app.open((await ask<{ id: string }>("/new", o)).id); document.title = `${o.name}, ${words(o.opened!.bp)}: ready`; }
    catch (e) { app.waiting = { title: `${o.name} could not be opened`, text: `${(e as Error).message}. Close this tab and pick another place.`, over: true }; document.title = `${o.name}: failed`; }
  });
}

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
  const cut = o.world === "place" && o.size! < 1000;
  app.waiting = cut
    ? { title: `Cutting the ground of ${o.name}`, text: "Terrain, rivers, rock and climate, from files on this machine. 10 to 40 seconds the first time, quick after that." }
    : { title: "Building the world", text: "The first years take a few seconds." };
  app.setPlay(false);
  app.serial(async () => app.open((await ask<{ id: string }>("/new", o)).id, then));
}
