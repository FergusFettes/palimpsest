export type Edge = "north" | "east" | "south" | "west";
export type Drift = { edges: Edge[]; amount: Record<string, number>; mix: Record<string, number> };
export type Knob = { part: string; key: string; label: string; min: number; max: number; step: number; value: number; unit: string };
export type Note = { what: string; status: string; text: string };
export type Tool = { kind: string; per_ha: number };
export type Habitat = { name: string; label: string; share: number };
export type Settings = { world: string; name: string; seed: number; precision: string; versions: Record<string, string> };

/** What a world says about itself when it is opened. */
export type Head = {
  kind: string; nx: number; ny: number; cell_m: number; packets: number; size: string; settings: Settings;
  detail: { labels: string[]; colours: string[]; per: number };
  layers: { key: string; type: string; label: string; unit: string; per: number; max: number }[];
  tools: Tool[]; choices?: { plant?: string[] }; knobs: Knob[]; notes: Note[]; habitats?: Habitat[]; names?: Record<string, string[]>;
  work_max?: number; life?: string; can_paint?: boolean; can_drift?: boolean; drift?: Drift; painted?: number;
};
export type World = Head & { c: number; land: Uint8Array; elev: Uint16Array; rgb: number[][] };

export type Layer = {
  key: string; group: string; label: string; unit: string; status: string; text: string; digits?: number;
  ramp?: string; colours?: string[]; labels?: string[]; live?: string; lo: number; step: number; max?: number; span?: number;
  months?: boolean; kinds?: string[]; agg?: string; data?: Uint16Array;
  memo?: Record<number, Float32Array>; spans?: Record<string, [number, number]>; means?: Record<number, number[]>;
};
export type Ground = { layers: Layer[]; elev: Float32Array };

/** Deer by month: five bytes an animal, x and y as shares of the map's sides, then hind, stag or under one year. */
export type Herd = { made_up: boolean; months: Uint8Array[] };
export type Actor = { name: string; policy: string | null; free: boolean; work: number; place: [number, number] };
export type PacketHead = { why?: string; times: number[]; layers: string[]; ms?: number; mean: number[]; stats: string[]; actors: Actor[] };
/** One year as drawn: a byte a cell for each picture. */
export type Frame = { t: number; cover: Uint8Array; height: Uint8Array; taxon: Uint8Array; end?: End };
/** The last year of a packet, which also says what every species has. */
export type End = { h: PacketHead; frame: Frame; total: Uint8Array; share: Uint8Array; i: number; drawn?: boolean };

export type Cell = { x: number; y: number; mx: number; my: number };
export type Pick = Cell & { r: number };
export type Reply = { ok?: boolean; reason?: string; packet: number; year: number };
